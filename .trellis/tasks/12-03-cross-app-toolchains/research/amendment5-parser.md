# Amendment 5 native request-parser handoff

Status: READY for coordinator source capture and GitHub-hosted validation.
This is a source implementation handoff, not a hosted PASS.
Date: 2026-12-04 (Asia/Shanghai). Worker: Herdr `w6C:p2`.
Observed environment: `PI_MODEL=gpt-6.1-sol`, `PI_REASONING_LEVEL=max`.

## Authority and owned delta

Read `implement.jsonl`, then the task PRD, design and execution plan before
implementation. Read the frozen Next Git objects, not moving checkout text:

| Frozen identity | Exact object |
| --- | --- |
| Amendment 5 commit | `67b384e0be946af43796852ceb920f15ee0b5c42` |
| Design | `40c81bc0e2da3c9339ecaab8c0069627d92c637a` |
| Implementation plan | `cc147c9026accc8ce5632305d81b9c73c28178cc` |
| Amendment 5 review receipt | `2a0be7a9317f6caf8ad8f40047a21e12ffec86a0` |

The inspected amendment-4-to-5 diff changes the package boundary in design
section 6.3 and adds implementation A46 / section 10. Design lines 741-775
separate decoded grammar, identity, correlation and semantics. Lines 781-815
retain strict JSON parsing and accepted-before-semantics ordering. Design
lines 216-241 retain amendment 4's distinct opaque-ID boundary.

