//! Shared read-only compiler boundary for the embedded run, analysis and debug
//! entry points.
//!
//! The embedded sessions compile learner source with the pinned rustc. Plain
//! rustc reads source through `RealFileLoader`, which follows symlinks, opens
//! FIFOs and reads any host path that `mod`, `#[path]`, `include!`,
//! `include_str!` or `include_bytes!` names. This module installs one
//! session-scoped replacement so all three entry points share a single policy.
//!
//! What the boundary enforces:
//!
//! * Two read roots only: the canonical project (or analysis mirror) root and
//!   the trusted packaged sysroot. Every other path is denied.
//! * Descriptor-relative `openat` traversal that never follows a symlink,
//!   rejects non-regular files (FIFO, device, socket) and bounds every read.
//! * A session working directory taken from the project root, so nothing reads
//!   or mutates the host process cwd.
//! * The patched `Options::embedded_boundary` switch, which also removes the
//!   ambient environment fallback of `env!`/`option_env!` and makes a missing
//!   `Config::file_loader` a fatal error instead of a silent downgrade.
//!
//! The boundary fails closed. A root that cannot be opened, an unsupported
//! host, or an argument surface this policy cannot cover stops the compiler
//! before the session exists. It never degrades to an unrestricted loader.
//!
//! What it deliberately is not: a process sandbox. Compiler metadata
//! (`--extern` libraries), codegen backend loading and generated output files
//! are separate host paths. See
//! `research/compiler-boundary-integration-current.md` for the exact gaps and
//! the gates that remain before any confinement claim.

use std::io;
use std::path::{Component, Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

use rustc_interface::interface::Config;
use rustc_span::fatal_error::FatalError;
use rustc_span::source_map::FileLoader;

/// Largest single source file the compiler may read.
const MAX_FILE_BYTES: u64 = 8 * 1024 * 1024;
/// Largest total of source bytes one session may read across all files.
const MAX_TOTAL_BYTES: u64 = 64 * 1024 * 1024;

/// Whether this host has a verified `openat` flag layout.
///
/// The values are not generic across the architectures this product ships. The
/// OpenHarmony ARM-family and x86_64 userspace headers disagree:
///
/// * `aarch64-linux-ohos/bits/fcntl.h` and `arm-linux-ohos/bits/fcntl.h`
///   define `O_DIRECTORY 040000` and `O_NOFOLLOW 0100000`;
/// * `x86_64-linux-ohos/bits/fcntl.h` defines `O_DIRECTORY 0200000` and
///   `O_NOFOLLOW 0400000`.
///
/// Both keep `O_NONBLOCK 04000` and `O_CLOEXEC 02000000`, and both `fcntl.h`
/// files reach `bits/fcntl.h` through one `#include`.
///
/// Only a target whose userspace header was actually read is accepted. The
/// adapter builds for `aarch64-unknown-linux-ohos` and
/// `x86_64-unknown-linux-ohos`, both verified, and `armv7-unknown-linux-ohos`
/// inherits the same verified ARM header. Android is separately admitted only
/// for aarch64/x86_64, using the actual NDK 27.0.12077973 header chain recorded
/// in the native driver plan. Android ARM64 overrides O_DIRECTORY/O_NOFOLLOW
/// before including asm-generic/fcntl.h; x86_64 uses the generic values.
/// Every other host remains refused; no generic Linux layout is inferred.
///
/// OpenHarmony is identified by `target_env`, not by `target_os`. In the pinned
/// compiler `base::linux_ohos::opts()` sets `env: Env::Ohos` but inherits
/// `os: Os::Linux` from `base::linux::opts()`, so every `*-unknown-linux-ohos`
/// target reports `target_os = "linux"` with `target_env = "ohos"`. Checking
/// `target_os = "ohos"` would match nothing.
const fn host_supported() -> bool {
    cfg!(all(target_os = "linux", target_env = "ohos"))
        && cfg!(any(
            target_arch = "aarch64",
            target_arch = "arm",
            target_arch = "x86_64",
        ))
}

// An OpenHarmony architecture with no verified userspace header is a build-time
// refusal, not a runtime one: the flag constants below would be undefined, and
// guessing them is exactly what this module must never do.
#[cfg(all(
    target_env = "ohos",
    not(any(target_arch = "aarch64", target_arch = "arm", target_arch = "x86_64")),
))]
compile_error!("this OpenHarmony architecture has no verified `openat` flag layout");

