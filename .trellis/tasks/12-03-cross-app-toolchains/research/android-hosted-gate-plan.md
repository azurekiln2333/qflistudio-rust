# Android hosted native and Next-UID gate plan

## 1. Decision and ownership

**READY for coordinator assignment.** Reuse the existing native-runtime producer;
do not bootstrap a second rustc/Miri runtime for the extension. Add a small
both-ABI NDK/header/C compile gate, then execute the real C suite on two hosted
Android x86_64 profiles. Keep that nonroot ABI diagnostic distinct from the
installed two-APK **Next-UID** gate. Neither native compilation nor shell-UID
execution makes a capability available.

This worker owns only this file under
`.trellis/tasks/12-03-cross-app-toolchains/`. The assigned worktree is
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Observed settings are `PI_PROVIDER=newapi`, `PI_MODEL=gpt-6.1-sol`, and
`PI_REASONING_LEVEL=max`. No task metadata was created, activated or switched.

Read `check.jsonl`, `prd.md`, `design.md`, `implement.md`, both referenced backend
specs, the workflow, AGENTS.md and cloud-only policy. Local activity was source
and immutable Git inspection, public documentation/SDK-catalog text inspection,
GitHub metadata inspection, Herdr coordination and this planning edit. No local
executable check, SDK/dependency install, artifact download, Git write or CI
control ran. **This plan reports no Android compile or execution pass.**

### Immutable baseline and concurrent integration

The assigned native ABI freeze is
`8e7e2889990e8e504003d349590b05543b82d862`. Source references without another
revision below refer to that commit, not a moving file or a generated artifact.

| Frozen object | Git identity |
| --- | --- |
| `native/miri_adapter` subtree | `eb2fb9e7651100b99d55bb8cec8ee29a3529244b` |
| `native/miri_adapter/qfli_toolchain.h` | blob `3d077fc81532637e3aeee6178f1fa4583648d5b9` |
| `native/miri_adapter/toolchain_abi_test.c` | blob `2daaeb6401e5cfe0cae771075553df2b3ff06904` |
| Entire `native` input | tree `893dd85cf19a059e362016f0242c051453c65847` |
| Entire `scripts` input | tree `aa4ac0669744b1dff841004ce22c6e7287f38e9d` |
| `.github/workflows/native-runtime.yml` | blob `fd600da271c6d6a4df5fc624c67ab040d43b3251` |

While this research ran, the coordinator captured header delivery as
`496ed15` and child lifecycle as
`79b5e994fe78c0c172b5ff467ca31022b3f7041a`. The adapter subtree at `79b5e99`
is still exactly the frozen subtree above. The later driver/producer sources
are other owners' work, not permission to change the ABI freeze. Further
amendment-5 parser edits were also present. All were preserved. The primary
checkout still reported `?? icon/`; this worker did not touch it.

**Do not hardcode the baseline's whole native/scripts trees into a future
selector.** Added driver/helper sources change those exact producer inputs.
At the coordinator's integrated source, recompute all `RUNTIME_INPUTS` and
require a fresh compatible native run whenever any input object changes.

## 2. Smallest existing-source reuse

| Existing source at the freeze | Reuse and remaining addition |
| --- | --- |
| `.github/workflows/native-runtime.yml:27-134` | Existing guest job, Android arm64/x64 matrix, Ubuntu 24.04 runners, pinned action references, NDK install and runtime/diagnostic uploads. Add Android-only compile checks beside the existing NDK setup; preserve every existing target. |
| `scripts/ci_native_runtime.py:27-37,40-95,220-281` | Existing matrix, `Runner`, minimal pinned Rust installation, source bootstrap, compiler/adapter/package pipeline. No second compiler recipe. |
| `scripts/ci_native_runtime.py:160-217` | Existing payload, native/JNI copies, original manifests, compiler/adapter/guest records and archive/sidecar. Do not put C probes or diagnostic reports inside this verified payload. |
| `scripts/build_rustc_host.py:61-92` and `scripts/build_miri_adapter.sh:92-115` | Matching target std/private compiler metadata, NDK target selection and existing 16-KiB linking. Producer compiler API is currently **21**, adapter default is **21**. Do not misreport it as an API29 runtime build. |
| `scripts/toolchain_driver_build.py:42,51-57,485-518` | `ANDROID_API=29`, five pinned NDK header hashes, `verify_ndk(ndk)` and `verify_ndk_flags(tools, work)`. These helpers already check the selected Linux r27 NDK and compile both target macro probes; no Core/profile/driver build is required to call them. Add a hosted orchestration wrapper, not another header-constant implementation. |
| `native/miri_adapter/toolchain_abi_test.c:29-62,855-903` | Compile the **actual complete C suite**, with its actual Android-only guard, flag/layout assertions and dynamic symbol loading. It needs no link-time adapter library. A synthetic tiny header fixture alone is insufficient. |
| `scripts/inspect_rust_catalog_hap.py:60-93,171,290` | Keep the historical 27-symbol tiers intact. Use its exported-symbol reader to require the three additive symbols on the selected adapter, in addition to the baseline. Do not redefine the old tier. |
| `tool/ci/app_build.py:317-333,441-545,548-576,707-816` | Existing offline source-binding check, bounded exact-input selector, safe extraction and producer-to-byte verifier. Resolve through this selector, never latest-name lookup or a new permissive selector. |
| `.github/workflows/toolchain-driver-checks.yml:27-143` | Existing hosted parser/bootstrap job, source guard, diagnostic upload and exact pinned compiler. Add separate native ABI execution jobs; retain the parser job's narrower evidence label. |
| `android/toolchain/prepare_inputs.py` | Existing dual-ABI module/input consumer and its call to the sole owner `verify_driver_build`. Do not fork this verifier or fabricate capabilities to run the ABI compile gate. |

