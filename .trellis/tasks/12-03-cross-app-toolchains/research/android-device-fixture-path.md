# Android real-device fixture path — proposed amendment, not adopted

## 1. Decision, authority and evidence boundary

**PROPOSED / NOT ADOPTED.** Use a nonce-confined tree on the existing `/dev`
tmpfs for the complete suite's mutable base. Keep the executable, native
libraries, materialized sysroot, licenses, control files and logs under the
existing `/data/local/tmp` deployment root. This addresses the source-backed
character-device mount/label prerequisite without changing the original suite's
argc5 contract, replacing its device node, remounting a filesystem or editing
SELinux policy. It does not establish fixture feasibility or full-suite success.

The coordinator accepted the earlier source findings and authorized **this
report only** under the existing in-progress task
`.trellis/tasks/12-03-cross-app-toolchains`. The only write owned by this slice
is `research/android-device-fixture-path.md`. No implementation, test, workflow,
probe, spec, task-pointer or other report edit is authorized here. This is not a
new adopted Next wire-contract amendment or permission to change product APIs.

The current acquisition report expressly prohibits silently moving fixtures to
`/dev` (`android-device-identity-acquisition.md:296-336`, especially `:330-334`).
Its rule and the frozen controller remain in force. Adoption needs a separate,
immutable coordinator decision covering the path split, expanded root scope,
cleanup, state compatibility and observer changes listed below. Do not run the
old controller with a patched argument or call an acquisition result acceptance.

Selected image candidates remain unchanged:

| Profile | SDK package | Revision | Historical catalog SHA-1 |
| --- | --- | --- | --- |
| `api29-x64` | `system-images;android-29;google_apis;x86_64` | `13` | `50c2953ab13f312ed797a961577ee74a911d087d` |
| `x64-16k` | `system-images;android-35;google_apis_ps16k;x86_64` | `5` | `d709cf26b375abecfbbf5803afd20749ddfa2865` |

Their exact archive URLs, sizes and provenance are in
`android-device-identity-acquisition.md:107-152`. This report did not obtain
archive bytes, installed inventories, booted fingerprints or compiled policy.
**Hosted compilation, two independent acquisitions of each profile, actual
native fixture observations and later full ABI execution all remain pending.**

## 2. Local source identities and preservation

