# GitHub application CI contracts

All commands below run only on GitHub-hosted Actions runners. Read
[Cloud-only workspace](../guides/cloud-only-workspace.md) first. This contract
records reviewed source, not executed application validation. Earlier handoff
paragraphs marked pending or UNRUN preserve their source-review snapshot.
Use the migration task's dated cloud evidence for actual run outcomes; this
specification does not establish a passing helper or application result.

## 1. Scope / Trigger

Apply to `.github/workflows/app-installers.yml`, `app-quality.yml` and
`tool/ci/{ci_support,app_build,package_installer,app_quality}.py`. Changes to core
checkout, SDK inputs, runtime restoration, packaging or report publication require
these contracts and their failure regressions to remain aligned.

All build/check workflows run on ordinary `pull_request` targeting main.
Code/workflow changes publish on a branch and merge only after every PR
workflow succeeds. Final main workflows must also succeed. Product rollout
uses the user's branch/PR authorization; historical migration push-gate
paragraphs describe that earlier handover rather than this publication path.

Installer targets are Android `arm64-x64`, iOS `arm64`, OHOS `arm64`, Linux
`x64`, Windows `x64`, and macOS `arm64`/`x64`. Android produces two APKs, not
three-ABI coverage. Android armv7 remains pending across compiler/backend, ELF32,
host selection, NDK triple, ABI maps, Gradle and Dart loading. Desktop packages
require system `cargo` and `rustc`; they do not embed the mobile runtime.

Quality runs on Linux/x64. Its format, analysis and full root `test/` results
are not target-device, native-runtime or installer evidence. The migration
parent uses the 2026-11-27 14:35 coordinator ruling: required hosted quality
checks and tracked clone parity must pass; missing product acceptance is listed
in planning-only `11-27-rust-compatibility-followups` and migration `done.json`.
Do not close installer/native product tasks merely because migration completes.

## 2. Signatures (commands)

```text
python tool/ci/app_build.py <stage> [--platform <platform>] [--arch <arch>] [--output-dir <target-dir>]
# stage: init, preflight, verify-core, setup-ohos, resolve-runtime,
#        install-runtime, setup-flutter, build, finalize
python tool/ci/app_build.py install-runtime --source <RUNNER_TEMP/native-runtime> --run-id <positive-id>
python tool/ci/app_build.py finalize --job-status <success|failure|cancelled>
python tool/ci/package_installer.py --platform <platform> --arch <arch>
python tool/ci/app_quality.py <resolve-assets|install-assets|prepare|format|analyze|test|finalize> [--output-dir <quality-dir>] [--bootstrap-dir <bootstrap-dir>] [--job-status <status>]
python tool/ci/app_quality.py install-assets --source <RUNNER_TEMP/quality-assets> --run-id <positive-id>
```

`QFLI_PLATFORM`/`QFLI_ARCH` supply target defaults. Installer bootstrap stages
run in order: `init`, `preflight`, `verify-core`, mobile runtime selection and
installation, platform setup, `setup-flutter`, `build`, `package`, `finalize`.
OHOS additionally requires `setup-ohos`. Finalization requires every applicable
stage, including the package stage, rather than trusting job status alone.

Quality bootstrap uses `app_build.py` stages `init`, `preflight`, `verify-core`,
`setup-flutter` with output `build/app-artifacts/app-quality-linux-x64`.
Then use `app_quality.py resolve-assets`, download the selected archives into
runner temporary storage, and run `install-assets`, `prepare`, each check and
its own `finalize`. Never use the installer finalizer as a quality-workflow API.

## 3. Contracts (environment, schemas and bytes)

### Hosted execution and immutable migration inputs

- Require `GITHUB_ACTIONS=true`, `RUNNER_ENVIRONMENT=github-hosted` and
  `RUNNER_TEMP`. Do not invoke helpers locally to exercise this guard.
- Bind reports to `GITHUB_REPOSITORY`, `GITHUB_SHA`, `GITHUB_RUN_ID` and
  `GITHUB_RUN_ATTEMPT`. Checkout HEAD must equal the workflow SHA.
- The user authorized the Rust Core wave on 2026-12-04. Pin workflow `CORE_REF`
  to accepted merge `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`, as recorded in
  `12-03-cross-app-toolchains/research/core-ref-wave-20261204.md`.
  The previous 2026-11-28 wave used `8e031313ffc8d531c5a6b4d131f721f35da04c86`.
  Update only through an authorized wave; do not follow arbitrary `main`
  changes. Before `init`,
  derive `APPROVED_CORE_SHA` and default `CORE_SHA` from that pin. An installer
  dispatch `core_sha` must match exactly: 40 lowercase hexadecimal characters.
  Reject superseded `ee83f1c` and `573d1b6` prefixes. The brain's later instruction
  required a pin-only commit, published as
  `68723d029dfd9dae8ea91c97b8a26848f116e8cd`. Gate, clean target parity and the
  exact-SHA acknowledgement passed before deferred quality repairs were restored.
  Restoration made the source dirty at that recorded point. Publish those repairs separately through a new gate,
  then renew parity and acknowledgement. Cloud checks `46072255988` passed;
  quality `46072256145` passed helpers, preparation and analysis but failed
  formatting and root tests. Installers `46072256031` passed six of seven
  platform jobs; iOS failed on `hashlib.file_digest`. Record actual evidence
  and failure triage in `done.json`; neither application quality nor product
  acceptance follows from the pin publication.
  All current Rust jobs use the OHOS SDK and retain the native Huawei view.
  Core's `prepare_flutter_core.py --flavor official` is required for official
  Flutter jobs; none is present in this workflow set, so no shim is applied.
  Core preparation does not select native ABIs. Retain strict arm64 HAP
  inspection; add a consumer packaging filter only for evidenced ABI drift.
- Set `CORE_SDK_CONTRACT` to the exact reviewed recipe:
  `flutter-oh-3.41.10-ohos-1.0.1@adaf911c35c9136a7d18fc424d714c9ec7724e60`.
  Keep SDK identity verification. Setting the contract selects the recipe;
  it does not establish final Rust native-hooks or production compatibility.