/// A denial or limit failure the adapter reports as an explicit boundary
/// failure instead of a user-source verdict.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BoundaryFailure {
    pub reason: &'static str,
    pub path: Option<PathBuf>,
    /// Underlying OS error text, when the failure came from a syscall.
    pub detail: Option<String>,
}

impl BoundaryFailure {
    fn new(reason: &'static str, path: Option<&Path>) -> Self {
        Self { reason, path: path.map(Path::to_path_buf), detail: None }
    }
}

impl std::fmt::Display for BoundaryFailure {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{}", self.reason)?;
        match &self.path {
            Some(path) => write!(formatter, ": {}", path.display())?,
            None => {}
        }
        if let Some(detail) = &self.detail {
            write!(formatter, " ({detail})")?;
        }
        Ok(())
    }
}

/// A policy denial. Always `PermissionDenied`, which is also the marker the
/// traversal uses to tell a policy refusal from an ordinary OS error.
fn denied(reason: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, reason)
}

/// Stops the session through the channel the adapter already catches with
/// `rustc_driver::catch_fatal_errors`.
fn fail_closed() -> ! {
    FatalError.raise()
}

/// One authorized read root, pinned by an open descriptor so a later rename of
/// the root path cannot redirect a read.
struct RootHandle {
    /// Path spelling of the root. OHOS canonicalizes legacy roots; Android
    /// keeps the validated canonical lexical spelling pinned by descriptor.
    path: PathBuf,
    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    directory: File,
}

impl RootHandle {
    /// Descriptor pinning follows the selected Android layout. Only toolchain
    /// constructors add staged-root owner/mode requirements; legacy ABI-1
    /// constructor semantics remain unchanged.
    fn open(path: &Path, require_android_owner: bool) -> io::Result<Self> {
        if !path.is_absolute() {
            return Err(denied("compiler read root must be absolute"));
        }
        #[cfg(not(target_os = "android"))]
        let _ = require_android_owner;
        #[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
        {
            if !require_android_owner {
                return Err(denied("descriptor-relative traversal is unavailable on this host"));
            }
            let path = android_absolute_path(path)?;
            let directory = descriptor::open_absolute_root(&path)?;
            validate_android_root(&directory)?;
            return Ok(Self { path, directory });
        }
        #[cfg(target_env = "ohos")]
        {
            // Keep legacy OHOS root resolution and open flags unchanged.
            let path = path.canonicalize()?;
            if !path.is_dir() {
                return Err(denied("compiler read root is not a directory"));
            }
            let directory = OpenOptions::new()
                .read(true)
                .custom_flags(O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
                .open(&path)?;
            Ok(Self { path, directory })
        }
        #[cfg(not(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))))]
        {
            let _ = path;
            Err(denied("descriptor-relative traversal is unavailable on this host"))
        }
    }

    /// Fresh descriptor for the pinned root directory.
    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn clone_directory(&self) -> io::Result<File> {
        self.directory.try_clone()
    }
}

/// Per-session state: authorized roots, byte budget and the first failure.
///
/// A root is `None` only when it could not be pinned. That case always records
/// a failure, and `install` then stops the compiler before traversal can run.
pub struct CompilerBoundary {
    /// Canonical project path, also the session working directory. Kept even
    /// when the descriptor could not be pinned, so reporting stays specific.
    project_path: PathBuf,
    project: Option<RootHandle>,
    sysroot: Option<RootHandle>,
    consumed: Mutex<u64>,
    /// Separate from `consumed` so recording never contends with accounting.
    failure: Mutex<Option<BoundaryFailure>>,
    reads: AtomicU64,
    /// Only the additive toolchain constructors may admit Android hosts.
    allow_android_toolchain: bool,
}

impl CompilerBoundary {
    /// Boundary for an ordinary run session. `project` is the explicit project
    /// root when the caller supplied one, otherwise the entry source's parent.
    ///
    /// Never returns a skip: a root that cannot be opened is recorded as a
    /// failure and `install` then stops the compiler.
    pub fn for_run(project: Option<&Path>, source: &str, sysroot: &str) -> Arc<Self> {
        let project: PathBuf = match project {
            Some(root) => root.to_path_buf(),
            None => match Path::new(source).parent() {
                Some(parent) => parent.to_path_buf(),
                None => return Self::rejected("source path has no parent directory"),
            },
        };
        Self::open(&project, Path::new(sysroot))
    }