Assigned worktree only:
`E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
Read-only baseline HEAD during this report:
`40a491e5ac7571cceeaef668d45d947637d1d70b`.
Another agent's untracked identity observer/materializer work was present and
preserved. HEAD and that other owner's files can advance independently of this
report. The source line references below bind the listed bytes, not an implied
clean workspace or review of concurrent changes.

| Path, relative to repository root | Git blob at baseline HEAD | Saved raw SHA-256 |
| --- | --- | --- |
| `scripts/android_toolchain_device.py` | `5689ee083335a938ad426204e989bf01f892f535` | `44a470fa04e645b2d795cc00a0b514b1f4c317eab0e3d88a3495d68446a2fe21` |
| `scripts/android_toolchain_device_runner.c` | `a873a028936f7a0c88479a8f2f21bf0937f8d3ec` | `44840121549124fdb60a5a514dfaaab5c26303e07131affa3378bc6982aa9d1d` |
| `scripts/test_android_toolchain_device.py` | `e142745e1bedc070a807350b55f4a606e508fdb6` | `63b799840ee274f4bb77a87224eac245a807c3f0c3fba17030dc11e05538cdc9` |
| `native/miri_adapter/toolchain_abi_test.c` | `2daaeb6401e5cfe0cae771075553df2b3ff06904` | `092872d13bd7c4c1542ea4dcae958cea7d9f6c9d5e46eca035844a56f639dfbc` |
| Task `research/android-device-identity-acquisition.md` | `de42fee32cefbbe2b30319aece2791ba73d022e8` | `eea132fb511b47c4db351031877ff9288d7921e7fb2d254fe1193249f1844463` |
| Task `research/android-device-implementation.md` | `852aaf8ee57aeefc2230f85c23302a24d1bcdef6` | `a863019a8e5ef92d4856ab47f3a842a10ae541b4df4f382e108958dd6651baea` |

The evolving `scripts/android_toolchain_identity_probe.c` was read only. Its
observed untracked snapshot SHA-256 was
`3e4b39e114d972b10dab90626e9d2ef8fad912d4cb379bd0d20a70d6289e527a`.
References to that snapshot are integration research, not an immutable producer
pin, source approval, compile result or instruction to alter its owner's file.
The coordinator must capture the owner's final commit/blob before integration.

## 3. Immutable upstream source ledger

### 3.1 Repository revisions

All source requests below were text/JSON inspections held in memory. No SDK,
archive, installer, build artifact or source checkout was downloaded to disk.
Tag/branch names explain discovery only. The full commit is the citation.

| Key | Repository and immutable commit | Discovery reference; limitation |
| --- | --- | --- |
| G29 | [device/generic/goldfish `6a722d785caa46ddd805f50ed0734fda5a992e99`](https://android.googlesource.com/device/generic/goldfish/+/6a722d785caa46ddd805f50ed0734fda5a992e99) | `android-10.0.0_r47`; not proven to be the selected Google rev13 build |
| G35 | [device/generic/goldfish `bf456f45b33733b943cbd32bc8f8967240232963`](https://android.googlesource.com/device/generic/goldfish/+/bf456f45b33733b943cbd32bc8f8967240232963) | `android-15.0.0_r1`; includes x86-16K recipe, not a selected rev5 manifest |
| P29 | [platform/system/sepolicy `6ec9b2e9e20213a19f8a05d0c20e903399cfd581`](https://android.googlesource.com/platform/system/sepolicy/+/6ec9b2e9e20213a19f8a05d0c20e903399cfd581) | `android-10.0.0_r47`; source policy, not observed installed policy |
| P35 | [platform/system/sepolicy `ad1c4255c49d57fe885894a8b690c0dfd542100b`](https://android.googlesource.com/platform/system/sepolicy/+/ad1c4255c49d57fe885894a8b690c0dfd542100b) | `android-15.0.0_r1`; same limitation |
| C29 | [platform/system/core `1dea9a052b7f214c10a77d5ed6ffd3602722a817`](https://android.googlesource.com/platform/system/core/+/1dea9a052b7f214c10a77d5ed6ffd3602722a817) | `android-10.0.0_r47`; init/adb source |
| C35 | [platform/system/core `fc7bc8c4bfb4c6095e34ea784509dae56f25b486`](https://android.googlesource.com/platform/system/core/+/fc7bc8c4bfb4c6095e34ea784509dae56f25b486) | `android-15.0.0_r1`; init source |
| A35 | [platform/packages/modules/adb `f8a7480bc3500502d5f12c8fd6d1aecc394a604f`](https://android.googlesource.com/platform/packages/modules/adb/+/f8a7480bc3500502d5f12c8fd6d1aecc394a604f) | `android-15.0.0_r1`; modular adbd source |
| K414 | [kernel/common `8c29afa6013897f201e7188d27eb2c60564070f9`](https://android.googlesource.com/kernel/common/+/8c29afa6013897f201e7188d27eb2c60564070f9) | `deprecated/android-4.14`; illustrative kernel implementation, not selected image kernel identity |
| K66 | [kernel/common `79b0613b1469034890f89c55eca1f22691874e5b`](https://android.googlesource.com/kernel/common/+/79b0613b1469034890f89c55eca1f22691874e5b) | observed `android15-6.6` head; frozen here, not selected ps16k kernel identity |

### 3.2 Fstab, init and kernel references

| Key / path:lines | Git blob | Concrete source fact |
| --- | --- | --- |
| G29 `fstab.ranchu:5` | `5fcd5ceceff5683d96cf709f59744f4b2bea2fd5` | `/data` ext4 includes `nosuid,nodev` |
| G29 `vendor.mk:145-154`; `init.ranchu.rc:1-2` | init blob `81bcc22705b94fd877d5bfd1683b249c72aacd39` | Copy fstab into vendor and invoke `mount_all /vendor/etc/fstab.ranchu` |
| G35 `board/fstab/x86:12` | `b6bb7ed3fa85aaa52e3b2cbbd30e676381df77cc` | `/data` ext4 includes `nosuid,nodev`, with `latemount` |
| G35 `board/emu64x16k/details.mk:17,27-33` | `ae8da0a68c21ede57cb433a5bd42cd3971a91bff` | x86-16K recipe copies that x86 fstab to vendor ramdisk and vendor/etc |
| G35 `init.ranchu.rc:4-9` | `001fd46fa70c807b5242a2dff8806cba08ee61bc` | Early and late `mount_all` use vendor fstab |
| C29 `init/first_stage_init.cpp:118-123` | `2b899408a7d6fe3173b946c015bf36a3ca3645a6` | Mount `/dev` as tmpfs, flags `MS_NOSUID`, mode0755; no `MS_NODEV` |
| C35 `init/first_stage_init.cpp:332-338` | `bfe636bbfb37b15258a88c0ec2841cf384ab52cf` | Same `/dev` mount shape |
| C29 `rootdir/init.rc:525-528`; C35 `rootdir/init.rc:862-865` | C29 `893998cee967dfaf96a50f1e76cd1b6733a5d6dd`; C35 `2443b7cf6dcb9a7b5d0d65d58e3b7e64be7fcb2c` | `/data/local/tmp` is shell-owned mode0771 |
| K414 `fs/namei.c:3055-3058,3078-3081` | `3817aa28be5bc59a2c4e1d7f39baabff5427150d` | `MNT_NODEV` or `SB_I_NODEV` prevents real device open, yielding `EACCES` |
| K66 `fs/namei.c:3226-3229,3251-3254` | `b31b583f18789cc8043770f0ed99b03e1c4856a8` | Same kernel gate |
| K414 `security/selinux/hooks.c:1997-2000,3304-3366` | `134c7b5f8a0b535b00cc6a581e8946c83ae594ad` | Creation/relabel requires inode-label-to-filesystem `associate`, in addition to subject relabel checks |
| K66 `security/selinux/hooks.c:1857-1859,3227-3288` | `3f4c1bfec0160268a4048710b02ad8fe3c29e880` | Same SELinux checks |
| K414 `security/selinux/hooks.c:2007-2050`; K66 `:1866-1907` | Same hooks blobs | Unlink requires parent search/remove_name **and** target object's class-specific unlink |
| K414 `security/selinux/avc.c:1011-1026`; K66 `:1007-1021` | K414 `634b75e60669a6f963ab80d83fea1ae3398210ef`; K66 `8e40b0941d1c8f05fbc338f78b9483d05e862894` | Global enforcing denies unless the access decision's source type is permissive |
| K414 `security/selinux/ss/services.c:1135-1137`; K66 `:1130-1132` | K414 `98c418060032bf0b008190db28db99019efe330a`; K66 `e5d143145c0a700ab4e6f2608b30c26679a0a95c` | Permissive flag comes from the access decision source context's type |

### 3.3 SELinux and root-service references

| Key / path:lines | Git blob | Concrete source fact |
| --- | --- | --- |
| P29 `public/device.te:33` | `e20a68bd09d27f28962d20e0e75dc0b89992b8ab` | `null_device` has `dev_type, mlstrustedobject`, not `file_type` |
| P35 `public/device.te:39` | `beafdf2998617b68bc4f3f66c7f9501f1346daf1` | Same type attributes |
| P29 `public/file.te:266,483-486` | `da990e306f8276c6784d9bc83bd768342b56f927` | `shell_data_file` is a file_type; file_type can associate with labeledfs/tmpfs; dev_type with tmpfs |
| P35 `public/file.te:397`; `private/file.te:187-190` | public `9f75f05d192093707b90643831f4ac69ff4970f9`; private `f8a48cd13cb7f4bba928a676a4eaeabac1eb0411` | Corresponding type and association rules |
| P29 `private/fs_use:6,9,21`; P35 `:6,9,23` | P29 `19643487d2c4c1d720005d241deb88d8443ac86e`; P35 `93d7f1b24461e533a62828687cc263752b0a00ec` | ext4/f2fs filesystem context is labeledfs; tmpfs filesystem context is tmpfs |
| P29 `public/domain.te:66,71`; P35 `private/domain.te:69,75` | P29 `987bb9f2d3de9c679965a488b1540ce19be533d0`; P35 `61e2ea66f7f07afb4cb085ba4fe6924a0096ff7d` | Domain can search device directories and use null_device chr_file with rw_file_perms |
| P29 `public/global_macros:25-37`; P35 `public/global_macros:25-37` | P29 `1a1d593b3eed00676ac2f88e208bc1f557238e43`; P35 `2c87fde5ee87630ae561f12deb88dd3f61c8dbc0` | rw_file_perms includes open/read, **not** unlink/create/setattr/relabel; directory and create grants are separate |
| P29 `public/shell.te:22-26,194-195`; P35 `private/shell.te:291-295,449-450` | P29 `56196c3d2fee0c26814dfa8b22278e6e5aaaec25`; P35 `e421ec6c0b0d726653fd06e5c1ca1c7ebf308af3` | Shell can manage shell_data_file directories/regular files/links; generic device directory and char-node grants are read/stat, not cleanup grants |
| P29 `private/file_contexts:73,113,452`; P35 `:96,149,603` | P29 `530bd45facfe44feb0006de2b75394531c1c3edf`; P35 `f0832f3b0791c8cbdec6c20079878506ac9164d1` | Generic `/dev` paths default to device; `/dev/null` is null_device; `/data/local/tmp` is shell_data_file |
| P29 `private/adbd.te:8-13`; P35 `private/adbd.te:8-13` | P29 `2fa4af63761543d4e04c2efa7ba9c0dc3d4856b2`; P35 `c85203806aa43952428f0cf1e40dbacea74b5e1f` | Shell transition and debug adbd-to-su transition are distinct |
| C29 `rootdir/init.usb.rc:15-19`; `adb/daemon/main.cpp:164-170` | rc `b6cba901e56366d31b2c28c2dd0b2b43c443120a`; main `e5a49171bc70a77ffcaa85c9ced21f9e7139a6aa` | Root adbd receives `u:r:su:s0` root_seclabel and applies it when not dropping privileges |
| A35 `apex/adbd.rc:1-7`; `daemon/main.cpp:165-175` | rc `0fb6f69d9894631905d4a22831d8b925937d832b`; main `77e535af5b76fe62ab58f2637364a390d561d32f` | Modular adbd uses the same root_seclabel shape |
| P29 `private/su.te:19-20`; P35 `private/su.te:26-27` | P29 `16e47bbbf6ad0f57687f62b5876453c302c7bec1`; P35 `2d4b0c64cc1e18d0cf8c35f404ec88fb8a81af61` | Stock userdebug/eng su domain is permissive; global Enforcing is not proof that the root subject is enforcing |

### 3.4 Selected complete-source raw hashes

These SHA-256 values cover complete decoded Gitiles source bytes, not only the
quoted lines. They are locally derived text identities, not Google image
checksums, publisher signatures or evidence of installed policy.

| Source | Decoded source SHA-256 |
| --- | --- |
| G29 `fstab.ranchu` | `4f8937aa3e2a47dd1a27a1fa3ee79f069f357cffe47aee4dff2dfa5b2288ec40` |
| G35 `board/fstab/x86` | `c5e33612915463e59d099922f38f30a977af2250bc4164f8e018f93c24a0f340` |
| G35 `board/emu64x16k/details.mk` | `52612a3bb1fd4805c584b909efcffa4c17c49551c88e9ed77d0370cfef6f85d8` |
| C29 `init/first_stage_init.cpp` | `6431c82fd0aa5bdec517b9872a368ce0b93c76ceca3471c4ac1716be2815e4ff` |
| C35 `init/first_stage_init.cpp` | `fc3715048505b96e82c0868985b158f773dbe46973cbc35b7a21d9a3c7b98b57` |
| K414 `fs/namei.c` | `6270865578b6e2a7ae9be1f158f094fd9d785fa8eb94b125a7d9fb54cf933bde` |
| K66 `fs/namei.c` | `8b0900f144bc09ea98b7784638c673df46a1d61587657d240a72e57cd086a8f2` |
| K414 `security/selinux/hooks.c` | `1f12cf9404df1f3bb14f1fc0ea46b8463baef437fbdc6e1f00a418020d397224` |
| K66 `security/selinux/hooks.c` | `980f007fecab66df9a9d9f2dd903817103b533f7b777ce7e79fd5d4302b0fb80` |
| P29 `public/file.te` | `b8822973e8c027a9d09086707ffe1da7261c1ca45c0183ca6eb4c3455d0819e7` |
| P35 `private/file.te` | `4018bd739a63d79371368d9e0962e237535a978a2c529c1be6202a77bd034013` |
| P29 `private/su.te` | `9598d174761a29aaff8ec2c91a7bbf52e3bef2151d521d6c72fc3e2628f22134` |
| P35 `private/su.te` | `c06d8329f712519acb7b3d9e1fc9a1b0830c58c20f2e7bc8ad2c7aa90aa9948d` |

### 3.5 What these sources establish, and what they do not

1. The cited ranchu recipes concretely specify nodev on `/data`. Kernel source
   rejects device opens on that mount even for UID0. The frozen controller's
   `fixture_mount_evidence:932-961` and `provision:993-999` correctly stop before
   root/native entry. UID2000 ownership, mode0600 and mknod success do not help.
2. On labeledfs, null_device lacks the association provided for file_type.
   Relabel checks use **the new inode label** as the source of the filesystem
   association decision. An already-permissive su task is not a justification
   for bypassing a `null_device -> labeledfs` association denial. On tmpfs, the
   cited rules explicitly permit both shell_data_file and null_device labels.
3. AOSP init provides an existing device-enabled tmpfs at `/dev`. Moving the
   private mutable base there is a source-supported candidate, not a reason to
   remove the nodev gate, add a mount, use a bind mount or remount `/data`.
4. Root UID alone does not prove SELinux authorization. The stock debug su
   domain is permissive while global mode can remain Enforcing. Record that
   distinction in provisioning and cleanup evidence. The proposed accepted
   observer/suite still runs as UID/GID2000 in `u:r:shell:s0`, not as su.
5. These public source revisions are not authenticated source manifests for
   the two Google archive revisions. Vendor/product policy, image patches,
   actual mount namespaces/options, root support and helper command behavior
   remain unobserved. Hosted acquisition must inspect them on the exact bytes.

## 4. Proposed two-root layout and unchanged suite contract

**One layout for both profiles, separate fresh nonce/tree/VM per job.** Shared
means a common recipe, not reusing a device or another job's fixture directory.
Let `NONCE` be the existing full 32-character lowercase hexadecimal state nonce.
Do not accept a user path, prefix-only match, glob or existing directory.

```text
/data/local/tmp/qfd-<NONCE[0:16]>/       existing payload root
  identity                             full NONCE + LF
  native/                              original native bytes + inspected wrapper
  sysroot/                             original materialized producer bytes
  licenses/                            original bytes, when present
  control/                             supervisor identity/result/stdout/stderr