### Header delivery is a captured dependency, not new P4 work

At `8e7e288`, producer `ci_native_runtime.py:202` copied only `qfli_miri.h` and
`qfli_debug.h`; consumer `app_build.py:754-757,794-815` also allowed only those.
Coordinator commit `496ed15` now adds the source-conditioned `qfli_toolchain.h`
copy, byte comparison and exact consumer allowlist plus regressions in:

- `scripts/ci_native_runtime.py`
- `scripts/test_ci_native_runtime.py`
- `tool/ci/app_build.py`
- `tool/ci/test_app_build.py`

Reuse that captured change. The coordinator must obtain its hosted results and
select a producer containing those exact source objects. Do not duplicate or
rewrite those files in parallel. Historical two-header payload acceptance is
not permission for a current exact-native payload to omit the additive header.

## 3. Immediate both-ABI NDK/header/C compile gate

**Can be assigned now.** It does not depend on Next, a new Core pin, generated
capabilities, a completed PIE driver or an Android emulator.

Recommended placement: Android-only steps in the existing native-runtime
`runtime` matrix, after its pinned NDK install and before expensive compiler
bootstrap. Each Android leg compiles its own target's complete C probe; the two
legs together provide mandatory arm64-v8a and x86_64 coverage. Do not add a
second runtime matrix or change the OHOS/Apple steps.

Use the existing pinned NDK `27.0.12077973` and Linux prebuilt. Capture actual
`source.properties`, clang version, the five header SHA-256 values and the
header/static-assert logs. Reuse `verify_ndk` and `verify_ndk_flags`; their
Windows-origin source hashes must match the **actual hosted Linux** bytes.
Mismatch fails the gate before native compilation. No locally installed SDK
is an input to this gate.

The following are **GitHub-hosted runner commands only**, not commands executed
by this worker. `OUT` is a fresh, confined directory below `RUNNER_TEMP`.

```sh
export PYTHONDONTWRITEBYTECODE=1
export NDK="$ANDROID_HOME/ndk/27.0.12077973"
export TOOLS="$NDK/toolchains/llvm/prebuilt/linux-x86_64"
export OUT="$RUNNER_TEMP/qfli-android-abi-compile"
mkdir -m 700 "$OUT"
python - <<'PY'
import os, sys
from pathlib import Path
sys.path.insert(0, 'scripts')
from ci_support import require_hosted_runner
from toolchain_driver_build import verify_ndk, verify_ndk_flags
require_hosted_runner()
tools = verify_ndk(Path(os.environ['NDK']))
verify_ndk_flags(tools, Path(os.environ['OUT']))
PY

# In the existing matrix use only its selected target; together both legs
# must execute these two equivalent invocations.
"$TOOLS/bin/aarch64-linux-android29-clang" \
  -std=c11 -Wall -Wextra -Werror -fPIE -pie -pthread \
  -I native/miri_adapter native/miri_adapter/toolchain_abi_test.c \
  -ldl -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384 \
  '-Wl,-rpath,$ORIGIN' -o "$OUT/toolchain_abi_test-arm64"
"$TOOLS/bin/x86_64-linux-android29-clang" \
  -std=c11 -Wall -Wextra -Werror -fPIE -pie -pthread \
  -I native/miri_adapter native/miri_adapter/toolchain_abi_test.c \
  -ldl -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384 \
  '-Wl,-rpath,$ORIGIN' -o "$OUT/toolchain_abi_test-x64"
"$TOOLS/bin/llvm-readelf" -h -l -d "$OUT/toolchain_abi_test-arm64"
"$TOOLS/bin/llvm-readelf" -h -l -d "$OUT/toolchain_abi_test-x64"
sha256sum "$OUT"/toolchain_abi_test-*
```

