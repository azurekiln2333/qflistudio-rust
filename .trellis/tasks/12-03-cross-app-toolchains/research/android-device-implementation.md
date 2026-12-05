# Android shell-UID ABI device diagnostic — P2 source freeze

## Status and boundary

**READY for coordinator source review and capture. All executable validation is
UNRUN.** This report supplies saved implementation and test source, not an
Android compile, fixture, runtime, device, Next-UID, release or availability pass.
No runtime acceptance is obtained from a mocked process, ELF fixture or marker
parser. Reviewed emulator/adb pins and complete installed image/tool inventories
are still prerequisites. This slice invents none.

Assigned worktree:
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Recovery session: `01a240b9-6809-76dd-80b0-6c1080a45991`, Herdr `w6C:p2`.
Final-review resume: `01a24133-c095-76dd-80b0-6c13fda4d563`, same assigned pane.
Direct PI environment/session inspection confirmed provider `newapi`, model
`gpt-6.1-sol` and thinking `max` in the resume. Initial observed HEAD was
`46564f0e3a3b7190f8049227de9fd94cadbf950d`. Resume observed HEAD was
`6133001b515f39346f1850136476a8ff3bf06d84`. These observations do not claim the
new files are committed. Read-only `task.py current` returned no pointer; the
existing task record is `in_progress`. No task pointer or metadata was changed.

Only these four new paths belong to this slice:

- `scripts/android_toolchain_device.py`
- `scripts/android_toolchain_device_runner.c`
- `scripts/test_android_toolchain_device.py`
- `.trellis/tasks/12-03-cross-app-toolchains/research/android-device-implementation.md`

The first recovery inventory confirmed all four were absent. Tools then saved
implementation in small slices. Read the task implement manifest, PRD, design,
implementation plan, cloud-only policy, scoped native/provenance/app-build specs,
`android-hosted-gate-plan.md` and `native-abi-implementation.md` before writing.
Existing selector, payload, compile/NDK and ELF source was inspected for reuse.

P4 retains `tool/ci/toolchain_apk*`. P5 retains `tool/ci/toolchain_android*`.
P3 retains `android/toolchain-probe/**` and its metadata report. No workflow,
module, driver, shared helper, capability, default, UI, primary checkout, icon,
Trellis task pointer or other owner's source was edited. Other workers' live
changes were preserved. P3's separately evolving metadata instrumentation is not
silently treated as accepted input to this shell-UID ABI diagnostic.

## Frozen source identities

SHA-256 values below bind the actual saved bytes. Coordinator capture must add
immutable commit/blob identities and account for any Git line-ending conversion.
The report's own hash is provided separately in the Herdr/final handoff.

| Path | Bytes | SHA-256 |
| --- | ---: | --- |
| `scripts/android_toolchain_device.py` | 82182 | `44a470fa04e645b2d795cc00a0b514b1f4c317eab0e3d88a3495d68446a2fe21` |
| `scripts/android_toolchain_device_runner.c` | 18859 | `44840121549124fdb60a5a514dfaaab5c26303e07131affa3378bc6982aa9d1d` |
| `scripts/test_android_toolchain_device.py` | 57801 | `63b799840ee274f4bb77a87224eac245a807c3f0c3fba17030dc11e05538cdc9` |

The untouched included suite remains
`native/miri_adapter/toolchain_abi_test.c`, 53425 bytes, SHA-256
`092872d13bd7c4c1542ea4dcae958cea7d9f6c9d5e46eca035844a56f639dfbc`.
The new fixture tests assert this raw identity. The frozen suite was not patched, weakened, split or regenerated.

## Final review changes

The final-review resume completes the four assigned fixes in the same source
slice. No workflow, shared/default/API or primary-worktree change is included.

