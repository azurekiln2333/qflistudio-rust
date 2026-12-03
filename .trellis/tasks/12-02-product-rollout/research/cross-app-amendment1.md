# Cross-app toolchain amendment 1 — Rust repo review

Read-only review of the frozen cross-app contract at Next commit
`a22773e89f6a04bfcb3006342c10da84fd1217cb`. Scope: what this Rust repository
must produce, what it already has, what is missing, and which dependencies are
still unmet. No source change, Git write, local validation, hosted run or
artifact API call produced this file.

Historical contract snapshot: Next subsequently published amendment 2 at
`9e74ae678acf87573700161c38bc83e4aa09334f`. Its Android parser/snapshot delta
requires a separate exact-object review; the amendment-1 findings below retain
their original commit and observation boundary.

## 1. Contract identity and the ACK boundary

| Item | Value |
|---|---|
| Reviewed commit | `a22773e89f6a04bfcb3006342c10da84fd1217cb` |
| Object type | commit |
| Commit tree | `4ed796bac6defda58b251d3de842a082c51a6cc9` |
| Parent | `f2f40db51cc9fa2fa9e87c75f24e3921548aae82` |
| Subject | `docs(toolchains): freeze wire and release receipt amendment` |
| Author date | Wed Dec 2 19:57:24 2026 +0800 |
| Delta vs `8be1e97651bd7a3ebd64e1ef2018bd5328b8ee5c` | 8 files, +2099 / -93 |

Reviewed blobs, all under `.trellis/tasks/12-02-cross-app-toolchains/`:

| Path | Blob | Bytes |
|---|---|---|
| `design.md` | `777e94c40eb613f293701019f4b1f3fee5012310` | 100041 |
| `implement.md` | `c19c6c191fbd4f0d30aa9beae1061631dd57080d` | 46989 |
| `research/capability-matrix.md` | `4d1e1e3dd2ca97f4f4197e0c2cd23ac024a36e9b` | 22406 |
| `release-gate/next-gate-contract-draft.md` | `63d5e5dc721ffe712c5d24d4488fe153bf89f51d` | 39786 |
| `release-gate/next-gate-records.schema.json` | `6a26e4ee516724c7555665e7a5e58bef126e1a20` | 28249 |
| `release-gate/next-gate-provenance.example.json` | `38853ba6c27db992716cf1c4040194a2939eb5c3` | 2398 |
| `release-gate/next-gate-receipt.example.json` | `b35fe86bcd6bbf0d86cee5231001386796fe5022` | 11970 |
| `release-gate/next-gate-promotion.example.json` | `4e4a1aed7c89ba4e292a6b443bfce19bac63b79d` | 4536 |

The per-file delta against `8be1e976` is `design.md` +347/-66,
`implement.md` +144/-25, `research/capability-matrix.md` +4/-2, and five new
release-gate files. The matrix delta only rewrites the preview paragraph
(`preview-ready.preview` returns bridge address, actual port and session URL;
Note delivers a validated `html-document` first).

ACK covers the commit only. The separate checkout
`E:/MyNewProjects/Temp/qflistudio-next-toolchain-contract-20261202` sits on
`a22773e` with uncommitted text: `design.md` +72/-8 and `implement.md` +6/-1,
adding a private project snapshot lease section and acceptance rows A37-A41.
That work is not part of `a22773e`. Grepping the pinned blobs for
`amendment 2`, `6.1.1`, `A37`-`A41` returns no match. Any later amendment needs
its own SHA and review.

## 2. Rust-owned scope

### 2.1 Package identity

| Field | Frozen value | Source |
|---|---|---|
| Android extension ID | `com.azurekiln.qfli.rust.toolchain` | `design.md:58`, `design.md:1324-1326` |
| OHOS bundle ID | `com.azurekiln.qfli.rust` | `design.md:58` |
| Existing Android app ID | `com.azurekiln.qfli.rustcore` (unchanged) | `design.md:64-65` |
| Catalog suffix | `rust` | `design.md:1320` |
| Artifact name | `qfli-toolchain-rust-android` | `design.md:1320` |
| APK glob | `packages/qfli-toolchain-rust-*-android-arm64-x64.apk` | `design.md:1320` |
| Producer workflow | `app-installers.yml` | `design.md:1320`, `design.md:1327-1328` |
| `toolchainId` | `rust` | schema `:16` |
| `applicationId` pattern | `com.azurekiln.qfli.(...|rust|...).toolchain` | schema `:21` |
| `apkPath` pattern | `packages/qfli-toolchain-(...|rust|...)-<version>-android-arm64-x64.apk` | schema `:23` |

