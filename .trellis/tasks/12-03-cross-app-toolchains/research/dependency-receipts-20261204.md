# Dependency receipts — 2026-12-04

## Decision

**Core S3 is accepted and merged green. Rust dependency adoption remains blocked.**
There is no authorized Rust `CORE_REF` wave in the inspected receipts. Actual
Next supervisor, Next-app-UID execution, reusable gate, harness, uploader-wrapper
and release-verifier green implementation pins remain undelivered.

Keep Rust `CORE_REF` at `8e031313ffc8d531c5a6b4d131f721f35da04c86`.
Keep frozen Next revision 1 amendment 5 at
`67b384e0be946af43796852ceb920f15ee0b5c42`.
This report adopts no dependency, contract or capability change.

## Inspection boundary

- Active Rust task: `.trellis/tasks/12-03-cross-app-toolchains`.
- Rust source anchor: `79b5e994fe78c0c172b5ff467ca31022b3f7041a`.
- Core accepted implementation: `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
- Core acceptance receipt: `0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`.
- Next observed GitHub main: `5fd42d5127c22d735603470436127cfd6da31e37`.
- Latest receipt inspection: `2026-12-04T05:43:31Z`.

Read exact committed Git objects from the existing Core/Next repositories and
worktrees. Read GitHub PR, commit, branch and Actions run/job metadata. Do not
interpret mutable worktree text, schemas, examples or an unrelated successful
workflow as acceptance. No artifacts were downloaded or opened. No local build,
test, analysis, lint, syntax check, dependency installation or product execution
ran. No sibling files, Git/CI state or owner messages were changed. The only
authorized authored file is this report; the coordinator owns publication.

## 1. Accepted Core S3 receipt

Repository: `azurekiln2333/qflistudio-core`.

- PR: <https://github.com/azurekiln2333/qflistudio-core/pull/5>.
- Final PR head: `552f57d416fb63e03f598b2da5f467275d46752f`.
- Accepted merge: `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
- Merge time: `2026-12-04T02:46:20Z`.
- Durable acceptance-receipt commit:
  `0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`.
- Receipt path:
  `.trellis/tasks/12-03-cross-app-toolchains/research/accepted-merge-receipt.md`.
- Receipt Git blob: `2adbaa469ba2178c3a903ff133572d4a7ddf1ad5`.

The receipt commit is a direct child of the accepted merge and changes only
planning/documentation. The tested implementation is the merge SHA, not an
inferred test pass at the later documentation commit. Receipt lines 3–6 bind
source contributions, final PR head and accepted merge. PR checkout was
synthetic; do not substitute PR head metadata for the actual checkout identity.

### Exact merge-SHA hosted results

