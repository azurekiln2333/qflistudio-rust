//! Dynamic use of the unchanged ABI-1 layouts plus the approved additive
//! toolchain constructors. No old-constructor fallback and no second compiler.

use std::ffi::{CString, c_char, c_void};
use std::io;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::sync::Arc;

use crate::request::ValidatedRequest;

use super::paths::Inputs;

const ABI: u32 = 1;
const OUTPUT_BYTES: usize = 131_072;
// Preserve the existing native runner's limits rather than broadening guest
// resources when introducing a new entry point (lib/native_miri_runner.dart).
const BASIC_BLOCKS: u64 = 10_000_000;
const GUEST_MEMORY: u64 = 64 * 1024 * 1024;

#[repr(C)]
struct OpaqueSession { _private: [u8; 0] }

#[repr(C)]
struct RunConfig {
    abi_version: u32,
    source_path: *const c_char,
    sysroot_path: *const c_char,
    stdin_data: *const u8,
    stdin_len: usize,
    max_basic_blocks: u64,
    timeout_ms: u64,
    max_output_bytes: usize,
    max_guest_memory_bytes: u64,
}

#[repr(C)]
struct AnalysisConfig {
    abi_version: u32,
    source_path: *const c_char,
    sysroot_path: *const c_char,
    crate_name: *const c_char,
    edition: u32,
    crate_type: u32,
    timeout_ms: u64,
    max_output_bytes: usize,
}

#[repr(C)]
#[derive(Default, Debug, Clone, Copy)]
pub struct ResultRecord {
    pub state: u32,
    pub exit_code: i32,
    pub basic_blocks: u64,
    pub peak_guest_memory_bytes: u64,
}

type Version = unsafe extern "C" fn() -> u32;
type CreateRun = unsafe extern "C" fn(*const RunConfig, *const c_char, *const c_char,
                                        *const *const c_char, usize) -> *mut OpaqueSession;
type CreateAnalysis = unsafe extern "C" fn(*const AnalysisConfig, *const c_char, *const c_char) -> *mut OpaqueSession;
type Execute = unsafe extern "C" fn(*mut OpaqueSession) -> i32;
type Cancel = unsafe extern "C" fn(*mut OpaqueSession);
type CopyOutput = unsafe extern "C" fn(*const OpaqueSession, u32, *mut u8, usize) -> usize;
type ResultCall = unsafe extern "C" fn(*const OpaqueSession, *mut ResultRecord) -> i32;
type OutputStatus = unsafe extern "C" fn(*const OpaqueSession, *mut u32) -> i32;
type Destroy = unsafe extern "C" fn(*mut OpaqueSession);

fn unavailable() -> io::Error { io::Error::other("native toolchain ABI is unavailable") }
fn cpath(path: &Path) -> io::Result<CString> { CString::new(path.as_os_str().as_bytes()).map_err(|_| unavailable()) }

struct Library { handle: *mut c_void }

impl Library {
    fn open(path: &Path) -> io::Result<Self> {
        let path = cpath(path)?;
        let handle = unsafe { libc::dlopen(path.as_ptr(), libc::RTLD_NOW | libc::RTLD_LOCAL) };
        if handle.is_null() { return Err(unavailable()); }
        Ok(Self { handle })
    }

    unsafe fn symbol<T: Copy>(&self, name: &'static [u8]) -> io::Result<T> {
        let pointer = unsafe { libc::dlsym(self.handle, name.as_ptr().cast()) };
        if pointer.is_null() || std::mem::size_of::<T>() != std::mem::size_of_val(&pointer) { return Err(unavailable()); }
        Ok(unsafe { std::mem::transmute_copy(&pointer) })
    }
}

// These are process-lifetime trusted handles. In particular there is no Drop
// implementation calling dlclose under rustc TLS/compiler-global state.
unsafe impl Send for Library {}
unsafe impl Sync for Library {}

pub struct Api {
    _adapter: Library,
    _backend: Library,
    create_run: CreateRun,
    create_analysis: CreateAnalysis,
    run: Execute,
    analyze: Execute,
    cancel: Cancel,
    output: CopyOutput,
    result: ResultCall,
    status: OutputStatus,
    destroy: Destroy,
}

impl Api {
    pub fn load(adapter: &Path, backend: &Path) -> io::Result<Arc<Self>> {
        let adapter = Library::open(adapter)?;
        // No symbol constructor is called until every required old/new symbol
        // is resolved. Missing optional extensions never fall back to legacy.
        unsafe {
            let version: Version = adapter.symbol(b"qfli_miri_abi_version\0")?;
            if version() != ABI { return Err(unavailable()); }
            let create_run = adapter.symbol(b"qfli_miri_create_snapshot_run\0")?;
            let create_analysis = adapter.symbol(b"qfli_miri_create_analysis_with_project\0")?;
            let run = adapter.symbol(b"qfli_miri_run\0")?;
            let analyze = adapter.symbol(b"qfli_miri_analyze\0")?;
            let cancel = adapter.symbol(b"qfli_miri_cancel\0")?;
            let output = adapter.symbol(b"qfli_miri_copy_output\0")?;
            let result = adapter.symbol(b"qfli_miri_result\0")?;
            let status = adapter.symbol(b"qfli_miri_toolchain_output_status\0")?;
            let destroy = adapter.symbol(b"qfli_miri_destroy\0")?;
            let backend = Library::open(backend)?;
            Ok(Arc::new(Self { _adapter: adapter, _backend: backend, create_run, create_analysis,
                               run, analyze, cancel, output, result, status, destroy }))
        }
    }