`design.md:1293-1296` fixes `androidToolchain` at exactly four keys and
preserves every existing entry. `design.md:1324-1326` forbids substituting
`rustcore` for the extension suffix.

### 2.2 Package shape

- Pure Android module: no Flutter, service, receiver, provider or activity.
  Merged manifest carries no `uses-permission`, `MAIN` or `LAUNCHER`
  (`design.md:67-72`).
- Required contents: `lib/<abi>/libqfli_toolchain.so`, optional real PIE
  commands, shared runtime libraries, `assets/qfli-toolchain/manifest.json`,
  optional data, `assets/qfli-toolchain/capabilities.json`
  (`design.md:74-83`).
- One universal APK per producer run, both `arm64-v8a` and `x86_64`, with
  `packaging.jniLibs.useLegacyPackaging = true` (`design.md:85-90`).
- Native classification, 16 KiB `PT_LOAD` alignment and `zipalign -c -P 16 4`
  before and after signing (`design.md:91-97`, `implement.md:555-556`).
- Same pinned runtime source and same-ABI runtime artifacts as the language
  app (`design.md:98-100`).

### 2.3 Capability profile

- Android candidates: Miri source run, and a compiler-backed `analyze` only
  through a real session ABI. OHOS gets the same runtime operations only when a
  receiver and ABI exist. Forbidden: `rustc`, `cargo`, artifact `compile`
  (`design.md:295`, `implement.md:401`).
- A compiler check is not `compile`; Miri analysis is not executable output
  (`design.md:274`).
- `engine` must be a real value such as `miri`, never the action name
  (`implement.md:587`). The Android cross-app column is empty and must not
  declare `compile`, `rustc` or `cargo` (`implement.md:579`,
  `implement.md:590-591`).
- An unimplemented profile uses empty `actions` and `commands`,
  `delivery=none`, `nestedPath=false` (`design.md:171-173`,
  `implement.md:363`). The empty Android cross-app column is a missing driver,
  not a contract conflict: `implement.md:551` (A23) requires the execution
  layer to reject those actions.
- Capability document: one `toolchain/capabilities.json` input, canonical
  UTF-8, closed schema 1, 16 KiB limit, both platform profiles, byte-identical
  Android and OHOS resources (`design.md:138-154`, `implement.md:362-364`).
- Commands: only real PIE files, never JNI or shared libraries; the registry
  must not expose Miri as a `rustc` CLI (`design.md:750-756`,
  `implement.md:381-383`).

### 2.4 Driver

`design.md:603-607` requires every library-only owner to ship a native driver
executable that calls its library C ABI in that child, owns conversion and
cancellation, and returns the real result. The same paragraph states existing
Rust library adapters are source-reuse inputs, not implemented PIE drivers.
`design.md:34-35` states Rust must supply a real PIE driver bridge before
entering the available set.

### 2.5 Rust-owned files

Per `implement.md:356-357`: `android/toolchain/` module,
`toolchain/capabilities.json`, `ohos/entry/src/main/ets/interop/` copy,
`.github/release-artifacts.json`, and the producer workflow. Per
`implement.md:509-519`, the language owner is the exclusive writer for S5
and root alone writes Git.

## 3. State of the Rust repository

All line references below are at Rust HEAD
`95ff532a17924d41f208eb340526cc9b6a5f2ef0`.

### 3.1 Missing pieces (feature gaps, not contract conflicts)

| Path | State | Note |
|---|---|---|
| `android/toolchain/` | absent | `android/settings.gradle.kts:26` includes only `:app` |
| `toolchain/capabilities.json` | absent | no capability input |
| `assets/qfli-toolchain/` | absent | no Android manifest or canonical capability asset |
| `ohos/entry/src/main/ets/interop/` | absent | OHOS `ets` has only `entryability/EntryAbility.ets`, `entryability/PickerBridge.ets`, `pages/Index.ets`, `pages/AgreementReader.ets` |
| PIE driver | absent | see 3.2 |
| `.github/release-artifacts.json` `androidToolchain` | absent | file has only `schema`, `branch`, `android`, `ohos` (lines 1-17) |
| Gate workflow in Next | absent | `.github/workflows/android-toolchain-gate.yml` does not exist at `a22773e` |

