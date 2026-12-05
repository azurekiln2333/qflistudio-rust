# Android diagnostic candidate producer

Date: 2026-12-05.
Task: `.trellis/tasks/12-03-cross-app-toolchains`.

## Source scope and evidence state

The producer and its hosted regression source are ready for independent source
review. All tests, actual Core generation, Rust driver builds, Gradle assembly
and APK static verification described here are **UNRUN** for these bytes.
Existing hosted parser or application results do not cover this new producer.

The coordinator transferred these three paths from P5 to the implementer:

- `tool/ci/toolchain_android.py`
- `tool/ci/test_toolchain_android.py`
- This new report.

P5's saved selector, payload projection, manifest, build and audit integration
are preserved. The completed handoff repairs the stale fixtures and adds saved
report binding regressions. It also requires exact manifest purity/alignment
claims, rechecks the raw stage and committed source after the audit, and keeps
failure reports unaudited. The workflow and its separately frozen
`android-candidate-workflow.md` report are read-only in this slice. P4 retains
ownership of `tool/ci/toolchain_apk.py` and its tests.

No local executable validation, dependency installation, SDK/artifact download,
Git write or CI control was performed. Source reads and hashes are inventory,
not runtime evidence.

## Public interface

Both commands require the real GitHub-hosted runner guard. Build additionally
requires Linux. Prepared input/output paths are explicit absolute paths.

```text
python tool/ci/toolchain_android.py resolve \
  --output-dir FRESH_RUNNER_TEMP_DIRECTORY [--run-id NATIVE_RUN_ID]

python tool/ci/toolchain_android.py build \
  --selection-file SELECTION_JSON \
  --runtime-dir DOWNLOADED_SELECTED_NATIVE_ARTIFACTS \
  --core-dir PREPARED_CORE \
  --dart PREPARED_DART_EXECUTABLE \
  --rust-toolchain PREPARED_RUST_TOOLCHAIN \
  --ndk PREPARED_NDK \
  --gradle PREPARED_GRADLE_8_14_LAUNCHER \
  --android-tools ANDROID_TOOLS_JSON \
  --android-tools-sha256 EXPLICIT_TOOLS_JSON_SHA256 \
  --work-root FRESH_RUNNER_TEMP_DIRECTORY \
  --output-dir FRESH_RUNNER_TEMP_DIRECTORY
```

Callable build parameter order is `selection_file, runtime_dir, core_dir, dart,
rust_toolchain, ndk, gradle, android_tools_file, android_tools_sha256, work_root,
output_dir`, with keyword-only `root=ROOT`. No wrapper launcher or artifact-name
discovery fallback is added.

`resolve` writes `native-runtime-source.json` using the existing exact-input
selector for `android-arm64` and `android-x64`. The caller downloads the selected
artifact IDs. `build` replays the selector for the same native run and requires
the complete selection record to match, including the selected attempt and
artifacts. It does not implement a second downloader or relax the release
consumer's source policy.

## Immutable inputs and preserved bytes

The source binding captures the existing native input Git objects plus
`tool/ci`, `android/toolchain`, `toolchain` and `pubspec.yaml`. It requires a clean
committed checkout and retains the existing `driver.source_context` policy.
Ordinary producer and release-consumer source policies remain distinct.