- The coordinator's 2026-11-27 14:35 ruling authorizes these migration inputs
  without the former repository approval-variable prerequisite. The existing
  `APPROVED_CORE_SHA` interface represents the migration pin. Its legacy
  approval field does not establish product acceptance. SDK/native-hooks,
  signing/device, armv7 and receiver hooks remain planning-only follow-ups.
- Check out sibling `qflistudio-core` from `azurekiln2333/qflistudio-core`.
  Keep Dart name `qfli_studio_core`. Pubspec, committed lockfile and resolved
  package configuration must agree on `../qflistudio-core` and its
  `vendor/re_editor` and `vendor/xterm` packages. Reject a linked checkout or
  app `pubspec_overrides.yaml`.

The core owner confirmed that dependency overrides are not inherited from a
dependency's pubspec. The consumer root `pubspec.yaml` must declare both vendor
overrides explicitly, alongside its existing core path dependency:

```yaml
dependencies:
  qfli_studio_core:
    path: ../qflistudio-core
dependency_overrides:
  re_editor:
    path: ../qflistudio-core/vendor/re_editor
  xterm:
    path: ../qflistudio-core/vendor/xterm
```

Preserve all other root dependencies. Committed lockfile descriptions and the
hosted resolved package configuration must bind `re_editor` and `xterm` to those
same sibling vendor paths. A hosted package from a registry is not an equivalent
input. Bootstrap verification and post-restore provenance must reject a missing
override, wrong path, missing vendor package or resolved-package path drift.
This is the required contract; the current P3/P4 implementation and hosted
regression evidence remain pending at this documentation handoff.

Flutter source is the pinned `openharmony-tpc/flutter_flutter` tag
`3.41.10-ohos-1.0.1` at the commit above. Verify tag, HEAD, Flutter/Dart version,
and immutable `engine.version`, `engine.ohos.version` and
`engine.ohos.har.version`. Retain generated tooling locks with hashes. Record an
in-fork tooling override against its immutable Git blob and SHA-256 if present.
Do not infer that Rust hooks work merely because no external override was
applied. Do not copy an old tooling pin or the app-owned upstream patch.
The baseline setup-script evidence is qflistudio-next
`tool/ci/setup_flutter.sh` at `69656b4ab14e706e85907ef4c4205d8cd35a1338`, blob
`05cb24cc4f0ecc3cbefbf9fe6f8a8e917ac14a05`; its scope is not Rust packaging.

### Release plugin regeneration and hosted diagnostics

Installer `release_command` uses `flutter build <target> --release --target
lib/main.dart` and allows Flutter's built-in package/tooling regeneration.
The pinned SDK's `packages.dart` generates unfiltered plugins during `pub get`.
Its `flutter_command.dart` regenerates release tooling only when pub is enabled.
Using `--no-pub` leaves Android's generated registrant referencing the
dev-only `integration_test` plugin while Gradle excludes its release dependency.
Do not add that test plugin to the production Gradle classpath as a workaround.
Quality analysis and root tests retain their explicit `--no-pub` contract.

Run and verify explicit preparation first. Capture the resolved lock SHA-256
and package-config SHA-256 before build. After the release command succeeds,
require identical lock bytes and revalidate all three canonical package roots.
Only then record compatibility and intermediates. `resolved-core.json` records
`lockfileSha256BeforeBuild`, `lockfileSha256`,
`packageConfigSha256BeforeBuild` and final `packageConfigSha256`.
Package-config metadata may change while all three roots remain valid.

On hosted Windows, set and read back user-scoped `core.longpaths=true` before
checkout or dependency cloning. Run that step from `github.workspace`, since
the job's normal repository working directory does not exist before checkout.
An ineffective setting must fail the step. This follows the one exhausted
infrastructure retry; no further unchanged rerun is required.

iOS retains `--no-codesign` and adds `--verbose`. Existing command capture
redacts its bounded 2 MiB log and publishes only a bounded console tail.
Generic Development Team advice after Xcode failure is not the underlying
diagnosis. The added verbosity does not establish a signing fix.

The following direct-interpreter source contract completed independent review.
Exact-revision hosted execution remains pending.

For iOS, `release_command(args, env)` passes the resolved absolute
`sys.executable` as `FLUTTER_XCODE_QFLI_RUNTIME_PYTHON`. It leaves the ordinary
`PATH` unchanged and does not rely on the standard Xcode `PATH` setting.
The pinned Flutter source forwards `FLUTTER_XCODE_*` environment values as
individual `xcodebuild` settings (`ios/xcodeproj.dart:347-365`,
`ios/mac.dart:524,744-748` at `adaf911c35c9136a7d18fc424d714c9ec7724e60`).
The custom setting reaches the Embed Rust Runtime phase as
`QFLI_RUNTIME_PYTHON`. The phase invokes that executable and
`$PROJECT_DIR/../scripts/embed_miri_frameworks.py` directly with quoted paths.
Do not add shell quotes to the environment value: the SDK passes it as one
argument in a list. Quote the variable when the shell phase invokes it.
Read the exported build-setting variable with ordinary shell expansion. Do
not require Xcode to rewrite shell command substitutions or fallback syntax.
The regression executes the decoded PBX phase with an injected environment;
it does not simulate or establish Xcode's internal build-setting processing.

An absent setting preserves the prior `python3` lookup for unconfigured Xcode
use. A configured interpreter must be an absolute executable file. Reject an
invalid configured path rather than falling back silently. Embedding still
receives the same `ios` argument and executes the unchanged hashing/signing
implementation. Neither the interpreter nor the source script is copied or
rewritten in the runtime producer input trees.

This targets the observed iOS embed failure on missing `hashlib.file_digest`.
The failed log records outer Python 3.13.15, but not the embed interpreter's
path or version. An older system interpreter is an inference, not a measured
version. Outer `actions/setup-python` did not establish the child identity.
The first `FLUTTER_XCODE_PATH` repair still produced the error at app `2afc72c`,
installer run `46152143967`, iOS job `141001008941`. Passing a PATH build
setting and unit-testing its string did not establish which interpreter the
phase executed. The direct custom setting requires actual hosted phase and
iOS execution evidence before a repair-success claim.
Do not change native/scripts producer inputs to bypass their exact Git-object
compatibility gate. Other platforms receive no new interpreter setting.
Missing hash APIs or embedding failures still fail the build; this environment
contract does not waive hashing, unsigned-package limits or real hosted iOS
acceptance. Helper source review alone cannot establish that acceptance.