### 3.2 Driver shape today

`native/miri_adapter/Cargo.toml:8-9` declares `crate-type = ["cdylib"]` with no
`[[bin]]`. The run entry is `native/miri_adapter/src/lib.rs:547`
`pub unsafe extern "C" fn qfli_miri_run`. Dart consumes it in-process through
`DynamicLibrary.open`: `lib/native_miri_runner.dart:305,407`,
`lib/native_miri_analyzer.dart:327,338`, `lib/rust_debugger.dart:1013,1206`.
That is the FFI shape the contract rejects for the extension. A thin PIE
wrapper that loads the same `qfli_miri` C ABI, owns argv/stdin/output framing
and cancellation, and exits with the program status satisfies the shape; it is
new packaging and wrapper work, not a rewrite of the Miri runtime.

### 3.3 Present and reusable

- 16 KiB link alignment already exists: `scripts/build_miri_adapter.sh:112`
  and `scripts/build_rustc_host.py:88,233` pass
  `-Wl,-z,max-page-size=16384`; `scripts/package_miri_runtime.py:161` rejects
  `loadAlignments` below 16384. This is packaging evidence, not the A28 ZIP
  gate.
- Native runtime CI already produces `android-arm64`, `android-x64`,
  `ohos-arm64`, `ohos-x64`, `ios-arm64` (plus optional `macos-x64`) from
  `scripts/ci_native_runtime.py:29-36`, uploaded as
  `native-runtime-<package>` archives by `.github/workflows/native-runtime.yml`.
  These are runtime build inputs and are not the extension producer.
- `.github/workflows/app-installers.yml:104-106` already declares
  `android/arm64-x64`, so both ABIs already share a producer matrix row.
  Its current split application APKs do not establish the required single
  universal extension APK.
- Existing runtime resolution details are in section 5.

### 3.4 Constraints that will shape the wrapper

- `pubspec.yaml` declares `version: 1.0.0+1`. Schema `:19` and
  `design.md:1302` accept `^[0-9][A-Za-z0-9._-]{0,63}$`, which excludes `+`.
  The producer must declare `1.0.0` and carry the build number as
  `longVersionCode`.
- `android/app/build.gradle.kts:26` namespace and `:51` applicationId are
  `com.azurekiln.qfli.rustcore`; `:79` gives the release build type the debug
  signing config. The extension needs its own module, unchanged app identity,
  and an unsigned or debug-only package for central signing.
- `assets/miri` holds only `.gitkeep`; runtime artifacts and
  `manifest.<platform>-<arch>.json` are injected by
  `scripts/package_miri_runtime.py:446,468`. `research/capability-matrix.md:257`
  still lists the OHOS packaging outcome as unproven.
- `native/runtime_bundle.cmake:4-29` wires runtime libraries only into
  `linux/CMakeLists.txt:94-95` and `windows/CMakeLists.txt:75-76`. Android
  receives its runtime through the manifest/jniLibs path, so a new toolchain
  module must copy or install the same verified bytes and record them in
  `nativeFiles`.

## 4. Dependencies that remain unmet

### 4.1 Core

- `implement.md:50` and `implement.md:355` require S5 to wait for the fixed
  Core commit merged in S3.
- The current pin `8e031313ffc8d531c5a6b4d131f721f35da04c86`
  (`app-installers.yml:42`, `app-quality.yml:24`) has no
  `qfli-toolchain` occurrence under `qflistudio-core/lib`; `interop/ohos/` is
  absent both at that pin and on Core `origin/main`; and
  `lib/interop/interop_targets.dart:71` still lists only
  `[java, cpp, python]`.
- Consequence: there is no Core green SHA to pin. Rust CI cannot move its
  `CORE_REF` before a brain-authorized wave.

### 4.2 Next gate and release

- `design.md:1464-1466` and `next-gate-contract-draft.md:87-94` require a
  reusable gate workflow at a full commit equal to `nextSha`. That workflow is
  absent at `a22773e`, so `a22773e` is a `contractSha` candidate only.
- `design.md:1501-1523` and draft `:101-120` fix candidate -> gate -> promote
  inside one run and attempt, with direct `needs.*` outputs and no fallback,
  dispatch override or cross-attempt reuse.
