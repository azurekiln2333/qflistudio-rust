# Android device identity acquisition — primary sources and hosted gate

## 1. Decision and boundary

**The four exact upstream archive candidates below are established. Complete
execution-ready expected identities are not acquired.** The image and
platform-tools catalogs publish SHA-1. Google separately publishes the selected
emulator archive's SHA-256. Complete installed inventories, property text,
emitted version text, per-profile fingerprints and fixture feasibility require
**two independent GitHub-hosted acquisition runs and a committed review before
the frozen ABI controller may execute**.

This is acquisition research, not an SDK install, boot, test, ABI execution,
Next-UID, release or availability result. No hosted acquisition run ID is
supplied. Probe source and the Cloud checks workflow remain frozen.

Authorized existing task: `.trellis/tasks/12-03-cross-app-toolchains`,
`task.json` status `in_progress`. Assigned worktree:
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Only this new report belongs to this worker. No task pointer, task metadata,
planning artifact, executable source, workflow, shared behavior, UI, default,
primary checkout or `icon/` was changed. The coordinator owns review, Git writes,
publication and CI controls. This report authorizes none of those operations.

Recovery identity was verified from PI environment and the current session's
model/thinking events: provider `newapi`, model `gpt-6.1-sol`, thinking `max`,
Herdr `w6C:p3`, session `01a241b1-dd99-74d5-8512-6738dd802584`.
No model switch was requested or performed.

## 2. Evidence recovery and frozen source

The prior research was recovered selectively from this worker's own session
`01a24157-c928-74d5-8512-6735d613fb73`, started
`2026-12-04T13:56:41.907Z`. Relevant text and message IDs were extracted in
memory; the transcript was not copied into the repository.

Local recovery source:
`C:/Users/lichengyu/.pi/agent/sessions/--E--MyNewProjects-QFLIProjects-qflistudio-rust--/2026-12-04T13-56-41-907Z_01a24157-c928-74d5-8512-6735d613fb73.jsonl`.
Observed bytes: `460929`. Observed SHA-256:
`8fde679f953a90b36bd2c50d0f591390f0405acdf88508f7ee17482ed0eaab5f`.
This is a local recovery locator and hash, not an upstream checksum or a
request to version session/runtime files.

| Recovered item | Session message ID | Evidence |
| --- | --- | --- |
| Initial image catalog package elements | `f5cce610` | Both exact package paths, revisions, sizes, SHA-1 and minimum emulator dependencies |
| Initial tool catalog elements | `a58137c9` | Stable platform-tools and emulator, plus distinct preview emulator |
| Completed earlier answer | `2867f8f4` | Archive table, published emulator SHA-256 and bootstrap ordering |
| Repeated image catalog text | `84e3a0c2` | HTTP 200; response Date `Fri, 04 Dec 2026 15:13:04 GMT` |
| Repeated Linux tool catalog text | `af18d79c` | HTTP 200; same response Date |
| Emulator archive checksum section | `e55d84e1` | HTTP 200; exact Linux URL, bytes and published SHA-256 |
| Platform-tools release section | `c35450a0` | HTTP 200; `37.0.3 (November 2026)`; no SHA-256 text match on inspected page |
| sdkmanager and page-size guidance excerpts | `828a451f` | HTTP 200; package-path/channel syntax and actual `getconf PAGE_SIZE` guidance |

These are recovered official **text observations**, not fresh network requests
in this recovery session. No archive URL was fetched. The saved excerpts do not
claim to preserve hashes of the full remote XML/HTML responses. Future hosted
acquisition must retain its own selected metadata, raw responses and hashes.

Read-only recovery HEAD:
`2e8816cb5ec26a681b3d42cd61259be98cf22144`.
The coordinator has captured the formerly untracked controller at
`770732a81483b4ecb3d7e22ca67ddaa1545f0a85`. Its raw saved hashes still match
`android-device-implementation.md`; this does not establish executable results.
Source references below use the observed HEAD and these immutable blobs.