The example shows both commands to make coverage explicit, not a requirement
to execute both redundantly in each native matrix leg. A controller must check
machine 183/62 respectively, ELF64, nonzero executable entry,
`/system/bin/linker64`, PIE properties, all `PT_LOAD` alignment/congruence,
`DT_NEEDED` and RELRO layout. Retain the C source/header blob identities and
binary hashes with source/run/attempt and target; no binary is a release APK.
Failures, zero discovered probes and a missing ABI fail closed.

The current Android build scripts set `max-page-size` but not `common-page-size`.
The current official page-size guide also describes r27 RELRO hazards. Inspect
**all selected runtime libraries**, not just the new probe, for a 16-KiB-safe
RELRO end or an isolated RELRO LOAD segment and execute them on the 16-KiB
profile. Do not relink, strip or patch frozen runtime bytes in a consumer to
repair a failure. A failed runtime layout/execution opens a separately reviewed
producer change; source inspection alone cannot waive it.

Compile logs can join the existing bounded native diagnostics. Leave runtime
`ci-build.json` flags `runtimeExecuted=false` and `deviceExecuted=false`:
a C compile is not execution. Keep C binaries outside native-runtime archives;
a later device job can cheaply compile the x64 probe again from the exact
committed source/NDK instead of introducing another runtime artifact format.

## 4. Concrete hosted Android profiles

Use two independent Ubuntu 24.04 hosted jobs. Reuse the completed compatible
native producer, not its compiler caches. Build/boot/device installs occur only
on the hosted runner. No self-hosted device or historical local emulator counts.

Public SDK catalog inspected as **text only** on 2026-12-04:
<https://dl.google.com/android/repository/sys-img/google_apis/sys-img2-3.xml>.
Both packages are in that catalog, including the ps16k package; there is no
separate successful `google_apis_ps16k/sys-img2-3.xml` source.

| Profile | Real package listed in the catalog | Revision and archive metadata | Mandatory runtime observation |
| --- | --- | --- | --- |
| `api29-x64` | `system-images;android-29;google_apis;x86_64` | revision 13; `x86_64-29_r13.zip`; 1,314,706,136 bytes; catalog SHA-1 `50c2953ab13f312ed797a961577ee74a911d087d` | API exactly 29, x86_64 process/ABI, nonroot execution; record actual page size. |
| `x64-16k` | `system-images;android-35;google_apis_ps16k;x86_64` | revision 5; `x86_64-ps16k-35_r05.zip`; 1,696,342,085 bytes; catalog SHA-1 `d709cf26b375abecfbbf5803afd20749ddfa2865` | API 35, x86_64, **observed** `getconf PAGE_SIZE=16384` and native `sysconf(_SC_PAGESIZE)=16384` from the actual tested process. |

These catalog SHA-1 values identify published metadata, not our cryptographic
acceptance of downloaded bytes. On the runner bind installed `package.xml`,
`source.properties`, emulator version and image/kernel/system-file SHA-256
inventory to the execution report. Reject an unexpected package revision rather
than silently taking an updated image under the same package name. Coordinator
review must pin the actual emulator tool revision before release use; the
catalog's minimum emulator versions are not implementation pins.

The official guide explicitly offers an x86_64 16-KB emulator and requires
`adb shell getconf PAGE_SIZE` to return 16384:
<https://developer.android.com/guide/practices/page-sizes?hl=en>.
Report this as the Android x86_64 ps16k **emulator environment**. Do not claim
physical x86 hardware has a native 16-KiB MMU granule; AOSP separately describes
x86_64 16-KiB userspace simulation. A filename, AVD setting, ELF alignment or
4-KiB kernel mapping alone is not the required runtime evidence. Next's pinned
probe must make the in-process observation as well.

Hosted setup shape after coordinator approval:

