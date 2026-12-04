# Android compile-gate Windows log serialization fix

## 1. Decision and ownership

**READY for independent source review; all new executable validation is UNRUN.**
The reported failure is caused by final Windows text newline expansion after
the shared logger has bounded its redacted UTF-8 tail. It is not an ELF,
compiler, C-suite or Android runtime failure. A gate-owned wrapper now saves
that already-redacted diagnostic with LF bytes before the existing size/hash
check. The accepted byte ceiling is unchanged. No log is truncated to hide a
bound violation and no command error is converted into success.

Authorized task: `.trellis/tasks/12-03-cross-app-toolchains`, in progress.
Assigned worktree:
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Only these paths were written in this slice:

- `scripts/android_toolchain_gate.py`
- `scripts/test_android_toolchain_gate.py`
- `.trellis/tasks/12-03-cross-app-toolchains/research/android-gate-log-fix.md`

`tool/ci/ci_support.py` was read only. No workflow, API/CLI signature, native
source, producer-selection rule, device controller, probe, task pointer or
other owner's file was edited. The prior fixture-path report remains frozen
at SHA-256
`99372672eb1adfa5e943aa5b0072a663c579075ed21ce91c8d6baffedc35c252`.
No watchdog/UI interaction or model switch occurred. PI environment reports
provider `newapi`, model `gpt-6.1-sol`; no fallback was requested or used.

## 2. Failure evidence supplied by the coordinator

- Source: `40a491e5ac7571cceeaef668d45d947637d1d70b`.
- GitHub run: `47384245795`.
- Windows job: `145220251813`.
- Supplied job locator:
  <https://github.com/azurekiln2333/qflistudio-rust/actions/runs/47384245795/job/145220251813>.
- Test: `BoundedDiagnosticsTests.test_real_logger_redacts_and_bounds_mocked_compiler_output`.
- Baseline assertion: `scripts/test_android_toolchain_gate.py:674`.
- Supplied actual failure: `AssertionError: 2169488 > 2162688`, where the
  ceiling is `LOG_LIMIT + 65536`.
- The coordinator reported the failure in both full 419-case and focused
  36-case discovery.

Those run/job observations are the coordinator's supplied evidence, not fresh
CI queries by this worker. No run, job, log archive, artifact or status was
requested or changed here. No post-fix hosted result exists in this report.

## 3. Source diagnosis before edits

### 3.1 Exact baseline sources

All three baseline sources were read in full before the fix. Baseline HEAD was
`40a491e5ac7571cceeaef668d45d947637d1d70b`.

| Path | Baseline Git blob | Baseline saved raw SHA-256 |
| --- | --- | --- |
| `scripts/android_toolchain_gate.py` | `d57b05ba4418bb6b7a29e5c7fe7008bd6c0c21e4` | `19a8258761f9f08b3963bc7af9214e633f1c44b66bc72fc78487b077161655f2` |
| `scripts/test_android_toolchain_gate.py` | `8b0692fa6cb843bbf07f00e4a70e9681d04971b2` | `7709e766658560a7dc701a3aecee86f2b91310d4c8379bbcc8b0552162268972` |
| `tool/ci/ci_support.py` | `c1a02c84c8ea64c849a03091c92555fb65a7e54e` | `833aed6f406398e3b0b611d39e325f6212c8305422986d9507607a660b056ea2` |

### 3.2 Data flow and failing boundary

1. The gate imports the shared `ci_support.run` directly at baseline
   `android_toolchain_gate.py:21`. Its compile command wrapper invokes that
   exact function at `:283`, then hashes the saved log with the existing
   `identity(..., LOG_LIMIT + 65536)` on success and failure (`:284-288`).
2. Shared `LOG_LIMIT` is `2 * 1024 * 1024` (`ci_support.py:22`).
   `bounded_log:212-238` opens raw compiler output in UTF-8 text mode, redacts
   complete diagnostic lines, counts **encoded UTF-8 bytes** (`:235`) and drops
   whole oldest lines until the retained tail is at most LOG_LIMIT (`:236-237`).
   Reading text uses universal-newline decoding, so Windows CRLF becomes LF in
   that returned string.
3. `run:246` constructs a command heading outside the retained-tail budget.
   After command completion or timeout, `:261-263` flushes the raw stream,
   obtains that bounded redacted tail, then calls
   `log.write_text(heading + output, encoding="utf-8")` without explicit newline
   behavior. On Windows, each LF is written as CRLF. That adds bytes **after**
   the count which proved the tail was bounded.