1. `setUpModule` retains only the hosted guard, with no platform-wide exception.
   Portable fixtures run on hosted Windows, macOS and Linux. Per-case decorators
   limit Linux process/pipe/state and Windows symlink skips. Source properties
   use explicit UTF-8 bytes to preserve LF on Windows. An overlap fixture now
   expects the reused helper's actual `ValueError`, not a fabricated exception.
2. `Device.selinux_context` uses the real `shell`/`command` transport without
   generic whitespace stripping. It accepts an exact context or one kernel
   terminal NUL, then rejects empty, repeated/embedded NUL, whitespace, controls
   and non-ASCII before exact identity comparison. Transport fixtures pass
   terminal-NUL bytes through `Device`, explicit adb argv and `assert_device`.
   The C reader applies the same one-terminal-NUL rule only to `attr/current`,
   rejects embedded/malformed bytes before `strcmp`, and retains native checks.
3. `deployment_inventory` copies expected sizes/hashes from the verified
   original producer manifest and the captured inspected compile result.
   Native inspection must agree with original native rows. No new stage hash
   becomes an expected identity. Closed local files/directories are checked
   before and after push. NUL-delimited remote inventory, owner/group, exact
   file/directory types/modes, size, single-link count and hashes are checked
   before native execution and again afterward. Postcapture drift fixtures
   mutate every leaf, including wrapper, at equal length and during push.
   Separate remote negatives reject each changed leaf and incomplete/extra sets.
4. `adb_server_arguments` emits `-L tcp:localhost:<private-port> server nodaemon`.
   Explicit clients retain `-H 127.0.0.1 -P <port> -s <serial>`, private-server
   identity checks and no auto-start. Source fixtures bind both argv contracts.

The covering fixture mount is also captured from actual device
`/proc/self/mountinfo`. A `nodev` covering mount stops before root/native entry
and remains in state/report. It does not waive the same-process real-char test.
All listed checks are authored source and **UNRUN**, not claimed CI results.

## Actual command-line contract

Every executable mode requires `GITHUB_ACTIONS=true`,
`RUNNER_ENVIRONMENT=github-hosted` and `RUNNER_TEMP`. Actual device execution
and cleanup additionally require Linux. Source-fixture discovery retains
portable Windows/macOS/Linux coverage with case-level host-specific skips, not
a module-level Linux requirement. Work/output/download directories
are canonical no-link descendants of `RUNNER_TEMP`, disjoint from the checkout,
SDK, NDK and protected inputs. `run` requires new work and output directories.

```text
python scripts/android_toolchain_device.py resolve \
  --output-dir <fresh-RUNNER_TEMP-resolution> [--run-id <positive-native-run-id>]

python scripts/android_toolchain_device.py run \
  --profile <api29-x64|x64-16k> \
  --sdk-root <installed-reviewed-SDK> --ndk <NDK-27.0.12077973> \
  --expected-identity <committed-reviewed-identity.json> \
  --selection <resolution/selection.json> --downloads <RUNNER_TEMP-downloads> \
  --work-root <fresh-RUNNER_TEMP-work> --output-dir <fresh-RUNNER_TEMP-output> \
  --serial <explicit-emulator-even-console-port>

python scripts/android_toolchain_device.py cleanup \
  --work-root <same-work> --output-dir <same-output>
```

`resolve` calls the unchanged `select_runtime_source` with only
`required=("android-x64",)`, current `RUNTIME_INPUTS` objects and current workflow
source. It preserves main/PR source binding, exact-input checks, newest-compatible
failure/wait policy and optional explicit run ID. It emits unchanged selector
content in `selection.json` plus existing `run_id` and `artifact_ids` GitHub step
outputs. It does not invent a second selector or fall back to an older success.

The workflow owns authenticated artifact download through the already pinned
`actions/download-artifact`, using selected repository/run/artifact IDs. The
controller expects exactly this layout, with no extra entries:

```text
<downloads>/<selected numeric artifact ID>/
  native-runtime-android-x64.tar.gz
  native-runtime-android-x64.tar.gz.sha256
```

