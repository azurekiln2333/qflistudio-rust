# Workflow and release-artifact routing

## Findings and change boundary

The existing Android installer job builds two release APKs and uses the debug
certificate. The OHOS job publishes one unsigned HAP before this task. Neither
App installers nor Native runtime originally has a `pull_request` trigger.
Application quality and Cloud checks already have that trigger.

P3 owns `.github/workflows/*`, `.github/release-artifacts.json` and this report.
P2 owns HAP/APP build and package verification. P5 owns the scoped native runtime
resolver and its new regressions. The coordinator owns Git writes, shared package
names, source/spec integration and publication. No local executable validation,
artifact downloads, dependency operations or Git writes were performed by P3.
The user's `icon/` source remains untouched.

The smallest behavior change is to run the existing real build jobs on PRs and
expose their existing artifact layout to central signing. No core/SDK/action pin,
native/compiler source, signing policy or target matrix changes are required.
PR and main results must retain the exact producer-to-payload provenance gate.

## Release manifest

`.github/release-artifacts.json` uses schema 1 and branch `main`:

| Target | Workflow | Artifact | Artifact-relative package pattern | Application identity |
| --- | --- | --- | --- | --- |
| Android arm64/x64 | `app-installers.yml` | `app-installer-android-arm64-x64` | `packages/*.apk` | `com.azurekiln.qfli.rustcore` |
| OHOS arm64 HAP | `app-installers.yml` | `app-installer-ohos-arm64` | `packages/*.hap` | `com.azurekiln.qfli.rust` |
| OHOS arm64 APP | `app-installers.yml` | `app-installer-ohos-arm64` | `packages/*.app` | `com.azurekiln.qfli.rust` |

Android's release application ID comes from `android/app/build.gradle.kts`, not
from the OHOS ID. The `.integrationtest` suffix applies only to integration-test
targets, not `lib/main.dart`. Release builds use `signingConfigs.getByName("debug")`.
The shared package names are:

- `QFLIRustCore-android-arm64-v8a-test-signed.apk`
- `QFLIRustCore-android-x86_64-test-signed.apk`

OHOS retains `ohos/AppScope/app.json5` bundle name `com.azurekiln.qfli.rust`.
`ohos/build-profile.json5` already has `signingConfigs: []`.
P2 confirmed the exact new package contract:

- `build/app-artifacts/app-installer-ohos-arm64/packages/QFLIRustCore-ohos-arm64-v8a-unsigned.hap`
- `build/app-artifacts/app-installer-ohos-arm64/packages/QFLIRustCore-ohos-arm64-v8a-unsigned.app`

The APP comes from pinned Hvigor `assembleApp`. P2 verifies its nested HAP and
requires that HAP's hash to equal the separately shipped HAP. Packages remain
unsigned/debug-signed; production signing belongs to `qflistudio-release`.
The artifact uploader preserves the `packages/` directory, so the manifest
patterns include that directory rather than pretending packages are at root.

## Native PR source identity

`app_build.py` compares exact Git objects for `native`, `scripts` and
`.github/workflows/native-runtime.yml`. Adding the native PR trigger changes
one of those inputs. Existing main artifacts must not bypass that difference.

The producer YAML is frozen with these changes:

- Add ordinary `pull_request` targeting `main`, without PR path filtering.
- Preserve default PR merge checkout semantics.
- Disable persisted credentials on both producer checkouts.
- Verify checkout `HEAD == GITHUB_SHA` in guest and runtime jobs.
- Retain the real shared guest and all five mobile runtime builds.
- Retain immutable action pins, SDK/toolchain recipes and ref concurrency.

