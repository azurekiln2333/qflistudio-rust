# Android candidate SONAME failure: source and hosted-log diagnosis

## Verdict

**Confirmed failure: installed native basename and a non-null ELF DT_SONAME
disagree during module input verification. No APK or execution acceptance.**

The source-level naming break is the producer's unconditional Cranelift backend
rename without a corresponding ELF identity adjustment:
`scripts/build_rustc_host.py:473-474` copies the Cargo artifact to
`librustc_codegen_cranelift-1.98.1.so`. Both Android producer logs explicitly
report that versioned backend path. Subsequent producer packaging and candidate
staging preserve that basename and the original bytes. The module rejects any
non-null SONAME different from the installed basename.

**Leading offender, inferred rather than printed:**
`jniLibs/arm64-v8a/librustc_codegen_cranelift-1.98.1.so`, manifest kind `shared`,
producer role `backend`. An unversioned `librustc_codegen_cranelift.so` SONAME is
the leading explanation for the renamed Cargo artifact, **not an observed
SONAME value**. The x86_64 producer uses the same versioned naming recipe.

The exact failed relative path and actual SONAME are not printed in the job
log; exposing both in the existing rejection diagnostic on a hosted runner
would settle them without weakening the check. Do not report the inferred
filename/SONAME pair as a readelf observation or an exact artifact finding.

## Scope and method

