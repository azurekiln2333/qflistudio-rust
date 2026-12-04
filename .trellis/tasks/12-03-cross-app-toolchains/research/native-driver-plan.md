# Rust native driver: implementation and ABI-root proposal

Sections 1-9 preserve the 2026-12-03 SOURCE PROPOSAL and its reviewed ABI/root
boundaries. Section 10 records the implemented receipt/parser slice after the
coordinator's implementation grant. P5 owns the driver source, build helper,
helper tests and this report. All paths are relative to the isolated Rust
worktree unless stated.

## 1. Decision and immutable inputs

Build a small, standalone Rust PIE executable that dynamically calls the same
packaged Miri C session ABI as the editor. Do not link another interpreter into
the driver, rename the adapter, invoke rustc/cargo, load JNI, or put extension
code into Next. One request uses one fresh supervised process. The installed
filename is `libqfli_toolchain.so`; its actual ELF kind is PIE.

Adopted contract, not moving Next HEAD:

- Next commit `2ceb001003b4185b01544242116bb7fb0d07e1e4`.
- `design.md` blob `8117175f49c174d190b340e29d4851a4bc8dba34`.
- `implement.md` blob `c5eb251fbd2a0a9fbdd7443fd0b24914a45c1d77`.
- `prd.md` blob `45f750e49bfd07aed575bbdb5a741f5077e922a6`.
- Objects read from `E:/MyNewProjects/Temp/qflistudio-next-toolchain-contract-20261202`.
  Its current HEAD is not a contract input. In particular, the pending ASCII
  proposal `d948a8817e60e88333490fd681c6a4eac94cbb69` is NOT adopted.
- Rust base `49ac14d994bf0f3b8ad0fdb5d10cda86dabe3b42` in
  `E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
  Planning/task commits may follow; no later source bytes are implied by this pin.

Preparation-only Core objects were read directly from the Core Git store:

- `009fbc3c23860780f9383a4c994fa95b3334b6b8`: public
  `lib/interop/interop_toolchain.dart` and `interop/ohos/receiver/v1/index.ets`.
- Generator commit `03fc46d09481cb5003e9447cc251a56507ab5046`:
  `tool/interop/canonicalize_capabilities.dart` uses the production
  `ToolchainCapabilities.decode`, not a separate serializer.
- Guide commit `e1a872f182f90ac700ba2b7f6f7f47198771fac6`:
  `docs/interop-toolchains.md`.

None is an accepted merged-green consumer pin. Keep CORE_REF
`8e031313ffc8d531c5a6b4d131f721f35da04c86` unchanged. Next's actual harness,
uploader, attestation verifier and test-plan pins have not been delivered.
No nonempty platform profile becomes available from this plan or a native build.

## 2. Concrete ABI-root proposal for Next review

No new request key is needed. Consume the existing `projectRoot` and `entry`.
The compiler read roots are exactly the staged project and the leased guest
sysroot. The installed backend is a separate trusted-native input, not another
source root. A source-relative `..` may normalize within the staged project;
it must never leave either pinned read root.

### Analysis: one additive constructor

Proposed new optional ABI-1 symbol, declared in a new `qfli_toolchain.h` that
includes the unchanged `qfli_miri.h`:

```c
QfliSession *qfli_miri_create_analysis_with_project(
    const QfliAnalysisConfig *config,
    const char *backend_path,
    const char *project_root);
```

This symbol DOES NOT EXIST at the Rust base. It is a proposal, not a call site
that can be used against existing producer bytes.

- Preserve `QfliConfig`, `QfliAnalysisConfig`, `QfliResult`, ABI version 1 and
  every existing exported symbol/layout. In particular, the 56-byte analysis
  config stays unchanged (`analysis_abi_test.c:49-66`).
- Preserve old `qfli_miri_create_analysis` source-parent-root semantics.
- The new constructor copies its absolute UTF-8 root, opens it no-follow,
  validates the source beneath it and stores the explicit compiler root in
  private session state. Invalid roots return NULL before claiming a backend.
- At analyze time, construct `CompilerBoundary` from that explicit root.
  Existing calls still use `CompilerBoundary::for_analysis` source parent.
  No environment variable, process cwd, synthetic crate-root rewrite or second
  mirror supplies the missing root.
- For `entry=src/bin/example.rs`, preserve its original path/bytes and Rust's
  ordinary module resolution. `#[path="../../shared.rs"]` and includes are
  allowed only when their lexical result stays inside `projectRoot`.
  Sibling snapshot modules are not accidentally excluded by the entry's parent.
- The new analysis constructor selects the toolchain-only bounded drain/drop
  output policy described below. Legacy analysis keeps its stop-on-overflow
  behavior. Optional output-status queries therefore work for either new
  toolchain session without altering QfliResult.
- Analysis still uses real rustc, stops before evaluation, sets no `cfg(miri)`,
  creates no program artifact, runs no build script/proc macro and writes no
  compiler output (`lib.rs:770-810,886-895`). FINISHED/0 may carry error
  diagnostics; it means analysis completed, never that the source is clean.

### Run: do not mutate the sealed snapshot

The existing project constructor is unsuitable unchanged: `lib.rs:520-537`
creates `EmbeddedFileSystem`, whose constructor creates a temporary beneath
its project (`native/patches/miri-1.98.1-embedded-session.patch:351-387`). It also
allows guest writes to that project. The run callback currently supplies only
argv[0] (`lib.rs:360-369`). Neither behavior meets the new cross-app boundary.

Propose one optional toolchain-only constructor rather than altering the editor:

```c
QfliSession *qfli_miri_create_snapshot_run(
    const QfliConfig *config,
    const char *backend_path,
    const char *project_root,
    const char *const *argv,
    size_t argv_count);
int32_t qfli_miri_toolchain_output_status(
    const QfliSession *session, uint32_t *flags);
```

These are proposed symbols too. `flags & 1` reports actual retained-output
truncation; other bits are zero. Invalid pointer/session returns -1.

- New constructor stores an explicit compiler root independently of guest I/O.
  It creates SessionIo with NO EmbeddedFileSystem, so it neither creates a
  project temporary nor grants guest filesystem writes. This is Miri's existing
  isolated mode, not a new writable filesystem implementation.
- Copy validated finite program args (64, 16384 UTF-8 bytes aggregate, 4096 each,
  no NUL). Keep the existing derived argv[0], followed by those exact args.
  Do not pass args as compiler flags. Analysis requires empty argv.
- A private toolchain output policy retains bounded prefixes, latches overflow
  and returns the full write length while dropping excess bytes. It continues
  executing/draining rather than reclassifying output overflow as timeout.
  Legacy SessionIo keeps its current stop-on-output-limit policy unchanged.
- All old run/debug/project-filesystem behavior, 16 MiB FFI stdin ceiling,
  compiler limits and existing output behavior remain unchanged. The wrapper
  applies its smaller Android bounds. No Miri upstream patch is required by
  these three additive adapter entry points.