    /// Boundary for an analysis session. ABI 1 has no explicit project root for
    /// analysis, so the entry source's parent — the immutable mirror — is the
    /// only correct choice.
    pub fn for_analysis(source: &str, sysroot: &str) -> Arc<Self> {
        match Path::new(source).parent() {
            Some(parent) => Self::open(parent, Path::new(sysroot)),
            None => Self::rejected("analysis source path has no parent directory"),
        }
    }

    /// A boundary that can never be installed; always records a failure.
    fn rejected(reason: &'static str) -> Arc<Self> {
        Arc::new(Self {
            project_path: PathBuf::new(),
            project: None,
            sysroot: None,
            consumed: Mutex::new(0),
            failure: Mutex::new(Some(BoundaryFailure::new(reason, None))),
            reads: AtomicU64::new(0),
            allow_android_toolchain: false,
        })
    }

    /// Toolchain-only explicit roots. Validate the entry through the pinned
    /// project descriptor before returning a usable boundary. The sysroot is
    /// never an alternative location for the entry.
    pub fn for_toolchain(project: &Path, source: &str, sysroot: &str) -> Arc<Self> {
        if !cfg!(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))) {
            return Self::rejected("toolchain compiler boundary unsupported on this host");
        }
        let boundary = Self::open_with_android_policy(project, Path::new(sysroot), true);
        if boundary.failure().is_none() {
            if let Err(error) = boundary.validate_entry(Path::new(source)) {
                boundary.record(annotate(
                    BoundaryFailure::new("compiler entry is not an owned regular file in the project root", Some(Path::new(source))),
                    &error,
                ));
            }
        }
        boundary
    }

    fn open(project: &Path, sysroot: &Path) -> Arc<Self> {
        Self::open_with_android_policy(project, sysroot, false)
    }

    fn open_with_android_policy(project: &Path, sysroot: &Path, require_android_owner: bool) -> Arc<Self> {
        let project_root = RootHandle::open(project, require_android_owner);
        let sysroot_root = RootHandle::open(sysroot, require_android_owner);

        let failure = match (&project_root, &sysroot_root) {
            (Err(error), _) => Some(annotate(
                BoundaryFailure::new("compiler project read root cannot be opened", Some(project)),
                error,
            )),
            (_, Err(error)) => Some(annotate(
                BoundaryFailure::new("compiler sysroot read root cannot be opened", Some(sysroot)),
                error,
            )),
            _ => None,
        };

        let project_path = project_root
            .as_ref()
            .map(|root| root.path.clone())
            .unwrap_or_else(|_| project.to_path_buf());

        Arc::new(Self {
            project_path,
            project: project_root.ok(),
            sysroot: sysroot_root.ok(),
            consumed: Mutex::new(0),
            failure: Mutex::new(failure),
            reads: AtomicU64::new(0),
            allow_android_toolchain: require_android_owner,
        })
    }

    /// The first boundary failure, for adapter-level reporting.
    pub fn failure(&self) -> Option<BoundaryFailure> {
        self.failure.lock().ok().and_then(|failure| failure.clone())
    }

    /// Source bytes this session has read so far.
    pub fn consumed_bytes(&self) -> u64 {
        self.consumed.lock().map(|consumed| *consumed).unwrap_or(0)
    }

    /// Session working directory. Never the host process cwd.
    fn working_directory(&self) -> PathBuf {
        self.project_path.clone()
    }

    fn record(&self, failure: BoundaryFailure) -> BoundaryFailure {
        if let Ok(mut slot) = self.failure.lock() {
            if slot.is_none() {
                *slot = Some(failure.clone());
            }
        }
        failure
    }

    fn deny(&self, reason: &'static str, path: Option<&Path>) -> io::Error {
        self.record(BoundaryFailure::new(reason, path));
        denied(reason)
    }

    fn charge(&self, bytes: u64) -> io::Result<()> {
        let mut consumed = self
            .consumed
            .lock()
            .map_err(|_| denied("compiler boundary accounting lock poisoned"))?;
        let next = consumed
            .checked_add(bytes)
            .ok_or_else(|| denied("compiler boundary byte accounting overflow"))?;
        if next > MAX_TOTAL_BYTES {
            return Err(self.deny("session source read limit reached", None));
        }
        *consumed = next;
        Ok(())
    }

    /// Installs the boundary into a session configuration.
    ///
    /// Call from `Callbacks::config`, before the session exists. Every path
    /// that cannot be confined stops the compiler here; none of them leaves the
    /// session running against the unrestricted default loader.
    pub fn install(self: &Arc<Self>, config: &mut Config) {
        // A boundary that could not establish its roots must not silently skip
        // installation: without this the session would run with
        // `RealFileLoader`, no flag and no confinement.
        if self.failure().is_some() {
            self.ensure_refusal(config);
            fail_closed();
        }
        if !host_supported() && !self.allow_android_toolchain {
            self.record(BoundaryFailure::new("compiler boundary unsupported on this host", None));
            self.ensure_refusal(config);
            fail_closed();
        }
        // `file_path_mapping` resolves `-Zremap-cwd-prefix` against the host
        // process cwd. The embedded surface never sets it, so a value here means
        // the argument surface changed.
        if config.opts.unstable_opts.remap_cwd_prefix.is_some() {
            self.record(BoundaryFailure::new(
                "embedded compiler sessions do not remap a host working directory",
                None,
            ));
            self.ensure_refusal(config);
            fail_closed();
        }
        // These sessions never pass `--extern`, so a non-empty map means a
        // caller changed the argument surface; stop before a crate is loaded.
        if config.opts.externs.iter().next().is_some() {
            self.record(BoundaryFailure::new(
                "embedded compiler sessions do not load external crates",
                None,
            ));
            self.ensure_refusal(config);
            fail_closed();
        }
        // Library search paths are not inspected here: the adapter argument
        // surface never contains `-L`, and a proc-macro crate root reached by
        // any route is refused by the patched `register_crate` before `dlsym`.
        config.opts.embedded_boundary = true;
        config.file_loader = Some(Box::new(Loader { boundary: Arc::clone(self) }));
    }

    /// Marks the configuration as an embedded, confined session on a refusal
    /// path.
    ///
    /// The patched switch also makes the compiler refuse a session with no
    /// loader, so setting both here keeps the refusal double-sided: even if a
    /// caller swallowed the fatal error, the session could not start
    /// unrestricted. The loader can only deny, so installing it is safe.
    fn ensure_refusal(self: &Arc<Self>, config: &mut Config) {
        config.opts.embedded_boundary = true;
        if config.file_loader.is_none() {
            config.file_loader = Some(Box::new(Loader { boundary: Arc::clone(self) }));
        }
    }

    /// Resolves `path` to a root and a lexically normalized relative path.
    ///
    /// Normalization is lexical on purpose: `canonicalize` would follow the very
    /// symlink the traversal has to reject. No failure is recorded here, so an
    /// existence probe can answer "no" without poisoning the session.
    fn locate(&self, path: &Path) -> io::Result<(&RootHandle, PathBuf)> {
        let absolute =
            if path.is_absolute() { path.to_path_buf() } else { self.project_path.join(path) };
        for root in [self.project.as_ref(), self.sysroot.as_ref()].into_iter().flatten() {
            if let Ok(relative) = absolute.strip_prefix(&root.path) {
                return Ok((root, normalize(relative)?));
            }
        }
        Err(denied("path is outside the compiler read roots"))
    }

    /// Checks an initial entry using the same pinned, no-follow traversal used
    /// by subsequent compiler reads.
    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn validate_entry(&self, path: &Path) -> io::Result<()> {
        #[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
        let path = android_absolute_path(path)?;
        let path: &Path = path.as_ref();
        let root = self.project.as_ref().ok_or_else(|| denied("project root is not pinned"))?;
        let relative = path.strip_prefix(&root.path)
            .map_err(|_| denied("compiler entry is outside the project root"))?;
        let relative = normalize(relative)?;
        self.walk(root, &relative, true)?;
        Ok(())
    }

    #[cfg(not(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))))]
    fn validate_entry(&self, _path: &Path) -> io::Result<()> {
        Err(denied("descriptor-relative entry validation is unavailable on this host"))
    }

    /// Reads one authorized file under the per-file and total byte budgets.
    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn read(&self, path: &Path) -> io::Result<Vec<u8>> {
        let (root, relative) = self
            .locate(path)
            .map_err(|_| self.deny("path is outside the compiler read roots", Some(path)))?;
        let file = self.walk(root, &relative, true)?;
        let remaining = self
            .consumed
            .lock()
            .map(|consumed| MAX_TOTAL_BYTES.saturating_sub(*consumed))
            .map_err(|_| self.deny("compiler boundary accounting lock poisoned", Some(path)))?;
        let bound = remaining.min(MAX_FILE_BYTES);
        if bound == 0 {
            return Err(self.deny("session source read limit reached", Some(path)));
        }
        // At most one byte past the bound proves growth without trusting the
        // metadata length that was observed earlier.
        let mut bytes = Vec::new();
        #[cfg(target_env = "ohos")]
        {
            file.take(bound + 1)
                .read_to_end(&mut bytes)
                .map_err(|_| self.deny("source file cannot be read", Some(path)))?;
            if bytes.len() as u64 > bound {
                return Err(self.deny("source read limit reached", Some(path)));
            }
            self.charge(bytes.len() as u64)?;
        }
        #[cfg(target_os = "android")]
        {
            let mut reader = file.take(bound + 1);
            let mut chunk = [0u8; 8192];
            loop {
                let count = match reader.read(&mut chunk) {
                    Ok(0) => break,
                    Ok(count) => count,
                    Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                    Err(_) => return Err(self.deny("source file cannot be read", Some(path))),
                };
                // Charge actual streamed bytes, even if growth or a later read
                // rejects this file. UTF-8 diagnostic retries are fresh reads.
                self.charge(count as u64)?;
                if bytes.len() as u64 + count as u64 > bound {
                    return Err(self.deny("source read limit reached", Some(path)));
                }
                bytes.extend_from_slice(&chunk[..count]);
            }
        }
        self.reads.fetch_add(1, Ordering::Relaxed);
        Ok(bytes)
    }

    #[cfg(not(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))))]
    fn read(&self, path: &Path) -> io::Result<Vec<u8>> {
        Err(self.deny("descriptor-relative reads are unavailable on this host", Some(path)))
    }

    /// Optional missing-file probes remain ordinary misses. On Android an
    /// actual policy denial is sticky, even when rustc only probes existence.
    /// Keep the old OHOS probe/report policy unchanged.
    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn exists(&self, path: &Path) -> bool {
        let (root, relative) = match self.locate(path) {
            Ok(found) => found,
            Err(_) => {
                #[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
                self.deny("path is outside the compiler read roots", Some(path));
                return false;
            }
        };
        self.walk(root, &relative, cfg!(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))).is_ok()
    }

    #[cfg(not(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))))]
    fn exists(&self, _path: &Path) -> bool {
        false
    }

    /// Walks `relative` from the pinned root descriptor, one `openat` per
    /// component, and returns the opened regular file.
    ///
    /// `report` is false for existence probes. A `NotFound` is never recorded:
    /// it is the ordinary answer to "does this optional file exist", not a
    /// boundary violation.
    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn walk(&self, root: &RootHandle, relative: &Path, report: bool) -> io::Result<File> {
        let mut directory = root.clone_directory()?;
        let mut components = relative.components().peekable();
        while let Some(component) = components.next() {
            let Component::Normal(name) = component else {
                return Err(self.fail(report, "source path is not a plain relative path", Some(relative)));
            };
            if components.peek().is_some() {
                directory = self.open_component_directory(&directory, name, relative, report)?;
            } else {
                return self.open_component_file(&directory, name, relative, report);
            }
        }
        Err(self.fail(report, "source path resolves to a directory", Some(relative)))
    }

    /// Records a policy denial, unless `report` is false or the entry is simply
    /// missing.
    fn fail(&self, report: bool, reason: &'static str, path: Option<&Path>) -> io::Error {
        if report {
            self.record(BoundaryFailure::new(reason, path));
        }
        denied(reason)
    }

    /// Classifies a failed `openat`: a missing entry stays an ordinary OS error
    /// so rustc reports its normal "file not found" diagnostic, while a symlink,
    /// wrong type or denied path is recorded as a boundary failure.
    fn classify(&self, report: bool, error: io::Error, reason: &'static str, path: &Path) -> io::Error {
        if error.kind() == io::ErrorKind::NotFound {
            return error;
        }
        if report {
            let mut failure = BoundaryFailure::new(reason, Some(path));
            failure.detail = Some(error.to_string());
            self.record(failure);
        }
        denied(reason)
    }

    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn open_component_directory(
        &self,
        parent: &File,
        name: &OsStr,
        relative: &Path,
        report: bool,
    ) -> io::Result<File> {
        // `O_DIRECTORY` makes a non-directory fail with ENOTDIR and
        // `O_NOFOLLOW` makes a symlink fail with ELOOP, so a swapped entry is
        // refused by the kernel instead of by a preceding metadata lookup.
        #[cfg(target_os = "android")]
        let open_flags = O_PATH | O_DIRECTORY | O_NOFOLLOW;
        #[cfg(target_env = "ohos")]
        let open_flags = O_DIRECTORY | O_NOFOLLOW;
        let directory = descriptor::open(parent, name, open_flags)
            .map_err(|error| self.classify(report, error, "source path component is not a directory", relative))?;
        // Re-check the opened descriptor. `O_DIRECTORY` is the primary guard;
        // this makes a wrong constant value visible instead of silent.
        let metadata = directory.metadata().map_err(|error| {
            self.classify(report, error, "source directory metadata is unavailable", relative)
        })?;
        if !metadata.is_dir() {
            return Err(self.fail(report, "source path component is not a directory", Some(relative)));
        }
        Ok(directory)
    }

    #[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
    fn open_component_file(
        &self,
        parent: &File,
        name: &OsStr,
        relative: &Path,
        report: bool,
    ) -> io::Result<File> {
        // `O_NONBLOCK` keeps a FIFO from blocking the open; the descriptor is
        // then classified and refused below.
        let file = descriptor::open(parent, name, O_NOFOLLOW | O_NONBLOCK)
            .map_err(|error| self.classify(report, error, "source file cannot be opened", relative))?;
        let metadata = file.metadata().map_err(|error| {
            self.classify(report, error, "source file metadata is unavailable", relative)
        })?;
        // Rejects FIFO, socket and device entries after a non-blocking open,
        // without ever re-deriving a host path.
        if !metadata.is_file() {
            return Err(self.fail(report, "source entry is not a regular file", Some(relative)));
        }
        #[cfg(target_os = "android")]
        if let Err(error) = validate_android_file(&file) {
            return Err(self.classify(report, error, "source file is not owned by the session UID", relative));
        }
        if metadata.len() > MAX_FILE_BYTES {
            return Err(self.fail(report, "source file exceeds the read limit", Some(relative)));
        }
        Ok(file)
    }
}