For the single selected x64 artifact the workflow can pass that exact numeric
output as `artifact-ids`, the unchanged selected `run_id` as `run-id`, and set
`path` to `<downloads>/<artifact-id>` with merged extraction into that directory.
This is an interface for coordinator wiring, not a workflow edit or an executed
download. Folder spelling is not independent authentication of a download; the
workflow's trusted exact-ID action invocation remains part of the evidence chain.
No name-glob lookup, network download, SDK install or pin capture is implemented.

`run` replays `validate_runtime_selection_source`, compares the current exact
native/scripts/workflow objects, validates the archive sidecar, calls the shared
safe `extract_runtime`, then calls `verify_runtime_payload`. Original payload
bytes remain under `original-payload/`. Each manifest `files[].path` is rebuilt
from verified `files[].asset`, with actual size/hash/path/duplicate checks. The
sysroot therefore contains logical compiler target paths, not hash filenames.
All native libraries are copied byte-identically from the producer inventory;
unique adapter/backend roles select launch paths. Logical files and native
members are bounded to 4096 for device staging. Producer records, selected
run/attempt/artifact data, manifest identity and archive hash enter diagnostics.

## Reviewed expected-image identity: prerequisite, not a supplied pin

No example below supplies an accepted emulator or adb version. The coordinator
must review real hosted inventory and commit the exact expected document before
execution. The controller has no accept-installed/latest/capture-and-trust mode.

Closed top-level fields:

| Field | Exact contract |
| --- | --- |
| `schema` | Integer `1`, not boolean/string/float |
| `profile` | One exact CLI profile |
| `review` | Object with `repository`, full `commit`, relative `path`, full Git `blob`; the immutable review object must resolve in this repository |
| `image` | Object with exact `package`, numeric final `revision`, complete `sourcePropertiesText`, complete `files` inventory |
| `emulator` | Same four fields plus nonempty exact emitted `versionText` |
| `platformTools` | Same four fields plus nonempty exact emitted adb `versionText` |
| `device` | Exact `fingerprint`, `abi="x86_64"`, `context="u:r:shell:s0"`, integer `uid=2000`, boolean `enforcing=true` |

The expected document must itself be a committed, raw-byte-matching regular
source file in the checkout, outside SDK roots. Its Git blob/hash and the
separate immutable review record enter the report. Each `files` inventory is a
sorted unique list of closed `{path,size,sha256,mode}` objects covering every
regular file under the selected component. Size/mode are integers, SHA-256 is
lowercase, and links/special files/hard links/unsafe paths fail. The image must
include system/userdata/ramdisk/kernel and package/property files; tool inventories
must include their selected executable and package/property files. Actual package
XML path/revision, full property text, complete file inventory and emitted tool
version text must match. Preview XML revisions are refused. Equivalent numeric
XML revision components are compared as a three-part tuple; exact property text
still binds the selected revision spelling.

Fixed image catalog choices:

| Profile | Exact package | Revision | Required process observation |
| --- | --- | --- | --- |
| `api29-x64` | `system-images;android-29;google_apis;x86_64` | `13` | API29, x86_64, shell UID2000, 4096-byte page profile |
| `x64-16k` | `system-images;android-35;google_apis_ps16k;x86_64` | `5` | API35, x86_64, shell UID2000, actual 16384-byte pages |

The earlier catalog SHA-1 values in the plan are historical catalog metadata,
not acceptance of installed bytes. Complete SHA-256 inventories are mandatory.
Emulator/adb versions, hashes, property/version text and device fingerprint are
**not delivered by this slice**. No invented numeric revision is accepted as a
reviewed prerequisite. Fixture-only version strings in unit tests are not pins.

## Compilation and unchanged native payload checks