- Initial cross-app run does not promise guest disk I/O, Cargo dependencies,
  external crates, procedural macros or commands. Supporting guest filesystem
  reads/writes later requires a separately reviewed read-only-input/writable-
  output capability, not reusing the sealed snapshot as scratch.

Coordinator should send this analysis/root and isolated-run decision to Next
before assigning boundary code. It is an owner ABI change, not a wire amendment.
A source-symbol receipt and fresh native producer are required before packaging
can use it. Existing producer libraries without the optional symbols fail closed.

## 3. Android FileLoader implementation, with actual header evidence

### Supported targets and preservation

Enable descriptor reads only for `aarch64-linux-android` and
`x86_64-linux-android` in the new Android branch. Do not enable armv7, i686,
Apple, Windows or generic desktop Linux by changing `host_supported` globally.
Keep the existing OHOS aarch64/arm/x86_64 flag branches and refusal behavior.

The repository pins NDK `27.0.12077973` in
`.github/workflows/native-runtime.yml:92-93` and
`android/app/build.gradle.kts:28`. I read the already installed copy at
`D:/ProgramData/Android/Sdk/ndk/27.0.12077973`, not a downloaded SDK.
`source.properties` says revision/base revision `27.0.12077973`, release r27.

Header root: `toolchains/llvm/prebuilt/windows-x86_64/sysroot/usr/include/`.
Include chain: `fcntl.h:41 -> linux/fcntl.h:9 -> <abi>/asm/fcntl.h`.
The arm64 header sets its overrides BEFORE including the generic header.

| Macro (octal) | Android aarch64 | Android x86_64 | Header source |
|---|---:|---:|---|
| O_RDONLY | 00000000 | 00000000 | asm-generic/fcntl.h:13 |
| O_NONBLOCK | 00004000 | 00004000 | generic:31-33 |
| O_DIRECTORY | 040000 | 00200000 | aarch64 asm:9; generic:46-48 |
| O_NOFOLLOW | 0100000 | 00400000 | aarch64 asm:10; generic:49-51 |
| O_CLOEXEC | 02000000 | 02000000 | generic:55-57 |
| O_PATH | 010000000 | 010000000 | generic:62-64 |

`fcntl.h:123` declares variadic `openat`. x86_64 `asm/fcntl.h:7` includes the
generic header without overrides. Do not apply the x86_64 values to arm64.

Read-only raw-byte inventory (SHA-256, not executed macro/ABI validation):

| Relative NDK path | Bytes | SHA-256 |
|---|---:|---|
| source.properties | 107 | 1c4a54b31c5ed242a901b4a472d412819b5e08405df1c58066bd555f9dd52515 |
| include/fcntl.h | 7796 | 3e0e891735353f47be85b14f8ee549b42cef4b4c3282395ecc0cbccf2a8f993c |
| include/linux/fcntl.h | 1958 | 21ce1e24e5774fcd09e74be221d7c4409dbaef727f1f5c38b898a29aca4859ee |
| include/asm-generic/fcntl.h | 2540 | 0344cc9d595fd81deb2c0bdce745c189448f7955ffc0618ffc7be20bbfd4b509 |
| include/aarch64-linux-android/asm/fcntl.h | 362 | 033e0650290b368ffa97c2f72c1fa670b17462a29cda067bc8cc95423d1e117d |
| include/x86_64-linux-android/asm/fcntl.h | 204 | 6c9355fe91c426182946518feb76bd73ea6264a6969deb1bfd66222bfa2b436d |

Here `include/` abbreviates the header root above. Hosted Linux NDK verification
must read its actual same-revision headers and compile target-specific static
assertions of the macro values before building either driver. Record its real
header hashes; do not treat this Windows source inspection as target execution.

### Descriptor policy

Implement Android-specific root pinning inside `compiler_boundary.rs`:

1. Validate a canonical absolute lexical path. Walk from `/` with
   `openat(O_PATH|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC)` per component. Check each
   opened descriptor is a directory. O_PATH permits Android `/data`,
   `/data/user` and other search-only ancestors without directory read/list
   permission. Do not use `read_dir`, O_RDONLY directory opens or realpath
   as a replacement for this traversal.
2. System ancestors are not required to be owned by Next. Require the final
   staged project and materialized sysroot roots to be owned by the calling
   effective UID and not writable by group/other. Keep descriptors alive for
   the compiler session. The driver likewise checks its request/output/assets
   session roots, but installed native files have package/system ownership,
   NOT Next ownership.
3. Traverse relative source directories through the pinned descriptor using
   O_PATH plus DIRECTORY/NOFOLLOW/CLOEXEC. Reject symlink/non-directory
   components. Open leaves O_RDONLY|NOFOLLOW|NONBLOCK|CLOEXEC, then fstat the
   opened fd: regular file, calling-UID owner, allowed size. NONBLOCK prevents
   FIFO-open hangs; reject FIFO/socket/device/directory without reading them.
4. Retain current lexical normalization and both roots. Never reconstruct a
   `/proc/self/fd/N/<user-path>` source read. Preserve optional missing-file
   probes as missing, while sticky policy denials remain boundary failures.
5. Keep `MAX_FILE_BYTES=8 MiB` and `MAX_TOTAL_BYTES=64 MiB` exactly
   (`compiler_boundary.rs:42-44`). Charge actual streamed reads, including
   repeated/UTF-8-diagnostic retry reads. Android snapshot size is separately
   32 MiB/4096 regular files/64 components/240 UTF-8 path bytes, enforced by
   Next during preparation; do not confuse aggregate snapshot bytes with
   cumulative compiler I/O. SDK data is separately inventoried.

The wrapper validates `entry` no-follow before native creation. The new
constructors also pin roots, and the FileLoader guards subsequent module/include
reads. Ownership checks here apply only to the new Android path. No new OHOS
ownership, snapshot-count or stdin policy is inferred.

Compiler metadata/backend loading is a separate trusted-input boundary, as the
current module explains (`compiler_boundary.rs:27-30`). Keep the patched rustc
embedded-boundary checks for env macros, external crates and proc macros.
Backend loading uses the pinned installed native path, never an input-selected
path or an unrestricted project library search.

## 4. Existing parser/dependency reuse, not a capability-codec fork

Use a standalone crate at `native/toolchain_driver/`; it has no rustc-private or
Miri dependency. Use the exact packages already present in the adapter lock:

- serde 1.0.228, checksum
  `9a8e94ea7f378bd32cbbd37198a4a91436180c5bb472411e48b5ec2e2124ae9e`.
- serde_json 1.0.149, checksum
  `83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86`.
- libc 0.2.186, checksum
  `68ab91017fe16c622486840e4c83c9a37afeff978bd239b5293d61ece587de66`.