### Runtime selection and producer-byte provenance

`GH_TOKEN` is needed only for runtime metadata selection. Optional
`RUNTIME_RUN_ID` or `--run-id` selects a positive run ID under the same checks.
Installer and quality share `select_runtime_source(repository, expected_inputs,
required, explicit, rejection_path, source=None)`. A main consumer accepts only
a successful same-repository and head-repository `native-runtime.yml` run on
`main`, with event `push` or `workflow_dispatch`. Historical main producers
remain eligible when exact input objects agree.

A PR consumer reads at most 1 MiB from a regular, non-symlink
`GITHUB_EVENT_PATH`. Require same-repository head and base, PR number, main
base and matching head/base refs. `GITHUB_REF` is `refs/pull/<number>/merge`.
The immutable Git commit API must prove that current `GITHUB_SHA` has ordered
parents `[event base SHA, event head SHA]`. The producer's ordinary
`pull_request` event and REST `run.head_sha` must match that event head.
Associated PR projections are consistency checks, not historical checkout
proof. Bind `selection.sourceCommit` to verified merge `GITHUB_SHA`, not REST
head SHA. Reject changed-head reuse and old payloads assigned to a new merge.

Compare exact Git object identities for `native`, `scripts` and
`.github/workflows/native-runtime.yml`. Inspect at most 100 candidate runs and
choose the highest numeric compatible run ID, including pending and failed
runs. Wait for the newest pending producer; fail on its terminal failure,
cancellation or timeout without falling back to an older success. Use a
120-minute polling deadline with sleeps of at most 30 seconds. API requests
and retries have separate bounds; this deadline is checked after each metadata
pass, not a hard wall-clock guarantee. Persist at most 200 redacted rejection
rows. A selected producer must be completed successfully. The installer job timeout
is 240 minutes, preserving its prior 120-minute execution budget after the
bounded producer wait.

Persist `sourceBinding` with consumer repository, commit, ref, event, run ID
and attempt. `validate_runtime_selection_source(selection, source=None)`
replays the current source/event and PR merge binding offline before install
and quality preparation/checks. These stages receive no read token and make
no metadata request. Preserve downloaded `ci-build.json` source/run/attempt
equality with the selected producer; keep tokens out of build/test processes.
Require exactly one unexpired, nonempty artifact per required target, at most
4 GiB each. Record run/attempt/source SHA, artifact IDs, digest and expiry.

Verify archive sidecar SHA-256 and filename before extraction. Confine downloads
to `RUNNER_TEMP`; reject traversal, duplicate members, links, devices, unexpected
roots, more than 50,000 members or more than 4 GiB expanded bytes. Runtime roots
are `assets`, `android`, `ohos`, `native` and `build-info`.

Use schema 2 for Android/iOS and schema 1 for OHOS. Bind manifest target,
Rust version/commit, guest target and compiler boundary to pinned app inputs.
Bind `ci-build.json` to the selected source commit, run and attempt. Verify raw
compiler/adapter record hashes and nested adapter `compilerBuild` identity.
Then bind actual library bytes, not only internally consistent JSON records:

- Adapter bytes must match `adapter.sha256` in the producer record.
- Compiler libraries must map from the adapter inventory into compiler
  `compilerArtifacts` runtime rows. Require producer path, size/hash coverage
  and matching driver/codegen inventory. Compare recorded absolute paths
  lexically across POSIX, drive and UNC namespaces; never open producer paths.
- For untransformed ELF payloads, final hashes equal producer hashes. For Apple
  transformations, bind `sourceSha256` to producer bytes and verify the final
  transformed `sha256` separately. App embedding may re-sign frameworks, but
  stripped-signature executable code must still match the verified input.
- Verify both Android `native/build/runtime/<target>` and
  `android/app/src/main/jniLibs/<ABI>` copies. Bind guest inventory, licenses,
  ABI headers and manifest aliases. Reject extra unverified payload files.

### Typed OHOS no-sign contract

In a clean disposable hosted checkout, temporarily edit both OHOS build files.
Clear `app.signingConfigs`, remove product `signingConfig` and
`compileSdkVersion`, and set `ohos/hvigor/hvigor-config.json5`
`properties.enableSignTask` to the Boolean `false` in an object. A string value,
CLI spelling or environment flag alone is not this typed Hvigor contract.
Build with `flutter build hap --release --target lib/main.dart
--no-codesign --target-platform ohos-arm64`. Restore both original files byte
for byte in `finally`, including on failure. Before leaving that same typed
no-sign context, invoke the pinned Flutter SDK's `flutter build app` with the
same release, target, codesign and target-platform arguments as the HAP build.
The pinned SDK forwards the complete Flutter build configuration to Hvigor's
`assembleApp`, including icon tree-shaking, target ABIs and Dart defines.
Do not substitute a direct Hvigor call with a partial property list: its Flutter
plugin can rebuild different assets and native snapshots. Validate the pinned
OHOS SDK wrapper, reject a project wrapper override and prepend the pinned
command-line-tools bin directory to the shared HAP/APP environment PATH.
Freeze a separate copy of the Flutter-produced HAP before `assembleApp` can
rewrite module outputs. Bind that copy to its original size/hash, source,
core, SDK and installed runtime inputs. Retain the assembled APP unchanged.
Never rename a HAP or arbitrary ZIP to APP.
Bind `reports/ohos-build-products.json` to the matching manifest record.
Use `schemaVersion=2` with `source`, `sourceCommit`, `coreCommit`,
`flutterCommit`, `ohosSdk`, `nativeRuntime`, `bundleIdentifier`, `sourceApp`,
`originalHap`, `embeddedHap` and `products`. `products` has exactly `hap` and
`app`; each row records relative path, filename, size and SHA-256.
The separate `manifest.ohosOriginalHap` records the frozen file plus
`buildIdentity`; it must equal the report's `originalHap`. `embeddedHap`
binds member filename/size/hash to `appSha256` and the original-payload proof.
Reject old schemas and mismatched report/manifest identities.
Validate its source, core, Flutter, OHOS SDK and installed runtime identities
before retaining intermediates, staging packages and finalizing publication.
Bind the complete installer source tuple (repository, commit, ref, event,
run ID and attempt) to the current workflow through the existing offline
source-context guard. A matching source SHA and native producer alone do not
authorize replay from another installer run or attempt.
Each recorded product must remain a regular file under its expected output
directory with the original size and SHA-256. Rehashing a substituted pair
does not replace this build-record comparison.