```sh
# Exactly one IMAGE per independent job, taken from the table above.
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install \
  'emulator' "$IMAGE"
# Record/verify image revision before avdmanager and boot.
printf 'no\n' | "$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager" \
  create avd --name qfli-abi --package "$IMAGE" --force
"$ANDROID_HOME/emulator/emulator" -avd qfli-abi -no-window -no-audio \
  -no-boot-anim -no-snapshot -gpu swiftshader_indirect \
  -accel on -memory 4096 > "$RUNNER_TEMP/emulator.log" 2>&1 &
adb wait-for-device
adb shell getprop ro.build.version.sdk
adb shell getprop ro.product.cpu.abilist
adb shell getprop ro.build.fingerprint
adb shell getconf PAGE_SIZE
adb shell getenforce
```

The future controller needs bounded boot/adbd waits, one explicit serial,
KVM availability, storage/memory preflight, no snapshot/cache reuse and cleanup
on failure/cancellation. These snippets are not an existing complete boot helper
or evidence it works. Keep immutable existing checkout/setup/upload action pins;
review any new emulator action rather than inserting a floating third-party pin.
No ARM64 execution follows from the dual-ABI build or these x64 jobs.

## 5. Real nonroot C ABI fixture, including the hard special files

### Identity and storage

The complete frozen suite itself rejects root and desktop execution
(`toolchain_abi_test.c:29-31,855-859`). Use the rootable **Google APIs**, not
Google Play, emulator only to provision the fixture. Then `adb unroot`, verify
effective UID 2000, and execute in Android's shell UID. This is native ABI
boundary evidence **only**, not app-domain/Next-UID execution.

Use these short, separate device directories:

- `/data/local/tmp/qf-abi`: fresh shell-owned mode0700 base, length below 80.
- `/data/local/tmp/qf-abi/special-fixtures`: shell-owned mode0700 directory.
- `/data/local/tmp/qf-abi-sysroot`: shell-owned materialized guest sysroot,
  canonical lexical path, root not group/other writable, regular input files.
- `/data/local/tmp/qf-abi-native`: complete matching selected native library
  inventory and the newly compiled C PIE. Set the dependency search path here.

The ABI base initially contains **only** `special-fixtures/`. Never put logs,
request files, the sysroot, libraries or other fixtures there; main enumerates
and rejects unexpected initial entries (`:860-875`). The suite creates its own
project/outside/include/FIFO/socket/0111/aggregate fixtures. Its aggregate test
is 72 MiB; this probes the native 64-MiB cumulative-read boundary and is **not**
an admissible 32-MiB Next project snapshot.

### Actual special-file provisioning

`check_prepared_special_leaves` (`:486-511`) requires both prerequisites below.
Do not replace either with a missing path, symlink, mock or generic EACCES:

1. `wrong-owner.bin`: real, nonempty **root-owned** regular file, mode0644,
   inside the shell-owned directory. Shell must successfully open/read it;
   then the compiler must refuse its ownership for both run and analyze.
2. `device.bin`: a **real character device node**, major/minor 1:3, owned by
   UID2000, mode0600. Shell must actually open it successfully before the suite
   tests compiler rejection. A symlink to `/dev/null`, a root-owned node or an
   SELinux-denied open does not meet the assertion.

Hosted root-preparation command shape, on a fresh disposable emulator only:

```sh
adb root
adb wait-for-device
# Controller must assert id -u == 0 here, before any provisioning.
adb shell 'umask 077; mkdir /data/local/tmp/qf-abi; \
  mkdir /data/local/tmp/qf-abi/special-fixtures; \
  chown 2000:2000 /data/local/tmp/qf-abi /data/local/tmp/qf-abi/special-fixtures; \
  chmod 0700 /data/local/tmp/qf-abi /data/local/tmp/qf-abi/special-fixtures'
adb shell 'printf "READABLE-DIFFERENT-OWNER\n" > /data/local/tmp/qf-abi/special-fixtures/wrong-owner.bin; \
  chown 0:0 /data/local/tmp/qf-abi/special-fixtures/wrong-owner.bin; \
  chmod 0644 /data/local/tmp/qf-abi/special-fixtures/wrong-owner.bin'
adb shell 'mknod /data/local/tmp/qf-abi/special-fixtures/device.bin c 1 3; \
  chown 2000:2000 /data/local/tmp/qf-abi/special-fixtures/device.bin; \
  chmod 0600 /data/local/tmp/qf-abi/special-fixtures/device.bin; \
  chcon u:object_r:null_device:s0 /data/local/tmp/qf-abi/special-fixtures/device.bin'
# Stage exact verified sysroot/native/probe bytes separately, set owner/modes,
# and record lstat/type/UID/GID/device number/SELinux label and file digests.
adb unroot
adb wait-for-device
adb shell id
adb shell getenforce
```