All writes are under
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203` and only:

- `native/toolchain_driver/src/request.rs`.
- `.trellis/tasks/12-03-cross-app-toolchains/research/amendment5-parser.md`.

The starting Rust HEAD is
`79b5e994fe78c0c172b5ff467ca31022b3f7041a`. Starting parser Git blob is
`e1691f0730120864e5f1011869d5b69c1e7f17fc`; starting raw-byte SHA-256 is
`fc24f2464ed2a4bfdb77cbac2e1807077705c3bda38c95381e2839d969299ef9`.

## Small behavior gap and implementation

The independently reviewed parser already rejected non-ASCII, empty or
non-letter-leading segments and required at least two complete dotted
segments. It lacked an explicit decoded package byte bound.

At `request.rs:290-302`, retain that complete ASCII segment validation and add
`(3..=223).contains(&value.len())` before it. `decode_node` has already decoded
JSON strings; Rust string length counts UTF-8 bytes. The comment states the
exact fullmatch grammar:

```text
[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+
```

The guard returns the existing `PreAcceptError::InvalidLease` through
`decode_lease` at `request.rs:266-280`. It adds no dependency, wire field,
version, error code, profile, canonicalizer, catalog check or normalization.
There is no per-segment/DNS cap, keyword blacklist or lowercase-only rule.

Only 190 lines are added to the parser: three explanatory comment lines, one
production guard and 186 lines of additive test helpers/vectors. The ten
existing parser test functions and their vectors are unchanged.

## Authored A46 coverage

Eight additive `request::tests::a46_*` functions cover the owned portable
request boundary. They are authored source, not executed results:

| Source lines | Test function | Required regression |
| --- | --- | --- |
| 506-521 | `a46_accepts_minimum_segments_and_all_frozen_extension_ids` | `a.b`, mixed case, digits/underscore, keywords and all eleven exact frozen extension IDs |
| 524-545 | `a46_bounds_decoded_bytes_without_dns_segment_or_release_record_caps` | 3/200/201/222/223 accept; 224/256 reject; either long segment allowed; 112 segments within 223 bytes allowed |
| 548-576 | `a46_decodes_escapes_before_matching_counting_and_preserving_identity` | Literal/escaped envelope equality; decoded case preserved; entirely Unicode-escaped 222/223 accepted and 224 rejected |
| 579-590 | `a46_rejects_invalid_segments_and_nonpackage_opaque_punctuation` | Empty/dot/segment-start errors; slash, backslash, colon, quote and other package-invalid punctuation; no percent decoding |
| 593-610 | `a46_rejects_controls_spaces_and_unicode_over_the_complete_decoded_name` | Every U+0000..U+0020 and DEL at start/interior/end; trailing CRLF; accents, combining scalars, CJK, full-width letters/dot, U+2028/U+2029, supplementary Unicode, NBSP and BOM |
| 613-630 | `a46_rejects_escaped_invalid_characters_and_surrogates_in_the_correct_phase` | Explicit JSON escapes cannot bypass package checks; valid surrogate pairs fail the ASCII lease grammar; unpaired surrogates remain invalid Unicode |
| 633-649 | `a46_rejects_missing_wrong_type_and_duplicate_package_members_preaccept` | Missing/null/numeric/boolean/array/object names; literal and decoded escape-equivalent duplicate member keys |
| 652-679 | `a46_keeps_different_valid_leases_and_later_semantic_failures_correlatable` | Exact complete lease/session preserved for different valid packages; case variants distinct; empty profile still unsupported; numeric and semantic NUL errors remain correlated; invalid package still preaccept despite unsupported action |

The new tests call `parse_envelope`, not just the private predicate. Their
positive and negative expected results distinguish the existing behavior from
the missing byte ceiling. No boundary-name APK installation is needed to test
this portable grammar.

## Preserved stages and other owners

Source tracing, without edits, finds:

1. `driver.rs:244` requires successful `parse_envelope` before creating the
   event writer or entering `admitted`.
2. `main.rs:19-21` uses the unchanged fixed raw-stderr diagnostic and exit 2
   on preaccept failure. `request.rs:16` remains caller-independent and LF-ended.
3. `driver.rs:208` emits accepted with `envelope.lease()` before semantic
   validation at line 210 and before native admission.
4. `events.rs:63-67` copies the validated decoded package and other lease fields
   into accepted without replacing the package with the Rust extension ID.
5. The new source tests check the exact lease handed to that existing writer.
   They do not claim to execute the writer, child or host correlation harness.

Next retains catalog/host exclusion, installed-package identity and snapshot
rechecks before launch. Host/Core retains accepted-lease mismatch handling and
cleanup. A valid different package is lexically correlatable, not authorized
work. Later action/owner failures keep the existing correlated error codes.

Amendment 4's decoded visible-ASCII opaque-ID rules for engine/archive/artifact
IDs remain untouched. Those fields are not package names, and their punctuation
must not be restricted by this package predicate. No runtime, ABI, module,
capability or canonical-generator source is changed. The existing cross-app
spec already states the adopted A46 contract; no spec amendment is necessary.

## Frozen header-chain preservation

The four files from
`496ed15b9fb32ad2bd5fdbb7e2dd4455ed069b17` are unchanged by this handoff.
Read-only Git comparison against that exact commit reports no delta for them.
Their raw-byte SHA-256 inventory is:

| Frozen file | SHA-256 |
| --- | --- |
| `scripts/ci_native_runtime.py` | `57c9ff65bd90fa76ba202ac47b2b3c53fd5197e0a4c918eeb3841c8f44536596` |
| `scripts/test_ci_native_runtime.py` | `9a85ec49e63b8ee17bffa77de645e9e8eda7654da925af356ad13f5579eb7568` |
| `tool/ci/app_build.py` | `ea59533a228fc32beb6c58754bf7a5e20a19dd0fb857ed98088b0f008efc6f6d` |
| `tool/ci/test_app_build.py` | `514150f576207880d879a41b8123282258c1c54723272080aa451cddeeead683` |

## Source identity and outstanding validation

Raw-byte SHA-256 of the READY parser:
`2a77144e8a82edfcc628c14177e0ab6608afd72af613aa150eb84e13893ea62f`.
The coordinator receives the report's own hash separately to avoid a
self-referential identity.

The existing `.github/workflows/toolchain-driver-checks.yml` hosted library
suite must discover and execute all eighteen parser tests, including the
eight A46 functions, at the coordinator's published exact source revision.
Run the full suite rather than replacing the original vectors with an A46-only
filter. Record checkout/source SHA, run ID, attempt, compiler/lock identity and
actual job/test outcomes. No hosted run for this delta is claimed.

Real preaccept child stdout/stderr/exit/side-effect assertions, exact accepted
event echo, Next catalog/identity/correlation stages, native ABI/descriptor
execution, API 29 / x86_64 16 KiB probes and release acceptance remain their
separate hosted gates. Source tracing here does not close them.

Local work was source reading/editing, read-only Git/text/hash inventory and
Herdr coordination. No local build, test, syntax check, formatter, analyzer,
linter, install, dependency restore or download ran. No Git write, CI control,
artifact acquisition, deletion or other worker's file edit ran. The coordinator
owns review, Git publication and hosted validation.