APP assembly can replace the nested HAP's root `pack.info` and recompress its
ZIP entries. The original module HAP is therefore an independent payload
reference, not the final paired HAP's container-byte expectation. See the
rollout's `research/ohos-app-repacking.md` for immutable upstream source and
the limits of that evidence; it does not prove the bundled SDK JAR's identity
or a supported Hvigor flag to disable replacement.

At the build boundary, inspect the APP's sole root-level HAP and compare it
with the frozen pre-assembly HAP. Require identical regular-member path sets
and streamed uncompressed sizes/SHA-256 values, excluding only root
`pack.info`. Permit root `pack.info` insertion/replacement only when its bytes
equal the APP's bounded root `pack.info`; retain all semantic app/version/module
checks. Reject every other added, removed or modified payload member, including
same-size substitutions. ZIP encoding, entry order and ordinary metadata may
differ, but unsafe paths, duplicate/case-colliding names, links, special files,
encryption and archive/metadata/expanded-byte bounds remain rejection gates
for every archive layer.

Stream the APP member once into an exclusive seekable temporary file with an
actual-byte cap and SHA-256. Inspect that file, then promote its exact bytes
to a distinct canonical output only after the checks pass. Never reconstruct
the ZIP, overwrite the frozen original, buffer the whole HAP in memory or
repeat random inner-ZIP reads over the outer compressed member stream.
Confine `original-unsigned.hap` and `canonical-unsigned.hap` to
`build/ohos-packaging-inputs/`. Retain the APP under its unsigned build-output
path. Reject linked path components and a preexisting evidence directory.
Record both original and canonical HAP identities, the unchanged APP identity
and the nested member name/size/hash. Packaging and finalization must revalidate
the original payload binding and exact canonical-HAP/APP-member byte equality.
Count original HAP, canonical HAP and APP together under the existing 4 GiB
retained-input limit. Retain the original evidence with those inputs. Extracting
a matching pair from an unvalidated APP, or refreshing both hashes after a
payload substitution, must never establish successful publication.

The no-override Flutter command takes the effective version name/build number
from `pubspec.yaml`. The pinned Flutter SDK writes `flutter.versionName` and
`flutter.versionCode` to `ohos/local.properties`; its Hvigor plugin applies
those fields to the in-memory app configuration during both package builds.
Keep the bundle ID bound to `ohos/AppScope/app.json5`, but validate package
versions against those effective Flutter inputs. The static AppScope version
is not the generated package version: with AppScope code `1000000` and
pubspec `1.0.0+1`, require generated code `1` and name `1.0.0`. Reject a wrong
bundle or effective version with observed/expected diagnostic values. Do not
derive the expected version from the package being verified. If command-line
version overrides are introduced, bind them to the build record and verifier
before accepting those outputs.

`ohos_app_identity(root)` uses the existing numeric `read_version` contract:
three numeric version components and an optional numeric build number.
An absent build number or `+0` produces code `1`; positive numbers retain
their numeric value. Reject source versions outside that supported grammar.

Validate the APP's bounded `pack.info` against the source bundle ID/effective version
and the HAP's entry module. Require one root-level nested HAP whose name maps
to the package metadata and whose bytes equal the separately published HAP.
Keep archive member, expanded-byte and metadata bounds. Finalization checks
the expected format for each package filename and reuses the package verifier
to recheck the source-bound pair and its recorded nested evidence.
Record unsigned state and never
include signing credentials. OHOS API26 SDK source is a checksummed third-party
repackaged mirror, not proof of official producer provenance.

### Installer and intermediate output schemas

Canonical installer output is
`build/app-artifacts/app-installer-<platform>-<arch>/`. `manifest.json` schema 1
contains application/target, source/core/Flutter/runtime identities, `status`,
`stage`, `completedStages`, signing, packages and coverage. Initialization sets
`status=incomplete`, `packages=[]`, `deviceReady=false`, `deviceTests=not_run`
and `applicationUiVerified=false`. A release build only establishes
`core.compatibility=this_platform_release_build_only`.

`reports/packages.json` schema 1 must match platform/arch and the exact
`ci_support.PACKAGE_NAMES` set. Each package records `file`, `format`, positive
`size`, `sha256`, nonempty `validation`, Boolean `installVerified`, signing and
`deviceReady=false`. Preserve OHOS source bundle ID `com.azurekiln.qfli.rust`,
not generic Android/Apple ID `com.azurekiln.qfli.rustcore`. Packaging verification
does not finalize the overall manifest. Only complete stage and package
verification may produce `status=success`; Android coverage still remains
`complete=false` with its armv7 blocker.

| Target | Output and verification boundary | Signing |
| --- | --- | --- |
| Android arm64/x64 | Two single-ABI APKs; Flutter/runtime bytes, ID, zipalign 16 KiB and debug certificate | Testing debug key, not store release |
| iOS arm64 | IPA Payload layout, device architecture, Flutter/framework bytes and code identity; no app profile/signature | Unsigned, not device-ready |
| OHOS arm64 | One unsigned HAP and APP; bundle ID, pack.info, nested HAP equality, entry module, ABI, Flutter bytes and schema-1 runtime hashes | Unsigned, signature not verified |
| Linux x64 | DEB metadata, hosted install, installed hashes, dependencies and uninstall | Not applicable |
| Windows x64 | Inno Setup EXE, x64 PE, silent hosted install, hashes and uninstall | Unsigned executable |
| macOS arm64/x64 | DMG with selected architecture and ad hoc app verification | Ad hoc, not notarized |

