# Rust cross-app toolchain extension

## Authorization and source

The user directed implementation on 2026-12-03 while product-rollout PR #4
continues. This task runs in its own Temp worktree and branch. The exact known
contract is Next revision 1 amendment 4,
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, design blob
`9ea3fe76c25afe3e007d338c06b15d4dd84892fc`. Read immutable Git objects under
`.trellis/tasks/12-02-cross-app-toolchains/`; moving worktree text is not a
contract. Later amendments require an explicit immutable adoption record.

## Required behavior

- Preserve the Rust editor Android identity `com.azurekiln.qfli.rustcore`
  and OHOS bundle `com.azurekiln.qfli.rust`.
- Add a pure separate Android application module under `android/toolchain/`,
  identity `com.azurekiln.qfli.rust.toolchain`. Package both arm64-v8a and x86_64
  in one universal APK, with native extraction and 16 KiB alignment.
- Provide an actual child-process PIE driver over the existing Miri session
  C ABI. A renamed shared library is not a driver. Candidate actions are Miri
  source run and real nonexecuting compiler analysis; never rustc/cargo or
  artifact compilation. Keep unproved capability profiles empty.
- Meet the frozen request/parser, lease, snapshot, output, cancellation,
  descriptor confinement and native ABI boundaries. Preserve original runtime
  bytes selected by the existing exact-input producer.
- Use Core's reviewed codec/generator and shared OHOS receiver at its delivered
  green implementation pin. Do not invent symbols, fork the shared codec or
  change CORE_REF without the authorized wave.
- Produce through app-installers.yml with exact artifact
  `qfli-toolchain-rust-android` and one glob
  `packages/qfli-toolchain-rust-*-android-arm64-x64.apk`.
  Keep existing product release routes. Bind candidate, gate and promotion to
  one run and attempt and retain unchanged candidate bytes.
- Require the pinned Next UID harness, real API 29 and x86_64 16 KiB execution,
  all declared actions, signer-set checks and release receipts before declaring
  availability. Contract review, native builds and packaging are separate proof.

## Acceptance and execution

All builds/tests/analysis/installations run on GitHub-hosted runners. Local
work is source/planning edits, Git inventory and metadata/log inspection.
Every source/workflow change uses a PR, reviewed exact inputs and green checks
before merge. The coordinator owns Git writes. Preserve other owners and icon/.
No production signing keys or artifacts are downloaded into this workspace.

Record source/API/pin prerequisites explicitly. Begin independent module and
native boundary work now; integration that consumes absent Core/Next APIs waits
for their actual receipt. Task completion requires implemented behavior, hosted
acceptance and branch/worktree closeout, not a scaffold or an empty profile alone.