`compile_wrapper` first reuses existing `compile_probe` for the actual complete
frozen x64 C suite. That helper reuses pinned NDK 27.0.12077973, actual target
header assertions, NDK header hashes, clang identity and PIE/RELRO checks. This
does not replace the independent arm64 compile leg in the existing producer.
The controller then compiles the new including wrapper with the same target
API29 clang and 16-KiB LOAD/common-page/RELRO/NOW/noexecstack/ORIGIN flags, and
reuses `inspect_probe_elf` on its actual output. Neither binary enters or alters
the producer runtime archive or an APK.

Every selected runtime library is inspected through the existing ELF reader plus
bounded program-header/mapping/RELRO checks. Require ELF64 x64 shared objects,
16-KiB LOAD alignment/congruence, no writable executable LOAD, no shared mapping
page between distinct LOADs, eager binding and safe aligned/isolated RELRO.
Resolve complete DT_NEEDED against selected producer basenames or the existing
public Android system allowlist. The adapter must export baseline27 plus the
three additive symbols through the existing dynamic-export reader. A layout or
export failure cannot trigger consumer relinking, stripping or byte repair.

All source/NDK/image/tool/payload inputs are rechecked before pass publication.
The controller compiles only on a hosted runner after source capture. Dirty or
uncommitted producer source fails existing guards; coordinator must capture this
slice before requesting real runs.

## VM ownership and real fixture lifecycle

The controller creates a fresh no-snapshot AVD below its work root. It requires
KVM read/write access, eight GiB free scratch, five GiB available host memory,
an explicit even emulator console port in 5554..5682, and no conflicting port
binding. It starts its own foreground adb server using the AOSP-supported
`-L tcp:localhost:<private-port>`, waits for its socket, pins all clients to
`-H 127.0.0.1 -P <private-port> -s <serial>`, then checks the booted AVD name.
It does not use/kill the shared default server.
Emulator launch receives the same reviewed adb executable and private port env.
Boot/transport/UID waits are bounded. SDK versions/inventories and actual device
fingerprint/API/ABI/page/UID/context/Enforcing are checked before execution.

Shell-owned short base:
`/data/local/tmp/qfd-<nonce-prefix>/base`. Both base and `special-fixtures` are
mode0700. Initially base contains only `special-fixtures`; control files, logs,
runner, native dependencies and materialized sysroot are separate siblings.
The frozen suite itself creates FIFO, Unix socket, search-only0111 ancestors,
source/outside sentinels and its 72-MiB aggregate-read fixture. They are not mock
or missing-path substitutes and not a valid 32-MiB Next snapshot.

Root is used only to provision the two real special leaves:

- `wrong-owner.bin`: nonempty root-owned regular file, mode0644, shell-readable.
- `device.bin`: actual character node major1/minor3, UID/GID2000, mode0600,
  explicitly labeled `u:object_r:null_device:s0`.

For the real character-device fixture, the longest actual covering mount must
permit device opens. **`nodev` on `/data` or a deeper covering mount rejects
`open(device.bin)` even when mknod/chown/chmod/chcon succeed.** A rootable image,
valid node metadata or `null_device` label does not satisfy that prerequisite.
The controller records the raw covering `mountinfo` line, IDs, root/mount point,
filesystem/source, mount options and super options in `fixtureMount`. If either
option set contains `nodev`, it fails before root provisioning/native execution.
It performs no remount, mount-policy change, permissive switch or fixture move.
A separately reviewed real dev-enabled mount/image is required to unblock the
full diagnostic. No actual device mount observation is claimed by these source
fixtures; the real hosted profiles must supply it.

Provisioning preserves every mknod/chown/chmod/chcon failure. Its finally path
attempts `adb unroot` and verifies UID2000. No permissive switch, SELinux policy
edit or privileged suite run exists. A captured closed inventory binds every
staged runtime/sysroot/license file to original producer hashes and the wrapper
to its inspected compile hash. The remote complete file/directory set and
ownership/mode/type/size/single-link/hash checks use those same identities, never
fresh hashes of changed staging. They repeat after the real suite. Denied
creation, relabeling or raw device open is a failed/blocked full diagnostic,
never a passing skipped subcase.