Hosted platform prerequisites must match the selected package inputs. Linux
installs `libsecret-1-dev` for the secure-storage plugin. Android split builds
use Flutter's `split-per-abi=true` Gradle property and omit both app-level NDK
`abiFilters` assignments in that mode. Keep the explicit arm64/x64 target list,
runtime inventory checks and final per-APK ABI checks. Non-split builds keep
the selected NDK filters. Apple architecture verification uses
`xcrun lipo <executable> -verify_arch <architecture>` so the executable is not
parsed as another architecture; a failed check must stop packaging.

Shared process diagnostics preserve redacted UTF-8 report bytes. For console
output, escape only characters that the selected stdout encoding cannot
represent. A Windows legacy console must not turn successful SDK setup into a
logging exception. Restore the GitHub stop-command boundary in `finally`,
and preserve the original nonzero subprocess result in failure reports.

Installer packages are bounded to 8 GiB total. Reports/licenses are bounded to
2,000 files and 128 MiB. Upload packages/reports as
`app-installer-<platform>-<arch>` for 14 days. Failure/cancellation must retain a
failure report, not publish packages as successful. Remove package outputs and
the stale package report on finalization failure. Recompute `SHA256SUMS` after
all final manifest writes. Publication/checksum errors must also fail closed.
B's frozen source now invalidates package outputs and stale checksums on that
failure boundary; source review is underway and hosted regressions remain
pending. This source change is not an executed application-helper pass.

Intermediates are separate `app-intermediates-<platform>-<arch>` artifacts under
`build/app-intermediates/<platform>-<arch>/`, retained one day. Archive the exact
Flutter inputs consumed by packaging: split APKs, unsigned HAP and APP, Runner.app,
Linux bundle, Windows Release bundle or macOS app. Retain actual bytes in
`flutter-packaging-inputs.tar.gz`, not only an inventory. `selection.json`
records per-file size/hash, directory/link entries, archive hash/size,
`uncompressedBytes`, limits and
`artifactKind=unverified_packaging_inputs_not_installers`. `provenance.json`
binds source/core/SDK/runtime; include resolved dependency evidence and checksums.
Limit selected/archive bytes to 4 GiB and members to 30,000. Preserve only safe
relative links within a selected bundle. Reject escapes, junctions, duplicates
and changes before archiving. Remove partial output on failure. Never upload
SDK, compiler, Gradle/Hvigor/CMake caches or the whole build root.

`.github/release-artifacts.json` schema 1 selects main's `app-installers.yml`.
Android `app-installer-android-arm64-x64` uses `packages/*.apk` and application
ID `com.azurekiln.qfli.rustcore`. OHOS `app-installer-ohos-arm64` uses
`packages/*.hap` and `packages/*.app`, bundle `com.azurekiln.qfli.rust`.
The uploader preserves the packages directory. Hosted source policy compares
the routing against actual app IDs, matrix, uploader and PACKAGE_NAMES.
Production signing remains in qflistudio-release.

### Quality-only reports

Output is `build/app-quality/linux-x64/`, artifact
`application-quality-linux-x64`, retained 14 days. Schema 1 has
`artifactKind=application_quality_not_an_installer`, `prepared`, source/core/SDK
identities, input hashes and `checks.{format,analyze,test}.status`. Status starts
`incomplete`; checks start `not_run`. Preparation verifies approved bootstrap,
clean tracked app/core source, resolved dependency paths, SDK executable/engine
and tooling-lock hashes. Dependency restoration must not change tracked inputs.
Remove read tokens from check subprocess environments.

Full root tests include real packaged OHOS manifest and asset assertions.
Before restoring Dart dependencies, select both `native-runtime-ohos-arm64`
and `native-runtime-ohos-x64` from one successful producer accepted by the
main or strict PR merge policy above. `resolve_quality_assets` delegates to
`app.select_runtime_source`; it must not maintain a second selector. Revalidate
selection and consumer source offline during install-assets, preparation and
prepared checks. Keep Linux/x64 bootstrap identity; asset inputs do not change
the quality execution platform. The application-quality job budget is 210
minutes, preserving quality execution time after the producer polling period.

`resolve-assets` emits `run_id` and `artifact_ids`. Supply `GH_TOKEN` only to
that step and the ephemeral `github.token` only to the artifact download
action. Grant `actions: read`; retain ordinary pull requests, read-only
permissions, no secrets and no persisted checkout credentials. Store downloads
below `RUNNER_TEMP` via `QFLI_QUALITY_ASSET_SOURCE`. Check each archive's
sidecar SHA-256, safe extraction and complete producer-to-payload binding with
the existing runtime verifier. Verify both architectures before copying only
`assets/miri` into the disposable checkout. Do not install or execute native
libraries, fabricate manifests, or filter the packaged-manifest tests.

Record `nativeAssetInputs` with source/run identities, producer compatibility,
both package identities and an exact size/hash inventory. Require both
architecture manifests, their distinct IDs and the ARM64 legacy alias. Reject
linked, unexpected, missing or altered files. Recheck the inventory before and
after dependency restoration and every quality check. Missing, expired or
incompatible inputs block preparation. The asset copy remains bounded by the
runtime member count and 4 GiB total; publish only the bounded provenance
reports, never the assets or downloaded archives. Scope is
`packaged_asset_bytes_only`, with native/device execution flags false.

Commands are non-mutating Dart format over `lib test integration_test`,
`flutter analyze --no-pub`, and exactly `flutter test --no-pub --machine test`.
The dedicated `run_machine` captures full machine-protocol stdout privately in
`RUNNER_TEMP`, with stderr in a separate file. Do not use `--file-reporter`,
`--reporter=expanded`, a filtered test selection or the shared bounded/redacted
merged-output helper to capture the protocol. Parse the complete private stdout;
limit accepted protocol to 128 MiB and 1,000,000 events. Publish only bounded,
redacted stdout/stderr tails, never the raw protocol or raw stderr.

