# Cross-app amendments 2 and 3: Rust exact-object acknowledgment

FROZEN, 2026-12-03. ACK covers the two immutable contract revisions below.
No Rust-specific contract conflict was identified in their changed boundaries.
This is documentation only: rollout remains first, and no cross-app code,
Core pin, workflow or availability declaration is changed by this acknowledgment.

## 1. Exact source identities

Read with `git show`, `cat-file`, `ls-tree` and direct-parent `git diff` from
`E:/MyNewProjects/Temp/qflistudio-next-toolchain-contract-20261202`.
The checkout and HEAD changed concurrently; neither worktree bytes nor its
moving HEAD were used as contract authority. Paths below are relative to
`.trellis/tasks/12-02-cross-app-toolchains/` in `qflistudio-next`.

| Identity | Amendment 2 | Amendment 3 |
|---|---|---|
| Freeze commit | `9e74ae678acf87573700161c38bc83e4aa09334f` | `2ceb001003b4185b01544242116bb7fb0d07e1e4` |
| Direct Git parent | `c9cfcb3e77b80dde481ce4f7d5a69670f7e599ce` | `0e3f1840bbf97266cf994bf5931ac84abb039bf8` |
| Commit tree | `e391109c521c14dfa3cb44170e73fe20e1899d10` | `955b127c01062245a3a503662d47c18d7f39b80c` |
| Contract predecessor | `a22773e89f6a04bfcb3006342c10da84fd1217cb` | `9e74ae678acf87573700161c38bc83e4aa09334f` |

**Parent correction:** `a22773e` is amendment 2's contract predecessor, not its
direct Git parent. The inspected parent objects retain the prior contract's
design/implementation blobs. Each freeze changes design, implementation plan
and its new review receipt relative to its actual direct parent.

| Frozen source path | Amendment | Git blob | Bytes |
|---|---|---|---:|
| `design.md` | 2 | `e791debc8f9518009ba3b412461cce8ca1244cae` | 105241 |
| `implement.md` | 2 | `fcd808d3917857a0b98220f04ae64ec35d1a2fd2` | 48277 |
| `research/amendment2-review-receipt.md` | 2, retained in 3 | `a0fff24a642f63771d6c7be473492423150f9fc8` | 2274 |
| `design.md` | 3 | `8117175f49c174d190b340e29d4851a4bc8dba34` | 107009 |
| `implement.md` | 3 | `c5eb251fbd2a0a9fbdd7443fd0b24914a45c1d77` | 49165 |
| `research/amendment3-review-receipt.md` | 3 | `7951d79782a3588fe0dfbd55ae4dfed562cceaa8` | 1854 |
| `research/capability-canonical-vectors.json` | 3 | `e08296014837f5095f462db3e62af126d8a6bb85` | 2458 |

The canonical-vector path is absent at amendment 2. Its exact amendment-3
blob already exists in amendment 3's direct parent; the freeze adopts it,
not a newly generated fixture. Receipt 3 lines 6-14 identify reviewed draft
`862a2323f2a27b413744545d5d94bb309caf1f67` and Core source questions
`dd5b62c60427d42f3314f73f8fc22ef5e17cec1c`; neither is a green implementation pin.

## 2. Changed boundaries Rust must consume

### Amendment 2: parser and project snapshot

Sources: design blob `e791deb` lines 554, 574-620 and 674-720;
implementation blob `fcd808d` lines 565-569 (A37-A41); review receipt lines 8-20.

- Keep lease `longVersionCode` a canonical positive decimal string, at most
  `9223372036854775807`. Reject zero, leading zeros, signs and numeric coercion.
- Separate untrusted request/envelope/lease rejection from correlated semantic
  errors. Preaccept failure emits no stdout/JSONL, one fixed bounded stderr
  diagnostic and exit 2 without action side effects. Once correlation is valid,
  emit `accepted` before semantic errors. Fraction/exponent tokens in integer
  fields become `bad_request`, not rounded integers or strings.
- Validate `entry` in UTF-8 bytes, not character count: at most 240 bytes;
  reject absolute/drive paths, colon, backslash, controls, empty/dot/dot-dot
  components and links. Search-only ancestors must work while final regular-file,
  ownership and no-follow confinement checks remain intact.
- Next owns the complete per-run snapshot, including unsaved edits and required
  relative dependencies. Android ceilings are 33554432 decoded bytes, 4096
  regular files, 64 path components including filename, and 240 UTF-8 path bytes.
  SDK/assets have separate inventories. Rust consumes the staged root and must
  not escape into the mutable workspace. Outputs/HOME/TMPDIR stay separate;
  snapshot/assets leases survive until real process and stream cleanup.
  This is cooperating-component race control, not hostile same-UID isolation.
  OHOS input limits remain unchanged.

