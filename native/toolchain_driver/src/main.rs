//! Actual one-request PIE entry point; no GUI/JNI or shared-object substitute.

mod driver;
mod events;
mod paths;
mod process;
mod runtime;

use qfli_toolchain_driver::request;

// No default, env fallback or synthetic configuration. The hosted builder
// supplies these exact constants and checks their binding in the final ELF.
include!(env!("QFLI_TOOLCHAIN_CONFIG_RS"));

fn main() {
    std::hint::black_box(&QFLI_BUILD_CONFIG);
    match driver::execute(BUILD_CONFIG_JSON) {
        Ok(exit) => std::process::exit(exit),
        Err(()) => {
            unsafe { libc::write(2, request::PREACCEPT_DIAGNOSTIC.as_ptr().cast(), request::PREACCEPT_DIAGNOSTIC.len()); }
            std::process::exit(2);
        }
    }
}