After a strict formatter failure, reverify prepared input identities before
collecting best-effort diagnostic previews. Preview only the literal analyzer,
workspace and terminal test paths listed in `FORMAT_DIAGNOSTIC_PATHS`; reject
links, path escapes, unreadable/binary inputs and oversized snapshots. Use the
verified Dart executable with `format --output=show --show=none --summary=none`
and the selected relative filename. Preview commands must not write source.
Redact complete input/output text before deriving a unified diff. Bound each
input and captured output to 256 KiB and the published report to 48 KiB.
Capture preview stdout in a private regular file; discard stderr. Poll output
size and a 120-second deadline per invocation, with at most five seconds for
direct-process cleanup. Up to three previews run sequentially; this is not an
aggregate 120-second budget. Size polling is not a disk quota. Do not wait on
an inherited pipe handle; reject incomplete or changing-size snapshots.
Nonzero exit, timeout, incomplete capture or read failure must omit the preview.
Report, console and annotation errors must preserve the original check failure.
Never accept a diagnostic preview as the required successful formatter check.

Flutter interleaves singleton arrays with package:test object events. Accept
only `[{"event":"test.startedProcess","params":{"vmServiceUri":null}}]`,
where `vmServiceUri` may also be a string, with no additional keys or array
members. Count these as `flutterStartedProcesses` metadata without publishing
the URI. Reject unsupported or malformed array envelopes. Notifications do
not supply suite, test completion or successful process evidence, and remain
subject to the same protocol size and event bounds.

Validate every tracked root test suite, positive passed count, no
failed/unfinished cases and exactly one successful protocol completion. Preserve
skips as `passed_with_skips`, never device/native passes. Publish sanitized
`reports/root-tests.json` with counts, missing suites, skipped names, errors and
raw-report hash/size; do not publish raw events.

After writing `reports/root-tests.json`, publish a bounded derived summary to
the job log so failures outside the raw log tail remain diagnosable. Include
counts, suite coverage, unfinished IDs and at most 30 redacted errors. Limit
public summary text to 64 KiB; omit raw protocol, raw hash, test-name fields
and VM service fields. Public success must derive from the strict summary.
Printing failure must not change the recorded test result or finalization gate.

Flutter widget failures can place the actual assertion in framework `print`
events while the `error` event only refers to those logs. Retain diagnostic
blocks per test ID starting at the explicit Flutter test-framework exception
header, ending at the closing separator, error, test completion or stream end.
Handle both multiline and split events. Publish blocks only for failed IDs;
ordinary stdout and successful-test blocks are omitted. Bound retained text
to 16 KiB combined across active raw blocks and stored sanitized blocks, and
each published record to 4,000 bytes. Reserve other active blocks when a
completed block expands during redaction. Omit a whole block
when capture overflows, redact the complete retained block before truncation,
and sanitize it again when selecting public summary fields. Exception text may
contain the test description and assertion context; raw event fields and VM
service addresses remain excluded. Diagnostic text never supplies protocol
completion, suite coverage or a successful test result.

Finalization independently verifies all checks and rechecks the persisted root
test summary against manifest evidence, complete suite coverage and skip status.
Report `blocked` when approval or preparation never completed, `failed` after
prepared failures, `cancelled` for cancellation, or `passed`/`passed_with_skips`
only for complete evidence. Always keep `deviceExecuted=false`,
`nativeRuntimeExecuted=false` and `applicationUiVerified=false`.

Final manifest write, report bounds, checksum generation, final bounds and step
summary share one failure boundary. Remove previous checksums before finalizing;
write checksums through `.SHA256SUMS.pending` and replace `SHA256SUMS` only after
the complete checksum file is written. Limit reports to 200 files/32 MiB. On any
publication-boundary failure, revoke candidate success, remove stale manifest
and checksum files, and attempt bounded failed diagnostics. Recovery is best
effort on a broken filesystem; failed recovery cannot establish publication.
Preserve individual check outcomes without retaining a successful overall
claim. `publication.status=complete` means runner report files only, with
`scope=runner_report_files_only` and
`artifactUpload=not_established_by_helper`; workflow artifact upload must
separately succeed. Installer-finalizer behavior is not evidence for this path.
These are C's final source contracts. Its machine-capture and finalizer failure
regressions are authored but UNRUN. No application helper, format, analysis or
root-test execution pass is established.

## 4. Validation & Error Matrix

| Condition | Required outcome |
| --- | --- |
| Non-hosted invocation | Reject before restore/build/check execution |
| Missing or mismatched immutable migration pin/SDK identity, or stale paths | Fail preflight/bootstrap; quality reports blocked, not skipped success |
| Root lacks either vendor override, or lock/resolved vendor path differs | Reject bootstrap or preparation; do not silently use registry packages |
| Fork run, wrong source objects, expired runtime or bad checksum | Reject selection/install with source-bound diagnostics |
| PR repository, ref, head, base or ordered merge parents differ | Reject before selecting a producer |
| Mutable PR projection or changed head is used as historical checkout proof | Reject payload rebinding |
| Newest compatible producer fails or polling deadline expires | Fail with diagnostics; do not reuse older success |
| Persisted consumer source or PR merge binding changes | Reject offline before installing or using selected bytes |
| OHOS APP omits pack.info or its nested HAP differs | Reject both-package publication |
| APP rewrites only root pack.info and ZIP encoding | Validate independent original payload, then publish its exact nested HAP |
| APP changes any other HAP payload or original evidence changes | Reject build record, packaging and finalization |
| OHOS package bundle or effective pubspec version differs | Reject with expected/observed values; static AppScope version is not the expectation |
| Producer hashes disagree, JNI-only corruption or extra payload | Reject before Flutter embedding |
| OHOS typed properties malformed or build fails | Fail and restore both original config byte sequences |
| iOS custom interpreter supplied as an empty, relative, missing or nonexecutable path | Fail the embed phase without trying a PATH fallback |
| iOS custom interpreter setting absent in manual Xcode use | Preserve the previous `python3` lookup; do not claim hosted Python identity |
| iOS embed script exits nonzero | Preserve that failure; no successful package result |
| Missing package, wrong ABI/ID/runtime bytes or absent install evidence | No successful installer publication |
| Intermediate bound/link/hash violation | Remove partial intermediate output and fail |
| Missing root suite, incomplete protocol, all-skipped or changed inputs | Quality cannot pass |
| Either OHOS asset input missing, incompatible or changed | Block preparation or fail the affected check; retain packaged tests |
| Valid Flutter started-process notification | Count metadata only; retain every test/process gate |
| Malformed or unsupported array notification | Reject protocol evidence |
| Formatter preview timeout, read error or unsafe path | Omit preview; retain original strict format failure |
| Diagnostic publication fails | Preserve required check status and exception |
| Framework exception block overflows or belongs to a passing test | Omit that diagnostic without changing test outcomes |
| Legacy console cannot encode a diagnostic character | Escape console representation; retain redacted UTF-8 report and subprocess status |
| Package/checksum/report publication failure | Revoke candidate success; report-file completion does not prove artifact upload; hosted regressions pending |
| Native-only/helper-only success | Application, signing, armv7 and device acceptance remain pending |

