# Android diagnostic candidate workflow

Date: 2026-12-04.
Task: `.trellis/tasks/12-03-cross-app-toolchains`.

## Scope and evidence state

The assigned workflow slice adds an independent
`android-toolchain-candidate` job to `app-installers.yml`. The existing
seven-platform `application` matrix and its steps are preserved. The new job
depends on the existing three-host `helper-checks`, uses `ubuntu-24.04`, and
has a 240-minute timeout.

Source is authored. All new workflow preparation, actual dual-ABI driver
builds, Gradle assembly, APK audits and artifact uploads are **UNRUN**. No old
remote green run is evidence for this source. Coordinator source capture,
independent review, branch publication and exact-revision hosted results are
still required.

Only these assigned files are edited by this worker:

- `.github/workflows/app-installers.yml`
- This report.

No module, producer, native boundary, device controller, metadata probe,
release artifact manifest or shared helper is edited. No local executable
validation, dependency installation, artifact download, Git write or CI
control was performed.

## Trigger and job boundary

The ordinary `pull_request` trigger on `main` remains unfiltered. The existing
main push paths gain `.github/workflows/native-runtime.yml`, `toolchain/**`,
`native/**` and `scripts/**`. The selector compares the producer workflow's
exact Git object alongside the native and scripts trees. Existing
`android/**`, `tool/ci/**`, pubspec and workflow paths already cover the other
candidate inputs.

The job runs the actual source-bound producer. Missing source, dependencies,
runtime artifacts, Core approval, report evidence or tools fail the job.
There is no optional success path or `continue-on-error` stage.

The existing workflow dispatch `runtime_run_id` and `core_sha` inputs are
reused. `core_sha` must equal the approved full `CORE_REF`, as enforced by the
existing application preflight. The candidate does not update the pin.

## Prepared immutable inputs

| Input | Workflow preparation |
| --- | --- |
| Core | `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`, checked out as sibling `qflistudio-core`; `CORE_SHA` and `APPROVED_CORE_SHA` bind the same accepted wave. |
| Flutter | Existing `app_build.py` setup for `flutter-oh-3.41.10-ohos-1.0.1@adaf911c35c9136a7d18fc424d714c9ec7724e60`; immutable tag/commit and engine records remain owned by that helper. |
| Dart | Actual SDK binary at `$QFLI_FLUTTER_ROOT/bin/cache/dart-sdk/bin/dart`, passed explicitly to the producer. |
| Java | Temurin 17 through the existing pinned `setup-java` action. |
| Python | 3.13 through the existing pinned `setup-python` action. |
| Android | Explicit `platforms;android-36`, `build-tools;35.0.0` for AGP 8.11.1, `build-tools;36.0.0` for static `aapt2`/`zipalign`, and `ndk;27.0.12077973`. |
| Gradle | Official `gradle-8.14-all.zip`, SHA-256 `efe9a3d147d948d7528a9887fa35abcf24ca1a43ad06439996490f77569b02d1`, then an absolute extracted `bin/gradle` launcher. |
| Rust | Existing `Runner.toolchain('x86_64-unknown-linux-gnu', reference=False)` and compiler identity validation; pinned Rust 1.98.1 / `48a229ceaefd4985c50990b14116b6d856af0985`; explicit `aarch64-linux-android` and `x86_64-linux-android` target installation. |

All preparation happens on the hosted runner. SDKs, caches, downloaded native
archives, Gradle distribution and Rust toolchain remain under runner storage
and are excluded from uploads. There is no tracked Gradle wrapper assumption
and no evaluation of the parent Flutter Android settings for module assembly.

The workflow reuses `app_build.py init`, `preflight`, `verify-core` and
`setup-flutter`. A bounded `preparation/init.log` preserves the init command's
failure even before the application report directory exists. Its ordinary application preparation report remains
incomplete. No installer finalization is called for this diagnostic candidate.

Core `flutter pub get` runs with a runner-local pub cache. Before and finally
after dependency preparation, the exact Core HEAD and clean protected inputs
(`lib`, `tool/interop`, `vendor`, `pubspec.yaml`, `pubspec.lock`) are checked.
The real Core package configuration is required. Canonicalization remains
inside the Core CLI used by the producer and module verifier.

Android preparation preserves each selected package's `source.properties`
and `package.xml`. Both build-tools revisions are verified from their installed
properties. The audit tools come from the exact `build-tools/36.0.0` directory
specified in the Android hosted gate plan. The supplied tools document has exactly the verifier's
schema-1 fields: `buildToolsVersion`, `aapt2` and `zipalign`, with absolute tool
paths, byte sizes and SHA-256 values. The record's byte digest is passed
separately. These actual installed-tool hashes bind the audit invocation;
they do not establish independent upstream tool authentication. The existing
runner `cmdline-tools/latest/bin/sdkmanager` is recorded, not described as a
separately approved immutable binary.

Gradle's ZIP hash is checked before extraction. `package_installer.archive_index` rejects absolute,
parent, backslash, drive-style, duplicate/case-colliding and special-file
members. It requires the `gradle-8.14` top-level directory and limits the
archive to 50,000 members and 2 GiB expanded bytes. The only launcher made
executable is the explicit extracted `bin/gradle`.

## Producer handoff

1. Invoke the actual `tool/ci/toolchain_android.py resolve --output-dir`
   under a fresh runner-temp selection directory, with the existing optional
   `--run-id` only when provided.
