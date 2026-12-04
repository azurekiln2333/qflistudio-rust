//! Descriptor-only admission for Next's already prepared private session.
//! System ancestors need search permission, not directory-read permission.

use std::ffi::CString;
use std::fs::File;
use std::io::{self, Read};
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd, RawFd};
use std::os::unix::fs::MetadataExt;
use std::path::{Path, PathBuf};
use std::time::Instant;

use crate::request::{REQUEST_MAX_BYTES, ValidatedRequest};

// Android arm64 overrides the generic fcntl values before including them.
#[cfg(all(target_os = "android", target_arch = "aarch64"))]
const DIRECTORY: i32 = 0o40000;
#[cfg(all(target_os = "android", target_arch = "aarch64"))]
const NOFOLLOW: i32 = 0o100000;
#[cfg(not(all(target_os = "android", target_arch = "aarch64")))]
const DIRECTORY: i32 = 0o200000;
#[cfg(not(all(target_os = "android", target_arch = "aarch64")))]
const NOFOLLOW: i32 = 0o400000;
const PATH: i32 = 0o10000000;
const CLOEXEC: i32 = 0o2000000;
const NONBLOCK: i32 = 0o4000;

fn invalid() -> io::Error { io::Error::new(io::ErrorKind::PermissionDenied, "invalid private session input") }

fn components(path: &str) -> io::Result<Vec<&str>> {
    if !path.starts_with('/') || path.len() > 4096 || path.contains('\0') { return Err(invalid()); }
    if path == "/" { return Ok(Vec::new()); }
    let parts: Vec<_> = path[1..].split('/').collect();
    if parts.iter().any(|part| part.is_empty() || *part == "." || *part == "..") { return Err(invalid()); }
    Ok(parts)
}

fn open_at(parent: RawFd, name: &str, flags: i32) -> io::Result<OwnedFd> {
    let name = CString::new(name).map_err(|_| invalid())?;
    let fd = unsafe { libc::openat(parent, name.as_ptr(), flags) };
    if fd < 0 { Err(io::Error::last_os_error()) } else { Ok(unsafe { OwnedFd::from_raw_fd(fd) }) }
}

fn descriptor_info(fd: RawFd) -> io::Result<libc::stat> {
    let mut info = std::mem::MaybeUninit::<libc::stat>::uninit();
    if unsafe { libc::fstat(fd, info.as_mut_ptr()) } != 0 { return Err(io::Error::last_os_error()); }
    Ok(unsafe { info.assume_init() })
}

pub struct Directory { fd: OwnedFd, path: PathBuf }

impl Directory {
    fn open(path: &str) -> io::Result<Self> {
        if !cfg!(any(all(target_os = "linux", target_arch = "x86_64"),
                      all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))) {
            return Err(invalid());
        }
        let mut fd = open_at(libc::AT_FDCWD, "/", PATH | DIRECTORY | NOFOLLOW | CLOEXEC)?;
        for part in components(path)? { fd = open_at(fd.as_raw_fd(), part, PATH | DIRECTORY | NOFOLLOW | CLOEXEC)?; }
        if descriptor_info(fd.as_raw_fd())?.st_mode & libc::S_IFMT != libc::S_IFDIR { return Err(invalid()); }
        Ok(Self { fd, path: PathBuf::from(path) })
    }

    fn private(path: &str, exact_mode: bool) -> io::Result<Self> {
        let directory = Self::open(path)?;
        let info = descriptor_info(directory.fd.as_raw_fd())?;
        if info.st_uid != unsafe { libc::geteuid() } || info.st_mode & 0o022 != 0
            || (exact_mode && info.st_mode & 0o7777 != 0o700)
        { return Err(invalid()); }
        Ok(directory)
    }

    fn same(&self, other: &Self) -> io::Result<bool> {
        let left = descriptor_info(self.fd.as_raw_fd())?;
        let right = descriptor_info(other.fd.as_raw_fd())?;
        Ok((left.st_dev, left.st_ino) == (right.st_dev, right.st_ino))
    }

    fn regular(&self, relative: &str, maximum: usize, private_mode: bool) -> io::Result<File> {
        let parts: Vec<_> = relative.split('/').collect();
        if parts.is_empty() || parts.iter().any(|part| part.is_empty() || *part == "." || *part == "..") {
            return Err(invalid());
        }
        let mut parent = None;
        for part in &parts[..parts.len() - 1] {
            let fd = open_at(parent.as_ref().map_or(self.fd.as_raw_fd(), |fd: &OwnedFd| fd.as_raw_fd()),
                             part, PATH | DIRECTORY | NOFOLLOW | CLOEXEC)?;
            parent = Some(fd);
        }
        let fd = open_at(parent.as_ref().map_or(self.fd.as_raw_fd(), AsRawFd::as_raw_fd),
                         parts[parts.len() - 1], libc::O_RDONLY | NOFOLLOW | NONBLOCK | CLOEXEC)?;
        let info = descriptor_info(fd.as_raw_fd())?;
        if info.st_mode & libc::S_IFMT != libc::S_IFREG || info.st_uid != unsafe { libc::geteuid() }
            || info.st_size < 0 || info.st_size as u64 > maximum as u64
            || (private_mode && info.st_mode & 0o7777 != 0o600)
        { return Err(invalid()); }
        Ok(File::from(fd))
    }
}