## 5. Good / Base / Bad Cases

- Good: APP assembly changes root `pack.info` and ZIP compression, every other
  HAP member matches the frozen pre-assembly copy, and the published HAP equals
  the APP member byte for byte.
- Bad: replacing the standalone HAP with an APP member makes the pair equal
  while losing the independent pre-assembly payload comparison.
- Good: workflows select the reviewed immutable migration inputs, a fresh hosted runner verifies the
  producer-to-package byte chain, checks the exact installer set and publishes
  bounded reports with honest signing/device limits.
- Good: the consumer root overrides both `re_editor` and `xterm`, and committed
  lock metadata plus hosted resolution point to the same pinned core vendors.
- Good: iOS invokes the supplied absolute Python path with quoted script and
  project paths; a PATH `python3` does not override the configured executable.
- Base: a manual iOS build without the setting retains its `python3` lookup.
- Bad: an explicitly invalid interpreter silently falls back, or a passing
  environment-string assertion is reported as successful Xcode integration.
- Base: required pinned inputs are absent. Independent helper contracts can run; core-bound
  application jobs fail with blocked evidence rather than becoming skipped passes.
- Bad: check out mutable main without recording its SHA, claim production approval
  from the migration pin, trust a recent runtime by name, rehash fabricated
  producer records, supply string `"false"` to Hvigor, upload an inventory as
  intermediate bytes, or label two debug APKs complete Android release coverage.
- Bad: assume core's own dependency overrides apply to the consumer, or override
  `re_editor` while allowing `xterm` to resolve from the package registry.

## 6. Tests Required (assertion points)

Run on GitHub-hosted runners only:

```text
python -m unittest discover -s tool/ci -p 'test_*.py' -v
```

Assert hosted guard, target allowlist, core pin/path/lock/SDK identity,
runtime API source/expiry/input-object rejection, safe extraction and duplicate
handling. Mutate producer adapter/compiler bytes while recomputing surrounding
record hashes: verification must still reject broken producer bindings. Cover
Apple source/final hashes, Windows producer paths, guest coverage and JNI-only
corruption. Cover typed Boolean no-sign configuration and byte-exact restoration
on success/failure. Assert actual intermediate archive bytes, per-file hashes,
safe links, limits and partial-output removal.

`test_runtime_source.py` must cover wrong PR repository/ref/head/base and
ordered parents, mutable projections, changed-head reuse, explicit IDs,
pending-to-success, deadline expiry and newest terminal failures. Test numeric
newest ordering in both API orders with IDs that differ from lexical order.
Assert a newer successful compatible run supersedes an older failed or pending
run while newest-run failed, cancelled and timed-out results remain rejections.
Keep payload source/run/attempt mutation regressions. Assert offline replay
does not call GitHub. Quality tests must prove actual shared-selector delegation,
absence of selection after failure, complete fixture `GITHUB_*` source fields
and offline rejection after source/binding changes. Source review alone does
not establish these hosted checks passed.

Cover valid null/string Flutter notification frames, malformed/unknown arrays,
notification-only streams, event bounds and nonzero process exits. Cover
cp1252 and UTF-8 consoles, redaction and stop-command restoration after output
failure. Verify exact Apple lipo argument order and rejection before further
packaging. Check split Android filters and rejection of unselected runtime
ABIs. The shared console tests are discovered by the full `tool/ci` suite in
Cloud checks and App installers; quality's independent helper job selects its
own `test_app_quality.py` suite.

Assert installer commands allow release plugin regeneration, preserve unsigned
iOS verbosity, reject post-build lock or vendor-root drift before compatibility,
and record the final package-config hash after harmless metadata changes.
Check Windows long-path setup before checkout from the existing workspace.
For iOS interpreter binding, assert the unchanged ordinary PATH, the resolved
absolute executable in `FLUTTER_XCODE_QFLI_RUNTIME_PYTHON`, and unchanged
unsigned, verbose and release-plugin flags. Assert no new setting on other
platform branches. Execute the extracted committed shell phase on hosted
POSIX runners with paths containing spaces, a hostile fallback `python3`, an
invalid configured path and an absent override. Require the chosen executable
and exact `ios` argument, and preserve failure exit codes. Run the actual iOS
embedding too; source review of SDK forwarding and helper string assertions
alone do not prove that Xcode used the intended interpreter.
These new regressions are authored but unexecuted until the next hosted run.
The drawer timeout diagnostic retains the 200-attempt budget and all assertions;
root/src/leaf match counts are diagnostic evidence, not a passing test.

Real terminal command tests use system `cargo`/`rustc` semantic-version output
when no bundled Windows override is selected. A selected Windows bundle must
report exact version `1.98.1`. Preserve real delegate claims, exit status,
stdout/stderr evidence and platform assertions. GNU linker fallback must return
an empty list on non-Windows hosts; Windows retains all six flag assertions.
The revised fixtures require hosted execution before any passing claim.

Formatter diagnostic regressions must cover supported stdout-only flags,
redaction before hunking, path/link refusal, input/output/publication bounds,
timeout and incomplete capture, and original failure preservation when reporting
fails. Assert preparation drift skips previews and other check stages do not
invoke them. Derived root-summary tests must preserve failing protocols, omit
raw fields and tolerate printing errors. These additions remain UNRUN until a
new committed hosted helper run executes them.