2. Project `runId` and the existing `artifacts[].id` values from its written
   `native-runtime-source.json` into action outputs. This is an output
   projection, not a second runtime selector.
3. Use the pinned `download-artifact` action with exact `run-id`,
   `artifact-ids` and `merge-multiple: true` to preserve both selected producer
   archives and sidecars under a runner-temp downloads directory.
4. Invoke the producer `build` CLI with explicit absolute selection, runtime,
   Core, actual Dart, Rust toolchain, NDK, Gradle, Android tools document,
   independent tools digest, fresh work root and fresh output directory.
5. Require the saved producer/audit reports and final byte identities before
   treating the job as a statically checked diagnostic candidate.

The resolve and build steps each receive `GH_TOKEN` at step scope. Build
reselects the exact producer and validates the same run/source/attempt and
payloads. The producer strips API credentials from build child environments.

Final agreed build CLI:

```text
python tool/ci/toolchain_android.py build
  --selection-file ABS/native-runtime-source.json
  --runtime-dir ABS
  --core-dir ABS
  --dart ABS/bin/cache/dart-sdk/bin/dart
  --rust-toolchain ABS
  --ndk ABS
  --gradle ABS/bin/gradle
  --android-tools ABS/android-tools.json
  --android-tools-sha256 HEX
  --work-root FRESH_ABS
  --output-dir FRESH_ABS
```

`toolchain_apk.verify_apk` writes
`toolchain-apk-static-verification.json` with the status
`unsigned_candidate_static_verified_not_runtime_accepted`. The workflow
requires the producer's `diagnostic_unsigned_candidate_static_verified_not_runtime_accepted`
status, `apkAudited: true`, and its binding to the audit report's absolute path,
size and SHA-256. It compares the APK bytes with both reports, checks the
expected-input and Android-tools digests, and binds the candidate source and
native producer to the audit. Only once these checks pass does it hard-link
the validated APK under the upload root's `packages/` directory.

## Diagnostic artifact and failures

Only `qfli-toolchain-rust-android-diagnostic` is uploaded, with 14-day
retention. Its APK glob is exactly:

```text
packages/qfli-toolchain-rust-*-android-arm64-x64-unsigned.apk
```

The final `qfli-toolchain-rust-android` artifact and
`qfli-toolchain-rust-*-android-arm64-x64.apk` name remain reserved for a later
actual Next gate and promotion. `.github/release-artifacts.json` is unchanged.

Workflow-launched installation, fetch, build and audit commands delegate to
`ci_support.run`, including the reused Runner's install commands. Its command
logs have per-command timeouts, redaction and the existing 2 MiB output bound.
Inside `Runner.toolchain`, `rustup which` and `compiler_identity` run outside
that wrapper. The 240-minute hosted job deadline bounds those calls.
Diagnostic collection runs with `always()`.
It reuses `regular_tree`, `no_links` and `read_bytes` for confined reads. It
limits retained command logs to 3 MiB including headings, JSON reports to
64 MiB, SDK metadata files to 1 MiB, the inventory to 512 files, and total
copied bytes to 256 MiB. Collection writes source SHA, run ID, attempt, original job status,
file hashes and any refusal. A refusal fails collection; the subsequent
`always()` upload preserves its diagnostic record and earlier bounded logs.

The upload retains failure evidence even if selection or tool preparation
fails before an APK exists. Diagnostic artifact presence is not acceptance.
Collection and successful upload-input records keep runtime execution, device
execution, PackageManager checks, actual Next UID checks and availability false.

`app_build.setup_flutter` copies `flutter-root-pubspec.lock` and/or
`flutter-tools-pubspec.lock` to its report directory. The collector accepts
only those two top-level SDK lock names (1 MiB each). The upload step requires
a nonempty, duplicate-free list matching the complete set of retained names.
It rehashes each lock against `manifest.flutter.toolingLocks`. The collector
also accepts the four top-level `<stage>-failure.txt` names corresponding to
`init`, `preflight`, `verify-core` and `setup-flutter`. The shared
`ci_support.report_failure` caps at 2 Mi characters, so the UTF-8 byte cap is
8 MiB. Other `.lock` and `.txt` files are refused, including matching basenames
inside other report roots or nested SDK directories.

## Required hosted evidence

- The unchanged helper matrix must execute the real `tool/ci` regressions and
  parse the workflow, including its new pinned action references.
- The hosted positive case must retain at least one actual SDK lock and match
  every lock listed by Flutter preparation. Missing, extra, duplicate and
  hash-drifted lock entries must block APK staging. On each of the four SDK stage
  failures, its real bounded diagnostic must survive the always-upload path.
  Extra/nested lock or failure-text names and excessive bytes must fail
  collection. The worker has not injected these failures locally.
- A committed exact-source PR run must prepare approved Core/SDK/tool inputs,
  select and verify both original native producers, compile both real driver
  ABIs, assemble the independent module, audit the actual APK and upload the
  bounded diagnostic artifact.
- Capture immutable source/merge identities, native producer run/attempt and
  artifact IDs, all job conclusions, final APK and report digests, and upload
  identity in the task evidence ledger.
- Actual Android ABI execution, PackageManager string values, test-copy
  signing, real API29/16KiB fixtures, Next UID/signer/supervisor checks and
  release promotion remain separate gates.

No checks in this list have been run by this worker.