The controller must preserve each command's failure, rather than let a later
successful chmod mask a failed mknod/chcon. Validate root/SELinux-tool support
and real shell open/read in a preflight **before** the full suite. Whether these
particular image revisions permit creating/relabeling/opening this node is
**unexecuted**; the hosted preflight resolves that prerequisite. Do not claim it
has been provisioned from this command plan.

If enforcing SELinux prevents this artificial device fixture, report that
subcase and the full frozen suite **blocked**. The coordinator may separately
approve a disposable **permissive ABI-diagnostic** run to exercise the owned
nonregular-file path; record that mode explicitly, keep execution nonroot, and
never count it as an enforcing Android/Next gate. Do not silently call setenforce,
modify production policy, skip the assertion or split off a fake passing suite.
The release Next gate uses a fresh enforcing emulator, never this modified one.

### Runtime input bytes and launch

Fetch the completed compatible native runtime only on the hosted runner through
`select_runtime_source`, with `required=("android-x64",)` for these x64 ABI jobs.
Reuse strict PR merge-parent binding on PRs and exact main-input rules on main.
Keep its newest-compatible failure/wait policy; no older-success fallback.
Use artifact IDs returned by the selector, not names guessed from another run.
Allow 120 minutes for its producer wait plus separate setup/execution budget.

After sidecar filename/SHA-256 and safe extraction, replay
`validate_runtime_selection_source(selection)` and
`verify_runtime_payload(payload, "android-x64", selection)`. Retain the original
payload unchanged. Materialize every selected manifest `files[].path` from its
flattened `files[].asset` bytes, with path/size/hash/link checks. This reconstructs
`sysroot/` and licenses; copying hash-named `.bin` files directly is not a sysroot.
Choose adapter/backend by verified native inventory role, not a filename glob.
Copy the complete matching native dependency closure without stripping it.

The shell-owned sysroot/input ownership is deliberate; installed native library
ownership is a different boundary. Record device-side copied bytes and compiler/
adapter/guest provenance. A host library or wrong-ABI stub cannot satisfy the run.

Hosted device launch shape after real provisioning:

```sh
# Assert shell id -u == 2000, not just != 0. Bind the explicit device serial.
# BACKEND is the unique selected manifest backend basename, not user input.
adb shell "GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted \
  LD_LIBRARY_PATH=/data/local/tmp/qf-abi-native \
  /system/bin/timeout -k 5s 2400s \
  /data/local/tmp/qf-abi-native/toolchain_abi_test \
  /data/local/tmp/qf-abi-native/libqfli_miri.so \
  /data/local/tmp/qf-abi-sysroot \
  /data/local/tmp/qf-abi-native/$BACKEND /data/local/tmp/qf-abi"
```

The future controller must verify the image's timeout CLI and propagate the
remote exit code. A host `timeout adb ...` alone does not stop the device process.
Use a device watchdog plus an independent host deadline and confirmed device
process cleanup. The frozen C suite does not daemonize or create grandchildren;
its worker/poller threads must finish before session destruction. Require exit0
**and** the actual final `toolchain ABI: real Android source/root/argv/output/lifecycle probes passed`
line, complete logs and environment identity. A timeout, assertion, skipped
special fixture or lost adb connection is not a pass.

Covered real probes are identified at `toolchain_abi_test.c:259-853`: nested
entries/sibling includes; caller-input copying; pinned-root replacement; no guest
filesystem writes/temp; outside/prefix/link/FIFO/socket/device/owner denials;
0111 search-only ancestors; env macros; post-create source growth; actual
stdin/EOF/raw output; nonexecuting analysis/type errors; drain/drop truncation;
block/memory/time limits; busy2, concurrent polling/cancel/join and fresh retry.
The old OHOS ABI/analysis/fs/debug suites remain separate required preservation
evidence; legacy Android host refusal does not execute those old behaviors.
Deterministic **mid-read** growth and repeated UTF-8 retry/cumulative-accounting
stress remain additional tests, not coverage supplied by post-create growth.

## 6. Next-UID acceptance and receipt dependencies

### Next: missing actual gate implementation receipt