/dev/qfd-<NONCE>/                       proposed private fixture root
  identity                             full NONCE + LF, outside base
  base/                                initially contains only special-fixtures/
    special-fixtures/
      wrong-owner.bin                  real root-owned readable regular file
      device.bin                       real owned char1:3, never /dev/null link
```

The `/data` name deliberately retains the frozen payload spelling. Exclusive
creation and the complete nonce marker must reject any prefix collision. The
`/dev` name uses the full nonce: its base length is 46 bytes, below the frozen
suite's 80-byte limit and short enough for its Unix socket descendants.
The fixture tree is **not** nested, linked or mounted under the payload tree.
Do not leave an unused payload `base/` that could be selected accidentally.

Proposed metadata before the native preflight:

| Object | Owner/group | Mode | Label / identity |
| --- | --- | --- | --- |
| Private `/dev/qfd-NONCE`, base and special-fixtures directories | 2000:2000 | 0700 | `u:object_r:shell_data_file:s0`; no links or deeper mounts |
| Fixture root identity file | 2000:2000 | 0600 | shell_data_file; one link; exact full nonce bytes |
| `wrong-owner.bin` | 0:0 | 0644 | shell_data_file; nonempty, fixed preparation text, raw-readable by shell |
| `device.bin` | 2000:2000 | 0600 | `u:object_r:null_device:s0`; actual character major1/minor3; one link |
| Payload and control tree | Existing captured contract | Existing modes | Stay under `/data`; original producer/compile identities remain authoritative |

The unchanged wrapper receives its executable, adapter, backend and sysroot
from the `/data` payload root, its control directory from that root's `control/`,
and only the final base argument from `/dev`. `LD_LIBRARY_PATH` remains the
payload native path.
`android_toolchain_device_runner.c:152-163` still calls the **original argc5
entry in the same process**. No native suite edit is needed to express an
absolute base on another filesystem. Its required base/special ownership,
initial contents, real wrong-owner read and owned character raw open remain
unchanged (`runner.c:116-149`; `toolchain_abi_test.c:487-510,855-903`).

The whole mutable base moves, not just device.bin: the suite joins device.bin
beneath its own special-fixtures root. Symlinking one leaf to `/dev`, passing a
second special root, omitting the hard subcase or weakening no-follow checks
would change that contract. The original suite continues to create its own
FIFO/socket, search-only0111 paths, sentinels, replacement roots and aggregate
read fixtures. No payload copy or compiler output is authorized in `/dev`.

**Remaining full-suite source gap:** the cited shell_data_file shell grants
cover dir/file/lnk_file, not proof of FIFO or pathname-socket creation. The
unchanged suite calls `mkfifo` and `bind` at `toolchain_abi_test.c:562-570`.
A device-enabled mount and successful character observer do not prove those
operations under the selected compiled policy. Keep them as explicit full-suite
hosted gates. Do not precreate them, change their labels speculatively, edit
policy or run that suite permissively to make this path proposal appear green.

## 5. Root provisioning proposal and Enforcing semantics

### 5.1 Root scope that needs explicit adoption

The frozen rule is "two real leaves, then unroot forever"
(`android_toolchain_device.py:964-1024`). The proposal requires root for:

- Exclusive creation of the one private directory entry beneath root-owned,
  non-shell-writable `/dev`.
- Initialization/labeling of that directory, its owned descendants and the
  two real special leaves.
- A **separate post-join cleanup phase**, including null_device unlink and
  removal of the top private entry from `/dev`.

These are concrete scope changes, not an implementation detail to hide in
acquisition. Do not chmod/chown/relabel `/dev`, `/dev/null`, another device
node, a payload, the policy or a mount. No `setenforce`, `runcon` suite launch,
new permissive declaration, namespace switch, new mount or remount is proposed.

Stock debug root can mean UID0/su in a preexisting permissive domain. It is
accurate to record "global Enforcing, root administrative subject su/permissive"
when observed; it is inaccurate to call that subject enforcing. If adoption
requires the administrative subject itself to be enforcing, these sources do
not supply a demonstrated authorized management domain/helper: keep that
requirement blocked rather than changing policy. Existing debug su behavior
must be explicitly accepted for administration, never for the observer/suite.

### 5.2 Ordered future provisioning contract

All steps below are design requirements for a later authorized implementation.
None is a command executed by this report.

1. Assert owned VM/private adb/explicit serial, complete expected SDK identity,
   shell UID2000/context and global Enforcing. Capture actual mountinfo for the
   intended `/dev/.../device.bin` and payload paths. Require the longest
   unambiguous fixture covering mount to be the existing `/dev` tmpfs, writable
   and device-enabled, with no deeper covering mount or link. Retain nodev
   refusal; a nodev `/data` payload mount is not the character-fixture mount.
2. Persist distinct payload and fixture intents, derived paths, expected layout
   version and current mount evidence **before** any remote mutation. Create
   and stage `/data` payloads under shell using original captured inventory.
   Never replace captured producer hashes with hashes of mutable staging.
3. Enter one bounded root administrative phase. Record actual UID/GID, process
   context, global Enforcing, command outcomes and reconnect/AVD identities.
   Refuse a preexisting `/dev/qfd-NONCE` of any type, including a dangling link.
   `test ! -e` alone is insufficient because it misses dangling symlinks.
4. Anchor management at a verified `/dev` directory descriptor. Use exclusive
   no-follow component creation and metadata checks. Capture each new owned
   directory's device/inode, type, owner/group, mode and label. Reject traversal,
   hard links, substituted ancestors or an unexpected mount. A future small
   management helper may implement the necessary descriptor-relative syscalls;
   it would need its own assigned source, compile/ELF/hash receipt and review.
   The read-only identity observer must not become this root helper.
5. Initialize only the declared directories/identity file and two leaves.
   Relabel private directories and regular files to shell_data_file explicitly;
   generic `/dev` restorecon would select device, not the intended writable
   shell directory type. Create the real char1:3 leaf, set UID/GID2000 and
   mode0600, then label that leaf null_device. Preserve every creation,
   chown/chmod/chcon error and verify the final inode/label, rather than trusting
   the last successful command. Do not recursively restorecon `/dev` or the
   completed mixed-label tree.
6. In every root-attempt exit path, attempt bounded `adb unroot`, reconnect only
   through the same owned private server/serial, and verify UID/GID2000,
   `u:r:shell:s0` plus global Enforcing. A disconnected or still-root device is
   failed, not provisioned. Record root/global-mode observations separately.
7. Recheck closed payload bytes and the separate exact fixture tree, its labels
   and covering mount. Initially base contains only special-fixtures; that
   directory contains exactly the two prepared leaves. Record administrative
   staging separately from native fixture feasibility. Acquisition feasibility
   requires the native observer/raw-open result; later ABI acceptance requires
   the unchanged same-process wrapper preflight before the original suite.
   No metadata-only or root-open observation substitutes for the unrooted
   shell raw open/read.

Reserve and observe `/dev` tmpfs capacity and device memory, not only the host's
work-root disk/memory checks at controller `:1287-1297`. The original suite has
nine 8-MiB aggregate inputs, oversized sparse inputs and compiler memory demand.
A resource failure is a blocker; do not resize tmpfs, shrink the suite or move
its special leaves back to nodev storage as an automatic fallback.

## 6. Cleanup, unlink and relabel analysis

### 6.1 Why the frozen shell-only removal cannot be reused

The frozen `confirm_remote_cleanup:1145-1185` restores shell directory search
permission and runs one shell `rm -rf` against the payload root. Splitting the
trees leaves the `/dev` base outside that removal. Broadening rm to two prefixes
without additional authority/identity checks is unsafe and does not solve:

- `null_device:chr_file rw_file_perms` is open/read/write/etc., **not unlink**.
  Kernel may_link additionally checks chr_file unlink on that target label.
  Shell's ownership and the parent's mode0700 do not supply the missing grant.
- Shell cannot remove the top entry from `/dev`: its parent is root-owned
  mode0755 and the cited device directory grants do not grant shell mutation.
- Shell is not granted null_device relabelfrom or shell_data_file chr_file
  relabelto by the cited rules. Changing a char node's label to shell_data_file
  would not make it a regular file. The shell_data_file **file-class** unlink
  grant does not thereby become a **chr_file-class** grant.

Do not relabel to a broadly writable type as a cleanup shortcut. No relabel is
needed for the recommended design: after all unprivileged evidence and process
joins are captured, a confined root administrative phase directly unlinks the
one owned null_device inode and removes only this private fixture tree.

### 6.2 Proposed ordered cleanup contract

1. Keep UID2000/global Enforcing while requesting cancellation, if necessary.
   Use the existing matching native supervisor and retain its PID/start/group/
   session, waitpid/reaped and stream EOF/drained acknowledgements. Confirm both
   remote parent and child absence before root reentry. Do not restart adbd
   while the suite or its log pipes are active. On uncertainty, skip destructive
   fixture management, retain failure, and still stop the owned VM/server.
2. Capture final payload inventory, native environment/fixture results and
   fixture-root/leaf/mount identities while the tree still exists. Persist
   fixture-cleanup intent. Require the same full nonce receipt outside base,
   expected derived paths, known root device/inode and private mount identity.
   Do not let resumed state supply an arbitrary privileged path.
3. Enter a new bounded root phase only for the confirmed owned VM. Record UID,
   context, global Enforcing and adbd reconnect identities. Retain the stock
   debug-domain limitation from section 5.1. Verify global mode before/after.
4. Anchor at `/dev` and the recorded nonce directory using no-follow directory
   descriptors. Refuse a replaced root, symlink ancestor, unexpected deeper
   mount or leaf inode/type/major/minor/owner/label/link-count mismatch. Recheck
   the declared character leaf against its provisioned device/inode before
   `unlinkat` of that exact name. Do not follow/open it for cleanup and do not
   resolve its major/minor to `/dev/null`. Never alter `/dev/null` itself.
5. Remove the root-owned regular fixture and the suite-created private objects
   under this same pinned fixture root. A descriptor-relative bounded walk must
   stay on its recorded filesystem, unlink links as links, never traverse them,
   reject unreviewed device nodes/mount crossings and restore traversal only on
   this run's owned directories. Unknown objects/identity drift fail cleanup;
   they are not permission for a broader root rm. Enforce inventory/deadline
   bounds and retain every failing syscall/command.
6. Remove base and the outside-base nonce receipt, then the top entry with the
   pinned `/dev` parent descriptor. Record each acknowledged phase. Confirm the
   exact top name is absent, not a dangling link; retain its original identity
   and removal result in host diagnostics. No recursive restorecon or relabel
   is required. Partial creation/removal and missing receipts need their own
   evidence states; do not fabricate attribution or an already-clean success.
7. Always attempt bounded unroot after a cleanup root attempt. Require the
   actual shell UID/GID/context and global Enforcing again. Then remove the
   independently nonce-bound `/data` payload/control tree under shell, after
   all diagnostics are captured and the original suite is confirmed absent.
   The final `/data` check must also detect dangling links, not just `! -e`.
8. Preserve the existing owned VM/private server shutdown and original
   reap/drain requirements. A stopped disposable VM is containment, not proof
   of successful remote file removal or restored shell identity. Any failed
   root attempt, unroot, acknowledgement or missing stream EOF keeps cleanup
   and diagnostic acceptance failed. Cleanup resumption never upgrades an
   earlier failed execution or creates original waitpid/EOF evidence.

Direct unlink in a root su/permissive subject is plausible from stock debug
source, not a demonstrated allow grant to an enforcing administrative subject.
The exact image's root/unlink/chcon behavior and post-unroot labels must be
observed. A denied cleanup is a failed fixture recipe, not grounds to relax
policy or silently ignore the leftover node.

## 7. Controller integration map — proposals before any executable edits

All line ranges refer to section 2's frozen Python bytes. **No row below is
implemented or adopted.** Keep current rejection behavior until a coherent
amendment and new owner assignments exist.

| Existing location | Required coherent change or retained invariant |
| --- | --- |
| `PROFILES:44-50`, expected schema/verification `:335-407` | Keep exact two image choices and external committed identities. Do not add nonce paths to the closed expected SDK schema or acquire-and-trust in run. Layout review belongs in separate immutable evidence. |
| State write/read `:692-720`; construction `:1298-1302` | Introduce an explicitly versioned two-root state layout, incompatible with interpreting old schema1 as new cleanup authority. Derive payloadRoot from nonce prefix and fixtureRoot/base from full nonce. Validate every derived relationship on load, not only nonce format. Persist independent creation/root-attempt/provision/cleanup intents, mount identities, inode/label receipts and phase acknowledgements. Keep source/run/attempt/tool/path binding and mode0600 atomic state. |
| `Device:723-765`, `assert_device:812-820` | Reuse explicit private server/serial and no-autostart transport. Extend administrative phase observations to distinguish UID0 context/global mode from post-unroot UID/GID2000/context. Do not weaken the accepted shell assertion. Make all root finally/unroot/error paths bounded and persistent. |
| `deployment_inventory:823-860`, local verification `:868-892` | Keep producer-bound native/sysroot/license hashes and the inspected wrapper identity unchanged. A separately authorized management helper/observer is a distinct compiled input with its own receipt; never manufacture a producer row or move producer payloads to `/dev`. |
| `verify_remote_deployment:895-929`, initial allowlist `:900-906` | Remove payload base/special-fixtures from the initial payload set. Preserve identity/control plus the complete original inventory. Add separate closed fixture-root/leaf verification, including labels, device/inode, UID/GID/modes and real char1:3. Do not weaken inventory by mixing special files into the regular payload allowlist. |
| `fixture_mount_evidence:932-961`, especially prefix guard `:934` | Replace hardcoded data-prefix authorization with exact nonce-derived fixture-path authorization for this adopted layout, not generic `/dev/` acceptance. Retain parsing/escape decoding/longest-unambiguous/nodev checks. Record actual `/dev` tmpfs mount identity separately from payload mount and recheck it at lifecycle boundaries. |
| `provision:964-1024`, path/state `:967-974` | Keep payloadRoot at `/data`, select deviceBase under the separate private `/dev` root, keep control/runner at `/data`. Change the docstring's two-leaves/unroot-forever promise explicitly. Add root creation/label scope and error/partial receipts from section 5. |
| Provision's creation/push/mode scripts `:975-992` | Shell creates only payload/control/identity and pushes verified roots. Stop creating payload base/special-fixtures. Root exclusively creates the declared `/dev` tree; never global `/dev` find/chmod/chown/chcon. Preserve pre/postpush hash checks. |
| Mount gate and root bracket `:993-1019` | Gate the actual proposed fixture path before mutation. Add global-mode/root-context observations, exact private directory labeling, all-leaf metadata receipts and finally-unroot verification. A successful mknod/chcon is still not shell-open evidence. |
| Provision result `:1020-1024` | Return and report two distinct roots plus fixture evidence, without changing what original payload inventory authenticates. Keep administrative staging separate from native raw-open feasibility and accepted execution. |
| Remote identity/result/absence `:1027-1078` | Retain the payload root's `control/` directory and its PID/start/group/session/nonces, fixed result schema, EOF/reap and absence checks. Path split must not relax cancellation identity or claim a different process was the suite. |
| `execute_suite:1081-1126`, argv/env `:1085-1089` | Leave native executable/dependencies/sysroot and `LD_LIBRARY_PATH` under payloadRoot. Pass only deviceBase from `/dev` as final base argument. Keep bounded supervisors, original marker/exit checks and log capture. |
| `validate_native_success:1129-1142` | Keep all original suite and same-process markers, SDK/page/UID/context requirements and failure refusal unchanged. An acquisition observation or root helper must never emit these markers. |
| `confirm_remote_cleanup:1145-1185`, path guard `:1157`, shell rm `:1176-1182` | Replace single-root cleanup with section 6's two-root, post-join administrative lifecycle. Validate both exact roots and receipts. Never run destructive root cleanup before process absence; do not treat shell rw_file_perms as null-device unlink authority. Preserve a failed phase even if later containment succeeds. |
| `cleanup_resources:1207-1247` | Aggregate separate fixture/payload/unroot outcomes before host VM/server stops. Persist partial phases and keep shutdown in failure paths. Do not reduce success to VM disappearance. |
| `run_device:1250-1369`, preboot `:1287-1297`, stages `:1331-1356` | Add observed device tmpfs/memory budget, distinct provisioning/admin-cleanup stages, two-root/mount/label receipts and coherent before/after checks. Preserve source/SDK/selection/producer rechecks, error logs, diagnostic-only scope and all-false acceptance on any failure. |
| Final publication `:1363-1366`; cleanup resume `:1372-1391` | Require original complete suite success and every new cleanup/unroot condition before execution flags. Validate new state version/receipts before privileged resumption. Cleanup-only output must keep diagnosticExecution/Next/availability false. |
| CLI `:1394-1420` | No free-form fixture-path or privileged fallback flag is proposed. Retain explicit profile/serial and reviewed identity requirements. Administrative subprocess/helper configuration requires its own reviewed ownership, not hidden environment overrides. |

The wrapper at `scripts/android_toolchain_device_runner.c:116-163` already
accepts an absolute base argument; its original suite call, pre/post checks and
markers can stay byte-for-byte unchanged. Neither that wrapper nor
`native/miri_adapter/toolchain_abi_test.c` is authorized for edits in this slice.
Adding an administrative helper must not teach this wrapper to run as root.

The frozen tests also stay unchanged now. A later authorized owner must revise
path/state/deployment mocks together and add source regressions for the new
root lifecycle, rather than merely replacing a string. Affected seams include
`test_android_toolchain_device.py:381-540` (closed deployment/drift),
`:684-747` (provision failure/nodev/mount), `:751` (control path), and
`:850-932` (state/reap/cleanup). Add full-nonce path mismatches, dangling-link
collisions, cross-root swaps, unexpected mounts/labels/inodes, partial root
phases, unlink/relabel denial, root-unroot failures, post-join ordering and no
acceptance after uncertain cleanup. Preserve actual same-process suite and
unmodified native source hash assertions at `:600-614`. These future tests run
only on hosted runners and are not device observations.

## 8. Acquisition observer and documentation integration map

The currently authored native observer is a separate owner's frozen slice.
The observed snapshot still derives `/data/local/tmp` and cannot observe the
proposed path by changing only its command-line argument. No edits were made.

| Observed `scripts/android_toolchain_identity_probe.c` location | Future integration requirement |
| --- | --- |
| `NONCE_PREFIX_LENGTH:23`; `open_confined_directories:223-302` | Full-nonce `/dev` fixture name needs a buffer large enough for `qfd-` + 32 hex + NUL; current qfd_name[32] is insufficient. Keep payload prefix16 outside the observer's fixture derivation. |
| Expected base `:233-240`; components/stages `:245-248` | Derive exactly `/dev/qfd-<full-nonce>/base`. Walk `/`, `dev`, nonce root, base, special-fixtures with no-follow directory descriptors; do not accept arbitrary roots, links or mounts. |
| Ownership/index logic `:270-288` | Adjust shell-owned thresholds and base/fixture descriptor indexes for the shorter component list. `/dev` is not UID2000; the three private descendants must be. Do not accidentally exempt nonce root from checks or weaken the existing no-follow traversal. |
| Main's duplicate base/path validation `:501-543`, especially `:523-525` | Update both derivations coherently; keep exact CLI options, strict profile/page pair and nonce validation. Reject old `/data` arguments under the newly adopted layout rather than quietly falling back. |
| Directory enumeration `:304-347` | Keep base initially special-fixtures only and exactly the two prepared leaves within special-fixtures. Keep nonce receipt outside base. |
| Wrong-owner and character observers `:352-453` | Preserve real fstatat/no-follow openat/fstat same-object checks, real one-byte regular read and char EOF; retain UID/GID/mode/major/minor requirements. Add or bind separate mount/inode/label evidence without turning a shell metadata check into raw-open proof. |
| Process observation `:187-220`, pre/post `:551-586` | Preserve same-process UID/GID2000, API/page/uname/context/global Enforcing before and after raw reads. Never run the observation in root/su. |
| Emitted observation `:455-498` | Review collector/parser compatibility for a layout/path/identity evidence sidecar or versioned observation extension before adding fields. Keep acquisition markers distinct and every ABI/runtime/device acceptance/Next/availability flag false. Do not alter the acceptance controller's closed expected-identity schema. |

The acquisition collector, its focused regressions and its workflow are proposed
ownership slices in `android-device-identity-acquisition.md:454-504`; this report
does not supply those implementations or assume another owner's evolving
materializer already integrates this path. Their later reviewed recipe must:

1. Adopt the explicit path/root-scope amendment before choosing a new fixture
   layout. Preserve evidence that the old `/data` prerequisite is blocked,
   rather than relabeling it a successful `/dev` observation.
2. Compile and inspect the observer and any separately authorized management
   helper on a GitHub-hosted runner using pinned NDK `27.0.12077973`. Bind source,
   compiler/headers, binary hashes and 16-KiB-compatible ELF evidence. Deploy
   those executables under `/data`, not in the fixture base. No ABI/native
   producer is needed or permitted for acquisition-only execution.
3. Use section 5's root preparation and section 6's post-observer cleanup, with
   the same exact nonce/private adb/AVD ownership, deadline/output bounds and
   always-attempt-unroot behavior. An observer has no supervisor ABI marker;
   the collector must confirm its own actual PID exit/reap/EOF before root
   cleanup. Do not invent the frozen native supervisor's acknowledgements.
4. Retain actual mountinfo, filesystem/label metadata, root contexts/global mode,
   full raw command outcomes, observed native raw-open/read evidence and
   per-phase cleanup/unroot facts in a separately bound evidence record. Do not
   replace missing image hashes/fingerprints with this report's source refs.
5. Run the identical immutable recipe in independent acquisition runs A and B,
   each observing both exact profiles on fresh hosted machines. Each profile
   needs two independent observations; the two matrix jobs of one run are not
   repeats. Compare static SDK/archive/inventory/fingerprint identities, while
   retaining differing nonces/PIDs/mount IDs as per-run ownership evidence.
6. Preserve all compile, root, mount, label, node/open, observer, unlink, unroot,
   timeout and uncertain-cleanup failures. A source-backed alternative with a
   failed observed cleanup remains a blocked recipe. Do not remount, relax
   policy, reuse a surviving directory, switch image or skip a subcase.
7. Commit immutable review first and approved expected identity documents later,
   as the existing acquisition plan requires. A review may approve SDK identity
   observations while explicitly keeping fixture/ABI feasibility blocked. Only
   a later authorized execution of the original full suite can establish ABI
   diagnostic execution, and Next/application acceptance remains separate.

Before adoption is reflected elsewhere, the coordinator must review consistent
changes to the acquisition report's section 5.3/root and cleanup procedure,
`android-device-implementation.md` lifecycle/freeze description, the historical
`android-hosted-gate-plan.md:222-299` recipe and
`.trellis/spec/backend/cross-app-toolchains.md:242-318` contracts. Preserve their
historical source/evidence limits; do not rewrite an unrun source freeze as an
execution receipt. No such document or spec was changed by this slice.

Any future change under `scripts/` changes a producer input tree:
`tool/ci/app_build.py:60` defines
`RUNTIME_INPUTS = ("native", "scripts", NATIVE_WORKFLOW)`.
After integration the coordinator must recompute exact objects and obtain a
compatible producer for later ABI execution using the unchanged selector.
Do not reuse a pre-amendment producer by editing selection or native bytes.

## 9. Explicit pending gates and handoff

| Gate | State after this report |
| --- | --- |
| Immutable public source basis for nodev, association, `/dev` tmpfs and unlink distinction | Recorded above; source research only |
| Adoption of path split and extra root lifecycle | Proposed, not adopted |
| Permission for an existing stock debug permissive administrative subject | Must be explicit in adoption; global Enforcing alone does not settle it |
| Controller, state, inventory, lifecycle and hosted regression changes | Not implemented or authorized by this report |
| Observer path integration / management helper | Owner review, source capture and hosted compilation pending |
| Exact selected images' installed inventories, fingerprints and compiled policy | Not acquired here |
| Actual char1:3 raw open/read under enforcing shell on both profiles | Pending in both independent acquisitions |
| Actual confined null-device unlink, top-root removal, unroot and confirmed cleanup | Pending on each profile/acquisition |
| Other original suite prerequisites, including FIFO/socket creation and tmpfs resources | Still required; not established by the char observer or this proposal |
| Full unchanged native ABI suite / Next UID / application or release availability | Not established |

Only this source report was written. No local test/build/syntax/lint/analyzer,
installation/restore, archive/artifact download, compilation, emulator command,
artifact generation, Git write, CI control or CI polling was performed. Allowed
work was source/Git metadata inspection, HTTPS source-text inspection in memory,
raw-byte source hashing and the explicitly assigned Markdown report write.
No run ID, compiler pass, device pass or runtime receipt is asserted.

Report raw SHA-256 and READY/frozen status are supplied separately in the final
handoff to avoid a self-referential hash. This report authorizes no executable
change and does not lift any existing freeze.

## 10. Finite source-review disposition — 2026-12-05

**SOURCE REVIEW COMPLETE / PROPOSED / NOT ADOPTED.** Sections 1–9 are
preserved proposal history, not an approved layout, a policy exception or an
execution receipt. This addendum completes only the report review. It does
not authorize any source, CLI, state-schema, workflow, image, mount, SELinux,
application or shared-default change.

Before this append, the existing untracked report was 45,345 bytes, raw
SHA-256 `99372672eb1adfa5e943aa5b0072a663c579075ed21ce91c8d6baffedc35c252`.
Its prior text and source ledger were retained. This review made no network
request. The upstream citations in section 3 remain historical source research;
they do not identify either selected image's installed kernel or policy.

Read-only HEAD at this review was
`17a56bb3eb64703fe6ee7eb213c1d465d8386bc5`. The controller, wrapper, controller
tests, native suite and acquisition research still match section 2's raw hashes.
The observer is now committed, not merely the earlier untracked snapshot:
commit `e73fa01b49c8df62b841a792c628ee3f81b41ff7`, Git blob
`45d1bcc19cc4842ca2ca89fc5f4f41905ad54472`, 22,361 bytes, raw SHA-256
`3e4b39e114d972b10dab90626e9d2ef8fad912d4cb379bd0d20a70d6289e527a`.
The bytes and line references used in section 8 are unchanged. This commit
identity is source provenance, not a compile or device result.

### 10.1 Closed finding set

The following eight dispositions are the complete bounded review outcome.
They distinguish retained invariants from implementation and permission gaps.
None is a new device observation.

| ID | Source evidence | Finite disposition and required resolution |
| --- | --- | --- |
| F1 — `/data` device-open gate | Controller `scripts/android_toolchain_device.py:932-961,993-999`; acquisition research `android-device-identity-acquisition.md:296-336`; section 3's fstab/kernel ledger | **Retain rejection.** The cited ranchu recipes use `nodev`, and device-open denial is a mount property that root ownership or mknod cannot repair. Actual selected-image mount options remain unobserved. Record the real longest covering mount and stop on nodev. Do not label the old `/data` route feasible or silently adopt `/dev`. |
| F2 — path-only substitution is unreachable | Controller `:967-974,895-906,1156-1158`; observer `scripts/android_toolchain_identity_probe.c:223-302,523-540` | **Coherent integration required after adoption.** Controller state, initial inventory, mount authorization and cleanup assume one `/data` tree. Both observer derivations reject `/dev` before raw observation. Its qfd-name buffer and traversal indexes also encode the old layout. A changed argv, prefix string or mock is not an implementation slice that can succeed safely. |
| F3 — full suite is not a two-leaf observer | Wrapper `scripts/android_toolchain_device_runner.c:116-163`; suite `native/miri_adapter/toolchain_abi_test.c:487-510,543-570,855-903` | **Preserve both native files.** The wrapper already passes an absolute final base argument to the original argc5 entry in the same process. The suite itself creates FIFO/socket and aggregate fixtures. The acquisition observer cannot stand in for them or prove complete ABI execution. No ABI/header/runtime change is needed merely to express a separate absolute base. |
| F4 — enforcing-shell SELinux scope | Section 3.3's exact shell/domain/global-macro sources; suite `:563-569`; observer process checks `:187-220,551-586` | **Real unresolved authorization gate.** Cited shell_data_file dir/file/link grants do not demonstrate fifo_file/sock_file create/bind/unlink authorization. Null-device open permission does not imply any of those grants. Keep this distinction even if the character observer later succeeds. Selected-image compiled-policy and actual enforcing-shell results are required; absent evidence is not a proved denial on those exact images. No permissive-suite or policy fallback is approved. |
| F5 — added privileged administration | Controller's two-leaf/unroot-forever contract `:964-1024`; section 3.3's `/dev`, adbd and su sources | **Explicit permission required.** Root creation/labeling of a new entry below `/dev` and a second root phase after process join exceed the frozen root scope. Record administrative UID/GID/context/global mode separately. Stock debug su can be domain-permissive while global mode is Enforcing; accepting that administrative subject requires an express ruling. The observer/suite must still run as enforcing shell UID/GID2000. |
| F6 — device resource budget | Controller host-only checks `:1287-1297`, VM RAM configuration `:794-809,1318-1321`; suite `:543-561,655-671`; section 10.2 | **Budget unresolved, not solved by moving paths.** Host scratch/memory and a 4096-MiB VM setting do not measure free `/dev` tmpfs bytes/inodes or available guest memory. Freeze finite device budgets before mutation, observe them on each profile and fail on exhaustion. Sparse logical lengths are not measured tmpfs allocation or a valid standalone memory budget. |
| F7 — privileged cleanup authority and identity | Controller `:692-720,1145-1185,1207-1247,1372-1391`; section 3.2's unlink checks; section 6 | **New lifecycle/state contract required.** The old shell rm covers one data root and cannot authorize removal of a root-parented `/dev` entry or assume null_device unlink grants. Derive both paths from the full validated nonce, bind directory/leaf inodes and mount identity, retain intents/partial receipts and require remote join/reap/EOF before root cleanup. Never interpret old schema1 state as permission for privileged two-root cleanup. |
| F8 — no boot/observer caller in the prepared collector | `scripts/android_toolchain_identity_acquire.py:1132-1152,1299-1369,1412-1427`; observer output `:455-498`; controller `:1277-1288,1363-1366` | **Separate future owner needed.** The saved collector prepares SDK observations only. It neither boots a VM nor launches the observer. The ABI controller selects a native producer and executes the original suite, so it is not an acquisition-only shortcut. Do not extend the frozen prepare callable, add a boot default, feed observation JSON to the closed expected-identity parser or set diagnostic/device acceptance flags from this report. |

### 10.2 Resource and cleanup details that must not disappear in integration

The native suite creates nine 8-MiB aggregate files with `ftruncate`, not nine
fully written 8-MiB allocations (`toolchain_abi_test.c:548-561`). It also leaves
two separate 8-MiB-plus-one sparse files, at `:543-546` and `:655-671`, during
this process. Their combined logical length is 88 MiB plus two bytes, before
ordinary source fixtures. That number is not a measured resident-memory peak,
allocated tmpfs size or approved minimum. Reading holes still allocates compiler
buffers and consumes the compiler's cumulative read allowance. The suite's
256-MiB guest-memory setting at `:111-116` does not bound the compiler process's
host allocations.

A later implementation must set, review and record all of these finite bounds:
fixture entry/directory count, logical and allocated byte admission, guest-memory
headroom, command/output limits, administration deadlines and bounded cleanup
walk. It must observe the actual fixture filesystem's available bytes/inodes
from its anchored directory and the device's available memory before mutation,
before the suite and before cleanup. Preserve the mount identity alongside
capacity observations. No measured capacity or safe numeric reservation exists
in this review. Do not copy the host's eight-GiB/five-GiB checks into a guest
success claim. Do not resize tmpfs, change VM RAM defaults, shrink the suite or
move only one special leaf as an automatic recovery.

The fixture root is under the VM's system `/dev`, not an empty mount owned by
the collector. Ownership must therefore bind **the one private entry**, never
the complete `/dev` tree. For provision and cleanup, retain the full nonce,
no-follow parent/root directory identities, expected device/inode/type/owner/
mode/label/link counts, actual covering mount identity and private VM/server/
serial binding. Recheck both the selected root and descendant mount set before
destructive work: equal `st_dev` alone does not exclude a bind mount on the
same filesystem. Restoring search access is limited to verified directories
inside this run's pinned root, including genuine suite-created mode0111 paths
(`toolchain_abi_test.c:598-613`).

A resumed host state is an intent/receipt record, not proof that a remote root
with a matching name is still the original object. Reject replaced roots,
ancestor links, swapped nonces, unknown special objects, changed labels/inodes,
new mounts, missing ownership receipts or unconfirmed process absence. Keep
partial provisioning and failed unroot distinct from confirmed removal.
Refusal must still contain the owned VM/server without claiming a filesystem
cleanup pass. No successful retry may recreate original waitpid or pipe-EOF
acknowledgements, which the frozen controller already refuses to invent
(`android_toolchain_device.py:680-689,1220-1247,1386-1391`).

## 11. Minimal future owner paths and permission decisions

All paths below are repository-relative. **These are proposed assignments,
not current write grants.** No owner is assigned by inference from an older
pane or task role. The coordinator must assign one writer per slice and
reconfirm absence/ownership immediately before creation. At this source review,
the proposed new administration, observer-test and observation-controller
paths below do not exist. The prepare-only workflow now exists. P2 authored
the initial draft and transferred its sole write ownership to the native
Trellis workflow worker. Existing frozen paths are preserved.

### 11.1 Finite implementation map

| Slice / order | Exact minimal paths for an explicitly assigned future owner | Deliverable and boundary |
| --- | --- | --- |
| A — constrained administration primitive | New `scripts/android_toolchain_fixture_admin.c`; new `scripts/test_android_toolchain_fixture_admin.py`; new `.trellis/tasks/12-03-cross-app-toolchains/research/android-device-fixture-admin.md` | Implement and review one descriptor-confined private-root provision/inspect/cleanup primitive, finite budgets and identity-bound partial receipts. No adb/VM controller, observation flag, root escalation, mount/policy change or ABI marker belongs in it. Its future caller obtains root only under separate authority. Hosted tests/NDK compile are required; fixtures do not prove Android labels or rootability. |
| B — observer path integration, only after A's management contract and layout decision | Existing `scripts/android_toolchain_identity_probe.c`; new `scripts/test_android_toolchain_identity_probe.py`; existing `.trellis/tasks/12-03-cross-app-toolchains/research/android-identity-probe.md` | Coherently change both exact path derivations, bounded name storage, descriptor walk/ownership indexes and negative vectors. Preserve CLI option meanings, same-process shell checks, real same-object raw reads and all-false acceptance fields. Keep root administration out of the observer. Freeze output compatibility before adding any observation fields; use separately bound management evidence rather than silently extending the closed output. |
| C — acquisition-only VM lifecycle and receipts | New `scripts/android_toolchain_identity_observe.py`; new `scripts/test_android_toolchain_identity_observe.py`; existing `.trellis/tasks/12-03-cross-app-toolchains/research/android-device-identity-acquisition.md` | Consume reviewed SDK-preparation evidence with exact source/tool/inventory rechecks. Compile/inspect A and B separately with pinned NDK, launch an owned VM/private adb, persist administration/observer/cancel/join/cleanup/unroot phases and retain blocked results. Reuse frozen transport/process/inventory primitives read-only where their contracts fit. Do not call ABI `run_device`, create a native producer dependency or add boot behavior to `prepare`. |
| D — isolated hosted entry, after source/permission review | Existing prepare-only `.github/workflows/android-device-identity.yml` | Coordinate with its current sole writer before extending the reviewed source-regression/SDK-preparation workflow with compilation and a separately authorized VM observation entry. No step in this report is a dispatch, no source-only result authorizes a boot, and no existing release/native/Cloud workflow is an implicit edit target. Two independent observations per profile remain required. |
| E — ABI controller adoption, only after real feasibility and coherent state review | Existing `scripts/android_toolchain_device.py`; existing `scripts/test_android_toolchain_device.py`; existing `.trellis/tasks/12-03-cross-app-toolchains/research/android-device-implementation.md` | Adopt versioned two-root state, exact derived paths, closed separate inventories, finite device budget, management receipt verification, post-join root cleanup and no acceptance on uncertainty. Keep the wrapper/suite unchanged, original native selector/payload hashes and same-process marker/reap/drain gates. Old single-root state is not upgraded by guessing. |
| F — authority/spec reconciliation and later identity approval | Existing `.trellis/tasks/12-03-cross-app-toolchains/research/android-hosted-gate-plan.md`; existing `.trellis/spec/backend/cross-app-toolchains.md`; this report and the existing acquisition report | Coordinator records an immutable adoption or rejection, reconciles historical single-root/permissive examples without erasing their limits and captures owner interfaces before integration. A later two-run review must name the approved identity-document paths explicitly; this proposal does not create placeholders or adopt any identity. |

A–F is a dependency map, not a grant to start parallel edits. Management and
observation source can be reviewed in isolation, but no partial slice may boot,
change expected identities or make the still-frozen ABI controller use `/dev`.
The compile-only `android_toolchain_gate.py::compile_probe` hardcodes the
original full-suite source (`:279-344`); it is not an arbitrary observer/admin
compiler API. A/C must own their compilation receipt instead of repurposing
that shared entry. Read-only reuse of pinned `verify_ndk`, executable and ELF
inspection contracts does not permit editing those helpers or silently assuming
new syscall/header provenance is already covered.

### 11.2 Required permission decisions, not hidden implementation details

1. **Device path and privilege change.** Approve or reject private `/dev` entry
   creation/labeling, the exact two-root derivation and the additional post-join
   root cleanup phase. Identify whether a stock domain-permissive debug su
   administrative subject is allowed with global Enforcing. This permission
   must exclude the observer/suite, `/dev/null`, all other `/dev` objects and
   image/mount/policy changes.
2. **Shared diagnostic lifecycle/state change.** Assign E and authorize a new
   state/receipt compatibility boundary, cleanup resumption rules and caller
   interface for A. This is a change to the shared diagnostic controller's
   behavior, not an internal string replacement. Reject old or partial state
   rather than granting broader cleanup paths or adding a free-form path flag.
3. **Device resource policy.** Approve fixed finite admission/headroom/walk
   bounds for the unchanged full suite. Changing its inputs, VM memory defaults,
   image selection, tmpfs size or subcase set is separate scope and remains
   unauthorized. Failed capacity remains failed feasibility.
4. **Observation entry and compiled evidence.** Assign C/D and approve the
   acquisition-only CLI/report/hosted-job interfaces, exact prepared-Java/SDK/
   NDK and license prerequisites, retention and the two independent runs. The
   saved prepare helper has no such entry. Do not broaden its API or the
   acceptance controller's closed SDK identity schema by implication.
5. **Policy denial or product impact.** No user-visible application/UI/default,
   permission manifest, Core/Next API, engine capability or production runtime
   change is required by the proposed diagnostic path split. If the selected
   compiled policy blocks shell FIFO/socket/character access or an enforcing
   administrative subject, report the exact blocker first. A policy grant,
   SELinux mode/domain change, new image or permissive diagnostic needs a new
   explicit user/coordinator scope decision and cannot satisfy the existing
   enforcing shell/Next acceptance gates by relabeling. No such permission is
   requested or granted by this source-review report.

All scripts-tree additions affect the producer input object through
`tool/ci/app_build.py:60`. After authorized integration, the coordinator must
capture final immutable objects and obtain an exact-compatible producer for
later ABI execution. A/C observation work must not weaken that selector or
reuse incompatible runtime bytes to avoid the new object identity.

## 12. Actionable next slice and final review limits

**Next: obtain the decisions in 11.2, then assign slice A only.** Its three
proposed paths isolate the unimplemented privileged-syscall/cleanup boundary
without touching the frozen controller, observer, prepared collector, native
suite, shared helpers or workflows. The coordinator must freeze the exact
layout/receipt fields, partial-state rules and finite budgets before authoring
that helper. This report supplies requirements and source insertion points,
not an approved new callable or wire schema.

Slice A's review gate must cover exclusive no-follow creation, full-nonce
mismatch, preexisting and dangling-link entries, device/inode and same-filesystem
mount substitution, exact mixed-label/type/owner/mode/link receipts, partial
mknod/chown/chmod/chcon failures, bounded traversal and byte/entry exhaustion,
0111 traversal restoration confined to owned directories, unknown device/mount
refusal and deletion acknowledgement. Its caller contract must refuse cleanup
before remote join/reap/EOF or after lost VM/server identity. Hosted negative
fixtures and actual NDK compilation remain **UNRUN**, and neither can establish
selected-image SELinux grants or root cleanup success.

The existing source-backed blockers remain intact: `/data` nodev, incomplete
selected-image shell FIFO/socket permission evidence, added administrative
root authority, unknown device tmpfs/memory budgets and absent two-root
identity/cleanup implementation. These are not cleared by a hash match, helper
source review, successful SDK preparation, a character observer or VM shutdown.

Only this existing untracked report was edited in this completion. All other
owners' files and saved bytes were preserved. Provider/model remain
`newapi/gpt-6.1-sol`, thinking max. No local build, test, import, syntax check,
lint, install, download, artifact generation or probe was run. No Git write,
CI control, artifact extraction or watchdog interaction occurred. No executable
validation, mounted filesystem, policy result or run ID is asserted.

**REPORT READY** means ready for coordinator source review, not layout adoption
or acquisition permission. The final report's size/SHA-256 are handed off after
saving. Hosted regressions/NDK compilation, official SDK/Java observations,
independent A/B observations for both profiles, actual enforcing-shell fixture
operations, bounded identity-confirmed cleanup/unroot, unchanged full ABI suite,
installed PackageManager, Next UID, signing/promotion and availability gates
all remain pending.