Both runs are attempt **1**, event `push`, and head
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`. GitHub reports completed/success.
The earlier inventory independently read all job conclusions; the immutable
acceptance receipt records the same counts and job identities at lines 14–18.

| Workflow | Run | Outcome |
| --- | --- | --- |
| `core-check` | [47254204593](https://github.com/azurekiln2333/qflistudio-core/actions/runs/47254204593) | **9/9 success** |
| `core-consumer-check` | [47254204633](https://github.com/azurekiln2333/qflistudio-core/actions/runs/47254204633) | **2/2 success** |

| Core job | Job ID | Conclusion |
| --- | ---: | --- |
| `check` | 144777262008 | success |
| `interop-contract` | 144777261819 | success |
| `interop-arkts` | 144777261962 | success |
| canonical path | 144777261994 | success |
| legacy path | 144777262076 | success |
| relocated path | 144777261913 | success |
| missing App negative | 144777262007 | success |
| invalid Java negative | 144777262019 | success |
| screenshots | 144777261598 | success |
| official consumer | 144777261710 | success |
| OHOS consumer | 144777262098 | success |

Final-head PR runs `47248193691` (`core-check`) and `47248193725`
(`core-consumer-check`), both attempt 1, also concluded success. Merge-SHA
results above are the acceptance anchor.

### Accepted scope and retained provenance

The Core receipt records 28 generation/synchronization tests and 152 production
receiver tests at line 16. Lines 22–28 record these immutable result identities:

- Canonical `CORE-SOURCE-MANIFEST.json`: `sourceRevision` equals the accepted
  merge, source path `interop/ohos/receiver/v1`, 10 files, manifest SHA-256
  `075d71ab737c731414a804c094583484210efeb0ddd045df2e9f045a68c497de`.
- Separate `receiver-sources.json` staging SHA-256:
  `fb1537c447835a96bb7095f599299727ad903556eb969726662a2c0e35405909`.
- Genuine ArkTS fixture: tools `26.0.0.821`, SDK `26.0.0.105` / API 26,
  Node `v24.14.1`, `BUILD SUCCESSFUL`.
- Unsigned fixture HAP SHA-256:
  `50d4e511ee9823d731327ab1c30a9e5ed87b6e8e779103ee82ea08af84575231`.

These provenance/compiler values are attributed to the committed Core receipt;
this inventory did not download artifacts to recompute them. Hosted Core source,
synchronization, Dart, receiver behavior, ArkTS compilation and consumer smoke
acceptance are established. Platform/device execution remains separate.

### Exact implementation interfaces

The following blobs are present at accepted merge
`97cad7ed134f6f9f3f1dae00a1a4a51586b4a524` and unchanged at receipt commit
`0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`:

| Path | Git blob |
| --- | --- |
| `lib/interop/interop_capabilities.dart` | `67825f688f1d397e3a4e37a4b9b5fd81dc066c43` |
| `tool/interop/canonicalize_capabilities.dart` | `a9f3e0142a5f57e4af02c98962518e3eb7b9d5dd` |
| `tool/interop/sync_ohos_receiver.py` | `b7d499d16ea0d674107c3cc73b2a9c3fc18872dd` |
| `interop/ohos/receiver/v1/index.ets` | `62f0c3a3214425ee484a56d99327452a7b4cb8c7` |
| `interop/ohos/receiver/v1/receiver_host.ets` | `87ad926e9e96639639d7738ed10bf7b14dca38cf` |

The updated guide `docs/interop-toolchains.md` at the receipt commit is blob
`33a4e9dde9e6b2bd7a05b060b010b55f5329d44d`. Its lines 90–114 describe the
production capability CLI, lines 210–224 define
`createInteropReceiverHost(ports: ReceiverPorts)`, and lines 308–331 define
exact-commit receiver synchronization and provenance. Receipt lines 10–12
confirm canonical capability bytes and the 64-byte lowercase hexadecimal digest
have no trailing LF; only receiver `CORE-SOURCE.sha256` has a trailing LF.

### No CORE_REF wave authorization

**The accepted Core merge is not authorization to advance Rust's dependency.**
The acceptance receipt explicitly states at line 30 that it does not authorize a
dependency pin wave. The updated guide at lines 5, 39 and 351 keeps dependency
approval separate. Core PR #5 also explicitly says that it does not authorize a
consumer pin wave. No authorizing Rust wave is supplied by these receipts.

Rust source `79b5e994fe78c0c172b5ff467ca31022b3f7041a`,
`.github/workflows/app-installers.yml:41–42`, requires a brain-authorized wave
and retains `8e031313ffc8d531c5a6b4d131f721f35da04c86`.
Core receipt line 30 separately excludes OS identity injection, URI grants,
runtime stop, preview lifetime, device execution, signing and release promotion.

## 2. Next: green foundations, missing actual execution/gate pins

Repository: `azurekiln2333/qflistudio-next`.

- PR #3 final head: `546585cd5322d8a0c91334b25cd809505b249e7f`.
- Merge: `fc60974438fef2786dfeb0095722c29a091c869c`.
- Observed main: `5fd42d5127c22d735603470436127cfd6da31e37`.
- Merge-SHA host tests/APK assembly: run `47240291476`, attempt 1, success;
  jobs `144729823471` and `144739542657`, both success.
- Merge-SHA descriptor/JNI/ABI checks: run `47240291406`, attempt 1, success;
  job `144729823795`, success.
- Merge-SHA App installers: run `47240291459`, attempt 1, success.

Changes from that merge to observed main are research Markdown only. PR #3's
body explicitly excludes toolchain availability and actual Next-UID execution.
Existing green jobs do not establish the missing runtime/release gates.

### Immutable remaining-gap evidence

At Next `5fd42d5127c22d735603470436127cfd6da31e37`:

| Path under `.trellis/tasks/12-02-cross-app-toolchains/` | Git blob |
| --- | --- |
| `research/native-supervisor-implementation-plan.md` | `c40521f0d93618ce6bf4456093170b786c660426` |
| `release-gate/next-gate-contract-draft.md` | `63d5e5dc721ffe712c5d24d4488fe153bf89f51d` |
| `design.md` | `40c81bc0e2da3c9339ecaab8c0069627d92c637a` |

The supervisor plan's lines 39–50 identify missing supervisor launch,
observation, kill/reap/drain, executable target and channel integration. Lines
273–277 distinguish existing JVM tests/APK assembly and descriptor/JNI tests
from running Next-UID/two-APK acceptance. Lines 284–305 require actual app-origin
execution on x86_64 API 29/4096-byte pages and API 35+/16384-byte pages, all
advertised actions, cleanup observations and immutable candidate/gate receipts.
These remain required, not delivered execution results.

The observed committed workflows contain only agent UI, Android host tests,
Android snapshot-native checks and App installers; no reusable toolchain gate
is delivered. The host workflow blob is
`9810d2ce82996c738ba3b76a93af3e2aee5896fc`; its lines 148–202 run JUnit and
assemble a debug APK. The snapshot-native workflow blob is
`141a26723772a4642805d5d594eb41660ea39377`; lines 61–120 run Linux descriptor
cases and cross-compile/check Android libraries, not an app-origin UID gate.

The gate contract's lines 3–13 adopt record shapes only. Lines 568–576 require
actual workflow, upload-wrapper, attestation and verifier pins, generated plan
and test-source hashes, hosted tamper/writer checks and API29/16-KiB probes.
The frozen design's lines 1628–1635 explicitly label example pins synthetic.
No actual green Next harness/uploader/verifier pin can be derived from them.

## 3. Accepted classifier transport is not Next gate acceptance

The exact Next transport receipt is committed at
`f7e41b09b0816bfc15ac87f89d82c7b9b87cc369` and retained at observed main:

- Path: `.trellis/tasks/12-02-cross-app-toolchains/research/public-classifier-transport-receipt.md`.
- Git blob: `f4f1b0716dace7641661a80c7ff999cef11aa3b0`.
- Public source: `azurekiln2333/qflistudio-signing-tools` at
  `a41ff44c81426da2fd8f0ace5d152984e6bbad8c`.
- `scripts/android_signing.py` blob:
  `e67af3ffe94ace80e3a53cfe587f4355929f9ec0`.
- `scripts/VerifiedJarMetadata.java` blob:
  `9303eae8579e2c4beab91a93c64c49a9612d5e15`.

Receipt lines 17–22 bind the public source pair unchanged to reviewed central
classifier `3ae0f5b7648df0f3585cbdbb6fb2243b135383d2`. Lines 35–42 record a
successful `central/public-classifier` status and central PR run `47188227945`,
attempt 1, source `9aa4bf5755a84293d8cc6d6923b6404bf226f0ea`.

Lines 59–61 identify the separate central durable receipt:
`qflistudio-release@e0c0a6df8ae179d497943aab9cf7881677101232`, path
`.trellis/tasks/12-02-toolchain-signing/research/public-classifier-transport-receipt.md`,
blob `5626e8ea883d83751b6d6d7ad2935fdeae66bfe7`. They record central run
`47213773775`, attempt 1, head `faa8f501992469467b38a23f7a8d6203f7db71a2`,
with all three jobs successful. These central facts are attributed to the
immutable Next receipt, not a newly executed classifier or artifact inspection.

**Exclusion:** Next receipt lines 28–31 say raw ZIP-member inventory is not the
canonical `apk-entry-inventory/1` digest. Lines 44–48 and 65 explicitly exclude
Next UID/process proof, APK/device gates, canonical payload-inventory acceptance,
signed release and release eligibility. Accepted classifier transport supplies
neither the missing Next gate/uploader/verifier receipt nor authorization to
adopt the separate canonical ZIP adapter.

## 4. Outstanding prerequisites

1. An explicit authorized Rust `CORE_REF` wave selecting the accepted Core SHA.
2. The actual Next supervisor implementation and app-origin two-APK UID,
   action, deadline/cancellation, reap/drain and resource-retention evidence.
3. Immutable reusable-gate/harness, generated test-plan/catalog,
   uploader-wrapper, attestation-writer and verifier pins with their hosted
   acceptance receipts and same-run/attempt candidate/gate/promotion bindings.
4. Rust consumer-specific source synchronization, packaging, runtime/device,
   signing and release evidence after separately authorized integration.

Core source acceptance closes the former missing merged-green S3 evidence.
It does not close any of the four prerequisites above. No pin or availability
state changes in this report. The runtime ABI source review requested after
this report's freeze is a separate read-only review, not dependency acceptance.
