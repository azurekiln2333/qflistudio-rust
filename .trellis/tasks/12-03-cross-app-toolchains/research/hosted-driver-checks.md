# Hosted driver committed-lock validation

Status: SOURCE READY for coordinator review; committed-lock hosted validation
is **UNRUN**. Publication permission is pending. The historical candidate-lock
runs below retain their original scope and do not validate this new path.

## Change boundary

The reviewed standalone Cargo.lock is already delivered and committed. Normal
PR checks must test that exact crate and lock, not regenerate a candidate from
the adapter lock. Changes in this slice are limited to
`.github/workflows/toolchain-driver-checks.yml` and this report. P5 separately
owns the reusable staging/validation helper and its regression suite.

Keep the ordinary PR trigger, default merge checkout, pinned toolchain,
helper regressions, existing job/artifact/log names and false runtime/device
flags. No driver receipt, capability, package, runtime or device interface is
changed. The coordinator owns review, publication and hosted execution.

## Reused source interfaces

| Source | Interface used |
| --- | --- |
| `scripts/ci_native_runtime.py` | Existing `Runner`, `Runner.toolchain('x86_64-unknown-linux-gnu', reference=False)` and `Runner.run(...)` |
| `scripts/android_toolchain_gate.py` | Existing raw producer `capture_source(ROOT)` for checkout/input/workflow/run evidence, including ordinary fork merge producers |
| `scripts/toolchain_driver_build.py` | P5-agreed `capture_driver_source(ROOT)`, `stage_source(ROOT, work, expected=expected)`, `verify_staged_source(ROOT, source, expected)` and unchanged `command_environment(work, toolchain)` |
| `native/toolchain_driver/src/lib.rs` | Actual parser and private Linux-x64 driver/events/paths/process/runtime library tests |

The P5-coordinated API captures one frozen in-memory `DriverSourceIdentity`.
It holds resolved root, commit, crate tree, immutable input-object tuples and
frozen file records. Each file record provides crate-relative path, mode,
blob, size, SHA-256 and raw bytes. Do not JSON-serialize the entire identity.
Use its `Cargo.lock` row for published lock evidence. Reuse the same captured
identity throughout the job; never recapture a mutated staged tree as expected.

`stage_source` takes an existing work directory below RUNNER_TEMP and refuses
an existing `work/source`, linked/overlapping inputs or inventory drift. Cargo
cache and target outputs stay at `WORK/cargo-home` and `WORK/target`, outside
`WORK/source`. The workflow creates a fresh mode0700 work directory. Other
helper callers may already have NDK flag probes in their own work directory.

The existing minimal toolchain recipe stays unchanged: Rust `1.98.1`, commit
`48a229ceaefd4985c50990b14116b6d856af0985`, without rustc-dev/private Miri
metadata. Retain the selected toolchain's actual `rustc -vV` log and library
path. No replacement bootstrap, dependency pin or compiler installation recipe
is introduced by this slice.

## Exact proposed hosted behavior

1. Require the committed standalone lock as well as crate sources, the adapter
   reference lock, producer guard, pinned-toolchain helper and helper tests.
2. Execute `test_toolchain_driver_build.py` through the existing explicit
   helper step; retain its log and propagate pipeline failure.
3. Capture raw producer identity and P5's committed-source identity before
   dependency preparation. Both require raw HEAD/GITHUB_SHA and committed Git
   input checks; neither applies the narrower release consumer source context.
4. Prepare the existing pinned toolchain and stage a byte-identical committed
   crate with `stage_source(..., expected=expected)`. Keep its committed lock.
5. Use the same source, Cargo cache, target directory and selected toolchain
   for these commands, with `cwd=source`:

   ```text
   cargo fetch --locked --manifest-path WORK/source/Cargo.toml
   cargo test --lib --locked --offline --manifest-path WORK/source/Cargo.toml -- --list --format terse
   cargo test --lib --locked --offline --manifest-path WORK/source/Cargo.toml -- --include-ignored --nocapture
   ```

6. Before every Cargo command, call `verify_staged_source` against the original
   frozen identity. Call it again from `finally` after every command, including
   failed commands. Also recheck raw producer evidence and exact lock bytes.
   Mutation is a failure, not a new input or a reason to regenerate a lock.
7. Require nonempty `request::tests::*` discovery. Run the full library suite,
   including private modules and ignored tests, without a parser-only filter.
   Report parser and complete-library discovery counts/lists separately.
8. Preserve `toolchain-driver-parser-diagnostics` for 14 days. Keep source/run/
   attempt metadata, source-input evidence, helper/compiler/fetch/list/test logs
   and a copy of the already committed lock. No cache or executable is uploaded.