| Source path | Git blob at observed HEAD | Saved SHA-256 |
| --- | --- | --- |
| `scripts/android_toolchain_device.py` | `5689ee083335a938ad426204e989bf01f892f535` | `44a470fa04e645b2d795cc00a0b514b1f4c317eab0e3d88a3495d68446a2fe21` |
| `scripts/android_toolchain_device_runner.c` | `a873a028936f7a0c88479a8f2f21bf0937f8d3ec` | `44840121549124fdb60a5a514dfaaab5c26303e07131affa3378bc6982aa9d1d` |
| `scripts/test_android_toolchain_device.py` | `e142745e1bedc070a807350b55f4a606e508fdb6` | `63b799840ee274f4bb77a87224eac245a807c3f0c3fba17030dc11e05538cdc9` |
| `scripts/android_toolchain_gate.py` | `d57b05ba4418bb6b7a29e5c7fe7008bd6c0c21e4` | `19a8258761f9f08b3963bc7af9214e633f1c44b66bc72fc78487b077161655f2` |
| `.github/workflows/toolchain-driver-checks.yml` | `fdcbbe2595ed1229c432d7d2409b1b8adcbb248e` | `90407a3fd095be301016c738cf27b09dcf9fffa31d00a319f9a917b0d3ce2d74` |
| `.github/workflows/native-runtime.yml` | `a04f7cbe600c30e48a94fbeedcecc150d748ea57` | `0626063a43dcfedf8f3dd16cfe68cadf1a651d7aa19cf14881cdd62c3aa96398` |
| `.github/workflows/cloud-checks.yml` | `024cc519d9258a5b8ca77e0421035084aee5d9b5` | `3b66239fbe4b059aedf34d23b2e22d1e8bef52fd97c4cebdab7505dfe8971777` |
| Task `research/android-device-implementation.md` | `852aaf8ee57aeefc2230f85c23302a24d1bcdef6` | `a863019a8e5ef92d4856ab47f3a842a10ae541b4df4f382e108958dd6651baea` |

Concurrent app-installer and APK/controller worker files were present and
preserved. This report does not capture, review or adopt those evolving files.
The selected worktree's `origin` fetch and push URLs both reported
`https://github.com/azurekiln2333/qflistudio-rust.git`; no remote was changed.

## 3. Exact primary-source archive candidates

### 3.1 Authoritative text locations

1. Image package/version/size/SHA-1 catalog:
   <https://dl.google.com/android/repository/sys-img/google_apis/sys-img2-3.xml>.
   **Both** selected images occur here, including `google_apis_ps16k`.
   No separate successful ps16k catalog URL was established.
2. Emulator and platform-tools package/version/size/SHA-1 catalog:
   <https://dl.google.com/android/repository/repository2-3.xml>.
3. Official emulator archive page:
   <https://developer.android.com/studio/emulator_archive?hl=en>.
4. The page's inspected checksum-table frame:
   <https://developer.android.com/frame/studio/emulator_archive_63b0395fa319eef265ad04d18a964240203068853f29f906079644ae79afc47f.frame>.
5. Platform-tools release notes:
   <https://developer.android.com/tools/releases/platform-tools?hl=en>.
6. SDK manager package/channel contract:
   <https://developer.android.com/tools/sdkmanager?hl=en>.
7. Actual Android page-size observation guidance:
   <https://developer.android.com/guide/practices/page-sizes?hl=en>.

These are metadata/documentation sources. A versioned URL and catalog checksum
are not evidence of installed or booted bytes.

### 3.2 Selected archives

| Component / profile | Exact package and final revision | Exact archive URL | Published bytes | Published SHA-1 |
| --- | --- | --- | ---: | --- |
| API29 / `api29-x64` | `system-images;android-29;google_apis;x86_64`, `13` | `https://dl.google.com/android/repository/sys-img/google_apis/x86_64-29_r13.zip` | 1314706136 | `50c2953ab13f312ed797a961577ee74a911d087d` |
| API35 16-KiB / `x64-16k` | `system-images;android-35;google_apis_ps16k;x86_64`, `5` | `https://dl.google.com/android/repository/sys-img/google_apis/x86_64-ps16k-35_r05.zip` | 1696342085 | `d709cf26b375abecfbbf5803afd20749ddfa2865` |
| Linux x64 emulator | `emulator`, `37.3.10`, build `16970787`, stable `channel-0` | `https://dl.google.com/android/repository/emulator-linux_x64-16970787.zip` | 350068887 | `5f7314368fc6c05c937f6991bb4106214dc389e7` |
| Linux platform-tools containing adb | `platform-tools`, `37.0.3`, stable `channel-0` | `https://dl.google.com/android/repository/platform-tools_r37.0.3-linux.zip` | 9571024 | `e1579b288a7ae4e9bc28dedec6a154d78b3c04ed` |

