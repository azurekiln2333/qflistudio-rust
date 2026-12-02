# Rust cross-app toolchain research

Recorded on 2026-12-02 for the future cross-app task.
This is source research, not an implementation or a validation result.
Implementation remains gated on the contract freeze from `w6D:p1`.

## Source identities and ownership

- Rust research base: `374cf8fc03c853e0b178e7727167d1f44df4aabe`.
- Rust HEAD when this record was written: `374cf8fc03c853e0b178e7727167d1f44df4aabe`.
- Core HEAD when recorded: `b3e5c3f35d985647e281d65bc3474e9ea4e084f7`.
- Java HEAD when recorded: `8d8ced8dcb76cabaa55f0bce4e5219ab2ed7cad6`.
- Next HEAD when recorded: `acd233d91ccd0238a31875f78cf0733b54c39278`.

Paths and line numbers below describe the inspected working-tree sources.
The cited runtime and protocol files had no tracked modifications in the
recording-time Git inventories. Other agents have concurrent edits.
This worker owns only this research file and preserves their files and `icon/`.

The authorized future scope is
`../qflistudio-next/.trellis/tasks/12-02-cross-app-toolchains/prd.md`, section 4:
language repositories may research packaging before the freeze, then implement
against the frozen contract. The PRD requires Android `ProcessBuilder`
execution from extension-package `nativeLibraryDir`, plus OHOS
`qfli-interop/1` receivers.

## Conclusion

The current Android Rust runtime exposes FFI shared libraries. It does not
provide executable `rustc`, `cargo`, or a Rust launcher CLI for the proposed
`ProcessBuilder` command table. Renaming the adapter to `lib<command>.so`
does not add a command-line entry point.

| Finding | Source proof |
| --- | --- |
| The adapter is a `cdylib`, with no binary target in its manifest. | `native/miri_adapter/Cargo.toml:8-12` |
| Its run entry point accepts an opaque session pointer. | `native/miri_adapter/qfli_miri.h:53-78`; `native/miri_adapter/src/lib.rs:546-548` |
| Dart loads the library and resolves `qfli_miri_run` through FFI. | `lib/native_miri_runner.dart:301-307` |
| Android, OHOS and iOS select the embedded runner before desktop Cargo discovery. | `lib/rust_runner.dart:52-68`; desktop discovery starts at `:83` |
| The current terminal rejects mobile `rustc` and `cargo` execution. | `lib/rust_terminal_commands.dart:235-243,345-353` |
| Compiler bootstrap installs rebuilt driver/std libraries, not bootstrap host binaries. | `scripts/build_rustc_host.py:478-490,588-607` |

This conclusion concerns the runtime this repository ships. It is not a
claim that Android forbids all compiler CLIs.

## Runtime paths, identities and assets

| Item | Existing layout or behavior | Source proof |
| --- | --- | --- |
| Android native payload | Shared libraries under `android/app/src/main/jniLibs/arm64-v8a/` and `x86_64/`. | `scripts/package_miri_runtime.py:362-376` |
| Native roles | Adapter, backend and transitive dependencies. The mobile package requires a matching external codegen backend. | `scripts/package_miri_runtime.py:195-212`; `lib/native_miri_assets.dart:267-286` |
| Library lookup | Android MethodChannel returns this app's `applicationInfo.nativeLibraryDir`; Dart resolves manifest library paths there. | `android/app/src/main/kotlin/com/example/qflistudio/c/MainActivity.kt:10-16`; `lib/native_miri_assets.dart:149-166,170-183` |
| Android ELF requirement | Package inspection rejects load-segment alignment below 16 KiB and glibc dependencies. | `scripts/package_miri_runtime.py:160-164` |
| Runtime manifest | `assets/miri/manifest.android-arm64.json` or `manifest.android-x64.json`; native entries and hashed data entries are distinct. | `lib/native_miri_assets.dart:26-27,46-50`; `scripts/package_miri_runtime.py:436-454,468-469` |
| Extracted data | `<storage>/rust_runtime/<manifest.id>/sysroot`; data assets use `<sha256>.bin` names in the package. | `lib/native_miri_assets.dart:128-146,161-166`; `scripts/package_miri_runtime.py:446-454` |
| Pinned compiler | Rust `1.98.1`, commit `48a229ceaefd4985c50990b14116b6d856af0985`. | `lib/native_miri_assets.dart:9-11,212-223` |
| Guest standard library | MIR-encoded `.rlib` data for `x86_64-unknown-linux-gnu`, with compiler/guest identity checks. This is the interpreter guest target on both Android ABIs. | `scripts/package_miri_runtime.py:256-274`; `native/miri_adapter/src/lib.rs:572-578` |
| OHOS native payload | `ohos/entry/libs/<ABI>/`, plus the Miri data manifest. | `scripts/ci_native_runtime.py:161-168` |