Evidence: `native/miri_adapter/Cargo.lock:232-235,481-519`. These transitive
packages are not presently direct adapter dependencies. Generate/resolve the
new small crate's locked dependency graph only on a hosted runner, with exact
versions and reviewed checksums. Do not install or synthesize a lock locally.

Use serde_json's `raw_value` feature plus a small recursive admission visitor.
Read source at tag v1.0.149, `src/raw.rs:15-32,194-228` and
`src/de.rs:1102-1142,1217-1292`. RawValue retains a numeric token rather than
rounding it to f64 or rejecting a syntactically valid large exponent as overflow.

Algorithm:

- Bound request bytes first, reject BOM/invalid UTF-8, parse exactly one value
  and require end-of-input except JSON whitespace.
- Recursively inspect each raw object with MapAccess: decode every key as a
  String, insert into a per-object set, reject decoded duplicates, recurse
  into every value. Validate every raw string with serde_json String decoding,
  including strings in unknown/semantic options; this rejects lone surrogates.
  RawValue's ignored-string path ALONE does not establish that Unicode check
  (`src/read.rs:598-617,874-971`).
- Keep numbers as raw lexemes. Only a lexically integer token in the semantic
  range becomes timeoutMs; `1000.0`, `1e3`, huge integers and `1e9999` are
  correlated semantic errors where applicable, not f64/string coercions.
- Cap JSON container depth at 128, matching inspected Core source parser's
  default. All request bytes remain bounded to 65536.
- Check the closed top-level keys, then protocol/session/closed lease. Missing
  semantic keys remain represented as missing until after accepted. Unknown
  options are semantic errors; duplicate decoded keys at ANY depth are syntax
  admission failures.

This is the native REQUEST parser required of Rust, not a second canonical
capability generator. Event serialization need not canonicalize capabilities.
Use Core's actual generator on hosted runners for both platform resources;
never regenerate canonical bytes with serde_json/Python/XML defaults.

## 5. Exact request admission and action mapping

Native argv is exactly the frozen invocation:

```text
<installed native dir>/libqfli_toolchain.so --qfli-request <absolute request.json>
```

Before accepted, open the request ONCE using the descriptor traversal above.
Its immediate private session parent must be caller-owned mode0700. The opened
leaf must be caller-owned mode0600, regular, no-follow and at most 65536 actual
bytes; recheck descriptor metadata for observed growth/change. No caller UID
comes from an extra wire/environment field: the child has Next's UID. Do not
require ownership/read permission on system ancestors.

The closed top-level key set is exactly:
`protocol,sessionId,action,language,projectRoot,entry,outputDir,assetsRoot,timeoutMs,stdinPresent,argv,lease,options`.
Only options is optional semantically. Preaccept validates JSON/Unicode/duplicates,
unknown envelope keys, protocol `qfli-toolchain/1`, sessionId 32 lowercase hex,
and the closed lease with exactly packageName/longVersionCode/abi/manifestSha256.
Version is a positive decimal STRING at most 9223372036854775807; lease ABI must
equal the compiled driver ABI. Next compares the lease to installed state; the
driver echoes it, with no invented self-embedded manifest hash or lease source.

Preaccept failure: stdout is empty, exactly one fixed diagnostic such as
`qfli-toolchain: invalid request\n` on raw stderr (<=4096 bytes), exit2,
no backend loading/source execution or action output. Do not echo attacker text.

After correlation, emit accepted seq1 before semantic errors. Then validate:

- Language exactly rust; the only implementation candidates are run and analyze.
  Both must also be in the build's Core-generated admitted Android profile.
  While profiles are empty, the driver returns unsupported_action after accepted
  and never loads the runtime. Do not turn a candidate list into an availability
  declaration. A valid but unsupported language uses unsupported_language.
- Existing projectRoot/entry combine to the exact staged entry; root <=4096
  UTF-8 bytes, entry 1..240 UTF-8 bytes/at most64 components. Reject NUL,
  colon, backslash, control/DEL, absolute/drive paths, empty/dot/dot-dot entry
  segments, links and wrong final ownership/type. Compiler-relative includes
  may normalize within the root; the REQUEST entry itself stays canonical.
- outputDir is caller-owned mode0700, distinct from projectRoot/assetsRoot;
  assetsRoot is the exact prepared lease root supplied by Next. The driver
  does not invent a path back to the original workspace. Cwd is already the
  staged project and is checked, not used to infer a missing root.
- options absent or `{}` for this first Rust implementation. No user compiler
  options, arbitrary env, backend path, external packages or new keys.
- run uses request-only finite raw stdin, max1048576 bytes; false requires EOF
  with zero bytes and true preserves empty bytes. Read in bounded chunks with
  poll/deadline checks before calling native; oversize rejects, never truncates.
  No project input.txt fallback is inferred. analyze declares none, requires
  empty argv and no stdin. Escaped NUL entry/argv is bad_request AFTER accepted.
- run copies exact bounded argv to the proposed snapshot constructor. Analyze
  uses fixed edition2024/crate-name qfli_user_program/bin, with compiler-backed
  JSON diagnostics. It is crate-source analysis, not Cargo-project analysis.

Driver derives its installed native directory from the actual executable,
not argv0. Build-time generated constants fix the selected ABI's backend basename
from the verified runtime manifest's unique backend role. The same generated
configuration fixes effective limits and admitted actions from the verified
manifest/canonical capabilities; the native driver does not canonicalize them.
Load exact sibling `libqfli_miri.so` and that backend, with no latest/name-search
or project fallback.
Guest sysroot is the selected layout's `assetsRoot/sysroot`. These are owner
layout translations, NOT new request keys. The build receipt binds the generated
constants and the same runtime inventory used by P4.

Resolve optional new symbols dynamically; absence yields toolchain_unavailable,
not fallback to the unsafe old constructor. Check ABI1 and result-call returns.
Keep the adapter/backend/compiler handles loaded until process exit. Destroy a
session only after the worker and all poll/cancel/output calls have finished.
One process/request also prevents a lease from switching process-global backend
identity (`lib.rs:455-464`, `qfli_miri.h:56-61`).

## 6. Output, deadlines and stop ownership

One event writer allocates seq and writes LF-terminated JSONL. Every event has
protocol/sessionId/seq/event. accepted contains the exact validated lease.
stdout/stderr contain text. done contains exitCode and outputTruncated. error
contains known code/text/nonzero exitCode/outputTruncated. No new diagnostics,
progress, root, timing or confirmation wire fields are introduced.

- Poll the existing three append-only output channels with bounded prefix
  copies/offsets (capacity <=128KiB, no unbounded allocation from an FFI return).
  Map diagnostic channel2 into stderr text events, preserving the rustc JSON
  text when analyze emits it. Do not print diagnostics directly on protocol stdout.