The checksum-table section is titled **Android Emulator (37.3.10) Stable**,
dated **Nov 19, 2026**. Its exact Linux download href is also preserved:
`https://redirector.gvt1.com/edgedl/android/repository/emulator-linux_x64-16970787.zip`.
The table identifies the same filename and `350068887` bytes as the catalog.
Google-published Linux emulator SHA-256:

`a4405349d8a9c52136ab7861e5331dc40e85574bd91cb8889a298a2ff4c52e26`

The API29 catalog requires emulator minimum `30.8.2`. The API35 ps16k catalog
requires minimum `33.1.24` and reports extension-level `13`. Those are package
metadata, not another Android package path or tested tool pins. Both images
are stable `channel-0`. The ps16k element also carries `page_size_16kb` and
`google_apis` tags; preserve its exact package path from the table.

The tool catalog simultaneously listed **preview** emulator `37.4.2`,
`channel-2`, archive `emulator-linux_x64-16982698.zip`, bytes `353128373`,
SHA-1 `68cef99afee0bdc875acb671082cb75a46a4ab79`. That is **not selected**.
Do not substitute it for the stable `37.3.10` candidate.

### 3.3 Hash provenance and limits

| Identity | Available now | Still required |
| --- | --- | --- |
| Emulator archive SHA-256 | Google-published value above, with exact table source | Verify downloaded archive against it on both hosted runs |
| Both image archive SHA-256 values | Not established in the inspected primary sources | Independently compute from each hosted download and compare the two runs |
| Platform-tools archive SHA-256 | Not established in the inspected catalog/release page | Same two-run hosted derivation |
| All installed file SHA-256 values | None acquired by this research | Complete independent installed inventories, including manager metadata |
| adb binary version/build text | No exact output acquired | Execute the selected adb under the frozen environment on both hosted runs |

A derived image/platform-tools SHA-256 must be labeled **hosted-derived**,
anchored to the recorded Google HTTPS catalog/size/SHA-1 evidence. It must not
be relabeled a Google-published SHA-256 or signature. No detached `.sha256`
endpoint for those three archives was established. Do not invent one.
Two matching observations establish reproducibility of observed bytes, not an
independent publisher signature or stronger authenticity than the recorded
upstream evidence. The coordinator must explicitly review that trust boundary.

`36.1.9` and `36.0.2` at
`scripts/test_android_toolchain_device.py:205-206` are synthetic fixture values.
They are **not** emulator/adb pins. Likewise `37.0.3` is the package revision,
not a guessed complete `adb version` transcript. Emulator `37.3.10` is a real
archive acquisition candidate; compatibility with the frozen launch flags has
not been observed.

## 4. What the frozen expected-identity contract consumes

Source: `scripts/android_toolchain_device.py:276-407`, especially
`verify_expected:335-407`; implementation report `:157-199`.
This is an existing closed schema, not a proposal to extend it.

| Object / field | Exact contract and required evidence |
| --- | --- |
| Top level | Exactly `schema`, `profile`, `review`, `image`, `emulator`, `platformTools`, `device` |
| `schema` / `profile` | Integer `1` (not boolean/string/float); exact `api29-x64` or `x64-16k` |
| `review` | Exactly `repository`, full lowercase 40-hex `commit`, canonical relative `path`, full 40-hex `blob`; matching immutable review object must resolve locally in the repository |
| `image` | Exactly `package`, final numeric revision **string**, `sourcePropertiesText`, `files`; revision fixed at `13` or `5` |
| `emulator` / `platformTools` | Same four fields plus nonempty exact `versionText`; selected package is `emulator` / `platform-tools` |
| `sourcePropertiesText` | Entire UTF-8 decoded `source.properties`, including line endings/final newline; read bound 65536 bytes; exactly one `Pkg.Revision` must equal the chosen revision spelling |
| `files` | Nonempty, complete sorted unique list of closed `{path,size,sha256,mode}` rows; size and mode are integers, lowercase SHA-256, mode in `0..0777`; maximum 10000 rows with additional directory-count bounds |
| Component `package.xml` | Real installed `localPackage`, exact package path, final numeric revision, no preview/entity/doctype; numeric XML revisions compare as three-part tuples, while property text remains exact |
| Tool `versionText` | Exact decoded stdout **followed by** decoded stderr, not shell-interleaved order; no trimming; at most 16384 characters; emitted by absolute `emulator -version` / `adb version` |
| `device` | Exactly `fingerprint`, `abi="x86_64"`, `context="u:r:shell:s0"`, integer `uid=2000`, boolean `enforcing=true`; actual nonempty fingerprint is mandatory |

