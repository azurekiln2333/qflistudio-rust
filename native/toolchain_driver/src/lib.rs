//! Standalone native request parser. Driver modules are compiled privately by
//! hosted Linux-x64 library tests without enabling a runtime action profile.

pub mod request;

#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
mod driver;
#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
mod events;
#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
mod paths;
#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
mod process;
#[cfg(all(test, target_os = "linux", target_arch = "x86_64"))]
mod runtime;