The local source inventory contains `assets/miri/.gitkeep` and no generated
Android `jniLibs` directory. Payload recipes provide the paths above.
No generated binaries or build artifacts were downloaded or inspected.

## Actual compile, analyze and run semantics

### Run

The mobile runner accepts a `.rs` crate root within an explicit project root.
It invokes the embedded rustc driver with edition 2024 and the fixed guest
target. After analysis, the callback calls `miri::eval_entry` and stops
compilation. It does not emit and then execute a native program.

Evidence: `lib/native_miri_runner.dart:43-66`;
`native/miri_adapter/src/lib.rs:349-373,572-585`.

The compiler boundary allows reads inside the project and packaged sysroot.
It rejects external crate arguments and refuses proc-macro loading.
The mobile branch does not load `Cargo.toml` target or dependency settings.
The guest argument vector contains only the source stem.

Evidence: `native/miri_adapter/src/compiler_boundary.rs:12-24,333-347`;
`lib/rust_runner.dart:52-68,83-93`;
`native/miri_adapter/src/lib.rs:360-368`.

### Analyze

The optional analysis ABI compiles through rustc analysis and stops before
Miri execution. It executes no Cargo command, build script, proc macro or user
program, writes no files, and does not set `cfg(miri)`. It accepts editions
2015, 2018, 2021 and 2024, plus bin/lib crate type.

Completed analysis returns exit 0 even when source diagnostics contain errors.
A caller must inspect the diagnostic JSON Lines rather than equating exit 0
with clean source.

Evidence: `native/miri_adapter/qfli_miri.h:89-125`.

### Compile

There is no mobile API that emits a reusable compiled executable or library.
The run callback stops after interpretation. The analysis ABI writes no files.
The PRD's example Rust `compile` capability must therefore receive an explicit
definition before this repository declares it.

Evidence: `native/miri_adapter/src/lib.rs:349-373`;
`native/miri_adapter/qfli_miri.h:89-95`.

Desktop behavior is separate: it resolves Cargo targets through metadata and
runs Cargo, or invokes standalone rustc and executes its output. Offline mode
forces both `CARGO_NET_OFFLINE=true` and Cargo `--offline`.

Evidence: `lib/rust_runner.dart:153-203,206-222,250-278`.

## Cargo, stdin, cancellation and resource limits

Cargo and Cargo-Miri are used on the hosted runner to build the reference
Miri engine and prepare the guest sysroot. These build commands are not
mobile application CLI capabilities. The current embedded API has no Cargo
dependency restore, registry or package-cache interface.

Evidence: `scripts/ci_native_runtime.py:121-132`;
`native/miri_adapter/qfli_miri.h:24-35,53-78`;
`lib/rust_terminal_commands.dart:235-243`.

| Surface | Current Rust runtime | Contract implication |
| --- | --- | --- |
| stdin | Reads `input.txt` before creating the session. Maximum 16 MiB. The ABI receives a fixed byte buffer. | A direct terminal pipe needs a defined adapter; the current API does not append live input. |
| stdout/stderr | Polls session output. Defaults to a 50 ms poll interval. Diagnostics feed the error stream. | Define raw-byte versus line/event transport. |
| Defaults | 10,000,000 basic blocks, 30 seconds, 1 MiB output and 64 MiB guest memory. | Define metadata limits and caller override rules. |
| Cancellation | Calls `qfli_miri_cancel`, then waits for the native run to finish. Checks occur at rustc phase callbacks and MIR block terminators. | Distinguish cooperative FFI stop from killing a CLI process tree. |
| Completion codes | Cancellation 130, limit 124, internal error 1. | Preserve the codes in terminal and OHOS responses. |
| Compiler/backend lifetime | The first successful creation fixes the backend for the process. Libraries stay loaded until process exit. | A future launcher must keep a compatible dependency closure alive. |

Evidence: `lib/native_miri_runner.dart:15-24,107-110,131-166,287-307`;
`native/miri_adapter/qfli_miri.h:24-35,56-78`.