Each inventory row's path is canonical relative POSIX spelling. Every regular
file under each selected component is covered, including hidden files; no
missing/extra subset is accepted. Symlinks, linked directories, hard-linked
regular files, special files, unsafe paths, unreadable traversal and oversized
inventories fail. Record POSIX mode as the integer, not an octal-looking string.
An observed archive containing disallowed entries is a blocker, not permission
to dereference, omit or rewrite it to manufacture a passing inventory.

Required image entries include `source.properties`, `package.xml`, `system.img`,
`userdata.img`, `ramdisk.img`, and a `kernel-*` file. Tool inventories include
the actual `emulator` / `adb` executable and both metadata files. Additional
files are still included. Archive hashes cannot substitute for these installed
inventories, and bare extraction without valid installed package metadata is
insufficient. Do not fabricate `package.xml` to satisfy the check.

The expected JSON is a committed regular source file under the checkout,
outside SDK roots, bounded to 4 MiB. Its worktree bytes must match its Git blob
exactly (`scripts/toolchain_driver_build.py:168-175`). Archive URLs, upstream
checksum algorithms, acquisition run IDs and raw evidence links belong in the
separate review/evidence record; adding them to this closed JSON would reject.

### Exact environment and repeatability

`scripts/android_toolchain_gate.py:228-234` supplies a reduced environment:
absolute executable selection, `PATH=os.defpath`, work-root `HOME`/temp paths,
`LANG=C.UTF-8`, `LC_ALL=C.UTF-8`, hosted guard variables and no read tokens,
ambient loader overrides or compiler flags. `run_device:1262-1264` adds the
selected SDK root as `ANDROID_HOME` and `ANDROID_SDK_ROOT` before version capture.
The version checks occur before private adb/AVD environment additions.

Acquisition must use that environment and the **intended execution SDK path**.
For example, an absolute `Installed as ...` line cannot be guessed or removed.
Record stdout/stderr separately, raw-byte hashes, exit codes and the exact
`stdout + stderr` decoded text used by the controller. Use its UTF-8 decoding
semantics; investigate invalid/unexpected output rather than silently changing
encoding. Repeat both version commands within each run and across runs.
Use reproducible absolute SDK/work paths on otherwise clean hosted machines.
If path-, host- or run-dependent text changes, stop and review the recipe.
Do not normalize a discrepancy, trim a newline or weaken the frozen equality.

### Bootstrap constraint

`run_device:1275-1285` calls `verify_expected` **before** runtime selection,
compilation or VM boot. The command therefore cannot discover its missing
fingerprint/inventory and approve those same observations in one run.
No accept-installed/latest/capture-and-trust option exists. A separate,
acquisition-only collector is required; an example JSON containing invented
fingerprints, zero hashes or fixture versions is not a prerequisite receipt.

## 5. Controlled observation boot and special-file feasibility

Reuse the frozen shape, not the older unbounded `adb wait-for-device` snippets
in historical plans. Source:
`android_toolchain_device.py:707-820,932-1024,1250-1369`.

### 5.1 Ownership and cold boot

- Use only a fresh GitHub-hosted Linux runner, with
  `GITHUB_ACTIONS=true`, `RUNNER_ENVIRONMENT=github-hosted`, and confined,
  disjoint directories below `RUNNER_TEMP`. No SDK/AVD/cache/snapshot restore.
- Preserve the source SHA, workflow blob, job/run/attempt identities, runner
  image/version, toolchain/installer identities, KVM permissions, memory and
  storage observations. The frozen ABI preflight requires KVM read/write,
  eight GiB free scratch and five GiB available memory; acquisition also needs
  explicit archive/extraction headroom beyond those preboot minima.
- Build a new AVD name/nonce and private Android user/AVD homes. Match
  `prepare_avd:794-809`: x86_64, two cores, 4096 MiB RAM, 4-GiB data partition,
  exact image directory/tag, no Play Store, forced cold boot, no fast boot.