/// Attaches the underlying OS error text to a root failure.
fn annotate(mut failure: BoundaryFailure, error: &io::Error) -> BoundaryFailure {
    failure.detail = Some(error.to_string());
    failure
}

/// Lexical normalization: rejects any `..` that would leave the root.
fn normalize(relative: &Path) -> io::Result<PathBuf> {
    let mut normalized = PathBuf::new();
    for component in relative.components() {
        match component {
            Component::Normal(name) => normalized.push(name),
            Component::CurDir => {}
            Component::ParentDir => {
                if !normalized.pop() {
                    return Err(denied("source path escapes its read root"));
                }
            }
            Component::RootDir | Component::Prefix(_) => {
                return Err(denied("source path is not relative to its read root"));
            }
        }
    }
    Ok(normalized)
}

/// Genuine `openat(2)` on a directory descriptor.
///
/// A `/proc/self/fd/N` path is not used: that re-derives a host path and then
/// reopens it, which is both slower and weaker than an `openat` on the same
/// descriptor.
#[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
mod descriptor {
    use std::ffi::{CString, OsStr};
    use std::fs::File;
    use std::io;
    use std::os::fd::{AsRawFd, FromRawFd};
    use std::os::raw::{c_char, c_int};
    use std::os::unix::ffi::OsStrExt;
    #[cfg(target_os = "android")]
    use std::path::{Component, Path};