Resource limits do not cap rustc host memory or preempt an active compiler
query. The compiler uses a process-wide lock for embedded runs.

Evidence: `native/miri_adapter/qfli_miri.h:75-77`;
`native/miri_adapter/src/lib.rs:565-570`.

## OHOS receiver seams and gaps

Rust's current `EntryAbility` registers the platform MethodChannel for
startup, sharing and file selection. It contains no `qfli-interop/1` Want
receiver. Its module declares only the exported home `EntryAbility`.

Evidence: `ohos/entry/src/main/ets/entryability/EntryAbility.ets:34-84`;
`ohos/entry/src/main/module.json5:14-34`.

The existing Rust execution service is Dart `RustProgramRunner`, then
`NativeMiriProgramRunner` and the C session ABI. There is no Rust-specific
ArkTS start/poll/cancel bridge in the inspected OHOS source.

Evidence: `lib/main.dart:31-43`;
`lib/rust_runner.dart:52-68`;
`lib/native_miri_runner.dart:149-166,301-307`;
`ohos/entry/src/main/ets/entryability/EntryAbility.ets:34-84`.

The Java receiver is an existing protocol reference, with protocol identity,
caller allowlist, project copying and result events. Its executor directly
imports Java's native start/poll/cancel module, so Rust needs its own executor
adapter beneath the planned shared receiver.

Evidence:
`../qflistudio-java/ohos/entry/src/main/ets/interop/InteropReceiver.ets:15-44,227-310,449-461`;
`../qflistudio-java/ohos/entry/src/main/ets/entryability/JavaBridge.ets:79-105`.

Core's current caller contract is `qfli-interop/1`, with `compile`, `run` and
`analyze`. Here `analyze` is also the existing no-files capability handshake.
It must remain distinct from Rust's compiler-analysis ABI.

Evidence: `../qflistudio-core/lib/interop/interop_protocol.dart:17-25,434-439`.

Core currently lists Java, C/C++ and Python targets. It has no Rust target or
Rust source-extension entry. Protocol requests carry files, entry, stdin and
timeout, but no program argv field. Limits are 64 files, 256 KiB decoded
payload, 4 KiB stdin and 1-120 seconds.

Evidence: `../qflistudio-core/lib/interop/interop_targets.dart:45-84`;
`../qflistudio-core/lib/interop/interop_payload.dart:144-157`;
`../qflistudio-core/lib/interop/interop_protocol.dart:67-90,284-317`.

## Decisions required before contract freeze

1. Define Rust `compile`: does it require a reusable artifact, or a source
   check? Current Miri run and analysis do not produce such an artifact.
2. Define the Android command guarantee: is a new CLI launcher around the
   existing Miri ABI in scope, or are native rustc/Cargo required? The command
   name and advertised semantics must describe the selected implementation.
3. Define capability metadata for an embedded interpreter, its guest target,
   external-crate restriction and analysis support. Android and OHOS must
   advertise the same supported actions without overstating compile support.
4. Define launcher inputs and environment: source path, project root, sysroot,
   backend location, argv, stdin and diagnostic format. The frozen ABI must
   explain how main-app terminal pipes reach a fixed-input Miri session.
5. If Cargo is required, define packaged executables, linker/output behavior,
   standard libraries, dependency cache/vendor inputs and offline policy.
   None of those Cargo runtime interfaces exist in the embedded runner.
6. Define shared asset layout and identity verification. Existing data uses a
   manifest ID plus hashed blobs, while native libraries remain outside the
   extracted sysroot. Preserve the pinned compiler/backend/guest identity.
7. Define cancellation and limits across transports. Map Rust's FFI stop and
   result codes to the Android process contract and OHOS response contract.
   Resolve the 16 MiB versus 4 KiB stdin limits and timeout override rules.
8. Define the OHOS executor adapter boundary: Dart FFI execution or a native
   ArkTS bridge. Add Rust target, `.rs` payload support, receiver identity and
   capability response through the coordinated core/next changes.
9. Define how capability handshake `analyze` differs from compiler analysis.
   Rust source errors must not become success merely because the analysis ABI
   returns exit 0.

The next coordinator owns the common contract. This record requests no
implementation before that contract is frozen.

## Validation status

Source inspection and read-only Git inventories completed. No builds, tests,
linters, analyzers, dependency installs or artifact downloads ran locally.
No Android or OHOS execution result is claimed. The future task's hosted
Android x86_64 end-to-end case and protocol/path tests remain unexecuted.