- Decode program bytes incrementally with replacement for invalid sequences,
  preserving partial multibyte characters across polls and flushing at EOF.
  Split at <=4096 UTF-8 bytes and ensure each serialized frame incl LF fits
  effective eventLineBytes. Escaping must be measured after serialization.
- Budget DECODED UTF-8 text after replacement, not only raw native bytes:
  <=131072 across program streams and diagnostics. Keep a scalar-boundary
  prefix, set truncation and continue draining/dropping. Never replay output in
  the final event. Keep serialized transport <=1048576 and events <=8192,
  reserving room for the terminal. Reject an implementation that silently turns
  overflow into a successful untruncated result.
- Early rustc/backend output may use process fd1/fd2 before session emitters.
  Inside this CHILD ONLY, reserve a duplicate of protocol stdout for the event
  writer and capture native fd1/fd2 through continuously drained bounded pipes
  after accepted/full semantic admission. Route these diagnostics as stderr
  events. Keep raw process stderr reserved for fixed driver diagnostics.
  No process-wide redirection occurs in Next or in the reusable adapter.
- Worker calls run/analyze; main thread polls output and a signal-safe atomic
  cancellation latch. Signal handlers do not call FFI/allocate. Polling code
  calls qfli_miri_cancel and joins before destroying. Miri source errors/run
  exits retain their actual 0..255 status. An adapter resource-limit exit124
  is not automatically timeout: only the actual elapsed driver deadline/native
  time-limit reason supports that label. Block/memory limits remain run_failed
  with their captured reason. Analysis diagnostics are data with done0;
  boundary/internal failures are structured errors, not checked-clean.

- Keep decoded output bounded and make protocol-fd writes nonblocking with
  poll/deadline/signal checks. A blocked Next reader must not trap the event
  writer beyond the session budget. Join native work and capture-reader threads
  before the terminal; no callbacks may race session destruction.

Next's original deadline starts before preparation (contract lines639-644).
At launch it must place the remaining bounded budget into existing timeoutMs;
no absolute deadline wire key is proposed. Driver starts its own monotonic
budget before request reading and charges parsing/stdin/loading/work/draining,
passes only the remaining time to native, and refuses a late native start.
Driver cancellation is cooperative and cannot preempt rustc queries.

The Next supervisor is authoritative: SIGTERM, up to2s, SIGKILL, then up to3s
for reap/drain acknowledgement (contract lines897-915). No driver final or
Future cancellation proves tree exit. Leases remain alive through confirmed
process AND stream cleanup. If killed with no terminal, only Next's registered
supervisor handle can classify timeout124/cancel130; never synthesize done0.
No setsid/daemon/process escape is added to the Rust child.

## 7. Smallest file/interface implementation slices

Proposed ownership to assign after coordinator/Next root approval:

| File | Smallest required change |
|---|---|
| native/toolchain_driver/Cargo.toml, Cargo.lock | standalone PIE crate; exact existing dependency versions; hosted lock generation |
| native/toolchain_driver/src/main.rs | exact argv, request fd, lifecycle/worker, exit; no GUI/JNI |
| native/toolchain_driver/src/request.rs | RawValue recursive lexical admission and semantic validators |
| native/toolchain_driver/src/paths.rs | Android descriptor traversal, request/root/entry checks |
| native/toolchain_driver/src/events.rs | bounded JSONL writer, incremental decoder, seq/terminal/retention |
| native/toolchain_driver/src/runtime.rs | qfli_miri.h layouts and dlsym, new optional symbols, session lifetime |
| native/miri_adapter/qfli_toolchain.h | optional additive prototypes above; old qfli_miri.h unchanged |
| native/miri_adapter/src/lib.rs | explicit compiler root, copied argv, isolated snapshot constructor and toolchain-only output policy |
| native/miri_adapter/src/compiler_boundary.rs | actual Android target flags/root descent/leaf checks; additive analysis root |
| native/miri_adapter/toolchain_abi_test.c | new real-ABI root/argv/isolation/output cases without rewriting old ABI tests |
| scripts/toolchain_driver_build.py | hosted-only driver build plus single receipt/verifier below |
| scripts/test_toolchain_driver_build.py | receipt/input/byte-tamper tests; hosted only |

Do not add a parser/canonicalizer to P4's module. Do not edit its paths without
handoff. Coordinator later owns workflow/build producer integration and the
native symbol-tier inspector update: preserve the existing27 baseline exports,
and require the new optional symbols only for the new toolchain gate. The new
header is deliberate so existing baseline header-tier tests are not silently
redefined. The receipt hashes BOTH headers.

Native adapter changes change the native input tree. Produce a fresh compatible
native runtime with the existing exact Git-object selector; do not locally patch
an old downloaded library or rebuild a different adapter only for the extension.
The product and extension consume those SAME new selected runtime bytes.
The driver can be built separately from them because it calls the C ABI by
symbol and embeds no second compiler. Its source/build receipt binds that choice.

## 8. One module-local native driver receipt and verifier

This is the proposed SINGLE handoff to P4, pending coordinator acceptance and
implementation. The verifier does not yet exist. A missing receipt/verifier
is a hard prerequisite failure, never a permissive stub.

Path: `<stage>/native-driver-build.json`, alongside the existing exact
`native-runtime-source.json`. Both ABI driver files are under
`<stage>/jniLibs/{arm64-v8a,x86_64}/libqfli_toolchain.so`. The original extracted
producer roots stay `<stage>/native-runtime/{android-arm64,android-x64}/`.
No second receipt schema is defined by the module.

Planned function and CLI, owner `scripts/toolchain_driver_build.py`:

```python
verify_driver_build(stage, selection, *, root=ROOT) -> dict
# stage contains the record and both original producer payload roots.
# selection must equal the already parsed native-runtime-source.json.
```

```text
python scripts/toolchain_driver_build.py verify --stage <absolute-stage>
python scripts/toolchain_driver_build.py build --stage <absolute-stage> --ndk <pinned-ndk> --toolchain <pinned-rust> --work-root <fresh-runner-temp>
```

`build` creates only the two genuine drivers and the receipt after all checks.
It never generates capabilities or overwrites original runtime payloads.
Both entry points require the hosted-runner guard. The module can import the
same verifier, after existing runtime verification and before copying inputs.

Closed schema1 structure (angle-bracket values are described fields, NOT
example pins that may be accepted):