- Select and verify the **absolute** reviewed adb/emulator executables, not
  ambient `PATH` tools. Start a privately owned foreground adb server as
  `adb -L tcp:localhost:<private-port> server nodaemon`.
  All clients use `-H 127.0.0.1 -P <private-port> -s <explicit-serial>`.
  Retain `ADB_SERVER_SOCKET=tcp:127.0.0.1:<private-port>`,
  `ANDROID_ADB_SERVER_PORT` and `ADB_SERVER_PORT` in the launch environment.
  Record PID/start/group/session ownership and refuse an absent/replaced server
  rather than auto-starting or touching shared `:5037`.
- Reserve an even emulator console port in `5554..5682` and its adjacent port.
  Verify the serial resolves to this run's AVD name. Use bounded socket,
  transport, UID and `sys.boot_completed=1` waits plus process-health checks.
- Match the frozen launch flags:
  `-no-window -no-audio -no-boot-anim -no-snapshot -wipe-data`
  `-gpu swiftshader_indirect -accel on -memory 4096 -no-metrics`
  `-adb-path <selected-absolute-adb>`, explicit AVD and console port.
  Unsupported flags or failed acceleration are failed acquisition observations,
  not permission to silently select another emulator/GPU mode.
- Reinventory immutable SDK components after version commands and after boot,
  then confirm owned VM/server cleanup on success, failure and cancellation.
  Record missing finalizers/reap/stream EOF as unconfirmed, never successful.

### 5.2 Actual device identities to observe twice

For **each** profile in **each** independent acquisition, retain actual values
and full bounded command transcripts for:

| Observation | `api29-x64` | `x64-16k` |
| --- | --- | --- |
| `ro.build.version.sdk` | Exactly `29` | Exactly `35` |
| `ro.product.cpu.abi` | Exactly `x86_64` | Exactly `x86_64` |
| `getconf PAGE_SIZE` | Exactly `4096` | Exactly `16384` |
| `id -u` / shell context | `2000` / `u:r:shell:s0` | Same |
| `getenforce` | `Enforcing` | `Enforcing` |
| `ro.build.fingerprint` | Actual nonempty value; not acquired here | Actual nonempty value; not acquired here |

Record `id`/GID, ABI list and kernel information as supporting observations,
not substitutes for exact required fields. Context transport permits the exact
context or one kernel terminal NUL; reject embedded/repeated NUL, whitespace,
controls or non-ASCII instead of generic stripping (`Device.selinux_context`).

A small acquisition-only native preflight can additionally record real,
effective and saved UID/GID2000, `uname=x86_64`, in-process
`sysconf(_SC_PAGESIZE)`, actual API, `/proc/self/attr/current`, and
`/sys/fs/selinux/enforce=1`. The later **accepted suite process** must still
make its own checks (`android_toolchain_device_runner.c:96-112`). A shell
`getconf` result or separate preflight cannot replace those same-process checks.
Describe the second profile as the Android x86_64 ps16k emulator environment,
not physical x86 hardware with a native 16-KiB MMU granule.

### 5.3 `/data` nodev and the real character node

Observe the actual `/proc/self/mountinfo` covering the intended
`/data/local/tmp/qfd-<nonce-prefix>/base/special-fixtures/device.bin`.
Select the **longest unambiguous covering mount**, decode mount escapes, and
retain its raw line, mount/parent IDs, device, root, mount point, filesystem,
source, mount options and super options. Rootability alone says nothing about
this mount or SELinux access.

If `/data` or a deeper covering mount has `nodev` in either option set, stop
before root provisioning/native fixture entry. Even a successful `mknod`,
`chown`, `chmod` and `chcon` cannot make a node on a nodev mount openable.
The frozen controller records `fixtureMount` and fails this prerequisite
(`fixture_mount_evidence:932-961`, `provision:993-999`). The archive/catalog
text does not determine either image's actual mount options.

Only when that gate passes may a disposable observation provision the same
short, shell-owned mode0700 base and `special-fixtures` layout. Restrict root
use to these real leaves, preserve every command failure, then unroot:

- `wrong-owner.bin`: nonempty root-owned regular file, mode0644, readable as
  UID2000. The suite requires a real successful raw read, not EACCES.