Frozen native-workflow blob: `fd600da271c6d6a4df5fc624c67ab040d43b3251`.
Coordinator commit: `6befc787efc5b6db4c2c09741d80e8f1247ad23c`.
Unchanged native tree: `1d110a450f2145a41a10d78744b63758a74176ea`.
Unchanged scripts tree: `42c9ee7a3c51ef884a168ad2f6bd8e7abf3f0de6`.
The former workflow blob was `2b8f84117cdb8128cecf5afa3c8b07bce205fba5`.
Subsequent application/package/documentation changes must not alter these three
producer inputs without another coordinated native build.

Observed PR identity evidence, from GitHub metadata and logs:

- Quality run `46724835514` reports API `head_sha`
  `9dce25b2108afd898008b3c2d9ee4d332d278a57`.
- Its checkout log reports a distinct merge commit beginning `a3ceef1` with
  head `9dce25b2108afd898008b3c2d9ee4d332d278a57` and base
  `87179759f7ec9c0dfd958d5d318499d31d5f6f1f`.
- The same historical run's associated PR projection later reports head
  `18d92ac9bacbbced2cdc5ffd81f7021c1298a21f`. That projection is mutable.

Therefore API `head_sha` is not proof of the actual PR merge checkout, and an
associated PR's current head is not a historical source receipt. The approved
resolver contract is strict same-merge only:

- Parse the current consumer `GITHUB_EVENT_PATH` and require its PR number,
  same-repository head/base, head ref and main base.
- Require `GITHUB_REF == refs/pull/<number>/merge`.
- Verify immutable `GITHUB_SHA` merge parents are exactly `[event base, event head]`.
- Require the PR producer's API `head_sha` to equal the event head exactly.
- Require producer PR projections to agree with the current event, without
  treating those mutable projections as historical source proof.
- Compare exact native/scripts/workflow Git objects at the verified merge.
- Bind selection `sourceCommit` to that verified merge and retain the existing
  strict `ci-build.sourceCommit`, run and attempt payload verification.

No ancestor lookup, older changed-head reuse, pending-source proof or payload
binder seam is approved. The final stable PR source needs its own complete
native producer. Main consumers retain successful same-repository main
push/dispatch sources and exact native input matching.

P5 selected a shared direct resolver with a bounded 120-minute wait and
30-second polls, including the fresh-main producer race after merge. No new
workflow metadata environment variables or privileged follow-up workflow are
required. Application timeout becomes 240 minutes and quality 210 minutes to
retain their build/check budgets after waiting. Invalid sources and matching
terminal producer failures must fail rather than become successful skips.

## Existing hosted native evidence

