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