```text
schema: 1
artifactKind: "rust_android_native_driver_build"
status: "built_not_executed"
contractSha: "2ceb001003b4185b01544242116bb7fb0d07e1e4"
source: {repository, commit, ref, event, runId, runAttempt}
sourceObjects: {"native": Git-tree, "scripts": Git-tree,
                ".github/workflows/native-runtime.yml": Git-blob}
driverSource: {
  path: "native/toolchain_driver", tree: Git-tree,
  cargoLock: {path, blob, sha256},
  headers: [{path, blob, sha256}],
  buildScript: {path: "scripts/toolchain_driver_build.py", blob, sha256}
}
nativeRuntimeSourceSha256: SHA256(raw native-runtime-source.json)
nativeProducer: {runId, runAttempt, sourceCommit}
toolchain: {
  rustVersion: "1.98.1", rustCommit: "48a229ceaefd4985c50990b14116b6d856af0985",
  ndkVersion: "27.0.12077973", androidApi: 29,
  ndkHeaders: [{path, sha256}], compiledLimits: {all 10 manifest limits}
}
abis: {
  "arm64-v8a": {
    target: "aarch64-linux-android",
    driver: {path: "jniLibs/arm64-v8a/libqfli_toolchain.so", size, sha256},
    generatedConfigSha256, backendFile,
    runtimeManifestSha256, compilerBuildSha256, adapterBuildSha256, guestBuildSha256,
    nativeLibraries: [{file, size, sha256, role}]
  },
  "x86_64": {same fields, target: "x86_64-linux-android", corresponding path}
}
runtimeExecuted: false
deviceExecuted: false
```

`driverSource.headers` has exactly the versioned qfli_miri.h and new
qfli_toolchain.h. `compiledLimits` includes assetBytes,assetFiles,stdinBytes,
argvCount,argvBytes,timeoutMs,eventLineBytes,retainedOutputBytes,artifactBytes,
artifactFiles (all TEN section4.2 fields; no new wire keys). `ndkHeaders.path`
is relative to the selected NDK sysroot include root, not a machine path.
Lists are sorted and duplicate-free. Size values are positive integers for
native files; source hashes have exact lowercase hex lengths. Driver path is
fixed by ABI, never a producer absolute path to open.

Verifier behavior:

1. Bounded duplicate-key-rejecting receipt JSON, <=1MiB, regular and link-free.
   Validate the full source tuple against the current hosted environment;
   source HEAD and all sourceObjects must equal current Git identities.
2. Reuse `validate_runtime_selection_source` and `verify_runtime_payload` for
   both original payload roots. Require their exact current native/scripts/
   workflow objects as P4 already does; compare raw selector bytes/hash and
   nativeProducer tuple. Do not confuse native producer and installer run IDs.
3. Hash all stated source/header/lock/build-script Git inputs and actual driver
   files. Require per-ABI runtimeManifest/three build-record hashes to equal
   the retained original producer bytes. Compare the complete normalized
   nativeLibraries inventory and unique backend role, not only adapter hash.
4. Reconstruct generated build constants from verified inputs: compiled ABI,
   backend basename, sysroot relative path, all compiled limits and admitted
   action names from stage's Core-validated capabilities/manifest; compare the
   digest to generatedConfigSha256. No stage-controlled executable/env path.
   The build must consume those same constants. This internal digest does not
   authorize a nonempty profile or replace Core/Next acceptance receipts.
5. Require genuine Android PIE entry/interpreter `/system/bin/linker64`,
   DF_1_PIE, correct machine, no text relocations and every PT_LOAD>=16384.
   Reuse the existing ELF/dependency readers and the same targeted assertions
   as P4; shared runtime names/hashes remain exactly the original inventory.
   Verify required old+new ABI symbols on the actual selected adapter bytes.
6. Return validated record; never rewrite it during verification. Record review
   and build verification separately from runtime/device/capability availability.

P4 should add exactly this top-level receipt to its staged-root allowlist once
the implemented verifier is delivered. Packaging compares compiledLimits with
manifest.limits exactly, driver rows with manifest nativeFiles, and source/runtime
hashes with its independently verified stage. It should not create a lookalike
receipt itself. New fields/renames require one coordinated update to this plan
and both implementations before handoff. Also extend the existing producer's
header-copy and payload-verifier allowlists coherently when the new header is
introduced; do not bypass verify_runtime_payload or its exact header comparison.
The baseline27 export-tier assertions remain distinct from the additive
extension-symbol gate.

## 9. Meaningful hosted tests and acceptance order

All checks below are hosted procedures, NOT commands run in this session.

1. **Parser corpus without the giant compiler:** standalone driver unit tests
   and real executable cases for invalid UTF-8/BOM/surrogates, escaped duplicate
   keys at every depth, unknown top/lease, version string bounds, wrong compiled
   ABI, numeric lexical distinctions, semantic NUL, missing semantic fields.
   Assert preaccept has empty stdout/fixed stderr/exit2/no native load, while
   semantic errors have accepted then exactly one error and no native start.
   Include large exponents and strings inside unknown options, not only simple
   serde_json happy paths. Compare classification with the actual Core request
   codec corpus when its green receipt is supplied, not capability vectors.
2. **Descriptor probes:** nonroot test process below0111 search-only ancestors
   reaches a readable owned final file. Real prepared outside sentinels,
   leaf/intermediate links, FIFO/socket/device, wrong final owner, prefix lookalike,
   absolute/traversal escapes, 240-byte Unicode boundary, growth and bounded reads.
   Do not count a missing sentinel or a root user bypass as a negative test.
3. **Real Android compiler boundary:** each supported ABI is built from the
   pinned headers; required hosted x86_64 emulator executes real `mod`, `#[path]`,
   include!, include_str!, include_bytes!, invalid-UTF8 diagnostic retry and
   env!/option_env! cases for run/analyze. Validate nested entry plus sibling
   source works with the NEW root, and old analysis still rejects that outside
   its source-parent root. Denied reads cannot become checked-clean.
4. **Real ABI run:** exact argv/empty arguments/Unicode, 0-byte and max finite
   stdin/EOF, false-with-bytes/oversize rejection, stdout/stderr newline and
   split-multibyte/invalid-byte handling, guest exit7, compiler error, basic-block/
   memory/time limits, bounded output that continues draining with honest
   truncation. Verify no snapshot file/dir/temp is added, changed or removed.
   Legacy ABI/fs/debug behavior has its own unchanged regression suite.
5. **Nonexecuting analysis:** main contains an execution sentinel/panic/write;
   analyze produces type diagnostics without that side effect and no artifact.
   New root handles a nested entry and sibling modules while retaining scope.
   Busy2, cancel, timeout, malformed native result, and destruction only after
   active calls stop are real lifecycle assertions.
6. **Receipt/packaging:** swap one ABI driver or runtime/backend/guest/header,
   recompute surrounding self-reported hashes, change source run/attempt/ref,
   omit an ABI, use a shared .so as driver, change DT_NEEDED or ELF alignment.
   Existing producer chains and exact current Git objects must reject them.
   Missing optional symbols rejects before declaring run/analyze support.
7. **Next gate:** two-APK Next-UID execution with matching and mismatching
   signer sets, API29 and real x86_64 16KiB pages, all declared actions. Cancel
   during preparation/stdin/compiler/run, block native compiler callback, and
   prove the independent supervisor kills/reaps/drains and releases leases only
   after cleanup. Driver success alone does not satisfy the gate; ARM64 build
   is not ARM64 execution. No harness pin is invented to start this integration.

