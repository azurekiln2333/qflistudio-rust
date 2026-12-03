# Hosted driver parser bootstrap

Source implementation is ready for coordinator review. Hosted execution is
pending publication. This record reports no passing run.

## Change boundary

The standalone parser has real Rust unit tests and no committed standalone
Cargo.lock at this slice. Existing Python helper discovery does not execute
those Rust tests. Add one hosted Ubuntu job that prepares the existing pinned
minimal compiler, generates a reviewable candidate lock in runner scratch,
and executes the parser tests offline. Changes are limited to the new
`.github/workflows/toolchain-driver-checks.yml` and this report.

The coordinator owns publication, run inspection and lock adoption. P5 owns
the crate, lock preparation helper and helper regressions. P4 owns the native
adapter/header slice. Concurrent source edits remain under their ownership.

## Reused source interfaces

| Source | Interface used |
|---|---|
| `scripts/ci_native_runtime.py` | `Runner(work, output)`, `Runner.toolchain(host, reference=False)`, `Runner.run(...)` |
| `scripts/miri_build_support.py` | Existing `compiler_identity` verification through `Runner.toolchain` binds Rust version and commit |
| `scripts/toolchain_driver_build.py` | `prepare-lock --toolchain <absolute-toolchain> --work-root <fresh-scratch>` and `command_environment(work, toolchain)` |
| `native/toolchain_driver/src/request.rs` | Actual `request::tests::*` lexical/correlation/semantic corpus |

`Runner.toolchain('x86_64-unknown-linux-gnu', reference=False)` uses the
existing minimal rustup recipe without compiler-private metadata. It checks
the pinned host, Rust version 1.98.1 and compiler commit
`48a229ceaefd4985c50990b14116b6d856af0985`. The workflow also retains actual
`rustc -vV` output in the compiler-identity log. No setup action or bootstrap
recipe is invented.

P5 froze these scratch paths for the workflow: `WORK/source/Cargo.lock`,
`WORK/cargo-home` and `WORK/target`. Both preparation and tests use the owner
`command_environment` API so offline tests use the prepared Cargo cache. The
test environment retains the selected toolchain's library path.

The initial helper fetched the adapter manifest, whose `../miri` path source
is absent from this checkout. P5 corrected that prerequisite before workflow
integration: seed the scratch standalone crate from the reviewed adapter
lock, run standalone `cargo metadata --no-deps`, verify every resulting
registry source/version/checksum against the baseline, then `cargo fetch
--locked` and `cargo metadata --locked --offline`. The workflow calls this
corrected owner CLI. It does not fetch the adapter manifest or require Miri
source for parser tests.

## Hosted job contract

- Run ordinary `pull_request` events targeting main with default merge checkout.
  Run main pushes that change this workflow, native sources, scripts or app helpers.
- Require `GITHUB_ACTIONS=true`, `RUNNER_ENVIRONMENT=github-hosted` and
  `HEAD == GITHUB_SHA`. Keep `contents: read`, disabled persisted checkout
  credentials and the repository's existing immutable action pins.
- Require the parser crate/source, baseline lock, bootstrap helper, driver
  helper and Python regression file before execution. Missing rustup, linker
  driver, dependencies, imports or test discovery fails the job.
- Run `test_toolchain_driver_build.py` explicitly. Preserve pipeline failures.
- Generate the candidate lock in fresh `RUNNER_TEMP` scratch. The helper prints
  `BEGIN REVIEWABLE native/toolchain_driver/Cargo.lock` and its matching
  `END REVIEWABLE` marker around the actual Cargo-generated source.
- Run actual `cargo test --lib --locked --offline -- --list --format terse`.
  Require nonempty `request::tests::*` discovery, then execute the same library
  suite with `--include-ignored --nocapture`. Require unchanged lock bytes.
- Retain source/run/attempt metadata, helper/bootstrap/compiler/test logs,
  candidate Cargo.lock and its SHA-256 on GitHub for 14 days under artifact
  `toolchain-driver-parser-diagnostics`. No artifact download or repository
  auto-commit is part of this workflow.
  Print the candidate hash before parser execution and the result metadata
  after success so the coordinator can review them through hosted logs.

All compiler/cache/test output stays below `RUNNER_TEMP`. The artifact contains
diagnostics and lock source, not compiler caches or Android package outputs.

## Evidence boundary and adoption

The job name is `Hosted parser bootstrap`; its successful result status is
`parser_bootstrap_passed_not_release_gate`. Tests use a generated candidate
lock under `--locked --offline`. This establishes parser regression behavior
for those logged candidate dependency bytes. It does not establish a committed
standalone-lock release build.

The coordinator must inspect the generated lock text, commit the reviewed
standalone Cargo.lock and run the real committed-source release build gate.
P5's `build` path already requires the committed driver source/lock/header
identities before actual dual-ABI builds. The bootstrap does not relax that
requirement or manufacture a driver receipt.

Native ABI/descriptor execution, the genuine PIE driver, declared action
behavior, API 29, x86_64 16 KiB pages, Next-UID signer/gate checks, packaging,
promotion and signing remain separate acceptance evidence. Parser and helper
success leaves `runtimeExecuted=false` and `deviceExecuted=false`. Capability
profiles remain unchanged.

## Validation record

Local work was source reading, read-only Git inventory, Herdr API coordination,
and edits to the two assigned files. No local build, tests, syntax checks,
linters, dependency preparation, downloads, artifact generation, Git writes
or CI control ran. Source review is not a hosted validation pass.

After publication, the coordinator records checkout SHA, run ID, attempt, job
conclusion, candidate-lock SHA-256 and test count from the real hosted job.
Failure logs must be inspected and corrected before this check is accepted.

## 2026-12-04 hosted lock source capture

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

The earlier `metadata --no-deps` preparation description above records the
initial slice. Run `47201917950` exposed that it did not produce the required
resolved lock. P5 removed that flag while retaining exact lock validation.
Successful run `47213875797` used the corrected full standalone resolution.

This capture supplies reviewed hosted-generated source for coordinator
commit. The source-file copy has not established committed-lock builds or
driver/device execution. The coordinator must publish it and inspect new
exact-source hosted validation before accepting the committed lock gate.
Local work for this capture was GitHub metadata/log inspection, immutable Git
source reading and the two authorized source/evidence edits. No local Cargo,
test, syntax, lint, build, dependency installation or Git/CI write ran.
