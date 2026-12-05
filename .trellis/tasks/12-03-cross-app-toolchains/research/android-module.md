# Android toolchain module: source-only implementation handoff

Status: **ready for coordinator commit and independent source review**.
P4 resumed the saved module/helper files in
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203` on
2026-12-03. The module is an input consumer, not a native builder or availability
receipt. No build, test, syntax check, linter, formatter, dependency restore,
installation, artifact download, Git write or CI control ran in this session.
Hosted validation remains **UNRUN**. No run ID or passing result is asserted.

## 1. Change boundary and exact inputs

The gap was an absent independently evaluated Android extension module. The
implementation lives only in `android/toolchain/`; this report is the only
additional task path P4 owns. The existing Flutter editor, product IDs, native
source, workflows, release routes, primary rollout checkout and `icon/` are
outside this worker's edits. The coordinator retains all Git/publication work.

Saved source was preserved and continued, not replaced: `settings.gradle.kts`,
`build.gradle.kts`, `gradle.properties`, `src/main/AndroidManifest.xml` and
`prepare_inputs.py`. The saved module-local `.gitignore` was also retained.
`test_prepare_inputs.py` is the new hosted-only regression source.

Read immutable objects, not the moving Next/Core worktrees:

| Input | Exact revision / role |
| --- | --- |
| Rust assignment worktree | User supplied HEAD prefix `4820cc9`; no source SHA change is claimed by P4. |
| Next contract | `2ceb001003b4185b01544242116bb7fb0d07e1e4`, design blob `8117175f49c174d190b340e29d4851a4bc8dba34`; sections 2, 3, 4, 13 govern this module. |
| Core source preparation | `009fbc3c23860780f9383a4c994fa95b3334b6b8`; public barrel/shared OHOS receiver source, not a consumer-pin advance. |
| Core generator | `03fc46d09481cb5003e9447cc251a56507ab5046`, `tool/interop/canonicalize_capabilities.dart`; production codec and exact `--input/--output/--digest-output [--check]` interface read from the Git blob. |
| Core guide | `e1a872f182f90ac700ba2b7f6f7f47198771fac6`, `docs/interop-toolchains.md`; source API guide, not whole-Core acceptance. |
| Current dependency pin | `8e031313ffc8d531c5a6b4d131f721f35da04c86` remains unchanged. No green receipt or Core wave was supplied. |
| Native owner proposal | `research/native-driver-plan.md` section 8, supplied by P5 in this worktree; planned single receipt/verifier, not implemented native source. |

Coordinator update: official amendment 4 is now adopted at
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, design blob
`9ea3fe76c25afe3e007d338c06b15d4dd84892fc`; see `amendment4-adoption.md`.
The module receipt constant uses that freeze. The table above records the
exact prior contract used for the initial module source review. The earlier
proposal `d948a8817e60e88333490fd681c6a4eac94cbb69` is not an authority.
Next's actual gate/uploader/verifier implementation pins are undelivered.

## 2. Module shape and Gradle boundary

- `settings.gradle.kts:1` is an independent build. It has no `includeBuild`,
  Flutter plugin loader, parent settings evaluation or `:app` inclusion.
- The hosted guard is inside `pluginManagement`, before plugin repositories
  are resolved. It requires `GITHUB_ACTIONS=true`,
  `RUNNER_ENVIRONMENT=github-hosted` and `RUNNER_TEMP`.
- AGP is `8.11.1`. The module requires the existing parent's Gradle `8.14`
  wrapper distribution rather than downloading/adding another wrapper locally.
- `build.gradle.kts` fixes namespace/application ID
  `com.azurekiln.qfli.rust.toolchain`, compile/target API 36, minimum API 29,
  NDK `27.0.12077973`, both `arm64-v8a` and `x86_64`, with ABI/density splits
  disabled. Release is unsigned, not debuggable/profileable and not minified.
- Version name is strict semantic `pubspec.yaml` version without `+build`.
  Version code is the separate canonical positive decimal build number within
  `1..2100000000`. Prerelease empty components/numeric leading zeroes fail.
- `packaging.jniLibs.useLegacyPackaging=true` and `keepDebugSymbols=**/*.so`
  retain the selected original native bytes. Native stripping is not an input
  repair step. The final APK still requires independent member-hash inspection.
- The source manifest has `hasCode=false`, `extractNativeLibs=true`, backup
  disabled and permission-removal directives. It declares no activity, service,
  receiver, provider, launcher, Flutter component, permission grant or Dex code.
- A generated verified manifest references exactly seven actual `<string>`
  resources with `android:value="@string/..."`. The helper writes those values
  to `res/values/qfli_toolchain_metadata.xml` with `translatable=false` and
  `formatted=false`. It rejects template component/attribute drift and preserves
  exact text, including `actions=[]` and `commands={}`. It uses no
  `android:resource` metadata field and invents no capability serializer.
- Verification runs before AGP build/merge/process/strip/package/lint tasks.
  Up-to-date and build-cache reuse cannot substitute for current input checks.
  Only this helper's completed generated directory supplies manifest/assets/
  jniLibs/res source roots. The Java source root stays empty.

## 3. Required prepared inputs

The input directory must be an absolute, nonlinked runner-owned directory below
`RUNNER_TEMP`. The output is fixed to
`android/toolchain/build/generated/verified-toolchain`. The helper rejects
input/output overlap, symlink/junction ancestors and nonregular inputs. A
bounded complete inventory rejects walk errors, extra files and special files.

```text
stage/
  assets/qfli-toolchain/manifest.json
  assets/qfli-toolchain/capabilities.json
  assets/qfli-toolchain/data/**
  capabilities.sha256
  jniLibs/arm64-v8a/libqfli_toolchain.so
  jniLibs/arm64-v8a/<exact selected runtime libraries>
  jniLibs/x86_64/libqfli_toolchain.so
  jniLibs/x86_64/<exact selected runtime libraries>
  native-runtime-source.json
  native-driver-build.json
  native-runtime/android-arm64/<complete original verified producer payload>
  native-runtime/android-x64/<complete original verified producer payload>
```

The two manifests/capabilities must already exist. Their expected lowercase
SHA-256 digests are explicit inputs, not discovered from a latest artifact or
replaced by self-reported names. The digest sidecar is exactly 64 lowercase
ASCII bytes, without LF, as the delivered Core generator specifies.

Required Gradle properties, all without fallback:

| Property | Value |
| --- | --- |
| `qfliToolchainInputDir` | Absolute staged root above. |
| `qfliToolchainPython` | Absolute prepared runner Python executable. |
| `qfliToolchainCoreDir` | Absolute prepared approved Core checkout. |
| `qfliToolchainDart` | Absolute prepared Dart executable. |
| `qfliToolchainManifestSha256` | Exact generated installed-manifest digest. |
| `qfliToolchainCapabilitiesSha256` | Exact Core canonical capability digest. |

The Python helper exposes the corresponding explicit `--input-dir`,
`--output-dir`, `--manifest-sha256`, `--capabilities-sha256`, `--core-dir` and
`--dart` arguments. No helper downloads inputs, selects a native run, installs
an SDK, restores Dart dependencies or creates a capability input.

## 4. Verification and byte flow

`prepare_inputs.py` checks in this order before creating new output:

1. Hosted execution and confined complete staged inventory.
2. Explicit manifest/capability byte hashes; strict bounded UTF-8 JSON with
   decoded-duplicate rejection, no floats/exponents/constants, no BOM/NUL/lone
   surrogates. Schema/limits/package/version/dual-profile projections are closed.
3. The sole versioned `toolchain/capabilities.json` must agree with the staged
   capability document. Both profiles must remain empty/unavailable. Supplying
   nonempty JSON cannot authorize an action or command.
4. `APPROVED_CORE_SHA == CORE_REF` must be a full immutable SHA; actual Core HEAD
   must match and generator/library/vendor/pubspec inputs must be clean. The
   prepared package config must resolve `qfli_studio_core` to that checkout.
   Invoke the actual delivered Core CLI with `--check`, explicit package config,
   source/canonical/digest paths and no GitHub read tokens. It never regenerates
   drifted canonical bytes. The current old Core pin lacks this prerequisite.
5. Reuse `app_build.validate_runtime_selection_source` and
   `app_build.verify_runtime_payload` for **both** original producer payloads.
   Exact native/scripts/native-workflow Git objects must match current source.
   Keep native producer source/run/attempt separate from the installer tuple.
6. Require P5's real `scripts/toolchain_driver_build.py` and call only
   `verify_driver_build(stage, selection, root=ROOT)`. Missing implementation,
   missing callable, invalid receipt or owner verification failure is fatal.
   P4 implements no receipt parser/schema substitute and no native verifier stub.
7. Bind the returned validated receipt's contract SHA, all TEN compiled limits,
   and both ABI driver path/size/hash rows to the installed manifest. The single
   receipt is bounded to 1 MiB. Its source/runtime/toolchain/header/symbol checks
   remain the native verifier's responsibility, per P5 section 8.
8. Inspect actual ELF bytes: machine, ET_DYN plus executable entry, Android
   interpreter and DF_1_PIE for drivers; shared dependencies must not be PIE.
   Reject malformed/beyond-file/dynamic-string tables, text relocations,
   non-16-KiB PT_LOAD alignment, nonrelocatable dependency names, wrong SONAME
   and non-ORIGIN search paths. Reuse the existing ELF dependency reader and
   Android public-system library classification.
9. Both native inventories must equal the original verified selected runtime
   libraries plus the separate actual PIE driver. Hash/size changes and extra
   files fail. No renamed Miri adapter or invented command can satisfy a driver.
10. Data uses direct regular assets only in this first Rust module. Archives
    and layout links are refused, not silently expanded. Validate per-ABI/common
    paths, hashes, selected-layout quotas/collisions and exact original MIR/
    license layout. Reject ELF magic in data. Mutually exclusive ABI rows may
    share a destination; common rows cannot collide with either ABI layout.
11. Recheck manifest/capability/receipt identities. Copy exact bytes to a fresh
    module-owned generated directory and rehash each destination. Publish only
    after every copy completes. Preserve a previous complete generated tree in
    a sibling runner build directory instead of merging stale files.

`verification.json` is an internal preparation report, NOT a Next provenance,
execution-gate, promotion or signing receipt. Its status is
`package_inputs_verified_not_device_accepted`, with explicit
`runtimeExecuted=false` and `deviceExecuted=false`; it binds Core/contract,
manifest/capability/selector/driver-receipt digests, native producer tuple,
version/code and both ABIs. It is outside Android asset/native source roots.

## 5. Authored regression sources and source-only review

`android/toolchain/test_prepare_inputs.py` contains guarded hosted-only tests:

- JSON decoded duplicates, invalid Unicode/BOM/NUL/numbers and byte bounds.
- Canonical UTF-8 paths, native basenames, link/special-file refusal and unreadable
  inventory failure. Internal inventory prefixes do not shrink 240-byte asset
  path limits.
- Strict version/code separation, invalid prereleases and duplicate version rows.
- Empty profiles only, package/version/driver/limit mismatch rejection and the
  pure seven-string metadata/resource projection. Numeric/boolean/float-like
  assetsVersion cases (`1`, `0`, `true`, `false`, `1.23`, `0x10`, `1e3`) retain
  their exact text through actual `<string>` resources and `android:value`
  references; `android:resource` is forbidden.
- Structural ELF PIE/shared distinction, wrong machine/interpreter/entry,
  alignment, relocations, dependencies, RPATH, SONAME and truncated segments.
- Dual-ABI/native-runtime equality, unresolved system dependencies, asset limits,
  prefixes, ABI/common collisions, ELF-as-data and undeclared inputs.
- Existing runtime verifier reuse, exact Core CLI/check arguments and token
  stripping, missing generator/digest-sidecar drift refusal.
- Missing native verifier refusal; the one owner-callable handoff and rejection
  propagation; compiled-limits/both-driver projection.
- Failure before output mutation, exact byte-copy/publication behavior, prior
  generated tree preservation, honest report flags, local guard refusal, and
  isolated pinned Gradle source settings.

The ELF/JSON fixtures are parser inputs, not real native drivers or generated
production capabilities. Mocked seams prove only their narrow orchestration
behavior when executed. They do not establish provenance authentication, a
working compiler, Core correctness, merged APK correctness or Next-UID execution.

Source review found and corrected these saved-source gaps:

- Gradle omitted required `--core-dir` and `--dart` arguments.
- The hosted guard followed settings plugin resolution; it now precedes it.
- `file(...)` converted relative property paths to absolute before their checks;
  explicit `File(...)` validation now rejects relative inputs.
- Native inputs had no driver-build receipt verification seam.
- Python boolean/integer equality could hide a changed embedded capability
  schema; each source/embedded document now receives explicit type checks.
- `os.walk` could omit an unreadable subtree; inventory errors now fail closed.
- Whole-stage inventory prefixes previously shortened the contract's 240-byte
  path budget; only contract paths use that limit, internal inventories use a
  separate bounded path ceiling.
- Final capability/manifest copy identities are anchored to the explicit
  expected digests, not a late untrusted rehash.

### Authorized metadata-typing repair after independent review

Independent Gradle review found that literal metadata values such as
assetsVersion `1`, `true` and `1.23` compile as integer/boolean/float values,
violating the required string metadata contract. P4 notified P2 and the
coordinator before opening/editing the repair files so the Python reviewer could
separate the pre-repair and final snapshots. The native reviewer reported no
other blocker in its scope.

The authorized repair changes only `android/toolchain/prepare_inputs.py`,
`build.gradle.kts`, `test_prepare_inputs.py`, and this report. The helper now
produces seven typed string resources and manifest `android:value` references.
Gradle's generated `res` root replaces its empty resource root. The source
manifest template, installed JSON assets, digest sidecar, driver receipt schema
and workflow delta stay unchanged. All generated resources publish together
with the verified manifest/native/data output after checks complete.

Android's documented `<meta-data>` semantics distinguish resource-backed
`android:value` (the resolved value) from `android:resource` (the resource ID):
<https://developer.android.com/guide/topics/manifest/meta-data-element>.
The `<string>` resource declaration supplies the string type:
<https://developer.android.com/guide/topics/resources/string-resource>.
These references identify the platform contract; no SDK/compiler or documentation
fetch ran locally. Hosted source tests assert exact text/reference mappings and
resource publication. Compiled APK validation remains pending: build/install a
hosted fixture for numeric/boolean/float-like assetsVersion and assert all seven
PackageManager metadata entries are actual String values with unchanged text.
No compiled APK or execution pass is claimed by source/resource inspection.

This is a source-only review. No executable verification result is reported.

## 6. Coordinator handoff and remaining gates

The following are **hosted-runner procedures only**, not locally executed
commands. The suite is outside `tool/ci/`, so the existing `helper-tests` OS
matrix in `.github/workflows/cloud-checks.yml` now has the named step
`Android toolchain input regressions`. That mandatory step runs on
`ubuntu-24.04`, `windows-2022` and `macos-15-intel`, refuses a missing suite
file before unittest discovery, and writes
`$RUNNER_TEMP/qfli-check-results/android-toolchain-tests.log`. The existing
always-run upload retains this log. The exact hosted command is:

```text
python -m unittest discover -s android/toolchain -p test_prepare_inputs.py
```

The existing source-policy AST step also includes `android/toolchain`, so the
same committed Python sources receive the workflow's existing hosted syntax
coverage. This workflow change is discovery only. It adds no native build,
Gradle invocation, dependency restore, runtime selection or release route.

Before a hosted Gradle candidate, deliver/accept P5's real driver build/verifier,
source/header/lock/ABI receipt and exact compatible fresh native producer inputs.
Deliver an authorized green Core pin containing the actual generator. Stage its
real generated source/manifest/native inputs and prepare dependencies on the
runner, then invoke the existing Android wrapper with `-p android/toolchain`,
`--no-daemon`, `assembleRelease` and all six required properties. No successful
APK is expected while these prerequisites are absent.

Coordinator/independent review must still establish Gradle Kotlin/AGP API
compilation, the merged pure manifest, unsigned APK identity/version, both ABI
member inventories/hash retention, actual ELF kinds and final
`zipalign -c -P 16 4` checks. Keep release packaging in `app-installers.yml`,
final artifact `qfli-toolchain-rust-android`, narrow APK name
`packages/qfli-toolchain-rust-*-android-arm64-x64.apk`, same-run/attempt candidate
-> pinned Next gate -> original-byte promotion, authenticated receipts and
central signing as subsequent integration. This worker changed none of them.

Availability additionally requires the actual Next-UID two-APK API29 and x86_64
16 KiB execution matrix, signer-set negatives, every declared action and
supervisor cleanup. Android ARM64 packaging is not ARM64 execution. P5's
additive analysis/snapshot-run ABI-root proposal needs coordinator/Next approval
before native edits. OHOS remains with P2 and the shared receiver owner. A native
build, this module, an empty capability profile or source report closes none of
those gates.

Ready notification goes to coordinator `w6C:p1`. P4 made no commits and no
publication/CI requests. New files remain for coordinator review/staging. Model
selection was not changed: `PI_MODEL=gpt-6.1-sol`; Herdr pane displayed
`newapi/gpt-6.1-sol`, reasoning `max`.

## 7. Coordinator source-review closeout, December 4

P2 delivered and froze the real `toolchain/capabilities.json` plus
`ProjectionTests.test_repository_delivers_closed_unavailable_capability_source`.
An independent Trellis reviewer confirmed that this closes the missing-source
finding: the test reads the repository path, checks the exact closed schema and
types, and derives installed version metadata from the actual pubspec. The
review also confirmed mandatory three-OS discovery and the unchanged Core pin.

Reviewed SHA-256 identities before staging:

- Capability source: `bfaff1f1c39d995b0d00d96bda651a3f6aba237a55bc12250ee313f49b02d94e`.
- Module tests: `dc7242b79b2c78e7eeefc56282f74585b4eb4083f6ee5d61f69c11411a71a6f5`.
- Cloud workflow: `3c0b54679e384ccd90b8cc49dccda1dbc50b610b61b259bc783ba8f134d71e39`.

The typed-resource source repair remains accepted. All executable validation
is pending the new PR's hosted jobs. This source-only module commit excludes
the partially authored native ABI, standalone driver and receipt builder.
Next has authorized the additive native implementation through the separate
source-level ACK in `native-root-review.md`; the earlier waiting statement
above is historical. Core S3 remains source-only: the coordinator's latest
receipt reports one ArkTS fixture failure at Core `56e52549dcbdf8a66c1e9b9271f8e1d8a8ac898d`.
There is no authorized CORE_REF wave or Next runtime-gate pin yet.