- `design.md:1535-1538` and draft `:67-69` record that the artifact API exposes
  neither uploader job nor attempt, so hosted verification combines signed
  records, reviewed output mappings, attempt-scoped jobs, exact artifact
  IDs/digests and downloaded member hashes.
- `next-gate-contract-draft.md:568-576` states these files establish no green
  harness, valid receipt or eligible APK.
- A33 (Next-UID foreign native directory), A28 after signing, and every
  runtime action claim belong to Next S7 and release S6 hosted jobs.

### 4.3 Execution order

Core S3 merge SHA -> `CORE_REF` wave in Rust (`app-installers.yml:42`,
`app-quality.yml:24`) -> Next gate workflow commit -> Rust extension PR ->
S6 signing -> S7 matrix. All green evidence must come from GitHub-hosted
runners.

## 5. Existing runtime selection and the receipt binding

Current selection at `tool/ci/app_build.py:437-526` is already exact-input and
immutable-by-identity:

- `RUNTIME_INPUTS = ("native", "scripts", NATIVE_WORKFLOW)` (`:56`) are
  compared as Git tree objects against the app checkout (`:454-465`,
  `:487-490`).
- An explicit `runtime_run_id` is read by ID and must match the response
  (`:471-472`, `:485`, `:493-494`).
- Without an explicit ID, candidates are listed for the current PR head SHA or
  `main`, each validated against the same inputs, and the maximum run ID is
  used; a completed non-success candidate fails rather than silently falling
  back (`:474-506`).
- `validate_runtime_run` records `runId`, `runAttempt`, URL and artifacts
  (`:403-430`); the resolved manifest stores `nativeRuntime` with status
  `selected_not_installed` (`:539`), and job outputs publish `run_id` and
  `artifact_ids` (`:540-541`).
- The recorded selection must match the manifest's own run identity
  (`:722`, `:987`).

This mechanism is compatible with the amendment. A selected immutable
producer run/attempt receipt can bind it, as long as the binding names the
exact run and attempt. A floating "latest" lookup alone cannot serve as
release evidence, and the selection must not be re-resolved later in a
different attempt. The URI/OHOS side of the contract is unchanged by this
amendment.

## 6. Contract conflicts versus feature gaps

| Item | Classification | Evidence |
|---|---|---|
| Empty Android cross-app actions for Rust | Missing feature; contract expects rejection | `implement.md:551`, `implement.md:579` |
| `cdylib`-only adapter, in-process FFI from Dart | Contract conflict resolved by a new wrapper | `design.md:34-35`, `design.md:603-607`, `Cargo.toml:8-9` |
| No `android/toolchain/` module, no capability assets | Missing feature | section 3.1 |
| No OHOS receiver copy | Missing feature | section 3.1 |
| `androidToolchain` absent from release manifest | Missing feature | `release-artifacts.json:1-17` |
| `version: 1.0.0+1` cannot be used verbatim | Contract constraint on naming | schema `:19`, `design.md:1302` |
| Existing app ID `rustcore` | Must be preserved, not renamed | `design.md:64-65`, `design.md:1324-1326` |
| Existing exact-input runtime selection | Compatible when bound to an exact run/attempt receipt | section 5 |
| Core pin and Next gate workflow | Blocking dependency, not a Rust defect | section 4 |

## 7. Allowed sequence and evidence boundary

Order is fixed by the user decision: finish rollout packaging first. After
rollout, Rust wrapper and packaging work may begin before a green Core, because
a pure module, capability document, manifest shape, provenance files and
`androidToolchain` entry do not consume Core APIs. Wiring that consumes Core
codecs, the receiver framework or the registry waits for the green Core pin and
the `CORE_REF` wave.

Universal packaging means both ABIs in one APK. An ARM64-only package is a
packaging failure, not a partial acceptance; ARM64-only builds never stand in
for A28/A33 evidence (`design.md:85-88`, `implement.md:372-373`).

Evidence for this review: `git cat-file`, `ls-tree`, `grep`, `diff` and text
reads against the Git objects of both clones. No repository edit outside this
file, no staging, commit or push, no build, test, lint, formatter, dependency
install, artifact download, workflow dispatch, rerun or artifact API call. The
concurrent rollout worktree changes (`tool/ci/package_installer.py`,
`tool/ci/test_package_installer.py`, `icon/`, the two modified Trellis files)
were left untouched.