Normative Next contract is amendment 5 commit
`67b384e0be946af43796852ceb920f15ee0b5c42`, task
`.trellis/tasks/12-02-cross-app-toolchains/`, design blob
`40c81bc0e2da3c9339ecaab8c0069627d92c637a` and release-record schema blob
`6a26e4ee516724c7555665e7a5e58bef126e1a20`.

- Design `:125-139`: install Next plus the pure extension; launch from Next's
  actual app process. Child UID must equal Next's UID and executable path must
  be the extension's installed `ApplicationInfo.nativeLibraryDir`. No adb shell,
  run-as, extension-owned app process or private-storage executable substitute.
- `:514-528`: exact current signer SHA-256 sets including cardinality. A shared
  temporary key signs **copies** of Next, instrumentation and candidate. Require
  mismatch, lineage-only and multi-signer negatives; no debug bypass.
- `:961-984`: authoritative process-group lifecycle, 2-second TERM grace then
  KILL, up to 3 seconds for reap/drain acknowledgement, late-start fencing and
  leases retained through confirmed cleanup. A C cancel result is not this proof.
- `:1675-1717`: immutable reviewed reusable-workflow and direct upload-output
  mappings, candidate-specific generated test plan, report/writer identities,
  signed gate/promotion subjects and authenticated exact run-attempt invocation.

Request from Next coordinator w6D:p1 the full accepted `nextSha`, actual reusable
workflow path/blob, instrumentation APK/source/build interface, test-plan
generator/catalog/transitive fixture paths and hashes, uploader/output mappings,
attestation action/verifier pins and authenticated claim API, package/probe
report schema/entry commands, and successful hosted run/job evidence. No guessed
workflow filename, CLI or placeholder SHA is an assignable release integration.
The already inspected Next host source at `546585cd...` contains discovery,
signer and snapshot checks, not this delivered two-profile gate receipt.

The Next gate must run both profiles in section 4 with enforcing SELinux and
real nonroot Next identity. It must test all declared actions through the real
PIE/JSONL path, source/assets leases, request admissions, EOF and limits,
retention/truncation, compiler diagnostics, cancellation during preparation/
stdin/compiler/run, blocked output readers, session/busy/stale generations,
process/stream cleanup and update/removal failures. P5's child-specific capture,
240-byte Unicode paths, request stdin bounds and malformed native-result tests
remain required; the C suite is not their replacement.

Current versioned capability profiles are empty/unavailable. A native ABI test
may directly exercise candidate run/analyze internals without declaring them.
The frozen release schema requires a nonempty advertised action set. An empty
profile, unsupported_action response or zero-action test loop cannot earn a
release receipt. Enabling run/analyze requires coordinated profile/source review
and the actual gates; it cannot be achieved by a test-only untrusted stage file.

### Core: green source receipt now delivered; consumer wave still absent

The task's earlier reports say Core S3 green was undelivered. New immutable
receipt read during this research supersedes that **evidence status only**:

- Core documentation commit `0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`,
  `.trellis/tasks/12-03-cross-app-toolchains/research/accepted-merge-receipt.md`.
- Accepted implementation merge `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
- Core run `47254204593`, attempt1, push/main, **9/9 success**; `check`
  job `144777262008`, Node receiver `144777261819`, genuine SDK ArkTS
  `144777261962`. Consumer run `47254204633`, attempt1, **2/2 success**,
  jobs `144777261710` and `144777262098`. Both runs' exact SHA, event,
  attempt and job conclusions were independently read through GitHub API.
- Receipt explicitly does **not** authorize a consumer dependency-pin wave.
  Rust `CORE_REF` remains `8e031313ffc8d531c5a6b4d131f721f35da04c86`.
  Obtain root/coordinator authorization, update coherent consumer pins and
  establish exact-source Rust compatibility before consuming the new APIs.

Actual delivered APIs at that accepted merge, not invented symbols:
`tool/interop/canonicalize_capabilities.dart` calls production
`ToolchainCapabilities.decode`; public Dart barrel is
`package:qfli_studio_core/interop/interop_toolchain.dart`. OHOS barrel
`interop/ohos/receiver/v1/index.ets` exports
`createInteropReceiverHost(ports: ReceiverPorts)` and its ports/types.
`tool/interop/sync_ohos_receiver.py --sync|--check --core-root ... --core-ref <full-SHA> --consumer-root ...`
uses immutable blobs and writes `interop/shared/core` plus source manifest/digest.
Receiver sync/device integration is a separate owner assignment, not a native
ABI-compile dependency.

After an authorized wave and hosted dependency preparation, the actual
capability command shape is:

```sh
"$DART" --packages="$CORE/.dart_tool/package_config.json" \
  "$CORE/tool/interop/canonicalize_capabilities.dart" \
  --input "$RUST/toolchain/capabilities.json" \
  --output "$STAGE/assets/qfli-toolchain/capabilities.json" \
  --digest-output "$STAGE/capabilities.sha256"