Coordinator first assigns the standalone crate/parser and receipt work, then
the reviewed ABI/root slice and real native gate. P4's isolated module proceeds
against verified inputs while capability profiles remain empty. Core/Next green
receipt adoption, capability generation, OHOS sync and final candidate/gate/
promotion wiring follow their actual delivered immutable APIs/pins.

This session read source/Git/installed-header text and wrote only this report.
No builds, tests, syntax checks, lint, dependency restoration, SDK installation,
product execution, artifacts, Git writes or CI controls were run.
Observed identity: newapi/gpt-6.1-sol, reasoning=max.

## 10. Receipt/parser source freeze after transport recovery

Status: READY for coordinator source capture and hosted validation, not a hosted
PASS. Recovered base is `effef3a6d8762a8cc0df51b6a3ece126b242d27b` in
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Observed `PI_MODEL=gpt-6.1-sol` and `PI_REASONING_LEVEL=max`.
Contract SHA is now `bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, superseding
the historical receipt proposal's amendment-3 `contractSha` only. Core remains
`8e031313ffc8d531c5a6b4d131f721f35da04c86`. No accepted Core/Next
implementation pin, generated lockfile, build receipt or runtime is invented.

Saved corrections:

- Every `TemporaryDirectory()` context string is consumed by `Path(temporary)`.
- The manifest fixture supplies all ten actual integer limits. Hosted negatives
  reject booleans, strings, null, tuple-shaped arrays, fractions, below/above
  bounds, missing fields and extra fields.
- Vacuous command-name/suffix assertions are replaced with mocked exact Cargo
  invocations, ordering, failure propagation, fresh-root/hosted guards, isolated
  cache paths and secret/override removal. Separate in-memory verifier fixtures
  reject changed source/version/checksum, missing pins, duplicate/path packages
  and checkout bytes that differ from the committed blob. These fixtures are
  not a resolved Cargo lockfile and cannot authorize a build.
- `prepare-lock` no longer fetches through the adapter manifest: that manifest
  requires separately staged `native/miri`, which a parser job does not have.
  It copies the existing reviewed adapter lock into standalone runner scratch,
  runs real full `cargo metadata --format-version=1` there, verifies every
  selected registry identity against the reference lock, fetches that graph
  with `--locked`, then rechecks real metadata with `--locked --offline`.
  Cargo alone writes the candidate lock. An unreviewed identity fails before
  locked acceptance. Full metadata may populate the isolated runner cache.
  The earlier `--no-deps` attempt did not resolve the lock and failed in hosted
  run `47201917950`; it is not retained as a successful procedure.
- `src/request.rs` is unchanged, retaining the explicit
  `stdinPresent=false` plus nonzero-input semantic rejection.

Raw-byte SHA-256 identities of the narrow bootstrap correction and preserved
parser source. The separately authorized runtime harness is NOT part of this
READY slice and is excluded from the bootstrap commit:

| Path | SHA-256 |
| --- | --- |
| scripts/toolchain_driver_build.py | 34da166ff73aa39560a5a6db40acd066eeb07aac355710d3fce6d6b37527c87c |
| scripts/test_toolchain_driver_build.py | e7fdaad4b6cf38a655dc4da5c2afb37bce2efac8cb5ae3cd8f8e8698ce042ffe |
| native/toolchain_driver/Cargo.toml | 333de2d17a2046e21583d5b55989e216aad2b20bd7afee76297b3070c8a4a909 |
| native/toolchain_driver/src/lib.rs (committed parser freeze at 4ffe8eb, not current harness WIP) | 865ffa5a2eb5c040192f28afa8c78d7eff98b9061ddd2c0dd24d56a41a2ae951 |
| native/toolchain_driver/src/request.rs | fc24f2464ed2a4bfdb77cbac2e1807077705c3bda38c95381e2839d969299ef9 |

### Toolchain-path correction and exact provenance boundary

The coordinator's narrow follow-up fixes `build_drivers`: normalize the selected
toolchain once before use, pass that absolute directory through validation and
Cargo PATH, and set the build subprocess `RUSTC` to the checked absolute rustc.
A hosted mock regression starts with a relative toolchain and hostile inherited
RUSTC/PATH, then asserts the first Cargo invocation uses the checked compiler
and absolute toolchain from its scratch working directory. It does not execute
a local compiler or simulate successful Android bytes.

Bare `verify_driver_build` is not independent driver provenance authentication.
`abi_record` reads the current driver size/hash and checks the public compiled
configuration marker. `expected_receipt` derives its expected driver identity
from those same current bytes. A substituted same-ABI/configuration PIE and a
recomputed receipt can therefore satisfy that consistency check. Source-object
checks bind stated inputs but do not cryptographically prove a binary was built
from them. Plan section 9.6 must not be reported as covered by self-rehashing.

The module's existing caller-provided `manifest_hash` is the separate input
anchor: `verify_manifest` checks raw manifest bytes against it before parsing.
`verify_driver_projection` binds receipt driver rows to that manifest's
`nativeFiles`, and `verify_native` checks actual files against those rows. The
anchored manifest bytes are rechecked on copy. An owned helper regression calls
those actual module digest/projection functions without changing module source.
It mutates a structurally valid same-ABI ELF fixture, recomputes its driver hash
in the receipt and asserts frozen-manifest projection rejection. It then changes
the manifest too and asserts the original external manifest digest rejects it.
The fixture contains no real executable instructions and proves no execution.

This anchor is effective only if the workflow supplies a trusted expected
manifest digest rather than recomputing it from arbitrary replacement inputs.
No independently accepted source-to-driver producer attestation or final
same-run candidate/gate/promotion receipt has been delivered. That independent
provenance/promotion gate remains PENDING. Do not add receipt fields, invent a
trust source or claim that source/marker/package consistency closes it.

### Actual hosted bootstrap failure and lock-resolution correction

The coordinator committed/pushed the first receipt/parser slice as
`4ffe8eb17fe7a7f5aa51164f42198713637c6b52`. GitHub Actions run
`47201917950`, attempt 1, completed with failure. Helper regressions passed.
The actual pinned toolchain installed and `rustc -vV` reported release 1.98.1,
commit `48a229ceaefd4985c50990b14116b6d856af0985`. Lock preparation failed
at `verify_lock` with `Driver lockfile contains an unexpected path package`.
No parser compilation/test or successful candidate-lock receipt was reached.
No artifact was downloaded locally.

Pinned upstream source confirms the cause and the bounded repair. Rust commit
`48a229ceaefd4985c50990b14116b6d856af0985` selects Cargo submodule
`797e8a9bca276c1c9f9f738d2a20f484fa4eea9d`:

- `src/cargo/ops/cargo_output_metadata.rs`, blob
  `929a4892e97a58e23ac8b48056e9355ddfe3edaa`, lines 35-43: `no_deps`
  serializes workspace members with `None` resolve. The other branch calls
  `build_resolve_graph`; lines 158-168 invoke `resolve_ws_with_opts`.
- `src/cargo/ops/resolve.rs`, lines 357-371, loads the previous package lock,
  resolves against it and writes the new lock. Lines 431-484 retain/prefer
  previous compatible identities.
- `src/cargo/ops/cargo_update.rs`, blob
  `0cf2ae9eef76b4c0805330098257f1d1d9273be4`, lines 40-53: `generate_lockfile`
  passes `previous_resolve=None`, so it is not the pin-preserving choice.

The saved repair removes only `--no-deps` from initial standalone metadata.
The seeded lock and strict exact-source/version/checksum verifier remain.
Mocked invocation coverage matches that change. Hosted verification of the
repaired lock path remains PENDING; do not treat source inspection as its pass.

### Hosted procedure for the workflow owner

Run on a GitHub-hosted Linux runner with Python 3.11+ and the minimal executable
Rust toolchain, version `1.98.1`, commit
`48a229ceaefd4985c50990b14116b6d856af0985`. The existing
`ci_native_runtime.Runner.toolchain("x86_64-unknown-linux-gnu", reference=False)`
can prepare that toolchain in its own independent runner scratch. Do not install
`rustc-dev`, build Miri/rustc or stage `native/miri` for the parser procedure.
Keep the bootstrap work/output roots disjoint from the lock work root.

The following are hosted commands, not local executions:

```sh
python -m unittest discover -s scripts -p test_toolchain_driver_build.py -v
python scripts/toolchain_driver_build.py prepare-lock \
  --toolchain "$TOOLCHAIN" --work-root "$RUNNER_TEMP/toolchain-driver-lock"