Quality asset regressions must reject an absent architecture, incompatible or
expired producer, corrupt sidecar/payload, mismatched manifest identities,
links, unexpected files and post-install mutation. Verify both full payloads
before copying assets only; never copy platform libraries into the checkout.
Assert immutable download IDs, resolver-only token scope and stage ordering.
Framework diagnostic regressions must cover split/multiline exceptions,
redaction before truncation, passing-test omission, overflow and interleaved
blocks whose redaction expands while another block remains active. Combined
active/stored text must remain within 16 KiB without changing protocol results.
These new asset/exception regressions are UNRUN until the published revision's
hosted helper jobs execute them.

Vendor-path regressions must accept both explicit root overrides and reject
each missing override, each wrong vendor path, missing vendor pubspecs, wrong
lock descriptions and registry or escaped resolved roots. Hosted resolution
must retain the immutable core and both vendor identities through quality and
installer preparation. P3/P4 own implementation and fixtures; this paragraph
does not claim those regressions have run or passed.

Package tests must reject missing/extra packages, wrong ABI, wrong OHOS ID,
stale runtime bytes, dishonest signing/device flags and absent desktop install
verification. OHOS regressions cover APP/HAP format
selection, missing or mismatched pack.info fields, nested filename/byte drift,
substituted valid package pairs and altered build-input identities. Exercise
the real OHOS finalization path through the shared package verifier, including
failure after staging. Verify the pinned `flutter build hap` and `flutter build
app` commands differ only in product kind and share their environment, pinned
Hvigor PATH and typed no-sign context. Both original configuration files must
restore after either build fails. Reject project wrapper overrides and a
missing/unpinned SDK wrapper. A changed `MaterialIcons-Regular.otf` payload
must still fail the independent original-versus-nested comparison; never widen
the `pack.info` exception to accommodate a second build's changed inputs.
Use a fixture whose static AppScope code differs from the pubspec build number.
Assert that the HAP and APP accept the effective Flutter version together and
reject wrong bundle IDs, version names, or version codes. Cover the pinned
SDK's build-number normalization without trusting generated metadata as input.
Use real ZIP fixtures with independently generated original and nested HAPs.
Cover root `pack.info` insertion/replacement plus changed compression/order,
and prove every other member is unchanged. Reject changed, missing and extra
payloads, mismatching nested/root `pack.info`, duplicate/colliding members,
and each archive layer exceeding its member/expanded/metadata bounds. Assert
malformed backslash names survive fixture serialization: Windows ZIP writers
normalize them to slashes. Replace equal-length local/central header names
after writing, assert both replacements and the decoded original filename,
then exercise the real verifier on every archive layer.
Assert
the original copy is captured before mocked `assembleApp` rewrites its input,
failed reconciliation produces no accepted record, and retention includes the
independent original. Mutating a published pair and refreshing package-report
hashes must still fail original/build-record revalidation and revoke publication.
Reject installer run/attempt substitutions separately from native producer
run/attempt substitutions, even when all package and source hashes match.
After a previously successful finalization, corrupt an APP and refresh its
byte records so the real validator reaches ZIP parsing. Require `BadZipFile`,
decompression errors and premature EOF to revoke package files, staging and
success reports, while preserving the independent original and rewriting
failure checksums. A checksum mismatch alone does not cover this boundary.
Require finalizer checksum/publication-failure cleanup assertions
for both installer and quality reports. C's authored quality regressions cover
private machine capture with separate stderr, redacted published logs, nonzero
exit, checksum/hash-read failure, partial checksum plus diagnostic failure,
manifest-write failure and summary failure. They remain UNRUN. Quality tests
must also cover missing approval, input/SDK drift, source mutation, missing
suite, malformed/incomplete protocol, all-skipped results, explicit skips and
no installer-finalizer coupling. B's frozen finalizer source remains under
review; hosted installer-finalizer regressions are pending.

Validate workflow syntax, immutable action pins and Node 24 action runtimes.
Then execute real pinned-input quality and six-platform application builds,
format-specific installer checks and upload/retention checks. Record app/core
SHAs, SDK/runtime identities, run/attempt/job results and output digests. No app
helper or application pass is established by Cloud checks 45894657274 at
`a075113`; those application files were not in that commit. Actual application
validation remains pending.

## 7. Wrong vs Correct

Wrong: bypass the nested-HAP mismatch or copy the APP member into the published
HAP without comparing it to the independently frozen Flutter output.

Correct: allow only the verified root `pack.info` transformation and ZIP encoding
differences, preserve original payload provenance, and retain exact final pair
equality through staging and finalization.

Wrong: pair unfiltered `flutter pub get` with `flutter build --no-pub`, then
add the missing dev-only Android plugin to the release classpath.

Correct: let the pinned SDK regenerate release plugins, then verify unchanged
lock bytes and canonical core/vendor roots before claiming build compatibility.

Wrong: infer the Python chosen inside Xcode from setup-python's outer PATH,
or test only the helper's environment string and claim the phase uses it.

Correct: pass the exact executable through the dedicated Xcode setting,
invoke it in the actual embed phase, and execute the decoded committed phase
in hosted regression tests. A real iOS build must separately verify the
Flutter-to-Xcode boundary. The repeated `2afc72c` failure exposed both an
unverified boundary assumption and a test gap; the log does not identify the
child executable or prove which PATH transformations occurred.

Wrong: choose the latest successful native artifact, verify only its outer hash,
reuse generic IDs and mark an unsigned HAP plus logs as a completed installer.

Correct: require the immutable migration core pin and exact SDK identity, compare exact native input Git
objects, verify producer and both copied-library byte chains, preserve OHOS ID,
validate the exact package set and publish final-byte checksums. Report unsigned,
armv7, device and unexecuted application gates separately.

Wrong: depend on `qfli_studio_core` and rely on its pubspec to supply transitive
vendor overrides, or advance core pins independently during consumer migration.

Correct: declare both vendor overrides in the consumer root, bind lock and
resolved paths, hold the coordinated core pin, and perform the later core bump
only through the brain's commit/gate/hosted-CI wave.

Migration completion requires actual hosted format, analysis and full root-test
success at the published SHA. A helper pass cannot replace them. Record latest
installer run IDs, per-platform outcomes, artifacts and signing state; absent
platform acceptance remains a named follow-up. Migration `done.json` never
asserts completion of SDK/native-hooks, signing, device/UI, armv7, receiver-hook
or installer product acceptance.