- `device.bin`: actual character device major1/minor3, UID/GID2000, mode0600,
  label `u:object_r:null_device:s0`.

Require Enforcing before/during/after provisioning. Always attempt bounded
`adb unroot` and verify UID2000 after a root attempt. A separate acquisition
native preflight must check real node metadata and successfully
`open(O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK)`, `fstat` the same object and
read EOF, under shell context/Enforcing. Metadata or `test -c` alone does not
establish raw-open feasibility. Match the later wrapper's checks at
`android_toolchain_device_runner.c:116-149` without invoking the ABI suite.

If the mount, creation, relabeling, unroot, raw open/read or cleanup fails,
retain the exact phase/error as a **blocked/failed feasibility result**. Do not
remount, change mount namespaces/policy, run `setenforce 0`, switch to a
privileged suite, relocate fixtures to `/dev`, replace the node with a regular
file/symlink/missing path or skip the hard subcase. Any new mount/image design
needs separate explicit review. An acquired SDK identity may still be valid
as observation data; it cannot unblock full ABI execution while this
prerequisite is blocked.

## 6. Ordered two-run hosted acquisition procedure

All execution below is **future GitHub-hosted work**, subject to coordinator
approval/publication and the existing cloud freeze. No step was executed here.

### A. Freeze an acquisition-only recipe before running it

1. Coordinator assigns new disjoint ownership slices from section 7 and reviews
   the collector, focused regressions, optional native preflight, selected
   metadata/archives, setup/materialization recipe and workflow. Commit exact
   source/action identities. Preserve all frozen probe/cloud/controller bytes.
2. Select the four versioned archives in section 3, never a floating
   `*-latest.zip`. Pin or provenance-bind the **actual** cmdline-tools /
   sdkmanager/materialization implementation and prerequisites. This research
   does not supply a cmdline-tools revision/hash, so that is an explicit open
   acquisition prerequisite, not permission to use `cmdline-tools/latest`.
3. Choose a reproducible isolated SDK installation recipe that generates valid
   installed `package.xml` and proves payload equality with the selected
   verified archives. Preserve extraction tool/version/mode behavior and all
   manager-generated files. Reject unsafe archive members and inventory types.
   Do not invent local metadata or accept whatever a preinstalled SDK contains.
4. SDK manager's documented argument is an SDK **package path**. `emulator`
   and `platform-tools` do not encode a revision; `--channel=0` selects stable,
   not a historical version. A package-only install must verify the selected
   archive and exact installed revision and fail on drift. Bare unzip, an
   unverified installer cache or a manager that silently fetches another
   revision cannot supply these expected identities.
5. Fix intended SDK/work paths, capture environment, time/output bounds,
   scratch budgets and retention. Define separate observation flags and error
   phases. No producer selection/download, application build/install,
   capability generation, ABI suite, Next gate or promotion belongs here.

### B. Acquisition run A: observe, never approve

1. Run from the reviewed immutable source/workflow on clean GitHub-hosted
   Ubuntu 24.04 machines. Collect both profiles as independent disposable jobs,
   with `fail-fast: false` so a blocked profile retains its own evidence.
2. Retain source SHA/trees/blobs, workflow event/ref/run ID/attempt/job ID,
   runner image identity, exact selected metadata (including response/fetch
   identities), installer provenance and expected archive URLs/sizes/checksums.
   Fetch metadata and archives **only on the runner**. Record requested and
   resolved download URLs without permitting an unreviewed source substitution.
3. Before extraction/execution, verify each complete archive's exact size and
   published SHA-1. Also verify the emulator's published SHA-256. Compute
   archive SHA-256 for **all four**, preserving the publisher-versus-derived
   distinction. A mismatch fails; no truncation, fallback mirror or repair.
4. Materialize into a new empty confined SDK using the frozen recipe. Capture
   complete `package.xml`, `source.properties`, final revisions and every
   regular-file `{path,size,sha256,mode}` row. Include manager metadata; do not
   exclude it because it is locally generated on the runner.
5. Capture both tool version streams twice with the exact environment/path
   contract in section 4. Preserve raw bytes/hashes, return codes and exact
   controller-compatible text. Compare repeats and verify SDK stability.
6. Boot each profile using section 5. Observe fingerprint/API/ABI/pages/UID/
   context/Enforcing and mount evidence. If allowed, perform the separate
   acquisition-only root/unroot/real-node preflight. Do not call `run_device`,
   materialize a native producer or execute the original C suite.