    // Declared here because this crate depends only on `miri`, so the `libc`
    // crate is unavailable, and `std` exposes `custom_flags` without the values.
    //
    // Verified against the pinned OpenHarmony SDK userspace headers, which the
    // integration report records with their sizes and SHA-256 digests. The
    // layout is architecture-specific, so the values are too. An architecture
    // with no verified header is refused by `host_supported` and by a
    // `compile_error!`, so no unverified constant can be compiled.

    /// `O_NONBLOCK` and `O_CLOEXEC` agree across every shipped architecture.
    pub(super) const O_NONBLOCK: c_int = 0o4000;
    pub(super) const O_CLOEXEC: c_int = 0o2000000;

    // NDK 27.0.12077973: aarch64 asm/fcntl.h overrides the generic
    // O_DIRECTORY/O_NOFOLLOW values. x86_64 includes the generic values.
    #[cfg(target_os = "android")]
    pub(super) const O_PATH: c_int = 0o10000000;

    // ARM family: the verified OHOS headers and Android aarch64 override.
    #[cfg(any(
        all(target_env = "ohos", any(target_arch = "aarch64", target_arch = "arm")),
        all(target_os = "android", target_arch = "aarch64"),
    ))]
    pub(super) const O_DIRECTORY: c_int = 0o40000;
    #[cfg(any(
        all(target_env = "ohos", any(target_arch = "aarch64", target_arch = "arm")),
        all(target_os = "android", target_arch = "aarch64"),
    ))]
    pub(super) const O_NOFOLLOW: c_int = 0o100000;

    // x86_64 OHOS bits/fcntl.h and Android asm-generic/fcntl.h.
    #[cfg(target_arch = "x86_64")]
    pub(super) const O_DIRECTORY: c_int = 0o200000;
    #[cfg(target_arch = "x86_64")]
    pub(super) const O_NOFOLLOW: c_int = 0o400000;

    unsafe extern "C" {
        /// POSIX `openat`. `mode` is variadic and is never supplied because
        /// `O_CREAT` and `O_TMPFILE` are never set.
        fn openat(directory: c_int, path: *const c_char, flags: c_int, ...) -> c_int;
        #[cfg(target_os = "android")]
        fn geteuid() -> u32;
    }

    #[cfg(target_os = "android")]
    pub(super) fn effective_uid() -> u32 {
        // SAFETY: geteuid has no preconditions and returns Android's uid_t.
        unsafe { geteuid() }
    }

    #[cfg(target_os = "android")]
    pub(super) fn open_absolute_root(path: &Path) -> io::Result<File> {
        let slash = CString::new("/").expect("static slash has no NUL");
        // SAFETY: AT_FDCWD is -100 and the absolute slash path is terminated.
        // O_PATH permits search-only ancestors without opening them for reads.
        let root = unsafe {
            openat(-100, slash.as_ptr(), O_PATH | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)
        };
        if root < 0 { return Err(io::Error::last_os_error()); }
        // SAFETY: successful openat returns an owned descriptor.
        let mut directory = unsafe { File::from_raw_fd(root) };
        for component in path.components().skip(1) {
            let Component::Normal(name) = component else {
                return Err(io::Error::new(io::ErrorKind::InvalidInput, "Android root is not canonical absolute path"));
            };
            directory = open(&directory, name, O_PATH | O_DIRECTORY | O_NOFOLLOW)?;
            if !directory.metadata()?.is_dir() {
                return Err(io::Error::new(io::ErrorKind::PermissionDenied, "Android root ancestor is not a directory"));
            }
        }
        if !directory.metadata()?.is_dir() {
            return Err(io::Error::new(io::ErrorKind::PermissionDenied, "Android root is not a directory"));
        }
        Ok(directory)
    }

    pub(super) fn open(parent: &File, name: &OsStr, flags: c_int) -> io::Result<File> {
        let bytes = name.as_bytes();
        if bytes.is_empty() {
            return Err(io::Error::new(io::ErrorKind::InvalidInput, "empty path component"));
        }
        // A component must never carry a separator: the kernel would then walk
        // a path this traversal did not chdir-check.
        if bytes.contains(&b'/') {
            return Err(io::Error::new(io::ErrorKind::InvalidInput, "path component contains a separator"));
        }
        let name = CString::new(bytes)
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidInput, "path component contains NUL"))?;
        // SAFETY: `parent` is an open directory descriptor, `name` is a valid
        // NUL-terminated string, and no variadic argument is required because
        // the flag set never contains `O_CREAT` or `O_TMPFILE`.
        let descriptor = unsafe { openat(parent.as_raw_fd(), name.as_ptr(), flags | O_CLOEXEC) };
        if descriptor < 0 {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: a successful `openat` returns a descriptor this call owns.
        Ok(unsafe { File::from_raw_fd(descriptor) })
    }
}

