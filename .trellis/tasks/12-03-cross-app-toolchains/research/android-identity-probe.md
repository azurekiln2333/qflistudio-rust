# Android identity and fixture probe

## Ownership and change boundary

This implementation adds only:

- `scripts/android_toolchain_identity_probe.c`
- `.trellis/tasks/12-03-cross-app-toolchains/research/android-identity-probe.md`

The probe is an acquisition-only observer. It neither calls nor includes the
frozen `android_toolchain_device_runner.c` or Miri/ABI suite. It creates no
fixture, changes no mount or SELinux policy, invokes no root/unroot operation,
and does not produce the ABI suite's success markers. It makes no profile,
runtime, device-acceptance, Next UID, or availability claim. P4 separately owns
mount observation and nodev diagnosis; the probe fails on actual open/read
failure and contains no workaround.

Source status: authored and **uncompiled/unexecuted**. The cloud-only workspace
policy prohibits local builds and tests. The exact probe input/compiler/binary
identity and actual Android observations remain for the future GitHub-hosted
NDK 27.0.12077973 acquisition procedure described by
`research/android-device-identity-acquisition.md` sections 5–7.

## Invocation contract

Invoke the compiled binary as shell UID/GID 2000, with the reviewed runner's
absolute executable path and explicit arguments:

```text
android_toolchain_identity_probe \
  --nonce <32-lowercase-hex> \
  --expected-sdk 29|35 \
  --expected-pages 4096|16384 \
  --base /data/local/tmp/qfd-<first-16-nonce-hex>/base \
  --wrong-owner /data/local/tmp/qfd-<first-16-nonce-hex>/base/special-fixtures/wrong-owner.bin \
  --device-node /data/local/tmp/qfd-<first-16-nonce-hex>/base/special-fixtures/device.bin
```

The accepted expected pairs are exactly `29/4096` and `35/16384`. The base and
both fixture path arguments must equal the exact nonce-derived absolute paths
above; no caller-selected path aliases, alternate roots, traversal components,
symlink traversal, or normalization are accepted. The process opens each path
component with `openat(..., O_DIRECTORY|O_NOFOLLOW)` from `/`, checks shell
ownership and mode for the nonce/base/fixtures directories, and requires the
closed directory entry sets. The only accepted fixture names are the two
specified leaves.

### Success output

Success writes one bounded line to stdout, prefixed by
`QFLI_ANDROID_TOOLCHAIN_IDENTITY:` and followed by a single schema-1 JSON
object. The JSON contains only these observations: nonce and PID; real,
effective and saved UID/GID; `uname.machine`; actual SDK property and
`sysconf(_SC_PAGESIZE)` values; exact SELinux context and enforcing state; and
fixture types/UIDs/GIDs/modes/size or device major/minor plus the number of
bytes read. Acceptance/execution fields are all literal `false`:
`runtimeExecuted`, `abiSuiteExecuted`, `deviceExecuted`,
`diagnosticExecution`, `nextUidExecuted`, and `availability`. The observation
kind and emitted line identify that this acquisition probe ran. In particular,
`deviceExecuted=false` preserves the separate accepted-suite gate; it does not
mean that this acquisition binary did not execute on the emulator.

No fixture payload, property blob, command transcript, environment, path
argument, or arbitrary device data is emitted. The root-owned regular fixture
is read for one byte into a discard-only local; the character node is read for
one byte and must immediately return EOF. Output is capped by fixed buffers.
Errors write only `QFLI_ANDROID_TOOLCHAIN_IDENTITY_FAILURE stage=<fixed-stage>
errno=<number>` to stderr and return nonzero. The stage identifies the precise
failed check without echoing caller-controlled data.

The SELinux context reader accepts only the exact ASCII bytes
`u:r:shell:s0`, optionally followed by exactly one terminal NUL. It rejects an
embedded/repeated NUL, whitespace, extra bytes, truncation, and overlong input.
The enforcing reader accepts `1` or `1\n` only. Both are checked before and
after fixture access.

## Checks performed in the observing process

1. Validate exact CLI shape, lowercase-hex nonce and expected SDK/page-size
   pair. Derive and compare all three explicit paths without normalization.
2. Require real/effective/saved UID and GID all equal 2000, `uname.machine`
   equal `x86_64`, exact `sysconf(_SC_PAGESIZE)`, and decimal Android SDK
   property equal the supplied expected value.
3. Read `/proc/self/attr/current` and `/sys/fs/selinux/enforce` through bounded
   `O_NOFOLLOW|O_NONBLOCK` descriptors. Require exact shell context and
   Enforcing.
4. Traverse the pre-existing fixture directories with descriptor-relative
   no-follow opens. Require shell-owned mode-0700 nonce, base and fixture
   directories. Require the base contains only `special-fixtures`, and that
   directory contains only `wrong-owner.bin` and `device.bin`.
5. Require `wrong-owner.bin` to be a nonempty root-owned regular file, mode
   0644. Open it read-only with `O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK`, compare
   opened `fstat` device/inode to the preceding no-follow metadata observation,
   recheck type/owner/mode, and successfully read exactly one byte without
   retaining or emitting its contents.
6. Require `device.bin` to be a shell-owned character device, mode 0600,
   major 1/minor 3. Open it read-only with the same no-follow/nonblocking
   protections, compare `fstat` identity and metadata, and require a raw read
   to return EOF. Failure is hard, including a `nodev` mount or SELinux denial.
7. Recheck process identity, page size, API, context and enforcing state after
   the raw fixture probes. Emit the observation only after every check passes.

The probe performs no `mknod`, `chown`, `chmod`, `chcon`, `mount`, `setenforce`,
root/unroot, fixture creation, deletion, or alternate-path retry. It never
executes the ABI suite. A blocked mount/fixture result must remain a failed
feasibility observation; P4's independent nodev work must not be replaced by a
probe-side workaround.

## Hosted integration and evidence

Compile only on a GitHub-hosted Linux runner with the reviewed NDK
`27.0.12077973`, using its explicit x86_64 Android compiler/sysroot and the
coordinator-approved runner environment. The compile command, compiler version,
NDK package identities, source SHA-256, resulting binary SHA-256, invocation
argv, bounded stdout/stderr, process exit status, observed result and runner
identity belong in future hosted acquisition evidence. Do not infer any of
those results from this source review.

The acquisition orchestrator must first independently inspect the covering
`/proc/self/mountinfo` record as specified in
`android-device-identity-acquisition.md` section 5.3. If the longest covering
mount is ambiguous, has `nodev` in mount or super options, or the intended
special files are not already provisioned by the separately approved
acquisition stage, stop and retain the precise blocked phase. The C probe does
not parse mountinfo, provision files, or relax policy.

Future focused source tests and actual NDK compile/runtime checks are pending.
The frozen ABI suite must remain byte-for-byte unchanged and is not run by this
probe. Passing the probe would establish only the recorded acquisition
observations; it would not establish identity approval, ABI suite execution,
PackageManager checks, Next UID acceptance, release eligibility, or
availability.