```

Set `PYTHONDONTWRITEBYTECODE=1`. `WORK` below is exactly the same fresh work
root passed to the CLI. The source is `WORK/source`, the real candidate lock
is `WORK/source/Cargo.lock`, the cache is `WORK/cargo-home`, and test outputs
stay `WORK/target`. `prepare_lock(...)` also returns that lock path when called
as Python. The CLI prints its unmodified bounded UTF-8 text between exact lines:

```text
BEGIN REVIEWABLE native/toolchain_driver/Cargo.lock
END REVIEWABLE native/toolchain_driver/Cargo.lock
```

The caller must preserve the CLI's nonzero status through any log piping and
must not turn marker discovery into lock acceptance. After successful prepare,
the callable test environment API is `command_environment(Path(WORK),
Path(TOOLCHAIN))`. Use its returned environment for the real host Cargo process:

```python
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, "scripts")
import toolchain_driver_build as driver
work, toolchain = Path(WORK), Path(TOOLCHAIN)
subprocess.run([
    str(toolchain / "bin/cargo"), "test", "--lib", "--locked", "--offline",
    "--manifest-path", str(work / "source/Cargo.toml"),
], cwd=work / "source", env=driver.command_environment(work, toolchain),
   check=True, timeout=600)
```

The committed parser-only `src/lib.rs` exposes `request`; Cargo discovers the
ten unchanged `#[test]` parser functions inside `src/request.rs` through
`--lib`. This bootstrap correction does not include the runtime harness.
Separately authorized private Linux-x64 test-only inclusions are saved WIP,
awaiting their own coherent source freeze and hosted compile/discovery/test
evidence. They have not been compiled or discovered. They are intended to
require no generated runtime configuration, Android executable or enabled
profile. Record actual hosted counts/results only after their own capture.

Hard failures: wrong/missing hosted environment, missing `RUNNER_TEMP`, wrong
Rust release/commit, reused or linked scratch, overlap with checkout/toolchain,
missing crate/reference lock, any registry identity outside the reviewed lock,
or any Cargo/helper failure. Lock preparation does not write the checkout or
produce `native-driver-build.json`. Native build/verification separately hard-
fails on absent real `src/main.rs`, committed Cargo.lock, optional ABI header/
symbols, exact matching selected runtime, generated manifest inputs, NDK or PIE
bytes. Empty profiles remain unavailable.

No local checks, builds, tests, syntax/lint, installation, downloads, Git writes
or CI controls were executed. P2 header-chain and P4 ABI sources were not edited.
The subsequent PIE/main/runtime slice is separately in progress and does not
change this parser freeze into execution evidence.

## 11. Committed-source staging fence — 2026-12-04

**READY for coordinator capture and hosted validation; all new executable
checks are UNRUN.** This section supersedes the earlier bootstrap's current-work
instructions, not its dated results. The coordinator authorized P5 to change
only `scripts/toolchain_driver_build.py`,
`scripts/test_toolchain_driver_build.py` and this report section. P2 separately
owns `.github/workflows/toolchain-driver-checks.yml` and
`research/hosted-driver-checks.md`. No source/lock, module, runtime, profile,
release schema or workflow file was edited by P5 in this slice.

Recovery began at clean source `9d7a80d1d7174a3635525dfef2fcde69419daac3`.
Observed model/environment: `PI_PROVIDER=newapi`, `PI_MODEL=gpt-6.1-sol`,
`PI_REASONING_LEVEL=max`. The session preserved concurrent P2 work. No Git write,
CI control, local compiler/test/lint/syntax execution, install or artifact
transfer occurred.

### Existing lock delivery is complete

The standalone Cargo lock is already committed at
`1a7d6e8dc84821308234b79af36a489554fc2daa`, blob
`5e4ae9401105fb3d2f1756c70db34b3594202d29`. Its 2,862 bytes have SHA-256
`4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711`.
The original source capture is recorded in `hosted-driver-checks.md`, section
`2026-12-04 hosted lock source capture`: run `47213875797`, attempt 1, job
`144638104543`, actual merge checkout
`601a69163598bc702578dcd733baeae07cc7453e`. The CLI printed full bounded lock
source between review markers; `Runner.run` retained that text. This is not a
missing digest-only artifact or a reason to synthesize or recommit a new lock.
The old successful bootstrap is not a committed-lock build result for this
new source revision.

### Captured identity and shared callable API

P5/P2 agreed the exact callable boundary through Herdr before dependent edits:

```python
expected = capture_driver_source(ROOT)
work.mkdir(mode=0o700)  # fresh path strictly below RUNNER_TEMP
source = stage_source(ROOT, work, expected=expected)  # returns Path
verify_staged_source(ROOT, source, expected)           # returns None
```

`DriverSourceIdentity` is a frozen in-memory value, not a new receipt. It exposes
`root`, `commit`, `tree`, `objects` and `files`. `objects` is an immutable tuple
of `(RUNTIME_INPUTS path, Git object ID)` pairs. `files` is a sorted immutable
tuple of frozen `DriverSourceFile` rows, each containing crate-relative `path`,
Git `mode`, `blob`, raw-byte `size`, `sha256` and immutable `raw_bytes`. Do not
serialize the entire identity or its raw source into a build receipt. The
workflow can report `expected.commit`, `expected.tree`, `dict(expected.objects)`
and the lock row selected by `row.path == "Cargo.lock"`.