7. Reinventory inputs, confirm cleanup, and publish only bounded acquisition
   diagnostics/evidence to GitHub using exact artifact IDs/digests. Retain raw
   large inventories in artifacts and their identities in logs/review records;
   never truncate an inventory and call it complete. Keep archives, SDKs and
   build outputs on GitHub, not either local checkout.

### C. Acquisition run B: independent repeat

1. Run the **same immutable recipe/source/workflow** in a second independent
   workflow run with a distinct run ID and new clean hosted machines. Two
   profiles in one run are not two observations of either profile. A workflow
   retry does not substitute for this independent acquisition requirement.
2. No reused SDK, installer cache, archive, AVD, snapshot or artifact from run A
   may seed run B. Acquire and observe again from the selected primary sources.
   Do not import run A's generated expected JSON as a trust decision.
3. Repeat every archive, materialization, inventory, property, version-text,
   device and feasibility observation. Retain separate source/run/attempt/job/
   artifact/digest and cleanup evidence for both profiles.
4. Compare both runs against the same selected metadata and against one another:
   all archive hashes/sizes, exact installed files/modes, complete metadata
   text, repeated stdout-plus-stderr version text, and per-profile fingerprint
   must agree. Verify each run independently met actual identity and fixture
   prerequisites. Nonces/PIDs/ports/run IDs differ as ownership evidence;
   they are not expected static SDK identity fields.
5. Any differing static field, missing job/evidence, invalid inventory,
   policy-blocked fixture or unconfirmed cleanup holds the execution gate.
   Investigate the recipe/provenance and repeat two clean observations after
   any material recipe change. Never fix the result by editing generated pins.

### D. Commit review, then expected documents, then separate ABI execution

1. Coordinator reviews the two independent observations and records a durable
   approval or blocker: exact recipe/source, catalog/checksum provenance,
   archive/inventory hashes, property/version text, per-profile fingerprint,
   run/attempt/job identities, artifact IDs/digests and actual fixture outcome.
   Record hosted-derived SHA-256 values as such. No successful acquisition job
   label replaces review of the full evidence.
2. Commit that immutable review record first. Then commit the two complete
   closed-schema expected JSON documents, each pointing to the **earlier**
   review repository/commit/path/blob. Avoid a self-referential commit identity.
   Ensure the referenced commit/object is available in the future execution
   checkout; default shallow checkout alone does not guarantee this.
3. Keep candidate observation data distinct from approved source. Do not write
   an approved expected JSON into the checkout during execution or add a
   capture-and-accept path to the frozen controller. No expected document or
   review pin is supplied by this research.
4. Only after valid committed identities **and** successful real-fixture
   feasibility exist, and the coordinator lifts the execution freeze, select
   an exact-compatible native producer using the unchanged selector. The
   existing ABI run compiles/inspects its wrapper, verifies original producer
   bytes, executes the full suite and rechecks identity/cleanup. Acquisition
   does not satisfy any of those checks.
5. Adding any future acquisition files under `scripts/` changes the existing
   producer input tree: `tool/ci/app_build.py:60` defines
   `RUNTIME_INPUTS=("native","scripts",NATIVE_WORKFLOW)`. At the integrated
   execution commit, recompute exact Git objects and obtain a new compatible
   producer if required. Never hardcode this report's old tree IDs, reuse an
   incompatible successful run or modify frozen producer bytes in a consumer.

## 7. Minimum future ownership slices and insertion points

**Proposed paths only; none was authored in this research.** Assign owners
before creation and check that another worker has not claimed them. Keep
bootstrap collection separate from the acceptance controller and release jobs.

