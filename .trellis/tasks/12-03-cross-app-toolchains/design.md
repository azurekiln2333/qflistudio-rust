# Design and change boundary

The current product contains a cdylib Miri adapter loaded in-process and no
cross-app Android module or OHOS receiver. Add a real PIE child entry point,
an independently built pure Android module and strict packaging integration.
Retain the editor app and its exact runtime provenance.

## Independent implementation

The contract-owned path is `android/toolchain/`. Use isolated Gradle settings
there so root Flutter project evaluation does not run. The module consumes
verified staged inputs for both ABIs and generated contract resources; it must
reject missing or inconsistent inputs rather than manufacture payloads.
Version name is semantic pubspec version without build metadata; the positive
numeric build code remains separate. No release route is advertised until the
candidate/gate/promotion integration has real pins and passes its required gate.

The native wrapper reuses `native/miri_adapter/qfli_miri.h`. A private native
request parser must meet the frozen acceptance and semantic boundary exactly;
capability canonical generation remains Core-owned. Inspect available source
reuse and dependency choices before authoring the wrapper. The native compiler
FileLoader currently supports only verified OHOS flag layouts. Android needs
an explicit descriptor-relative safe-read implementation with authoritative
NDK header evidence and real hosted negatives. Do not enable Android by simply
removing host_supported rejection or altering the existing OHOS limits.

Analysis has no explicit project-root field today; the implementation decision
must handle nested entries and sibling modules without broadening read roots.
Native cancellation is cooperative; the driver/Next supervisor must enforce a
total process deadline and confirmed cleanup. Do not infer streaming stdin.

## Ownership

- Coordinator: task/spec integration, commits, pushes, PRs, pin adoption and CI.
- P4: `android/toolchain/`, its report and the scoped Cloud test-discovery step.
  After module freeze, P4 owns the additive adapter header, `src/lib.rs`,
  `src/compiler_boundary.rs`, new `toolchain_abi_test.c` and ABI report.
- P5: `native/toolchain_driver/`, `scripts/toolchain_driver_build.py`, its tests
  and the native driver plan. P5 owns the single driver receipt/verifier used
  by the module. No edits to the rollout checkout.
- P2: independent module helper review, then the sole versioned
  `toolchain/capabilities.json` source and its repository-delivery regression.
- P3: rollout evidence ledger, frozen after handoff; then independent native
  request-parser source review. No concurrent ownership of implementation.

Next reviewed Rust proposal commit
`c94f9d136b759efb95d6cfd35e9bdeecc7c637ce`, sections 2-9 of
`research/native-driver-plan.md`, against frozen Next `2ceb001` and its exact
design blob. Its source-level ACK authorizes the additive explicit-analysis
root, isolated snapshot-run/argv/output APIs and Android descriptor boundary.
It does not change the wire or establish native/device execution. Existing
ABI-1 layouts, old symbols/source-parent behavior and OHOS limits stay intact.
Implementations must deliver the plan's real hosted negative tests. The
coordinator subsequently adopted official amendment 4 at
`bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`; its exact objects and decoded
opaque-ID rules are recorded in `research/amendment4-adoption.md`. This does
not change the ABI/root proposal or turn its source ACK into execution proof.

The coordinator subsequently read and adopted official amendment 5 at
`67b384e0be946af43796852ceb920f15ee0b5c42`, design blob
`40c81bc0e2da3c9339ecaab8c0069627d92c637a`. Its adoption record is
`research/amendment5-adoption.md`. The existing Android request parser must
enforce the decoded package grammar and 3..223-byte bounds before acceptance.
Catalog membership and installed identity remain Next-owned checks; source
adoption does not establish A46 execution or any additional capability.

## Receipt dependencies

Core S3 accepted merge is `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
The user authorized its Rust consumer pin wave on 2026-12-04; see
`research/core-ref-wave-20261204.md`. The two application workflows adopt that
exact SHA. Rust compatibility still requires their own hosted results.
Next gate/uploader/verifier implementation pins requested from w6D:p1 remain
outstanding. Continue independent implementation while tracking those receipts.

No edits in sibling repositories, no production signing and no claims that a
contract receipt establishes execution. Code/spec/negative tests must stay in
the same reviewed change. Hosted runs establish actual support.