4. The baseline regression calls the actual shared logger and mocks only the
   subprocess (`test_android_toolchain_gate.py:660-676`). Its returned string
   still meets the LOG_LIMIT assertion, but its saved file exceeds the gate's
   unchanged `LOG_LIMIT + 65536` allowance. The old test is correctly exposing
   a real serialization gap; a fixture-only threshold adjustment would hide it.
5. In production compile orchestration a similarly enlarged saved file also
   reaches `identity`'s bounded reader and fails. The compile CLI itself is
   deliberately Linux-only, so this Windows helper failure is not evidence
   that a real Android clang invocation failed. Nonetheless the portable
   gate-owned diagnostic boundary should not depend on host newline expansion.

### 3.3 Exact byte accounting for the reported fixture

This is arithmetic from the source text and supplied failure, not a local
execution or a regenerated log.

| Item | Bytes / count |
| --- | ---: |
| LOG_LIMIT | 2,097,152 |
| One `ordinary compiler diagnostic` line including LF | 29 |
| Redacted final sensitive line including LF | 37 |
| Retained ordinary lines | 72,314 |
| Returned redacted tail: `72,314 * 29 + 37` | 2,097,143 |
| `Command: ['fixture-clang']` heading including two LFs | 28 |
| Correct LF-encoded full log | 2,097,171 |
| Tail LF count, including the sensitive line | 72,315 |
| Additional CR bytes on final Windows write, including two heading LFs | 72,317 |
| Windows saved file: `2,097,171 + 72,317` | **2,169,488** |
| Existing allowed full-log ceiling | **2,162,688** |
| Excess | 6,800 |

The exact match to the supplied 2,169,488-byte failure identifies the newline
boundary. The raw temporary stream's own Windows newline behavior is not the
final-byte guarantee: bounded_log reads and bounds decoded text again, and the
final text writer then expands it a second time at the publication boundary.
Redaction has already happened; this is not a secret scanner or UTF-8 counting
failure and not permission to increase the bound.

## 4. Narrow implementation and invariant preservation

The root defect physically lives in shared `ci_support.run`, outside this
assignment. The authorized gate-owned repair does not copy its process runner,
redactor, tail retention or exception policy.

`android_toolchain_gate.py:21` aliases the same import as `_run`. New
`run:59-73` retains the exact prior callable signature:

```text
run(command, log, *, cwd=ROOT, env=None, timeout=3600)
```

Its behavior is deliberately small:

1. Apply the existing GitHub-hosted guard **before** entering finalization, so a
   refused local invocation cannot rewrite a preexisting log.
2. Delegate the same arguments to the actual shared `_run`, returning its exact
   text without trimming, re-redacting or accepting a different process status.
3. In `finally`, if the shared runner produced a log, read that regular/no-link
   file through the existing bounded, stability-checked `read_bytes` helper.
4. Permit at most `2 * (LOG_LIMIT + 65536)` **transport read headroom**, since
   final CRLF encoding can add at most one CR per existing LF byte. This is a
   read bound, not a larger accepted diagnostic budget.
5. Replace only CRLF byte pairs with LF. Require the resulting complete saved
   diagnostic to meet the **same** `LOG_LIMIT + 65536` byte ceiling. A truly
   oversized canonical log or transport fails; do not trim its content, drop
   the heading, enlarge the ceiling or turn it into successful diagnostics.
6. Write those complete bytes with `Path.write_bytes`, avoiding a second
   host-dependent text conversion. Existing compile success/failure identity
   checks now bind those saved canonical bytes (`:302,304`).

The shared runner still owns hosted execution, raw capture, redaction before
retention, console protection, timeouts and nonzero command failures. A normally
serialized failure keeps its original RuntimeError and message; the wrapper's
finally path does not suppress it. A serialization/read/write/bound failure
remains a failure, not a success with missing diagnostics. Byte replacement
acts only on an already-redacted diagnostic, never compiler inputs, signed or
hash-pinned payloads, SDK inventories, source fixtures or runtime bytes.

No public signature, CLI, report schema, native argument, ELF predicate, header
check or workflow changed. The existing compilation fixtures still patch the
same `gate.run` seam. There is no new launcher, timeout policy or dependency.

### Shared-owner follow-up, not edited

A shared owner can fix the original newline boundary directly at
`tool/ci/ci_support.py:263`, for example:

```text
log.write_bytes((heading + output).encode("utf-8"))
```