`capture_driver_source` binds `HEAD == GITHUB_SHA`, the complete committed driver
Git tree and every exact `RUNTIME_INPUTS` object before Cargo commands. It
rejects dirty runtime input trees, then enumerates the captured tree through
NUL-delimited `git ls-tree` and uses the existing `git_blob` raw-byte equality
check for every crate file. It requires the committed manifest, standalone lock,
library and executable entry. It also applies the existing exact adapter-lock
package/checksum validation. Ordinary fork PR producers can use this raw source
fence; it does not call either consumer `runtime_source_context` or release
`source_context`. P2 retains `android_toolchain_gate.capture_source` separately
for producer event/ref/run/attempt evidence and unchanged-source comparison.

`stage_source(root, work)` remains a two-positional callable returning `Path`;
without an explicit expected identity it captures one before copying. The
explicit `expected=` form permits capture before toolchain preparation. Existing
work must be disjoint from the checkout and below `RUNNER_TEMP`, without links.
`work/source` must be absent. The work root may contain NDK assertions or Cargo
cache/target data outside that source child, because the existing dual-ABI
builder already creates header probe files first.

### Closed inventory and stable verification

The source checker validates the complete on-disk directory and regular-file
inventory against the captured committed rows. It rejects extra or missing
files, extra empty directories, symlinks/junctions, hardlinked files, nonregular
entries, unreadable inventory, raw-byte changes and POSIX executable-mode drift.
An ignored `.cargo/config.toml` or ignored scratch file is still an extra input;
Git ignore/status alone cannot admit it. The capture never trims line endings
or reserializes Cargo source. Copy verification uses the same expected identity
before copying and before returning the staged source.

Every later `verify_staged_source` validates both the original checkout and
scratch tree against that one identity. It does not recapture expected bytes
from mutable checkout/scratch. Equal substitutions in both locations still
fail against the original raw bytes. This detects observed cooperating input
changes at command boundaries; it does not claim hostile same-UID isolation or
an atomic filesystem snapshot throughout an arbitrary command.

The real `build_drivers` path still applies the original `source_context` and
`driver_source_record` release guards first. It captures once before toolchain/
NDK commands, passes that identity to staging, verifies before and in `finally`
after `cargo fetch --locked` and each ABI's
`cargo build --release --locked --offline`, and verifies again before receipt
construction. The existing partial-output cleanup remains in force. A failed
command or changed source cannot become a successful receipt.

`prepare_lock` remains separate candidate-generation tooling with its unchanged
CLI, return value and adapter-seed/full-metadata/strict-verify/locked-fetch/
locked-offline-metadata behavior. Its old permissive source copy is now private
`_stage_candidate_source`, used only by that explicit candidate API. The normal
committed workflow and real build do not use it. There is no uncommitted-lock
acceptance flag, scratch receipt, new receipt key or source-policy relaxation.
`verify_driver_build`, `driver_source_record`, `source_context`, the receipt
schema and module projection contracts are unchanged.

### Authored hosted-only regression coverage

All new Git and Cargo subprocesses are mocked. Scratch filesystem fixtures run
only under the existing GitHub-hosted test guard. They supply no accepted native
receipt or execution proof. Tests exercise:

- exact committed lock/source staging and immutable identity rows;
- ignored `.cargo` configuration, extra/missing files and empty directories;
- raw source/lock changes, CRLF conversion and equal checkout/scratch substitution;
- changed HEAD/environment/runtime objects, dirty input and malformed Git inventory;
- duplicate/escaping/link/submodule entries, file/directory replacement,
  symlink/hardlink checks, POSIX modes and inventory errors;
- source-copy substitution, stale destination preservation, wrong roots and
  hosted-only entry guards;
- the same identity before/finally-after fetch and both ABI builds, including
  command failure with unchanged source and successful/failed Cargo mutation;
- refusal to reach receipt construction or retain staged drivers after a
  mutation, while retaining the original release policy calls.

Candidate-lock mock tests still exercise the unchanged explicit candidate
procedure through its private copy seam. The earlier relative-toolchain test
continues to assert checked absolute Cargo/rustc paths and now asserts both
staged-source fence calls even when Cargo fails.

### Independent source and caller review

P4 independently returned **source-review READY** on the exact helper/test
hashes below. It checked closed inventory, immutable expected input reuse,
copy verification, before/finally command fences, original release policy and
candidate separation. This review is not a hosted regression result.

P5 read P2's workflow callable integration without editing it. The workflow
captures one expected identity before `Runner.toolchain`, stages the already
committed lock, reports its Git blob/size/hash, and calls the same verifier
before/finally after fetch, library-test discovery and full `--lib` tests. It
retains nonempty `request::tests::` discovery and runs all private library
modules with `--include-ignored`. It does not call `prepare-lock` or release
`source_context` on the ordinary producer path. No API/caller mismatch was found.

P2 separately froze these caller-owned byte identities:

- `.github/workflows/toolchain-driver-checks.yml`:
  `90407a3fd095be301016c738cf27b09dcf9fffa31d00a319f9a917b0d3ce2d74`.
- `research/hosted-driver-checks.md`:
  `7e9f6c546b25ae8655a56e486f4c03fbdd8b5a28a30fe1c9b5943ca1da374aa2`.

### P5 freeze and hosted validation handoff

| Assigned source | Bytes | SHA-256 |
| --- | ---: | --- |
| `scripts/toolchain_driver_build.py` | 41981 | `c2ee3fb2c510c3ea431b0d8e73acd9269ee12bc6d75832298b2253c773f4f996` |
| `scripts/test_toolchain_driver_build.py` | 51066 | `73038ef1441756b55c7d020ec0d79e1a9d2aedd71f7377b0ab4dcf3a9d8ec0e3` |

This report's final hash is delivered separately, not embedded in itself.
Coordinator owns source capture, commit, PR, publication and hosted execution.
The exact-source hosted helper command is:

```sh
python -m unittest discover -s scripts -p test_toolchain_driver_build.py -v
```

Run the existing `toolchain-driver-checks.yml` committed-lock workflow after
coordinator publication to obtain real `--lib --locked --offline` fetch/
discovery/test evidence. Actual dual-ABI PIE builds still require the selected
exact producer, generated manifest/capability inputs, pinned compiler/NDK and
existing build invocation. Record source SHA, run ID/attempt, per-job conclusions,
committed lock/tree identities and both ELF hashes. **UNRUN** applies to the new
mocked regressions, committed-lock test stage and real PIE build in this session.
Runtime/device and release acceptance remain separate; profiles are unchanged.