| Slice | Minimal proposed ownership | Boundary / reuse |
| --- | --- | --- |
| Acquisition collector | New `scripts/android_toolchain_identity_acquire.py` | Hosted guard, metadata/archive verification, recorded materialization, complete observations, bounded owned VM/server lifecycle; reuse frozen inventory/transport/environment semantics read-only, never bypass `verify_expected` in the acceptance controller |
| Native identity/fixture preflight | New `scripts/android_toolchain_identity_probe.c` | Small non-ABI observer for actual process UID/GID/pages/context/Enforcing and real raw-node access; compile with reviewed hosted NDK `27.0.12077973`, record source/compiler/header/binary identities; no Miri library, original suite or marker reuse |
| Focused collector regressions | New `scripts/test_android_toolchain_identity_acquire.py` | Hosted-only tests for archive mismatch, revision drift, complete inventory refusal, exact version text, ownership/timeouts, nodev/malformed mount records, root/unroot failures and uncertain cleanup; fixtures do not count as device observations |
| Isolated workflow | New `.github/workflows/android-device-identity.yml` | A PR-triggered hosted source-contract job plus a separately coordinator-enabled acquisition-only two-profile job; read-only permissions, pinned existing actions, explicit evidence upload and failure cleanup; no native producer/Next/promotion dependency |
| Approval and expected sources | Coordinator-assigned new task research/identity paths after both runs | Review record first; two exact JSON identities later; do not populate placeholders or modify shared task metadata |

The small native observer is required to claim actual same-process raw-open
feasibility during acquisition. If it is omitted, boot/property/inventory
acquisition can still produce observation data, but native fixture feasibility
stays **unobserved** and ABI execution stays blocked. A shell metadata check is
not an equivalent smaller replacement.

### Workflow integration locations, without changing frozen owners

- `.github/workflows/toolchain-driver-checks.yml:3-5` already demonstrates a
  `pull_request` trigger, and `:25-26` starts the separate `parser-bootstrap`
  job. A coordinator-approved alternative to a new workflow is a **new sibling**
  acquisition-only job after that existing job block, not embedded parser steps
  or an extra native bootstrap. Choose one placement, not duplicate collectors.
- The minimal isolated new workflow avoids edits to
  `.github/workflows/cloud-checks.yml`, its reviewed Java probe step,
  `android/toolchain-probe/**`, the frozen device controller/wrapper/tests,
  `.github/workflows/native-runtime.yml`, and the app-installer/Next owners.
  Do not insert execution into any of those files in this slice.
- Reuse the current exact action pins, subject to coordinator review:
  checkout `3d3c42e5aac5ba805825da76410c181273ba90b1`, setup-python
  `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`, upload-artifact
  `cf430e030ddbb5b0abf93d22962f4752f3646cd9`. The existing Python choice is
  `3.13`. No new floating emulator action, unreviewed setup action or guessed
  SDK-manager pin is proposed.
- Keep tests runnable on PRs; acquisition needs an explicit coordinator-controlled
  hosted entry after source review. Two separately authorized runs of the same
  committed recipe provide A and B. This document neither dispatches nor
  changes a workflow trigger, input or CI state.

Acquisition output needs its own label, for example
`android-device-identity-observation`, not the existing
`android-toolchain-shell-abi-diagnostic` pass label. Record observation boot and
preflight execution separately. `runtimeExecuted`, accepted ABI
`diagnosticExecution`, `nextUidExecuted` and `availability` remain false;
acquisition must not emit the frozen native suite's success marker or count an
observation as its `deviceExecuted` acceptance result. This describes evidence
semantics, not a new accepted report schema or API change.

## 8. Unacquired prerequisites and handoff

| Item | State after this research |
| --- | --- |
| Four exact archive URLs/revisions/sizes and published SHA-1 | Established from recovered Google text |
| Selected emulator published SHA-256 | Established with exact official checksum-table source |
| Image/platform-tools archive SHA-256 | Unacquired; two independent hosted derivations required |
| Installer/materialization implementation and provenance | Not pinned by this report; coordinator review prerequisite |
| Full installed inventories / metadata / exact tool version text | Unacquired for all selected components |
| Actual per-profile fingerprint, UID/pages/context/Enforcing | Unobserved here; required in both hosted acquisitions |
| Actual covering mount and real character-node feasibility | Unobserved here; nodev/SELinux/rootability remain hard gates |
| Two-run comparison and immutable review record | Pending; no run IDs invented |
| Two committed expected-identity JSON documents | Not supplied |
| Full shell-UID ABI / Next-UID / release acceptance | Not established by acquisition research |

Only the report was saved. No executable check, build, syntax check, lint,
installation, archive/artifact download, artifact generation, Git write,
CI control or CI polling was performed in this recovery. Source and Git reads,
selective local history recovery, read-only hashes and Herdr coordination were
the work performed. Hashes identify source bytes; they are not test results.
The report's final raw SHA-256 is handed off separately to avoid self-hashing.