## Same-process native evidence and independent watchdogs

The new C translation unit includes the frozen source under
`#define main qdev_original_suite_main`. Its test child checks real/effective/
saved UID/GID2000, native `sysconf(_SC_PAGESIZE)`, uname x86_64, actual system API,
`/proc/self/attr/current=u:r:shell:s0` and `/sys/fs/selinux/enforce=1`. It checks
base contents/modes, root-owned regular-file metadata plus successful raw read,
and actual owned character1:3 metadata plus successful raw open/read. Only then
it invokes **the original argc5 entry in that very process** with verified
adapter/sysroot/backend and fresh base. Native postchecks and markers identify
the same child PID/nonce. No separate preflight PID, exec replacement, fake
library, subset or unsupported-action loop substitutes for the original suite.

A device supervisor creates a new session and child process group, captures
PID/start/group/session identities, publishes identity atomically, then releases
a start gate. It independently drains the child's two pipes, limits each log to
2 MiB, drops overflow while stopping/failing, and applies the 2400-second remote
deadline. Before TERM or KILL it rechecks the live PID/start/group/session.
TERM gets two seconds, then KILL; lack of join/reap acknowledgement remains
failure. Successful completion requires waitpid, both EOFs, no remaining child
group and atomic result publication. The frozen suite joins its actual native
workers/pollers before its original main returns.

The host independently bounds the suite wait to 2430 seconds after remote
identity acknowledgement. Ordinary command capture has independent deadlines,
process identity checks before group signals, bounded capture and confirmed
wait/EOF. Host VM/server guards retain stable session/group leaders even if the
selected tools exec or fork. Start gates prevent tools starting before ownership
state is saved. Guard markers acknowledge the selected target's actual wait/reap;
reader threads must join and EOF. Shutdown rechecks PID/start/group/session/exe
and command digest before signals, then confirms no nonce-bearing AVD process
remains. Unknown/reused identity never authorizes a guessed kill.

## Cleanup and evidence publication

State is mode0600 under the fresh work root, atomically replaced and fsynced.
It binds repository/source/event/ref/run/attempt, canonical work/output paths,
nonce/profile/serial, reviewed tool bytes, private adb port, owned process
identities, provisioning/launch intent and remote PID/start/group/session.
`cleanup` must match those identities and tool bytes in the original hosted job.
It resumes cleanup; it does not rewrite selector/source/run identity or grant
execution acceptance after recovery.

Remote cleanup needs live owned adb identity, shell UID2000, Enforcing, the
nonce directory marker, remote supervisor reap/drain acknowledgement and confirmed
parent/child disappearance. Cancellation asks only the still-matching native
supervisor to terminate its child group; no guessed remote PID kill is issued.
Only confirmed joined cleanup removes the disposable nonce-owned fixture tree.
The unchanged suite's owned0111 directories regain search/read permission only
inside that owned tree. Host source, SDK, download and original payload trees
are not deleted. Lost adb or uncertainty fails; owned VM/server stop is still
attempted. A detached recovery process can stop a matching VM but cannot invent
the original waitpid/pipe-EOF acknowledgement: report that limit and remain failed.
Previously saved complete cleanup acknowledgements can be resumed idempotently.

`android-toolchain-device.json`, bounded redacted command logs, actual suite logs,
`native-suite-result.json`, compile diagnostics and state/cleanup summaries retain
workflow/source objects, selector/run/artifact/record hashes, SDK/NDK identities,
device observations, native markers/result, watchdog and cleanup facts. The suite
result is saved before marker acceptance so assertion/nonzero failures retain
real evidence. No raw GitHub token enters build/device children.

