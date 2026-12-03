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
- P4: `android/toolchain/` and the module design/validation report only.
- P5: native driver/boundary design report first; source ownership follows the
  reviewed file/interface plan. No edits to the rollout checkout.
- P2/P3: continue rollout helper/OHOS and overall CI respectively until green.

## Receipt dependencies

Core S3 merged green SHA, exact generator/receiver API and authorized CORE_REF
wave have been requested from w6A:p1. Next gate/uploader/verifier implementation
pins have been requested from w6D:p1. The starting Core pin stays
`8e031313ffc8d531c5a6b4d131f721f35da04c86` until the coordinated update.
These are implementation prerequisites, not reasons to stop independent work.

No edits in sibling repositories, no production signing and no claims that a
contract receipt establishes execution. Code/spec/negative tests must stay in
the same reviewed change. Hosted runs establish actual support.