The job key/name and `parser-bootstrap.log` / `parser-bootstrap.json` paths
remain for continuity. The new result status is
`committed_lock_tests_passed_not_release_gate`, not the historical candidate
bootstrap status. Its fields identify committed lock hash/blob/size, crate
commit/tree/input objects, checkout/run/attempt, parser/library counts and
`runtimeExecuted=false`, `deviceExecuted=false`.

## Candidate generation and release boundary

The explicit `prepare-lock --toolchain ... --work-root ...` API remains a
separate hosted candidate-generation operation. It may seed the adapter graph
and emit full reviewable source markers. Normal PR committed-lock tests no
longer call it. No candidate generation, lock recapture or another lock commit
is required for the already delivered lock.

Release `source_context`, `driver_source_record`, `verify_driver_build` and
schema-1 `native-driver-build.json` remain unchanged. The parser producer path
admits ordinary fork merge checkouts under raw Git guards; this neither admits
fork artifacts to downstream consumers nor changes release source policy.

Committed-lock library tests establish only their actual hosted compile/test
result. Genuine dual-ABI PIE builds/ELF checks, native ABI/descriptor execution,
Android API29/ps16k execution, Next-UID/signers, packaging, promotion and signing
remain separate gates. Capability profiles are not changed.

## Current validation record

**UNRUN:** no new hosted execution or passing result is claimed for this slice.
After publication is authorized, record exact checkout/source SHA, run ID,
attempt, compiler/lock identities, helper count, parser count, full library
count and actual job conclusions. Inspect and fix failures before acceptance.
Local work is assigned source edits, source/Git/hash inventory and Herdr API
coordination only. No local build/test/syntax/lint/analysis, installation,
restore, download, Git write or CI control ran.

## 2026-12-04 historical hosted lock source capture

Run `47213875797`, attempt `1`, completed successfully on the GitHub-hosted
Ubuntu 24.04 runner. Job `144638104543` (`Hosted parser bootstrap`) passed
20 driver-helper tests and all 10 parser tests, with zero failed or ignored
parser tests. Its event was ordinary `pull_request` for PR 5 in
`azurekiln2333/qflistudio-rust`.

The run head was `577e349220fe07f27e0a34f94e8b47956eefad8a`. The actual
checked-out and reported source was merge commit
`601a69163598bc702578dcd733baeae07cc7453e`, whose immutable Git commit API
parents are ordered as follows:

1. Base `0d3c6f9bbaf87825feda8e1ba3f38fc833d63a20`.
2. Head `577e349220fe07f27e0a34f94e8b47956eefad8a`.

These identities agree with the run's PR metadata. Checkout logs selected
`refs/remotes/pull/5/merge`; the hosted `HEAD == GITHUB_SHA` guard passed.
The compiler log reports Rust `1.98.1`, commit
`48a229ceaefd4985c50990b14116b6d856af0985`.

The actual `BEGIN REVIEWABLE native/toolchain_driver/Cargo.lock` through
`END REVIEWABLE native/toolchain_driver/Cargo.lock` log interval supplied
the new versioned source file. Capture removed only GitHub job/step/timestamp
prefixes and the enclosing markers. The source uses UTF-8, LF lines and a
final LF. No artifact was downloaded or opened.

Hosted log SHA-256 for the captured Cargo.lock:
`4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711`.

The lock has one standalone root (`qfli_toolchain_driver` `0.1.0`) and
12 registry packages. Source reading compared every registry package's name,
version, source and checksum with the committed adapter lock, blob
`9247ce11add390f96c29b3ec5a5fd1521a09d685`. GitHub's exact merge contents
API and the run-head Git object identify that same baseline blob. The direct
pins remain `serde 1.0.228`, `serde_json 1.0.149` and `libc 0.2.186`; all
registry entries retain the reviewed crates.io source and checksums.

The historical candidate helper initially used `metadata --no-deps`.
Run `47201917950` exposed that it did not produce the required resolved lock.
P5 removed that flag while retaining exact lock validation.
Successful run `47213875797` used the corrected full standalone resolution.

At that historical capture, the coordinator still needed to commit the
reviewed source and establish a committed-lock gate. That delivery is now
complete: commit `1a7d6e8dc84821308234b79af36a489554fc2daa`, lock blob
`5e4ae9401105fb3d2f1756c70db34b3594202d29`, 2862 bytes, SHA-256
`4a44fc41c89f4d3eeaf23e8d64571724e628f88a9ddec21c9bf532b4ff09c711`.
The starting source for this workflow change, `9d7a80d1d7174a3635525dfef2fcde69419daac3`,
retains that exact blob. Do not recapture or regenerate it for this task.

The historical candidate run does not establish committed-lock builds or
native/device execution. The new committed-source path above remains UNRUN.
Local work for the original capture was GitHub metadata/log inspection,
immutable Git source reading and the two authorized source/evidence edits.
No local Cargo, test, syntax, lint, build, dependency installation or Git/CI
write ran for that capture.