Only all of these permit `diagnosticExecution`, `runtimeExecuted` and
`deviceExecuted` to become true: original suite exit0, original final success
marker, correct same-process native pre/postcheck/fixture/success markers,
source/SDK/payload stability, no timeout/overflow/lost transport and confirmed
remote plus owned-VM cleanup. `nextUidExecuted=false` and `availability=false`
are invariant. A later cleanup invocation always reports diagnostic execution
false and never upgrades a failed run. This remains shell-UID native ABI
**diagnostic evidence only**, not installed application/Next UID evidence.

## Authored tests and hosted handoff

There are 55 authored `test_` methods in the final review source.
They are **UNRUN**. All process/Git/clang/adb/emulator calls are mocked. Real file
fixtures exercise actual readers without launching native code. Coverage includes:

- Hosted/explicit-CLI/fresh-path/link/traversal/overlap guards.
- Existing selector call and unchanged saved selection/output identities.
- PR/offline source-binding rejection, current input objects and exact ID layout.
- Missing/changed image/tool revisions, properties, inventories and version text.
- Safe extractor/payload-verifier reuse, sidecar/hash/asset/path/duplicate/source
  failures and logical sysroot materialization instead of raw hash filenames.
- Actual ELF tables for wrong machine/alignment/W^X/RELRO and missing exports.
- Closed deployment inventory, original producer/native-inspector/compiled
  wrapper binding, equal-length postcapture/push drift, remote set/hash/type/
  owner/group/mode/link failures, and retained mountinfo `nodev` refusal.
- Native marker/UID/page/PID/context/nonce, timeout/cancel/nonzero/overflow,
  missing reap/drain and frozen C source identity negatives.
- Context transport with exactly one kernel terminal NUL and embedded/repeated/
  malformed-value negatives, without generic trimming or mocked acceptance.
- Explicit localhost listener plus private client/serial, no auto-start on
  identity loss, fixture denial, finally-unroot, duplicate/malformed native
  results and lost transport.
- Host watchdog TERM/KILL/wait/EOF and overflow using pipes plus fake processes.
- Run failure before boot, PID reuse refusal, state run/attempt/tool mismatch,
  lost-adb owned shutdown, missing original recovery acknowledgements,
  cleanup uncertainty and no mocked/cleanup-only acceptance.

Coordinator-hosted fixture discovery (not executed by this worker):

```sh
export PYTHONDONTWRITEBYTECODE=1
python -m unittest discover -s scripts -p test_android_toolchain_device.py -v
```

Run discovery on all three hosted helper operating systems. No module-level
platform exception or whole-suite skip is permitted. The expected authored
counts are 55 discovered on each host: Linux executes all 55 with zero skips,
macOS executes 51 with four Linux-only skips, and Windows executes 49 with four
Linux-only and two symlink-permission skips. These are source-inventory counts,
not results. Retain real hosted discovered/run/skip counts and full success.
Windows/macOS still execute the actual portable selector, SDK/inventory,
materialization, ELF, deployment/drift, transport, mount and cleanup fixtures.
The existing compile-helper regression and actual both-ABI
compile remain separate required checks. After immutable expected identities and
an exact compatible native producer exist, run one independent disposable hosted
job for each profile using the actual CLI above. Keep all downloaded/generated
bytes on GitHub; publish bounded diagnostics with source/run/attempt/artifact
identities and per-job conclusions. A real runner must resolve pinned emulator
CLI support, actual root/unroot behavior and enforcing special-node feasibility;
source review is not that evidence. Failed layout/fixture/cleanup gates stay
failed instead of relaxing this controller or the frozen owner suite.

No local build, syntax check, test, analyzer, formatter, linter, installation,
restore, download, native compile, emulator operation or artifact generation ran.
No Git write or CI control ran. Local activity was source/planning reads and
edits, allowed file/Git/session inventory, raw-byte hashes and Herdr coordination.
No run ID, PASS, signed-package or release receipt exists for this source slice.
Next's separate installed two-APK UID/action/signing/lease/cleanup gate, P3's
PackageManager metadata diagnostic and P4/P5's package/provenance integration
remain independent owner responsibilities.