# Repeat with --check before packaging; no regeneration in the verifier.
```

Canonical capability and digest files have **no terminal LF**; digest is exactly
64 lowercase ASCII bytes. The old Rust pin lacks the generator and must fail,
not trigger a Python/Rust capability serializer fallback.

### Build receipt is not independent binary provenance

`research/native-driver-plan.md` section 10 records the actual limitation:
`verify_driver_build` compares current driver bytes/public config marker to a
receipt reconstructed from those same bytes. It is consistency checking, not an
authenticated source-to-binary attestation. The module's trusted external
manifest digest anchors native-file projection; computing that expected digest
from arbitrary substituted input does not establish trust.

Next/release receipts must authenticate separate-runtime source/build/output
subjects, producer workflow/job/run/attempt, artifact IDs/API digests and actual
payload bytes. P5's module-local `native-driver-build.json` is **not** the
normative signed `runtimeBuildReceipt`. Do not invent a second local schema or
relax the producer-byte chain to fill this missing receipt dependency.

Keep amendment identities coherent in the later integration: the frozen module
and driver builder still name amendment4 in their `CONTRACT_SHA`; the task adopts
amendment5. Coordinator and owners must align constants/fixtures in one reviewed
slice without calling amendment4 an amendment5 execution receipt.

## 7. Exact next assignments and order

These are proposed disjoint assignments, **not edits or new ownership granted
by this worker**. Coordinator rechecks live ownership before dispatch.

| Order | Exact files the coordinator can assign | Work and gate |
| --- | --- | --- |
| 1 — independent now | **New** `scripts/android_toolchain_gate.py`, `scripts/test_android_toolchain_gate.py`; existing `.github/workflows/native-runtime.yml` | Hosted-only NDK/header/C orchestration using existing helpers; both actual target compiles, native symbol/ELF/RELRO evidence and bounded reports. No adapter/driver/module source edits. Keep script/output paths disjoint and original runtime archive unchanged. |
| 2 — after successful exact native producer | Same new controller/tests plus `.github/workflows/toolchain-driver-checks.yml` | Separate API29 and ps16k x64 jobs; reuse actual selector/extractor/verifier, safely materialize guest files, provision/preflight real special files, execute full nonroot C suite, bounded watchdog and cleanup. Read-token only in resolution; downloads only into RUNNER_TEMP on the runner. Add `actions: read` only where needed. |
| 3 — owner handoff, not concurrent rewrite | `scripts/toolchain_driver_build.py`, `scripts/test_toolchain_driver_build.py`, `native/toolchain_driver/**`, `android/toolchain/prepare_inputs.py`, `android/toolchain/test_prepare_inputs.py` | Existing P5/P2/module owners complete driver/committed-lock/action/receipt/contract alignment and trusted manifest anchor. Preserve all frozen `native/miri_adapter/**` sources. Driver helper build uses the same selected two-ABI runtime, not a separate adapter build. |
| 4 — after Core wave and Next implementation receipt | **Proposed new** `tool/ci/toolchain_android.py`, `tool/ci/test_toolchain_android.py`; `.github/workflows/app-installers.yml`; `.github/release-artifacts.json` | Dedicated pure-module staging/package/provenance, actual pinned Next reusable gate and unchanged-member promotion. Preserve ordinary product entries. Do not add the release route before gates exist. |
| 5 — coordinator evidence | This task's receipt/plan integration and `docs/development.md` | Record source/pins/run/attempt/jobs/ABI/device identity, hashes, blockers and final main results. Task/spec metadata and Git/PR/CI remain coordinator-owned. |

For orders 1-2, a proposed controller may expose `compile`, `resolve`,
`materialize` and `execute` modes, but **no such CLI exists yet**. Review its
actual interface/tests before wiring workflow commands; do not dispatch a
fictional Next or ABI helper as if already implemented. Existing exact commands
available now are the C/NDK procedures above and hosted helper discovery:

```sh
python -m unittest discover -s scripts -p test_toolchain_driver_build.py -v
python -m unittest discover -s scripts -p test_ci_native_runtime.py -v
python -m unittest discover -s tool/ci -p 'test_*.py' -v
python -m unittest discover -s android/toolchain -p test_prepare_inputs.py -v
# After order-1 source exists, require its file/tests before discovery:
python -m unittest discover -s scripts -p test_android_toolchain_gate.py -v
```

New controller regressions must cover hosted guard; wrong NDK/header/ABI;
missing/symlinked C source; failed clang/ELF checks; missing/changed payloads;
unsafe materialization; wrong image revision/UID/page size; actually missing or
unopenable special files; incorrect ownership/modes/base contents; timeout/adb
loss/nonzero/assertion; cleanup not confirmed; bounded redacted publication;
and zero-test/skip success rejection. Mocks cover orchestration only. The real
hosted Android jobs establish the fixture and native behavior.

After stage prerequisites exist, use existing owner build commands, **hosted
only**, preserving strict committed-source checks:

```sh
python scripts/toolchain_driver_build.py build --stage "$STAGE" \
  --toolchain "$TOOLCHAIN" --ndk "$NDK" --work-root "$RUNNER_TEMP/driver-build"
python scripts/toolchain_driver_build.py verify --stage "$STAGE"
# Prepared Core/Dart, generated manifest/digests and all six properties required:
android/gradlew -p android/toolchain --no-daemon assembleRelease \
  -PqfliToolchainInputDir="$STAGE" -PqfliToolchainPython="$PYTHON" \
  -PqfliToolchainCoreDir="$CORE" -PqfliToolchainDart="$DART" \
  -PqfliToolchainManifestSha256="$MANIFEST_SHA256" \
  -PqfliToolchainCapabilitiesSha256="$CAPABILITIES_SHA256"
"$ANDROID_HOME/build-tools/36.0.0/zipalign" -c -P 16 4 "$APK"
```

The Gradle example must run from an invocation context where the existing
wrapper resolves its own distribution; the workflow owner must verify wrapper
working-directory handling. This is not permission to run the parent Flutter
settings or add a new wrapper. Actual module APK/merged-manifest/metadata-string
checks, both native inventories and source-bound manifest digests remain
mandatory; a successful Gradle process alone is not package acceptance.

Final producer remains `app-installers.yml`, application identity
`com.azurekiln.qfli.rust.toolchain`, exact final artifact
`qfli-toolchain-rust-android`, single glob
`packages/qfli-toolchain-rust-*-android-arm64-x64.apk`. Candidate, gate and
promotion share one run/attempt; candidate APK/provenance/SHA256SUMS member
bytes are unchanged by promotion. Temporary test-signed copies are never the
promoted candidate. Production signing stays in private `qflistudio-release`.
No branch/PR/native-only artifact is substituted for a completed main release.

## 8. Required evidence and coordinator inspection

Persist one bounded diagnostic per named check with repository, actual checkout
SHA (including PR merge SHA and ordered parents), relevant Git objects, source/
header/lock hashes, selected native run/attempt/artifact IDs/digests, compiler/
adapter/guest record hashes, NDK/API/clang/header identities and library hashes.
Device records also bind image/revision/tool versions, fingerprint, ABI,
observed UID/context/page size, SELinux mode, real fixture metadata/raw-access
preflight, command exit/assertions, watchdog outcome and confirmed cleanup.
Keep all artifacts on GitHub and separate compile, ABI execution, packaged
Next-UID behavior, promotion and production-signing evidence.

Read-only coordinator metadata commands (no dispatch/rerun/control implied):

```sh
gh run list --repo azurekiln2333/qflistudio-rust --workflow native-runtime.yml --branch main
gh run list --repo azurekiln2333/qflistudio-rust --workflow toolchain-driver-checks.yml --branch main
gh run view <run-id> --repo azurekiln2333/qflistudio-rust --json headSha,event,attempt,conclusion,jobs
gh run view <run-id> --repo azurekiln2333/qflistudio-rust --log-failed
gh run list --repo azurekiln2333/qflistudio-rust --branch main
```

**Open gates at this handoff:** exact-source both-ABI header/C/native compile;
actual nonroot API29 and ps16k C execution including special-file feasibility;
deterministic mid-read/retry stress; independent driver provenance; Rust's
authorized Core consumer wave/compatibility; Next's actual accepted UID/harness/
uploader/verifier/test-plan receipt; all declared-action execution; unchanged
candidate promotion and central signing. Core's accepted hosted source receipt
is delivered and must not be relabeled missing. No open gate is converted to a
pass by this READY planning handoff.