/// Pin the request once; all reads and both metadata checks use that same fd.
pub fn request(path: &str) -> io::Result<Vec<u8>> {
    let parts = components(path)?;
    if parts.is_empty() { return Err(invalid()); }
    let (parent, leaf) = path.rsplit_once('/').ok_or_else(invalid)?;
    let directory = Directory::private(if parent.is_empty() { "/" } else { parent }, true)?;
    let mut file = directory.regular(leaf, REQUEST_MAX_BYTES, true)?;
    let before = file.metadata()?;
    let mut bytes = Vec::with_capacity(before.len() as usize);
    (&mut file).take((REQUEST_MAX_BYTES + 1) as u64).read_to_end(&mut bytes)?;
    let after = file.metadata()?;
    if bytes.len() > REQUEST_MAX_BYTES || bytes.len() as u64 != before.len() || before.len() != after.len()
        || (before.dev(), before.ino(), before.mtime(), before.mtime_nsec(), before.ctime(), before.ctime_nsec())
           != (after.dev(), after.ino(), after.mtime(), after.mtime_nsec(), after.ctime(), after.ctime_nsec())
        || after.mode() & 0o7777 != 0o600 || after.uid() != unsafe { libc::geteuid() }
    { return Err(invalid()); }
    Ok(bytes)
}

/// Descriptors remain live through the native session; the adapter independently
/// pins compiler roots at create rather than using these paths as capabilities.
pub struct Inputs {
    pub source: PathBuf,
    pub sysroot: PathBuf,
    _roots: [Directory; 4],
    _entry: File,
}

pub fn admit(request: &ValidatedRequest) -> io::Result<Inputs> {
    let project = Directory::private(&request.project_root, false)?;
    let output = Directory::private(&request.output_dir, true)?;
    let assets = Directory::private(&request.assets_root, false)?;
    let sysroot_path = Path::new(&request.assets_root).join("sysroot");
    let sysroot = Directory::private(sysroot_path.to_str().ok_or_else(invalid)?, false)?;
    if project.same(&output)? || project.same(&assets)? || output.same(&assets)? { return Err(invalid()); }
    // Compare a direct dot descriptor with the pinned project. Never traverse
    // /proc/self/cwd as a source/root capability.
    let dot = open_at(libc::AT_FDCWD, ".", PATH | DIRECTORY | NOFOLLOW | CLOEXEC)?;
    let observed = descriptor_info(dot.as_raw_fd())?;
    let expected = descriptor_info(project.fd.as_raw_fd())?;
    if (observed.st_dev, observed.st_ino) != (expected.st_dev, expected.st_ino) { return Err(invalid()); }
    let entry = project.regular(&request.entry, 8 * 1024 * 1024, false)?;
    let source = project.path.join(&request.entry);
    Ok(Inputs { source, sysroot: sysroot.path.clone(), _roots: [project, output, assets, sysroot], _entry: entry })
}

/// Native libraries have package/system ownership, never an assumed Next UID.
/// Resolve the actual executable rather than trusting argv[0] or an env path.
pub fn installed_libraries(backend: &str) -> io::Result<(PathBuf, PathBuf)> {
    if backend.len() > 128 || !backend.starts_with("lib") || !backend.ends_with(".so")
        || backend.bytes().any(|byte| !(byte.is_ascii_alphanumeric() || b"+._-".contains(&byte)))
    { return Err(invalid()); }
    let executable = std::fs::read_link("/proc/self/exe")?;
    if executable.file_name().and_then(|value| value.to_str()) != Some("libqfli_toolchain.so") {
        return Err(invalid());
    }
    let parent = executable.parent().and_then(Path::to_str).ok_or_else(invalid)?;
    let root = Directory::open(parent)?;
    let info = descriptor_info(root.fd.as_raw_fd())?;
    if info.st_mode & 0o022 != 0 { return Err(invalid()); }
    for name in ["libqfli_toolchain.so", "libqfli_miri.so", backend] {
        let fd = open_at(root.fd.as_raw_fd(), name, libc::O_RDONLY | NOFOLLOW | NONBLOCK | CLOEXEC)?;
        let info = descriptor_info(fd.as_raw_fd())?;
        if info.st_mode & libc::S_IFMT != libc::S_IFREG || info.st_mode & 0o022 != 0 { return Err(invalid()); }
    }
    Ok((root.path.join("libqfli_miri.so"), root.path.join(backend)))
}

pub fn finite_stdin(maximum: usize, deadline: Instant) -> io::Result<Vec<u8>> {
    let flags = unsafe { libc::fcntl(0, libc::F_GETFL) };
    if flags < 0 || unsafe { libc::fcntl(0, libc::F_SETFL, flags | NONBLOCK) } < 0 { return Err(io::Error::last_os_error()); }
    let mut bytes = Vec::new();
    loop {
        super::process::wait_fd(0, libc::POLLIN, deadline)?;
        let mut chunk = [0u8; 8192];
        let capacity = chunk.len().min(maximum.saturating_sub(bytes.len()) + 1);
        let length = unsafe { libc::read(0, chunk.as_mut_ptr().cast(), capacity) };
        if length == 0 { return Ok(bytes); }
        if length < 0 {
            let error = io::Error::last_os_error();
            if matches!(error.kind(), io::ErrorKind::Interrupted | io::ErrorKind::WouldBlock) { continue; }
            return Err(error);
        }
        bytes.extend_from_slice(&chunk[..length as usize]);
        if bytes.len() > maximum { return Err(io::Error::new(io::ErrorKind::InvalidData, "finite stdin exceeds its bound")); }
    }
}

#[cfg(test)]
include!("paths_tests.rs");