### Amendment 3: canonical bytes and request distinctions

Sources: design blob `8117175` lines 147-170, 191-209 and 691-745;
implementation blob `c5eb251` lines 96-101 and 573-575 (A42-A44);
review receipt lines 16-35.

- Follow recursive canonical string spelling, Unicode-scalar key order and
  decoded-duplicate rejection. No Unicode normalization, BOM or final LF.
  Use Core's canonical codec; do not substitute a platform serializer's defaults.
- `queryModes` is required/nonempty/unique for query and forbidden for other
  actions. Rust run/analyze descriptors must therefore omit it; this adds no
  Rust query capability.
- Lease ABI must equal the running driver's compiled ABI before `accepted`.
  Merely recognizing either supported ABI is insufficient.
- Valid escaped NUL in semantic entry/argv strings survives JSON syntax parsing
  but receives correlated `bad_request` after `accepted`. Invalid correlation
  fields remain preaccept failures; capability-document NUL remains forbidden.
- The vector blob contains four authored positive primitives (expected lengths
  35, 27, 48 and 41 bytes) and seven rejection inputs. It is not a complete
  capability document. Its lengths/hex/digests were read as authored text here;
  no codec, vector or expected digest was executed or independently validated.

Amendment 2 remains cumulative. Preview HTTP ownership, receiver Ability-name
provenance, C++ link-time ELF assets, prior-artifact mappings, signature-member
classification and preserved-binary acquisition are not approved by these receipts.

## 3. Rust ownership remains narrow

Amendment-3 design lines 22-38, 61-103, 315, 671-675, 1130-1136 and 1419;
implementation lines 356-404 retain Rust's owned files: `android/toolchain/`,
`toolchain/capabilities.json`, its generated resources/manifest, the OHOS
`interop/` source copy and runtime adapter, `.github/release-artifacts.json`
and `app-installers.yml` producer integration.

A real separate-child PIE bridge may reuse the Miri session C ABI. Candidates
remain Miri source run and actual nonexecuting compiler-backed analyze; neither
amendment authorizes `rustc`, `cargo` or artifact compile. Preserve Android app
`com.azurekiln.qfli.rustcore` and OHOS `com.azurekiln.qfli.rust`; the separate
extension is `com.azurekiln.qfli.rust.toolchain`. Its single universal APK uses
both Android ABIs and selector `qfli-toolchain-rust-android`, with
`packages/qfli-toolchain-rust-*-android-arm64-x64.apk`.

Next retains discovery/snapshot/supervisor ownership; Core retains codecs,
catalog/registry and shared OHOS lifecycle. Rust must not fork those contracts.
Unproved profiles/commands stay unavailable. This report does not re-audit or
close the implementation gaps recorded in `cross-app-amendment1.md`.

## 4. Unmet pins and acceptance boundary

- **Core S3:** neither freeze supplies a passing, merged S3 implementation SHA
  or its final Dart API receipt. Both implementation plans line 50, and
  amendment-3 lines 358-361, require that fixed input for integration. Rust
  commit `3970a86e7f820348864d6418f01cf55c8338beda` still pins
  `8e031313ffc8d531c5a6b4d131f721f35da04c86` at
  `.github/workflows/app-installers.yml:42` and `app-quality.yml:24`.
  This ACK neither replaces that pin nor authorizes a CORE_REF wave.
- **Next gate:** `.github/workflows/android-toolchain-gate.yml` is absent from
  both exact freeze trees. A contract freeze is not the reviewed green `nextSha`
  required by design amendment 3 lines 1563-1566. Actual workflow/action,
  verifier, generator/test-plan and test-catalog pins plus hosted evidence remain
  implementation-receipt inputs (lines 1554-1561, 1634-1644).
- Candidate -> gate -> promotion remains same-run/same-attempt with direct
  outputs, original candidate members preserved, API29 and real x86_64 16 KiB
  probes, authenticated receipts and later central signing. No example pin,
  research receipt, native-only build or existing product APK satisfies this.
- No current CI, Core-main or later Next-main status was queried. Missing pins
  here mean unmet in the inspected source/receipt set, not a claim about unseen
  concurrent work. Both source review receipts expressly exclude implementation,
  device, signing and release acceptance evidence.

Read-only Git-object inspection plus this sole report write completed the ACK.
No product code, other reports or `icon/` were changed. No vectors, tests,
builds, lint, syntax checks, installs, downloads, CI queries/control or Git
writes were performed. Rollout remains the active implementation priority.