#[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
use std::ffi::OsStr;
#[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
use std::fs::File;
#[cfg(target_env = "ohos")]
use std::fs::OpenOptions;
#[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
use std::io::Read;
#[cfg(target_env = "ohos")]
use std::os::unix::fs::OpenOptionsExt;
#[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
use std::os::unix::fs::MetadataExt;

#[cfg(target_env = "ohos")]
use descriptor::O_CLOEXEC;
#[cfg(any(target_env = "ohos", all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64"))))]
use descriptor::{O_DIRECTORY, O_NOFOLLOW, O_NONBLOCK};
#[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
use descriptor::O_PATH;

/// Check lexical spelling without resolving links or requiring read/list access
/// on Android's search-only system ancestors. Compare raw spelling because
/// Path equality itself normalizes repeated separators and dot components.
#[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
fn android_absolute_path(path: &Path) -> io::Result<PathBuf> {
    let text = path.to_str().ok_or_else(|| denied("Android root is not UTF-8"))?;
    if !path.is_absolute() || text.as_bytes().contains(&0) {
        return Err(denied("Android root is not absolute"));
    }
    let mut lexical = PathBuf::from("/");
    for component in path.components().skip(1) {
        match component {
            Component::Normal(name) => lexical.push(name),
            _ => return Err(denied("Android root is not a canonical lexical path")),
        }
    }
    if lexical.as_os_str() != path.as_os_str() {
        return Err(denied("Android root is not a canonical lexical path"));
    }
    Ok(lexical)
}