Core is the user-authorized merge
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`. Both `CORE_REF` and
`APPROVED_CORE_SHA` must equal it. The producer verifies the exact Core checkout,
clean generator/codec inputs, Git blob bytes, package-config root and explicit
Dart executable. It invokes Core's actual
`tool/interop/canonicalize_capabilities.dart`, then the module's real Core
`--check` boundary. Core owns canonical capability bytes and their digest.

The contract remains amendment 5 at
`67b384e0be946af43796852ceb920f15ee0b5c42`. The versioned Rust capability source
must retain empty Android/OHOS profiles. `run`, `analyze`, query, artifacts and
availability are not enabled by this diagnostic build.

The driver builder owns Rust toolchain and NDK verification. Gradle must report
exactly 8.14. The workflow prepares the pinned SDK/toolchain inputs and supplies
the explicit `aapt2`/`zipalign` identities. The producer binds their JSON digest;
P4 verifies the actual prepared tool paths, bytes and build-tools directory.

Each native archive and `.sha256` sidecar must match the selected names and
hash. Extra downloaded files, duplicate archives and missing ABIs fail. The
existing safe extractor and actual runtime verifier consume each archive.
Original roots remain under `stage/native-runtime/android-arm64` and
`stage/native-runtime/android-x64`, together with the unchanged selector record.

The direct-data manifest projects each original MIR/license path, size and
digest. Equal data across both ABIs shares one content-addressed asset. Unequal
data remains ABI-specific. The asset version is an internal digest of this
inventory; it is not a replacement canonical capability encoding. Private data
rejects ELF content, unsafe paths, prefix collisions, duplicates and limit
overruns. Native shared libraries retain their original names and bytes.

## Build and static audit sequence

1. Revalidate source, Core, tools and both original runtime payloads.
2. Generate canonical capabilities through Core and check them through the real
   module API. Create the initial manifest with selected data and shared native
   libraries, plus the fixed effective limits.
3. Invoke the actual `scripts/toolchain_driver_build.py build` for both ABIs.
   Its only permitted stage additions are the two PIE outputs and its receipt.
   Verify the receipt, project its actual driver byte identities into the final
   manifest, freeze that digest, then verify the receipt again.
4. Call the real module preparation with the final manifest/capability digests,
   Core directory and Dart executable. Assemble the isolated module through
   the prepared Gradle launcher and all six explicit module properties.
5. Recheck the complete original stage, preserved runtime roots, tool identities,
   source objects and driver receipt. Require the module's closed verification
   report, exact version, native producer identity, digests, both ABIs and false
   execution flags.
6. Accept exactly one unfiltered unsigned release APK. Copy its bytes to the
   diagnostic package path and write the frozen expected audit document.
7. Invoke P4's actual verifier on the final generated module directory. Read its
   persisted report and compare it recursively with the returned result.
   Require exact input/source/tool/receipt identities, signing, version, closed
   report fields, manifest purity, 16 KiB ZIP alignment and all five false
   runtime/device/Next-UID/PackageManager-type/availability flags.
8. Recheck APK, expected and tools bytes. Recheck the original stage and
   committed source before recording candidate success.

The verifier's stage is exactly
`ROOT/android/toolchain/build/generated/verified-toolchain`. It is distinct from
`WORK/stage`, which retains original extracted native payloads, final manifest,
capabilities, selector and driver receipt. Passing the raw stage to P4 would
violate its generated-directory confinement.

The exact P4 call is:

```text
verify_apk(apk, generated, expected_file, expected_sha256,
           android_tools_file, android_tools_sha256, audit_output, root=ROOT)