Latest successful native run inspected: [45894657258](https://github.com/azurekiln2333/qflistudio-rust/actions/runs/45894657258),
main push at `a07511394cfc8a8079e226e37468c571b9d0ed1e`, attempt 1.
All six jobs concluded `success`.

| Job | Job ID | Observed duration |
| --- | --- | --- |
| Shared Linux x64 MIR data | `140182880027` | 2m 05s |
| Android arm64 | `140183648528` | 18m 48s |
| Android x64 | `140183648546` | 13m 32s |
| OHOS arm64 | `140183648540` | 19m 51s |
| OHOS x64 | `140183648523` | 16m 54s |
| iOS arm64 | `140183648564` | 75m 34s |

The run was created at 20:56:50 UTC and its guest job started at 21:42:01 UTC.
Queueing added 45m 11s. Total run lifetime was 2h 02m 56s. A bounded wait can
expire under runner queueing; expiration must fail rather than pass a skipped
or unexecuted build.

All runtime artifacts below were unexpired when inspected. Artifact digests are
GitHub's artifact ZIP digests, not archive-sidecar or final-package hashes.
Keep downloads and package checksum verification on hosted runners.

| Artifact | ID | Bytes | Expiry (UTC) | Artifact SHA-256 |
| --- | --- | --- | --- | --- |
| `native-runtime-android-arm64` | `15156108223` | 128544947 | 2026-12-10 22:02:11 | `8566283b374320dc3bb2e036a3207be780c18ce9d2d720568f579a47ee5884cc` |
| `native-runtime-android-x64` | `15155672582` | 128566749 | 2026-12-10 21:57:27 | `f0e37966d86f9fb6592672a288c67cc2f566e26d9001cef92b1c65b3accbb030` |
| `native-runtime-ohos-arm64` | `15155258958` | 86389814 | 2026-12-10 22:03:11 | `86be112f8dee86eefc0c4230a434de01795e3a7b0c79524f595c6484c6f108da` |
| `native-runtime-ohos-x64` | `15155143780` | 86138119 | 2026-12-10 22:00:00 | `bc34f5396a0208f9accf8bbe9c70224b592edf75584f6ab3eeeb04e22961aa6a` |
| `native-runtime-ios-arm64` | `15159405814` | 76132526 | 2026-12-10 22:57:35 | `9b6fcacd85e9abfc977a1151a06fe881ff764f44cfed25122a7ebedf31f5a499` |

Those artifacts belong to the old workflow input, not the new PR producer.
The one-day guest artifact no longer appears in the inspected artifact list.
Diagnostics are separate artifacts and do not replace runtime archives.

## Existing application baseline

Main installer run [46163067962](https://github.com/azurekiln2333/qflistudio-rust/actions/runs/46163067962)
at `87179759f7ec9c0dfd958d5d318499d31d5f6f1f` concluded `success` for all seven
application target jobs. Relevant unexpired artifacts:

- Android `app-installer-android-arm64-x64`, ID `15270820565`,
  196969375 bytes, artifact SHA-256
  `4ec4bf2b63350175088620b30e01705e59300d34e0d872ab51f0d5d0ac0c93ea`.
- OHOS `app-installer-ohos-arm64`, ID `15270885755`,
  359971900 bytes, artifact SHA-256
  `dfd8b7691440a0c0be3474bcb22d0843bd783259339b65c61a801861c86fb66f`.

This baseline predates APP support and does not validate the new APP package.
PR #1's original docs-only head `9dce25b` passed Cloud checks `46724835518`
and Application quality `46724835514`; Native runtime and App installers had
no PR trigger at that revision. Those green checks do not close rollout CI.

## Pending hosted validation and README coordination

The coordinator must publish each logical change through PR #1 and require real
Cloud checks, Application quality, App installers and Native runtime success,
then record final main source/run/job/artifact identities. Do not claim a local
source review as executed workflow/helper/package validation.

All four workflows now have PR triggers in source. The hosted source-policy
job enforces their presence and rejects `pull_request_target`. It validates the
schema-1 release manifest against actual source IDs, the installer matrix,
uploader layout and shared `PACKAGE_NAMES`, including both OHOS packages.
It constructs literal matrix placeholders in Python without embedding Actions
expressions in that run script. The tracked-output exclusion list now includes
`.app` alongside HAP/APK and other generated package types.

Immutable action/runtime parsing, actionlint, helper suites, actual native
builds, full root quality and all seven application target jobs remain hosted
gates for the changed revision. Native PR run `46734563501` at intermediate head
`5bf31e639df876865ee507a2bc543907aecc1d24` was running when inspected; this is
not a final-source pass.

## Spec handoff

The coordinator must update `github-app-builds.md` and `github-native-builds.md`
with ordinary PR triggers, strict merge/head source identities, bounded hosted
producer waiting, HAP+APP output and schema-1 central release routing. This
worker does not own spec paths. In particular, preserve the distinction between
an API head SHA, a verified merge checkout and a validated payload source SHA.
A current mutable PR projection must not be used as historical source evidence.

Current Chinese lint checks `docs/native-github-build.zh-CN.md`. P4 confirms
neither new README translation exists yet. Wait for reviewed
`docs/README.zh-CN.md` and `docs/README.zh-TW.md` plus coordinator approval before
adding both to the lint command. Preserve the native guide and do not lint the
English `README.md` as Chinese. README work is delegated separately.
