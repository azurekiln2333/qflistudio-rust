# Research: OHOS receiver implementation ports

- Query: Which OHOS receiver changes can land against the accepted Core source, and which platform/native/device gates still prevent Rust toolchain execution?
- Scope: mixed. Read-only source research in the assigned Rust Temp worktree and immutable Core/Next/OpenHarmony sources. This report is the only authored file.
- Date: 2026-12-04
- Task: `.trellis/tasks/12-03-cross-app-toolchains`.
- Worktree: `E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.

## Findings

The Core receiver can be integrated without advertising actions. The current
OHOS profile has empty actions/commands and `delivery=none`. That is a valid
unavailable profile, not completed receiver execution. Source synchronization,
canonical resource preparation, the real Want envelope mapping, and isolated
port tests can proceed now. Actual execution requires OHOS-specific native
boundary work plus an authenticated, signed, device-tested platform adapter.

### Source authority

| Source | Exact identity | Scope of evidence |
| --- | --- | --- |
| Core implementation | `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` | Read `interop/ohos/receiver/v1/{types,identity,request_codec,receiver_host}.ets`, sync helper, real ArkTS compile fixture and compile script through GitHub contents API. |
| Frozen Next contract | `67b384e0be946af43796852ceb920f15ee0b5c42`, design blob `40c81bc0e2da3c9339ecaab8c0069627d92c637a` | Read exact design and existing `StudioInterop.ets`. Amendment 5 is not a device or runtime receipt. |
| Ability Runtime caller update | `7ac9d0eba2f0ae1b933c7f1b6b1075f2e3373582` | Read `services/abilitymgr/src/utils/update_caller_info_util.cpp` through GitHub contents API. It proves this source revision's caller-field replacement, not the installed firmware revision. |
| Rust working sources | Paths and line references below | Moving concurrent worktree source read only. No Git operation, executable check, artifact download or CI control was performed by this researcher. |

Core's accepted 9/9 and consumer 2/2 runs, and the authorized Rust pin wave,
are recorded in `research/dependency-receipts-20261204.md` and
`research/core-ref-wave-20261204.md`. This research does not reclassify those
Core checks as Rust receiver-device evidence. The task's `design.md:69` records
the accepted pin and user authorization.

### Implementation decisions and minimal ownership

These are proposed disjoint assignments, not claims that the new files exist.
The coordinator should assign each slice before editing shared files.

| Slice | Minimal files | Decision while profiles remain empty | Required evidence |
| --- | --- | --- | --- |
| Core source import | `ohos/entry/src/main/ets/interop/shared/core/**`; proposed hosted preparation helper `tool/ci/ohos_receiver.py` and focused test | Import exact Core blobs with its existing synchronizer. Do not hand-copy or fork the ten receiver modules. Retain manifest/digest and make hosted `--check` mandatory. | Exact Core/source inventory, drift rejection, real ArkTS compilation through a consumer import. |
| Capability resource | Proposed `ohos/entry/src/main/resources/rawfile/qfli-toolchain/capabilities.json` and digest under the same owned directory; preparation helper above | Generate from the existing `toolchain/capabilities.json` with Core's actual canonicalizer. Keep both profiles unchanged. The resource path is a proposed Rust adapter choice, not a new wire field. | Canonical bytes/digest equal the same source used by Android, and packaged HAP bytes equal the prepared resource. |
| Platform envelope and handshake | Proposed `ohos/entry/src/main/ets/interop/RustReceiverEnvelope.ets`, `RustReceiverIdentity.ets`, `RustReceiverReply.ets`, focused hosted tests | Implement real system-Want mapping, own identity and fixed callback routing. Keep unknown protocol-field rejection. Empty-profile execution must stop before stage/runtime side effects. | Genuine SDK compilation, cold/warm malformed caller tests, real handshake against Studio on the target firmware. |
| Ability registration and lifecycle | Proposed `ohos/entry/src/main/ets/interop/InteropAbility.ets`, `RustReceiverPorts.ets`; one owned addition to `ohos/entry/src/main/module.json5` | Preserve existing `EntryAbility` and `mainElement`. Register a distinct receiver once its concrete ports and lifecycle are coherent. Do not call dummy runtime/grant success a completed adapter. | Existing app startup preserved, new exported route resolves, cold/warm/dispose/readiness behavior on actual OHOS. |
| Stage and grants | Proposed `ohos/entry/src/main/ets/interop/RustReceiverStage.ets`, `RustReceiverGrants.ets`, focused tests | Implement the concrete ports from the reviewed SDK. No global temporary or caller filesystem path. Empty profiles remain until execution is accepted. | Real URI grant copy/revocation, ZIP negatives, cancellation during I/O, owned cleanup, output TTL/restart tests. |
| Runtime bridge | Proposed `ohos/entry/src/main/ets/interop/RustReceiverRuntime.ets` plus a separately reviewed native bridge | Design against actual OHOS native support. A Dart adapter around the old runner is insufficient. Source work can proceed only with explicit native policy/ownership. | New native boundary behavior and finite argv/input/output verified on OHOS, stop/join/destroy and stage release proven. |
| Hosted integration | Coordinator-owned narrow extension of existing OHOS preparation/build and focused hosted discovery | Reuse existing app build and producer provenance. Do not duplicate P2/P3/P4/P5 Android helpers or create a new release route. | PR source checks, Core sync/canonical check, ArkTS consumer compile, existing OHOS HAP/APP verification, and separately recorded device results. |

The empty profile is useful for a real capability response and fail-closed
dispatch. It does not excuse unfinished mandatory `ReceiverPorts` functions.
Until those functions are concrete, preparatory source/adapter modules can land
without claiming that the exported receiver is finished.

### Exact synchronization destination and hosted commands

Core `tool/interop/sync_ohos_receiver.py:19` fixes the source directory at
`interop/ohos/receiver/v1`. Line 20 fixes the relative destination at
`interop/shared/core`. `synchronize` at line 125 appends that destination to the
supplied consumer root at line 128. The effective Rust consumer root is:

```text
--consumer-root <rust-checkout>/ohos/entry/src/main/ets
=> <rust-checkout>/ohos/entry/src/main/ets/interop/shared/core
```

This matches Core's actual fixture destination in
`tool/interop/compile_receiver_arkts.sh:155`. The fixture's
`entry/src/main/ets/entryability/CompileContractAbility.ets:6` imports
`../interop/shared/core/index`. That fixture compiles the factory and every
production module; it does not implement OS ports.

Hosted preparation/check entry, using the already prepared immutable Core
checkout:

```text
python <core>/tool/interop/sync_ohos_receiver.py --sync --core-root <core> --core-ref 97cad7ed134f6f9f3f1dae00a1a4a51586b4a524 --consumer-root <rust>/ohos/entry/src/main/ets
python <core>/tool/interop/sync_ohos_receiver.py --check --core-root <core> --core-ref 97cad7ed134f6f9f3f1dae00a1a4a51586b4a524 --consumer-root <rust>/ohos/entry/src/main/ets
```

Run generation only on GitHub-hosted runners. The synchronizer reads immutable
Git blobs, produces `CORE-SOURCE-MANIFEST.json` and `CORE-SOURCE.sha256`, rejects
links/nonfiles and stale destination entries, and never deletes stale files.
The manifest contains schema/sourceRevision/sourcePath and exact path/length/
SHA-256 rows. Its digest covers the exact compact manifest bytes.

Canonical capability generation must call Core's existing
`tool/interop/canonicalize_capabilities.dart` with explicit package config,
input, output and digest-output. Rust's existing consumer demonstrates the
real `--check` call at `android/toolchain/prepare_inputs.py:317`. Do not introduce
a separate OHOS codec or reserialize the generated canonical document.

The existing application build entry is `tool/ci/app_build.py:1234`:
`flutter build hap --release --target lib/main.dart --no-codesign
--target-platform ohos-arm64`. `ohos_assemble_app_command` at line 1184 derives
the matching `flutter build app` command. Preserve this path. It forwards the
full BuildInfo, including icon tree shaking and target properties, and retains
the original-versus-nested HAP checks. Direct Hvigor assembly does not reproduce
that forwarding contract. Typed no-sign preparation/restoration is already
implemented at `app_build.py:1204`.

### OS caller identity and the concrete envelope gap

Core `identity.ets:3` fixes the authorized caller bundle to
`com.azurekiln.qflistudio`. Lines 4-6 read the actual system keys:
`ohos.aafwk.param.callerBundleName`, `ohos.aafwk.param.callerUid`, and
`ohos.aafwk.param.callerToken`. Lines 17-24 are pure normalization only. They do
not establish that an arbitrary supplied map came from the OS. The Ability
must supply the received OS Want, not caller-controlled aliases.

The frozen Next design at lines 1214-1242 requires system-populated Want data
and rejects lifecycle `IPCSkeleton.getCallingUid()` as the original caller
identity. It prohibits privileged UID-to-bundle lookup and
`startAbilityAsCaller`. Normalize decimal strings/numbers to the exact Core
int32 rules and keep the OS access token distinct from protocol sessionToken.

There is a concrete adapter mapping decision before integration:

- Core `request_codec.ets:195-198` rejects every parameter outside the protocol
  fields and the three system identity keys.
- Pinned Ability Runtime `update_caller_info_util.cpp:64-69` also overwrites
  caller PID. Lines 97-101 set caller ability name, clone index and signature
  metadata. Lines 111-116 write caller AppId/AppIdentifier.
- Therefore blindly forwarding the entire raw `Want.parameters` map fails
  Core's closed set when those ancillary system fields are present.

The new adapter must define a source-reviewed mapping for ancillary OS-only
fields. Preserve the three actual OS identity fields and reject unknown caller
protocol keys. Do not solve this by trusting claimed identity, discarding all
unknown fields, or widening Core's shared wire. Pin the exact SDK key spellings
and test a real cold/warm Want on supported firmware. This report identifies the
decision; it does not select an unverified list of fields to strip.

Both `onCreate` and `onNewWant` authenticate before pending state, busy state,
URI work or callbacks. Core `receiver_host.ets:82-100` already orders that
logic. Constructing the host makes no port calls (`receiver_host.ets:25`).
Own identity must use installed bundle/UID/access token/version and pass Core's
`validateOwnIdentity` (`identity.ets:36`).

The fixed existing Studio source at the Next pin uses target
`InteropAbility` (`StudioInterop.ets:42`), request action
`action.system.qfli.interop.request` (line 348), and Studio callback ability
`InteropBridgeAbility` (line 39). Its probe uses bridge action
`action.system.qfli.interop.event` (line 452). The Rust reply adapter must fix
these receiver/Studio routes in owned source, never accept a caller-selected
destination.

### Port ownership, stage and cleanup contract

| Port/phase | Concrete contract | Source |
| --- | --- | --- |
| Capabilities | Read canonical full dual-platform bytes and current installed receiver identity. Empty profiles advertise no execution. | Core `types.ets:230`, `receiver_host.ets:112`. |
| URI input | Preserve actual Want.uri/flags/type. Check the reviewed SDK read-grant bit. No caller-local zipPath parameter is a filesystem authority. | Core `types.ets:233`; Next design:1414. |
| Stage allocation | Fresh owned random stage bound to caller/receiver/session/token/generation. Cancellation must clean partial allocation or return ownership for cleanup. | Core `types.ets:148`, `:234`. |
| Archive read | Copy granted URI to the stage, return bounded entry inventory/bytes without extracting. Reject links and validate canonical files/digests before materialization. | Core `types.ets:152`; Next design:1418. |
| Preparation I/O | Every promise settles only after actual I/O quiesces, including cancellation. Do not race a stop promise against live I/O. | Core `types.ets:154`. |
| Finite input | Supply explicit finite input and EOF. Never use inherited/global stdin. Any supported overlay stays inside projectRoot. | Core `types.ets:139`, `:158`. |
| Runtime start | Return a stop handle synchronously before asynchronous native start. Own completion, actual native cancellation and every active call. | Core `types.ets:131`, `:237`. |
| Runtime stop | Report runtimeStopped/resourcesReleased only after actual completion/join/destruction. Failed or uncertain stop keeps the slot/lease held. | Core `types.ets:121`; receiver host stop lifecycle. |
| Stage release | Idempotent uncancelled release of URI/input/stage. Settle after actual cleanup. Never remove user project paths. | Core `types.ets:160`. |
| Output grant | Independent receiver-owned data, Studio-only read grant, persisted epoch/deadline, fixed 900000 ms TTL. Revoke/delete at expiry; no reset on restart. | Core `types.ets:215`; Next design:1436. |
| Ability destruction | Invoke host.dispose and preserve outstanding stop ownership until settled. Valid retained output grants are independent of runtime/input cleanup. | Core `receiver_host.ets:43-49`. |

The input ceilings remain 256 KiB/64 files, bounded paths, 4 KiB stdin and the
existing timeout range. Output grants remain at most 32 MiB/64 files. Do not
import Android's larger limits into OHOS. Foreground delivery remains one final
callback with bounded text, not Android JSONL streaming.

### Native execution boundary and existing behavior

`native/miri_adapter/src/compiler_boundary.rs:251-254` explicitly rejects
`for_toolchain` on every host except Android arm64/x64. Both additive
snapshot-run and explicit-root analysis constructors call it
(`src/lib.rs:570`, `:974`). Shipping those symbol names in an OHOS library does
not make them usable there.

The legacy run path creates `EmbeddedFileSystem` (`src/lib.rs:620`) and uses
its existing argv behavior (`:634`). Old analysis derives a source-parent root
in the legacy boundary. Those paths do not implement the reviewed snapshot/
exact-argv/explicit-root toolchain semantics. Do not bypass the new constructor
failure by falling back to the editor runner.

An OHOS additive boundary needs its own reviewed host flags, root/entry
ownership policy, snapshot/argv/output semantics, native bridge and real
negatives. Existing OHOS run/fs/analysis/debug suites remain preservation
requirements. Adding the receiver is within the task's feature scope. Changing
existing editor startup, filesystem capability, source-parent semantics, old
constructors, UI/defaults, limits, signing or release behavior is a separate
shared behavior change requiring the user's approval. The coordinator should
obtain source-policy approval for the new OHOS native slice before assigning it.

## Files found

| File | Purpose |
| --- | --- |
| `ohos/entry/src/main/ets/entryability/EntryAbility.ets:18` | Existing Flutter entry, window setup, sharing and picker integration to preserve. |
| `ohos/entry/src/main/module.json5:7` | Existing mainElement/Ability declaration. No receiver declaration was present in this read. |
| `ohos/build-profile.json5:7` | Existing compatible SDK 5.1.0(18), HarmonyOS runtime, target 6.1.1(24). |
| `toolchain/capabilities.json:15` | Sole maintained OHOS empty profile. |
| `tool/ci/app_build.py:53` | Existing SDK distribution pin 26.0.0.821 and archive SHA-256. |
| `tool/ci/app_build.py:1184` | Reviewed APP build derived from Flutter's full HAP build configuration. |
| `native/miri_adapter/src/compiler_boundary.rs:251` | Current Android-only additive toolchain root admission. |
| `android/toolchain/prepare_inputs.py:317` | Existing actual Core canonical capability check, for reuse of invocation contract only. |

## External references and related specs

- Core at `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`: receiver v1 source,
  synchronizer, `tool/interop/compile_receiver_arkts.sh`, and
  `tool/interop/arkts_fixture/entry/src/main/ets/entryability/CompileContractAbility.ets`.
- Next at `67b384e0be946af43796852ceb920f15ee0b5c42`: exact task design
  sections 11-12 and `ohos/entry/src/main/ets/interop/StudioInterop.ets`.
- OpenHarmony fixed caller source:
  `https://raw.githubusercontent.com/openharmony/ability_ability_runtime/7ac9d0eba2f0ae1b933c7f1b6b1075f2e3373582/services/abilitymgr/src/utils/update_caller_info_util.cpp`.
- `.trellis/spec/guides/cloud-only-workspace.md`: hosted-only execution,
  coordinator ownership, preservation and evidence separation.
- `.trellis/spec/backend/native-runtime.md`: legacy runtime/ABI behavior,
  stop-before-destroy, packaged byte verification and separate OHOS device gate.
- `.trellis/spec/backend/github-app-builds.md`: approved Core wave, exact
  runtime producer selection, typed no-sign and HAP/APP preservation.
- Task `prd.md`, `design.md`, `implement.md`: feature scope, empty-profile
  rule, Core/Next receipts and user approval boundaries. Role-isolated context
  JSONL files were not read.

## Caveats / Not Found

- No accepted OHOS device firmware/build identity, signing/install receipt,
  authenticated Studio-to-Rust callback result, URI grant/expiry result or
  Rust receiver native execution result was supplied or established here.
  Coordinator/platform owner must collect them through a permitted hosted
  device route. Local/shared physical-device execution is not authorized by
  this cloud-only task.
- The current SDK distribution pin exists. It is not the device firmware pin.
  Core's real ArkTS fixture uses locked SDK/tools 26.0.0.105/26.0.0.821 and
  API26. That proves neither Rust API18 compatibility nor installed firmware
  caller/grant behavior. Preserve existing Rust compatible/target SDK values.
- Actual pinned SDK APIs for own token/version lookup, durable URI grant
  creation/revocation, monotonic epoch recovery and cleanup still require
  source/header review in the platform implementation slice. No values or
  firmware pins are guessed here.
- Core rejects an absent action descriptor at `request_codec.ets:235-236`,
  before createStage/startRuntime. The current host catches decoder errors
  and emits `bad_request` at `receiver_host.ets:98-100`. A test must assert the
  actual pinned host behavior, not invent an unavailable error code. A desired
  shared error-mapping change belongs to the Core owner.
- The concrete ancillary-system-Want parameter mapping decision above is
  unresolved. Resolve it from the pinned platform key definitions plus a real
  ordinary startAbility Want, then retain strict unknown protocol rejection.
- No source sync, canonical generation, ArkTS compile, helper test, native
  build, installation or device check was run. No Git operation or CI control
  was performed. This report does not establish ALL-DONE or availability.