- Task: `.trellis/tasks/12-03-cross-app-toolchains`, already in progress.
- Worktree: `E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
- Sole authored path: this new report. No implementation, fixture, workflow,
  task pointer, shared helper, native ABI, default, UI or other owner's file
  was edited. Other workers and `icon/` were preserved.
- Read the loaded task PRD/design/implementation/check context and cloud-only
  policy. Read source and immutable Git objects; inspect GitHub metadata and
  plain-text job logs with read-only `gh api` calls. Logs were streamed to the
  tool output, not saved as files. No artifact archive was requested.
- No local tests, syntax checks, analyzer/linter execution, builds, dependency restoration,
  installation, artifact generation/download, Git writes, CI controls or
  polling. No watchdog interaction or fallback. Environment exposes provider
  `newapi` and model `gpt-6.1-sol`; `max` remains the requested thinking setting,
  not an independently exposed environment measurement.

This is source/log diagnosis and a repair proposal, not an executable PASS.
The earlier gate-log review and commit `dae27c7` are separate and are not
repeated or relabeled here.

## 1. Immutable source and hosted identities

Candidate:

- Run `47384245937`, attempt `1`, workflow `.github/workflows/app-installers.yml`.
- Job `145254805871`, `Android toolchain diagnostic candidate`, conclusion
  `failure`; started `2026-12-04T18:06:32Z`, completed `19:31:03Z` that day.
- API head: `40a491e5ac7571cceeaef668d45d947637d1d70b`.
- Actual checkout in the job log:
  `2be08ec814cace3638eec835a5e771b3f4571608`, PR #5 merge of that head into
  `a3540e61dbeae1032a50574fffcca47fcb857cf6`.
- Native selection printed by the candidate binds producer run `47384245700`,
  attempt `1`, to that same merge checkout using verified PR merge parents and
  exact native/scripts/workflow input objects.
- Input manifest digest passed to module preparation:
  `ba6169921f23001ea80d893ce9a36a1642cc986ef5b1c4e86aceda2a197492c7`.
- Capability digest:
  `6fff7ba8018476d21315432acec9dd17a0735353ee3fe1b85658098aef1f48e8`.

The merge object is absent from this local object store. It was not fetched.
The GitHub Git-tree/contents APIs establish that the relevant tested-merge
blobs equal the locally available immutable head blobs below. Scoped read-only
Git diff also found no working-copy differences from that head for these
reviewed implementation/fixture files.

| Path | Exact tested-merge/head Git blob |
| --- | --- |
| `android/toolchain/prepare_inputs.py` | `40bf4e42b2c78823cf52bcf60e1ac95d104b9ffc` |
| `android/toolchain/test_prepare_inputs.py` | `73c7619d4bd3111958451e9d8e66cc0fa59627e4` |
| `scripts/build_rustc_host.py` | `52df8ce45729324d681e8170de8221ab0e786c0b` |
| `scripts/package_miri_runtime.py` | `4a7df5c28117b61a7595fec5c940865e06a74f13` |
| `scripts/toolchain_driver_build.py` | `a05cc0c41735d8f525db8c8b143dd95bb18c9faa` |
| `scripts/build_miri_adapter.sh` | `9a66efb8e2376cda365dbacc4bb73781b5138944` |
| `scripts/ci_native_runtime.py` | `fc7b77eafc78bf801676293b1eb607ec2d43b8bc` |
| `tool/ci/toolchain_android.py` | `a353c8ab845b181b92144147f63140c7f26b9537` |
| `tool/ci/app_build.py` | `d7b556f3dc1fc038ab9a003fe02660e905dccadd` |
| `scripts/test_build_rustc_host.py` | `29581819fa7cb022c91db6713d96b34d9f2e4724` |
| `tool/ci/test_toolchain_android.py` | `bb6c702d2fb5e06b72967ef2ae2a7a1de2e5f705` |

## 2. Direct hosted-log findings

The exact candidate job-log API response establishes:

1. At `19:28:10Z`, the resolver selected native producer `47384245700` and the
   original `native-runtime-android-arm64` / `native-runtime-android-x64`
   artifacts. Runtime selection and the job's runner-side archive retrieval
   succeeded. No such archives were downloaded by this reviewer.
2. At `19:30:59.9390346Z` and `19:30:59.9393057Z`, the captured driver-build
   output records two successful release-profile compilations of
   `qfli_toolchain_driver`. The pipeline then invokes module preparation.
   These are compilation observations, not Android execution observations.
3. At `19:30:59.9409569Z` onward, the traceback reaches
   `prepare_inputs.py:592` (`verify_native`), `:441` (`verify_elf`), then `:267`:
   `require(observed["soname"] in (None, path.name), ... )`.
4. At `19:30:59.9414859Z`, the exception is exactly
   `RuntimeError: ELF SONAME differs from its installed basename`.
   Neither `path`, `abi`, `kind` nor `observed["soname"]` is included.
5. APK binding is skipped. Source ordering places the failing preparation
   before Gradle APK assembly. The uploaded diagnostic reports are not proof
   of an APK, static APK audit, signing, device execution or availability.

Native producer job logs separately establish the producer's backend names:

| Job | Hosted log timestamp on 2026-12-04 | Reported backend suffix |
| --- | --- | --- |
| `145222815690` / android-arm64 | `17:43:46.1212141Z` | `runtime/lib/rustlib/aarch64-linux-android/codegen-backends/librustc_codegen_cranelift-1.98.1.so` |
| `145222815865` / android-x64 | `17:47:14.9552596Z` | `runtime/lib/rustlib/x86_64-linux-android/codegen-backends/librustc_codegen_cranelift-1.98.1.so` |

They also report `libqfli_miri.so` adapter output and completed native packaging.
Neither producer log prints the backend's actual DT_SONAME.

A one-time producer jobs API read confirms all six jobs of `47384245700` are
`success`: shared MIR data, Android arm64/x64, OHOS arm64/x64 and iOS arm64.
The final iOS job completed at `19:27:54Z`. That producer success does not negate
the later consumer SONAME rejection.

The user separately supplied that quality run `47384245996` exhausted its
120-minute producer wait just before producer completion. That different run
was not queried here and is not diagnosed as a SONAME or driver-build failure.

## 3. Producer -> manifest -> copy -> verifier

### Producer and native manifest

`scripts/build_rustc_host.py:428-475` builds the Cranelift crate using Cargo's
reported native artifact, then copies it to the versioned runtime destination
at `:473-474`. The function does not inspect the artifact SONAME, relink it for
that destination or rewrite its dynamic identity. Its native Rust flags at
`:369-375,435-442` add the target linker and ORIGIN search path, not an explicit
versioned backend SONAME.

`scripts/ci_native_runtime.py:274-277` passes the recorded backend path to
`package_miri_runtime.py --codegen-backend`.

`package_miri_runtime.py:202-209` queues that exact basename with role `backend`.
`:230-239` checks relocatable dependency names and compiler-record hashes, but
not a library's own SONAME against its chosen installed name. `:430-437` sets
`path = name` and records name/path/role/size/sourceSha256/sha256 in
`nativeLibraries`. `copy_verified_native:316-320` preserves and checks bytes.
The manifest does not publish an independently observed SONAME field.

### Candidate copy and installed manifest

`tool/ci/toolchain_android.py:229-235` derives each destination name from the
verified producer `nativeLibraries[].path`, copies it unchanged into
`jniLibs/<abi>/<name>`, and emits manifest kind `shared`. There is no consumer
rename or ELF mutation here. `finalize_manifest:271-287` adds only the two new
PIE drivers, then sorts all rows by `(abi, file)`.

`tool/ci/app_build.py:602-705,733-810` binds producer library names and hashes
to compiler/adapter records and verifies packaged bytes. This provenance
validation is not an own-SONAME/basename equivalence check.

### Rejection and isolation

`prepare_inputs.py:429-453` checks staged byte identity, then invokes the real
ELF verifier for every installed row. `:267` requires absent SONAME or equality
with the installed basename. Native dependency closure and producer-byte
checks remain required at `:447-462`.

The new PIE driver is not the supported root-cause candidate: the preceding
native-owner receipt verification checks both driver bytes with
`toolchain_driver_build.py:347` using the same absent-or-DRIVER SONAME rule.
The candidate source snapshots and module receipt verification precede the
observed `verify_native` failure. Under that unchanged-byte chain, the rejected
row is a selected `shared` runtime member, not a renamed shared object posing
as the new executable.

The backend rename is the concrete upstream source defect candidate. Normal
adapter naming is retained, while this backend is explicitly copied under a
new name. Sorting puts arm64 before x86_64 and the versioned Cranelift basename
before the rustc-driver names. Thus the arm64 backend is the leading first
failure; the log alone does not exclude an earlier shared member or directly
identify either ABI's actual SONAME.

## 4. Smallest repair proposal, not implemented

1. **Expose the exact mismatch without changing acceptance.** In
   `android/toolchain/prepare_inputs.py:267`, retain the predicate and add ABI,
   kind, installed basename and observed SONAME to its bounded failure context.
   Add a regression in `android/toolchain/test_prepare_inputs.py` for those
   fields. A hosted diagnostic run can then establish the exact offending
   tuple; retain its source/run/attempt/job identities.
2. **If that confirms the renamed backend, repair the Android producer at
   link time.** Keep the current versioned installed name and native wire/ABI
   interfaces. In `scripts/build_rustc_host.py::build_embedded_backend`, give
   only the final Android backend crate the SONAME equal to that versioned
   installed basename. Use the existing `cargo rustc` final-crate argument
   boundary, not common `native_rustflags`/global encoded flags, which would
   risk assigning the backend SONAME to dependency libraries. Verify the
   actual linked result before publication. This is a proposal whose linker
   behavior still needs real hosted proof.
3. **Preserve immutable producer bytes downstream.** Publish a new native
   producer at the repaired source and let the existing exact-input selector
   consume it. Do not patch the selected old archives, rename files only in
   candidate staging, rewrite manifest hashes, add aliases, relax SONAME
   equality or whitelist the versioned/unversioned pair. No change to
   `verify_elf` acceptance, driver config/schema, module API, capability
   defaults, UI or native ABI is proposed.

Primary repair files: `scripts/build_rustc_host.py` and
`scripts/test_build_rustc_host.py`. Diagnostic-only files:
`android/toolchain/prepare_inputs.py` and its existing test file.

A separate producer fail-fast check in `scripts/package_miri_runtime.py` could
reject mismatched own SONAME before upload; its natural regression home is
`scripts/test_compiler_provenance_consumers.py`. That is defense in depth, not
permission to modify the shared packager in this diagnosis slice, and not a
substitute for fixing the link/name mismatch if confirmed. No workflow change is
needed to explain or repair the identified naming path.

## 5. Missing regressions and hosted acceptance

Existing source fixtures do not reproduce the cross-layer mismatch:

- `scripts/test_build_rustc_host.py:477-495` tests DLL artifact selection and
  byte copying, not Android backend SONAME consistency.
- `tool/ci/test_toolchain_android.py:50-57` uses unversioned backend names and
  inert text bytes; its staging coverage cannot expose a real ELF SONAME.
- `android/toolchain/test_prepare_inputs.py:379-397` rejects a wrong SONAME,
  but its native inventory fixture at `:407-414` has only adapter and PIE
  rows, with no producer-renamed backend carrying a non-null SONAME.

Regressions for the owner/coordinator to author and execute only on
GitHub-hosted runners:

- Both Android ABIs: a shared ELF under the versioned backend name with an
  unversioned SONAME must still fail, with exact mismatch context.
- Both ABIs: matching versioned basename/SONAME succeeds through native
  inventory verification with exact producer hashes and dependencies.
- Final-crate link arguments target only the Android backend, not dependencies
  or other platforms. Existing DLL/import-library behavior remains unchanged.
- Carry structural ELF backend bytes through actual producer staging and
  manifest projection into module native verification, instead of mocking
  away that boundary. Assert unchanged copied hashes/names/kinds.
- Retain wrong-machine, non-PIE driver, unresolved dependency, unsafe path,
  hash drift and undeclared-file rejection.
- At the repaired immutable source, retain new dual-ABI native producer
  evidence, actual ELF filename/DT_SONAME observations and a candidate job that
  completes module preparation, unsigned APK assembly and its existing static
  audit. Those results still do not establish signing, Next UID harness,
  Android device execution or runtime availability.

No new hosted validation was triggered by this reviewer. Diagnosis ends at
this report; all repair and validation steps above remain unperformed.

## 6. Authorized diagnostic-only follow-up — SOURCE READY, UNRUN

The coordinator authorized the minimal observability follow-up after receiving
this diagnosis. This append records that later source change; sections 1-5
retain the original evidence and conditional producer-repair proposal. No
actual offending tuple has yet been observed in hosted output.

### Change boundary and preserved predicate

Only the two assigned module Python files and this report were edited.
Applicable cloud-only, native-runtime, application-CI and cross-app module
contracts were read. No task pointer, workflow, shared helper, native source,
builder, producer payload, interface, default, capability or UI changed.
Other workers and `icon/` remain untouched.

`android/toolchain/prepare_inputs.py:29,267-275` now imports the existing shared
`ci_support.redact` and adds a JSON diagnostic suffix to the mismatch message.
The exact SONAME acceptance predicate remains:

```text
observed["soname"] in (None, path.name)
```

The original error prefix remains `ELF SONAME differs from its installed
basename`. Its suffix contains exactly `abi`, `kind`, `installedBasename` and
`observedSoname`. No absolute source or temporary path is included.

For each field, shared redaction sees the complete value **before** truncation.
The display then retains at most 128 characters and appends `...` when longer.
`json.dumps(..., ensure_ascii=True)` escapes CR/LF, tabs, quotes, backslashes,
Unicode separators and directional characters instead of emitting raw log
controls. The shared redactor removes its existing prohibited controls and
credentials; it is reused unchanged, not replaced with a local secret scanner.

The resulting message is ASCII and bounded below 4096 bytes. Earlier ELF
checks constrain ABI/kind to known ASCII values of at most nine/six characters.
Even allowing arbitrary Unicode in both displayed basename and SONAME, each
has at most 128 retained characters plus three literal dots. JSON uses at most
twelve ASCII bytes per retained Unicode character. Fixed keys, quotes,
separators and prefix add less than 256 bytes, so the conservative bound is
`2 * (128 * 12 + 3) + 9 + 6 + 256 = 3349` bytes. The regression asserts the
complete UTF-8 message ceiling of 4096. No diagnostic shortening changes the
values used for ELF acceptance.

Absent/matching SONAMEs remain accepted under the same ELF conditions.
Mismatched SONAMEs still raise RuntimeError at the same verification boundary.
Machine, segment, PIE/shared, interpreter, text-relocation, search-path,
dependency and producer-byte/inventory checks remain unchanged. No selected
library is renamed, relinked, patched or rehashed into a new receipt here.

### Focused authored fixtures, not executed

`android/toolchain/test_prepare_inputs.py:400-467` adds two methods using the
existing structural `elf_fixture` and real `verify_elf`; no native program is
executed by those fixtures:

- Both ABIs and both `pie`/`shared` kinds: absent and matching SONAME acceptance,
  mismatch rejection, exact ordinary tuple fields and unchanged fixture bytes.
- Both ABIs: token-bearing installed basename, a token spanning the truncation
  boundary, a sensitive assignment, long ASCII and multibyte SONAMEs, CR/LF,
  tab, ESC, Unicode separator/directional characters, quote and backslash.
- Require parseable single-line ASCII JSON, no raw controls/credential prefix
  or sensitive assignment value, at most 131 characters per displayed field,
  an explicit truncation marker, no absolute temporary path, unchanged fixture
  bytes and a complete diagnostic no larger than 4096 UTF-8 bytes.

Existing rejection fixtures were left intact. Hosted helper-matrix execution
of the module suite and the next actual candidate diagnostic remain pending;
no run, test, syntax or lint result is claimed for these additions. The
producer/linker proposal stays conditional on the actual hosted tuple.

### Frozen saved code identities

Raw saved bytes, not Git commit/blob or executable-validation identities:

| Path | Bytes | SHA-256 |
| --- | ---: | --- |
| `android/toolchain/prepare_inputs.py` | 35,930 | `c0d3e0a45dfea749d806c71984c80dfa21db979497df9ba106af5bf67194a183` |
| `android/toolchain/test_prepare_inputs.py` | 48,059 | `79b654cd48f2c02ea088809cd1f39b29c211cc56e388e6234cc9c06c1c3f4a16` |

The final report hash is handed off separately to avoid self-hashing. Git's
read-only diff warned that a future Git operation can convert LF to CRLF;
these are the saved raw-byte identities, not a promise that a later checkout
will preserve them without explicit coordinator comparison.

Only source reads, scoped text edits, read-only diff/status and file hashes
were used. No local executable validation, artifact download, Git write,
CI control/polling, fallback or watchdog interaction occurred. Source READY
means ready for independent review and coordinator-owned hosted validation,
not a passing test or a confirmed offending SONAME. Freeze these three files
at the separately reported handoff identities.