```

The producer requires the persisted
`reports/static-audit/toolchain-apk-static-verification.json`; a returned success
dict alone is rejected. P4's `apk` identity has only `size` and `sha256`. Its
`source` and `sourceObjects` are flat fields. The producer preserves its own
nested `source = {source, objects, runtimeObjects}` binding. It does not rewrite
either owner's schema to make mismatching reports appear equal.

## Outputs and failure state

The diagnostic APK path is:

```text
packages/qfli-toolchain-rust-VERSION-android-arm64-x64-unsigned.apk
```

The saved producer report is `reports/android-candidate.json`. A successful
static build has status
`diagnostic_unsigned_candidate_static_verified_not_runtime_accepted`,
`apkAudited=true`, and path/size/SHA-256 records for `apk`, `staticAudit` and
`staticAuditExpected`. It also binds final manifest/capability/module/driver/
native-selection identities, native producer run/attempt, tools and Core.

`runtimeExecuted`, `deviceExecuted` and `available` remain false. Signing remains
`unsigned_diagnostic_not_release`. The native producer run/attempt is distinct
from the installer candidate's source/run binding.

Once report initialization is reached, any failed command, missing report or
drift writes status `failed`, keeps `apkAudited=false`, records a bounded
redacted error and propagates the failure. No success APK/static-audit handoff
fields are set. Earlier preflight failures stop before report initialization;
the caller's command log remains their diagnostic evidence. A copied APK left
in a failed job is not an accepted output. The workflow performs its separate
success/report checks before staging an upload.

## Authored hosted regressions

The focused command, on a GitHub-hosted runner only, is:

```text
python -m unittest discover -s tool/ci -p test_toolchain_android.py -v
```

The existing `tool/ci/test_*.py` discovery includes this file once committed.
External commands, native extraction/build and the external P4 operation are
mocked in these tests. The producer's projection, actual module helper APIs,
file inventories, JSON parsing, digest comparisons, orchestration and
`verify_static_audit` implementation run against real fixture files. Fixture
APK/native bytes are deliberately nonexecutable and do not prove package or
runtime validity.

Coverage includes original layout preservation, deterministic assets identity,
unsafe/duplicate/prefix/ELF/oversize rejection, exact sidecar/inventory selection,
actual both-ABI driver manifest projection and frozen-input mutation. The
orchestration fixture checks Core/driver/module/Gradle order and the exact
generated-directory audit handoff. It checks that audit failure and post-audit
raw-stage/source drift leave the saved candidate failed and unaudited.

Static-audit regressions require persisted report bytes, recursive result/report
equality, strict types, source/run/object identities, contract/Core/package/
version identities, independently supplied tools digest, input receipt digests,
unsigned status, manifest purity, 16 KiB alignment and false execution flags.
They mutate both returned and saved report values together to ensure that
self-consistent forged identities still fail the producer's input binding.
They also mutate actual APK/expected/tools files during the call, modify receipt
bytes before the call, and cover missing reports and propagated verifier errors.
The CLI requires both Android tool arguments.

## Remaining acceptance

Coordinator capture and independent source review precede hosted helper tests
and the actual diagnostic job. The job must execute Core generation/check,
both driver builds, isolated Gradle assembly and P4's actual APK audit at one
recorded source/run/attempt. A mocked test pass cannot replace those results.

This flow binds consistency to committed source, selected native inputs and a
same-process expected digest. It does not authenticate an independent release
promotion receipt or establish source-to-binary provenance by rehash alone.
The reviewed Next UID harness/uploader/verifier pins, real API29 and x86_64
16 KiB execution, PackageManager String proof, signer gates and promotion
receipt remain separate requirements. No release route or nonempty capability
profile is introduced here.

## Source capture inventory

Read-only inventory observed worktree HEAD
`0ac0c9ef03bef1ce6a5591768c8cee0c2077c244`. The three assigned files are
untracked authored source at this handoff. The coordinator owns their commit.

| Source | Bytes | SHA-256 |
| --- | ---: | --- |
| `tool/ci/toolchain_android.py` | 37146 | `4b8874044b5415777a260e7c4032e19268b05eb4efa4af29384ed808566cffed` |
| `tool/ci/test_toolchain_android.py` | 38797 | `c63ca5038fc8b8395ae2c730f0257a118c104c36add411dd02d73e5ffc53ac0c` |

The frozen workflow SHA-256 remains
`0b73ed2b7986fc103e68e6c4515038b1edf5c6481405ce1f9878142fec844498`.
Its separately owned report remains
`6f1b3465d96e5abb2854b16351ac5b9904bb07b8770a8438941db5f5c1c7c422`.
These values establish source readback only. All executable validation remains
UNRUN. The final report hash is supplied in the coordinator handoff rather
than embedded recursively in this file.