#[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
fn validate_android_root(directory: &File) -> io::Result<()> {
    let metadata = directory.metadata()?;
    if !metadata.is_dir() || metadata.uid() != descriptor::effective_uid()
        || metadata.mode() & 0o022 != 0
    {
        return Err(denied("Android compiler root must be an owned directory without group/other write access"));
    }
    Ok(())
}

#[cfg(all(target_os = "android", any(target_arch = "aarch64", target_arch = "x86_64")))]
fn validate_android_file(file: &File) -> io::Result<()> {
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.uid() != descriptor::effective_uid() {
        return Err(denied("Android compiler file must be regular and owned by the session UID"));
    }
    if metadata.len() > MAX_FILE_BYTES {
        return Err(denied("Android compiler file exceeds the read limit"));
    }
    Ok(())
}

/// The `FileLoader` rustc uses for every source read in this session.
struct Loader {
    boundary: Arc<CompilerBoundary>,
}

impl FileLoader for Loader {
    fn file_exists(&self, path: &Path) -> bool {
        self.boundary.exists(path)
    }

    fn read_file(&self, path: &Path) -> io::Result<String> {
        let bytes = self.boundary.read(path)?;
        // Text reads decode strictly. The patched parser retry reads the same
        // bytes through `read_binary_file`, so an authorized invalid-UTF-8 file
        // keeps its precise diagnostic without a second raw host read.
        //
        // A decode rejection is a user encoding error, not a boundary violation.
        // `new_parser_from_file` reports it as "couldn't read `<path>`", then
        // retries through `read_binary_for_diagnostic` so `utf8_error` can emit
        // the exact "invalid utf-8 at byte N" diagnostic. Recording it as a
        // policy failure would convert that diagnostic into INTERNAL_ERROR, so
        // this returns `InvalidData` and leaves the sticky failure untouched.
        // The read itself already recorded any real policy denial.
        String::from_utf8(bytes)
            .map_err(|_| io::Error::new(io::ErrorKind::InvalidData, "source file is not valid UTF-8"))
    }

    fn read_binary_file(&self, path: &Path) -> io::Result<Arc<[u8]>> {
        // Bytes are preserved exactly: no BOM removal and no lossy decoding, so
        // `include_bytes!` sees the real authorized file contents.
        Ok(Arc::from(self.boundary.read(path)?))
    }

    fn current_directory(&self) -> io::Result<PathBuf> {
        // `SourceMap::with_inputs` takes its working directory from here, and
        // never falls back to the host process cwd.
        Ok(self.boundary.working_directory())
    }
}