    pub fn create(self: &Arc<Self>, request: &ValidatedRequest, inputs: &Inputs,
                  backend: &Path, stdin: &[u8], remaining_ms: u64) -> io::Result<Session> {
        if remaining_ms == 0 { return Err(unavailable()); }
        let source = cpath(&inputs.source)?;
        let sysroot = cpath(&inputs.sysroot)?;
        let backend = cpath(backend)?;
        let project = CString::new(request.project_root.as_bytes()).map_err(|_| unavailable())?;
        let pointer = if request.action == "run" {
            let arguments = request.argv.iter().map(|value| CString::new(value.as_bytes()).map_err(|_| unavailable()))
                .collect::<io::Result<Vec<_>>>()?;
            let argv: Vec<_> = arguments.iter().map(|value| value.as_ptr()).collect();
            let config = RunConfig { abi_version: ABI, source_path: source.as_ptr(), sysroot_path: sysroot.as_ptr(),
                stdin_data: stdin.as_ptr(), stdin_len: stdin.len(), max_basic_blocks: BASIC_BLOCKS,
                timeout_ms: remaining_ms, max_output_bytes: OUTPUT_BYTES, max_guest_memory_bytes: GUEST_MEMORY };
            unsafe { (self.create_run)(&config, backend.as_ptr(), project.as_ptr(), argv.as_ptr(), argv.len()) }
        } else if request.action == "analyze" {
            let config = AnalysisConfig { abi_version: ABI, source_path: source.as_ptr(), sysroot_path: sysroot.as_ptr(),
                crate_name: c"qfli_user_program".as_ptr(), edition: 2024, crate_type: 0,
                timeout_ms: remaining_ms, max_output_bytes: OUTPUT_BYTES };
            unsafe { (self.create_analysis)(&config, backend.as_ptr(), project.as_ptr()) }
        } else { return Err(unavailable()); };
        if pointer.is_null() { return Err(unavailable()); }
        Ok(Session { pointer: pointer as usize, api: Arc::clone(self), analysis: request.action == "analyze" })
    }
}

/// Private ownership prevents destroy from overlapping the scoped worker. Only
/// run/analyze, cancel and bounded copied output/result have concurrent access.
pub struct Session { pointer: usize, api: Arc<Api>, analysis: bool }

impl Session {
    fn pointer(&self) -> *mut OpaqueSession { self.pointer as *mut OpaqueSession }
    pub fn execute(&self) -> i32 { unsafe { if self.analysis { (self.api.analyze)(self.pointer()) } else { (self.api.run)(self.pointer()) } } }
    pub fn cancel(&self) { unsafe { (self.api.cancel)(self.pointer()); } }

    pub fn copy(&self, channel: u32, buffer: &mut [u8]) -> io::Result<usize> {
        let length = unsafe { (self.api.output)(self.pointer(), channel, buffer.as_mut_ptr(), buffer.len()) };
        if length > OUTPUT_BYTES { return Err(io::Error::other("invalid native output length")); }
        Ok(length)
    }

    pub fn result(&self) -> io::Result<ResultRecord> {
        let mut record = ResultRecord::default();
        if unsafe { (self.api.result)(self.pointer(), &mut record) } != 0
            || !(2..=5).contains(&record.state) || !(0..=255).contains(&record.exit_code)
            || record.state == 3 && record.exit_code != 130 || record.state == 4 && record.exit_code != 124
            || record.state == 5 && record.exit_code != 1
        { return Err(io::Error::other("invalid native terminal result")); }
        Ok(record)
    }

    pub fn truncated(&self) -> io::Result<bool> {
        let mut flags = 0;
        if unsafe { (self.api.status)(self.pointer(), &mut flags) } != 0 || flags & !1 != 0 {
            return Err(io::Error::other("invalid native output status"));
        }
        Ok(flags & 1 != 0)
    }
}

impl Drop for Session {
    fn drop(&mut self) { unsafe { (self.api.destroy)(self.pointer()); } }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn abi_one_layouts_match_authoritative_64_bit_c_headers() {
        assert_eq!(std::mem::size_of::<RunConfig>(), 72);
        assert_eq!(std::mem::offset_of!(RunConfig, max_basic_blocks), 40);
        assert_eq!(std::mem::size_of::<AnalysisConfig>(), 56);
        assert_eq!(std::mem::offset_of!(AnalysisConfig, timeout_ms), 40);
        assert_eq!(std::mem::size_of::<ResultRecord>(), 24);
    }
}