The alternative explicit `newline="\n"` text write needs its supported Python
version reviewed. Neither change was made here. A shared fix affects every
`ci_support.run` consumer, saved log sizes/hashes and Windows line endings, so
it requires its own shared-owner regressions and hosted helper validation.
The gate's existing full-log allowance still needs to reject a genuinely
oversized command heading; changing shared serialization alone does not create
an unbounded heading allowance. Other shared-run users are not repaired by this
scoped gate wrapper. Do not claim a repository-wide logger repair.

## 5. Authored portable regressions — UNRUN

`BoundedDiagnosticsTests.logger_patches:660-672` keeps the actual shared runner
and redactor. It mocks subprocess execution and console/annotation emission,
then forces the final `Path.write_text` to use CRLF on **every** hosted helper
OS. Without the gate-owned serialization repair, the original assertion fails
on this forced Windows path on any host. A Linux runner can no longer mask the
Windows publication defect merely by using LF natively.

| New source location | Assertion and boundary |
| --- | --- |
| `test_real_logger_redacts_and_bounds_mocked_compiler_output:674-695` | Original near-limit fixture, exact unchanged ceiling, complete heading+returned-text byte equality, no CR, no token, visible redaction and actual size/hash identity of saved bytes |
| `test_real_logger_preserves_timeout_and_nonzero_status_with_redacted_log:697-720` | Near-limit newline-heavy real logger output on timeout/nonzero, exact original error messages, retained diagnostics/redaction and bounded LF bytes in the finally path |
| `test_real_logger_bounds_short_and_multibyte_lines_after_crlf_serialization:722-735` | One-byte LF lines exercise worst-case expansion; multibyte snowman+LF lines prove byte rather than character behavior and intact UTF-8 output |
| `test_gate_logger_hosted_guard_preserves_existing_log_before_delegation:737-747` | Refused local guard neither delegates nor reserializes an existing CRLF log |
| `test_gate_logger_rejects_genuinely_oversized_bytes_without_truncation:749-761` | Canonical size `limit+1` and transport size `2*limit+2` fail, leave original file unchanged, and never become accepted truncation |

The owner-header helper test remains after these regressions. All real compiler,
Git, native and subprocess execution remains mocked in helper fixtures. These
sources are not a native compilation or Android/device observation.

Source inventory adds three `test_` methods to the previous focused 36, giving
an expected **39** focused methods before platform-specific skips. That is an
authored count, not a discovered/run/pass result. The supplied full suite's
419 count would change by three for this slice alone; other active owners can
change the integrated discovery scope independently.

Coordinator-hosted validation, not executed here:

- Focused `test_android_toolchain_gate.py` discovery on Windows, Linux and macOS.
- Full helper discovery on the same OS matrix; retain actual discovered/run/skip
  counts and exact source/run/job identities.
- Existing real Android arm64 and x64 compile-only legs remain separate evidence
  requirements. This source fix does not establish either result.

Independent review should confirm the wrapper is reached by both actual gate
command error/success paths, the canonical bound is unchanged, failure messages
survive and genuinely oversized logs are still rejected. Read-only source
review cannot make these pending hosted checks pass.

## 6. Saved diff and source identities

Saved code bytes at this handoff:

| Path | Bytes | Raw SHA-256 |
| --- | ---: | --- |
| `scripts/android_toolchain_gate.py` | 20,308 | `b297d7f0f6103fa7d36d8c45e5e580e55a284213aa30945584702d93cf21690e` |
| `scripts/test_android_toolchain_gate.py` | 44,543 | `ed50dc333feb9e7f1d208d25243a67aecf0522e88aa0b4d300861837e596b495` |
| Untouched `tool/ci/ci_support.py` | unchanged | `833aed6f406398e3b0b611d39e325f6212c8305422986d9507607a660b056ea2` |

Read-only diff inventory for the two authorized code files: gate **17 insertions,
1 deletion**; tests **79 insertions, 10 deletions**. The only product behavior
addition is the small gate-owned serialization wrapper. Source hash identities
above are raw saved bytes, not final Git commit/blob claims. Git warned of
future LF-to-CRLF working-copy conversion on these paths; coordinator capture
must verify committed/retrieved raw-byte identities, as the existing source
receipt code already requires, rather than silently relabeling a hash.

No local tests, syntax checks, lint, analyzer, build, compilation, installation,
dependency restore, archive/artifact download or artifact generation ran. No
Git writes, CI controls/polling or watchdog/UI actions ran. Local activity was
source reads, allowed source edits, read-only Git diff/status/object inventory
and raw file hashes. Another owner's dirty paths were preserved.

The report's own raw SHA-256 is supplied separately to avoid self-hashing.
READY means saved source for independent review, not hosted validation success.
