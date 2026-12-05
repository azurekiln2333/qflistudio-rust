# Additive native toolchain ABI: P4 source freeze

## Decision and authority

**READY for coordinator source capture and GitHub-hosted validation.** This is
an authored-source freeze, not a compile, test, runtime, device or release pass.
P4 recovered the previously saved implementation without discarding another
owner's edits. The recovery session is `newapi/gpt-6.1-sol`, thinking `max`,
as recorded by its model/thinking metadata and `PI_PROVIDER`/`PI_MODEL`.

Worktree: `E:/MyNewProjects/Temp/qflistudio-rust-cross-app-toolchains-20261203`.
The existing task is `in_progress`; its reviewed implementation authorization
remains in force. Recovery observed HEAD `4ffe8eb` initially and coordinator
HEAD `577e349220fe07f27e0a34f94e8b47956eefad8a` at source freeze. These are
checkout observations, not a claim that the uncommitted P4 bytes are in HEAD.

Exact authorities read:

- Rust ABI/root proposal commit
  `c94f9d136b759efb95d6cfd35e9bdeecc7c637ce`,
  `.trellis/tasks/12-03-cross-app-toolchains/research/native-driver-plan.md`,
  sections 2–9; its source ACK is recorded in `research/native-root-review.md`.
- Official Next amendment 4 commit
  `bd9a9e5fd29ed2fbdaef3309efb719ea43fcbfcd`, design blob
  `9ea3fe76c25afe3e007d338c06b15d4dd84892fc`, read through immutable Git objects.
  Amendment 4 changes opaque token validation, not these ABI/root boundaries.
- Task `implement.jsonl`, `prd.md`, `design.md`, `implement.md`, the referenced
  native/provenance/app-build specs and cloud-only policy. No wire field,
  capability profile, Core pin or OHOS receiver contract is changed.

## Frozen files and raw-byte identities

Only these four source files and this report belong to the P4 ABI slice.
Paths below are relative to the named worktree. Hashes are SHA-256 of the
actual saved bytes, not a locally generated binary or hypothetical commit.
The coordinator records the final commit/blob identities after capture; Git
line-ending conversion can change a raw-byte hash.

| Path | Bytes | SHA-256 |
| --- | ---: | --- |
| native/miri_adapter/qfli_toolchain.h | 2953 | 9f37e5e0dfc7f4a2b5fcb289959b000d2f3ddf16e620ba94b8ecda746493a21c |
| native/miri_adapter/src/lib.rs | 44675 | 23dcfdcad57e5b9565b6725a31b73e02cfccd5c2bda991c3078f34ef0a2a5e1a |
| native/miri_adapter/src/compiler_boundary.rs | 39303 | cf9d124d7e1a143d656f6d76728ad6f78842b74d48a4923287fda38b5ff6e3f2 |
| native/miri_adapter/toolchain_abi_test.c | 53425 | 092872d13bd7c4c1542ea4dcae958cea7d9f6c9d5e46eca035844a56f639dfbc |

This report's hash is supplied in the Herdr handoff rather than embedded into
its own contents. The freeze includes saved `src/lib.rs` changes; recovery did
not rewrite that file. Recovery clarified header/lifetime contracts, removed
unused descriptor-module imports and completed the real C regression source.

## Implemented boundary and audit findings

### Three optional ABI-1 exports

`qfli_toolchain.h` includes the unchanged `qfli_miri.h` and declares:

```c
QfliSession *qfli_miri_create_analysis_with_project(
    const QfliAnalysisConfig *, const char *backend_path,
    const char *project_root);
QfliSession *qfli_miri_create_snapshot_run(
    const QfliConfig *, const char *backend_path, const char *project_root,
    const char *const *argv, size_t argv_count);
int32_t qfli_miri_toolchain_output_status(
    const QfliSession *, uint32_t *flags);
```

- `src/lib.rs:527–589,950–996`: validate/copy configuration and arguments,
  pin both compiler roots and validate the entry before backend resolution or
  process-global backend claim. Invalid roots cannot select a backend identity.
  The private session keeps the pinned boundary for its full lifetime.
- `src/lib.rs:374–390,558–589`: preserve the ordinary derived argv[0], then
  append the exact copied program arguments. Limits are 64 strings, 4096 UTF-8
  bytes each and 16384 aggregate bytes. Arguments never become compiler flags.
  Snapshot-run passes `filesystem=None`; it never calls EmbeddedFileSystem::new
  and creates no project temporary or guest disk capability.
- `src/lib.rs:171–193,499–516,756–767`: toolchain-only output retains bounded
  raw prefixes, latches discarded-byte status and returns the entire write
  length while dropping excess. Overflow does not stop execution or become a
  timeout. Status is a monotone bit 0; other bits remain zero. A null or legacy
  session is rejected. A valid query may overlap execution before destruction.
- `src/lib.rs:652–722,1003–1088`: new constructors select their own execution
  kind; analysis cannot accidentally run Miri. Analysis retains real rustc JSON
  diagnostics and stops before execution. FINISHED/0 means completed analysis,
  not clean source. Boundary failures remain INTERNAL_ERROR/1.

No native library is unloaded by these constructors. The old process-global
backend identity remains in force. P5 resolves all required symbols without a
legacy fallback and ACKed the exact three signatures. P5 reports a scoped
worker owning loading/creation/execution, with worker join and the end of every
poll/cancel/output call before final session destruction. Next's independent
supervisor still owns
confirmed process/output-stream cleanup and snapshot/assets leases.

### Android descriptor policy

`src/compiler_boundary.rs:147–186,251–300,423–494,570–630,681–833`:

- Only the new toolchain constructors admit Android aarch64/x86_64. Walk from
  `/` and through source directories with O_PATH|O_DIRECTORY|O_NOFOLLOW|
  O_CLOEXEC. Check opened directory metadata without requiring ancestor listing
  or final-UID ownership of system ancestors. No realpath or proc-fd source
  reopening substitutes for descriptor traversal.
- Final project/sysroot roots must be directories owned by the effective UID,
  without group/other write permission. Require canonical absolute lexical
  UTF-8 root/entry spellings and keep both root descriptors alive. Validate the
  entry under the project descriptor, never under the sysroot as an alternative.
- Source leaves use O_RDONLY (zero)|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC. Check the
  opened descriptor for an owned regular file and per-file size before reading.
  Symlinks, directories, FIFO, socket and device leaves cannot supply source.
- NDK arm64 O_DIRECTORY/O_NOFOLLOW are octal 040000/0100000; x86_64 uses
  0200000/0400000. Both use O_PATH 010000000, O_NONBLOCK 04000 and O_CLOEXEC
  02000000. The C suite compiles static assertions from the actual target NDK
  headers for each ABI. Historical Windows NDK header identities remain only
  source evidence: that recorded SDK path is absent in this recovery session.
  Hosted jobs must verify the selected NDK revision and their real header hashes.
- Source-relative `..` may normalize inside a pinned root; leaving either root
  is denied. Keep 8 MiB per-file and 64 MiB cumulative compiler-read ceilings.
  The Android branch charges every successful streamed read, including UTF-8
  diagnostic retries and bytes observed before a later rejection. Missing-file
  probes remain ordinary misses; actual Android policy denials stay sticky.

Compiler metadata/backend loading remains the separately trusted installed
native/runtime input boundary. No project-selected backend search, proc macro,
Cargo/build script or ambient env-macro fallback is introduced.

### Preserved behavior and scope

`qfli_miri.h`, `qfli_debug.h`, `src/debug.rs`, all four old C ABI suites and
both upstream patch files have no working-tree diff at freeze. Read-only Git
comparison returned exit 0. The compiler-boundary patch SHA-256 remains
`7236eff645ddf45eb87e78865a7d805a3443234e23c0855bee7956882c9989ee`.

- ABI version 1 and the old C layout/symbol set are unchanged. The C source
  statically checks 72-byte run config, 56-byte analysis config and 24-byte
  result layouts on both supported 64-bit Android targets.
- Legacy analysis still derives its compiler root from the source parent.
  Legacy run/debug filesystem and stop-on-output-overflow policy stay intact.
  stdin still has the old 16 MiB FFI ceiling; the driver owns the smaller
  Android request-only 1 MiB admission rule.
- The OHOS flag branches, canonical-root policy, lack of new Android ownership
  checks and compiler read limits are preserved. Android support is not enabled
  by widening `host_supported`; legacy Android constructors remain refused.
- The C suite previously claimed legacy Android overflow from a legacy analysis
  call. That call cannot reach ordinary analysis on this host. Recovery removed
  the false assertion and labels the legacy refusal honestly. Android refusal
  cannot prove old source-parent execution or old overflow behavior; the actual
  existing OHOS suites remain required for that preservation evidence.
- `qfli_miri_destroy` is unchanged. Its latch is not a join primitive. Callers
  must stop/join every run/analyze/poll/cancel/output call before destroy; racing
  destroy is not an accepted usage and no test claims otherwise.

No additional shared behavior change was needed. P2 owns producer header-copy,
archive/payload-verifier allowlists and their regressions. P5 owns the driver,
build receipt/verifier and its source report. The coordinator owns publication,
source integration, workflows and CI. P4 edited none of those paths.

## Authored real Android C regressions

`toolchain_abi_test.c` dynamically loads the actual adapter and requires all new
symbols plus legacy ABI1. It refuses desktop compilation, root execution and
missing hosted environment identity. Every assertion below is authored and
**UNRUN** in this session:

| Source | Actual assertion |
| --- | --- |
| check_arguments_and_validation | Invalid config/argv/root/entry/sysroot fails before a fake backend identity is claimed; 64 empty arguments and four 4096-byte arguments actually reach the guest intact |
| check_nested_and_isolation | src/bin/example.rs loads mod, #[path], include!, include_str! and include_bytes! across the explicit root; copied paths/crate-name/empty/Unicode/flag-shaped argv survive caller mutation |
| check_pinned_project_root | A harness-controlled root rename/replacement cannot redirect an already-created session to replacement source; both real trees remain unchanged by execution/destruction |
| check_guest_filesystem_isolation | Real disk read/write/create attempts cannot acquire a snapshot guest filesystem; no file/dir/temp appears and existing bytes/inodes/modes/mtime survive |
| check_descriptor_denials | Real outside/prefix-lookalike sentinels, traversal/includes, leaf/intermediate links, oversize/aggregate inputs, FIFO/socket/directory are refused for run and analyze; genuinely missing module remains E0583 |
| check_prepared_special_leaves | A readable different-UID regular file and an actually openable caller-owned character device are refused, not replaced by missing paths or symlinks |
| check_search_only_ancestors | Nonroot opendir fails on a real 0111 ancestor while both new constructors still reach and read the owned project |
| check_environment_macros | A prepared present host variable remains absent to option_env! and env!; analysis and execution assert the distinct compiler outcomes without leaking the value |
| check_entry_growth_after_create | An entry grown beyond 8 MiB after construction is refused by later compiler loading for both session kinds |
| check_streams_limits_and_analysis | Exact binary stdin/EOF and copied 1 MiB input, split writes with invalid/NUL bytes, exit7, raw retained prefix and honest truncation while later stderr/exit continue, type/UTF-8 errors, diagnostic truncation, nonexecuting no-cfg(miri) analysis and independent block/memory/time limits |
| check_busy_cancel_and_fresh | Busy2 leaves pending analysis READY; real run plus output/result/status poller overlap cancellation, both threads join before destroy, then retry/fresh execution succeeds |

Tree assertions compare actual regular-file bytes and path sets, device/inode,
owner/group, mode and mtime before construction and after joined destruction.
They do not claim host-enforced immutable same-UID storage. The root-replacement
probe is a controlled harness violation of the cooperating snapshot lease to
test descriptor binding, not permission for application-managed snapshot writes.
The 72 MiB aggregate fixture directly probes the unchanged 64 MiB compiler I/O
boundary; it is not an admissible Next snapshot (whose independent ceiling is
32 MiB).

### Hosted fixture and execution handoff

The coordinator must compile this source against **each** selected target's
actual NDK 27.0.12077973 headers, link libdl/pthread, and use the newly built
matching adapter/compiler/backend/guest sysroot. Example hosted-only shape:

```text
<NDK API29 target clang> -std=c11 -Wall -Wextra -Werror \
  -I native/miri_adapter native/miri_adapter/toolchain_abi_test.c \
  -ldl -pthread -Wl,-z,max-page-size=16384 -o <runner-output>/toolchain_abi_test

toolchain_abi_test <actual-adapter.so> <materialized-guest-sysroot> \
  <actual-matching-backend.so> <fresh-private-base>
```

These are procedures to run on GitHub-hosted runners, not local commands. The
Android child needs GITHUB_ACTIONS=true and RUNNER_ENVIRONMENT=github-hosted
passed through the harness. Keep every native handle loaded until process exit.

Required real fixture:

- Fresh canonical absolute caller-owned mode0700 base, pathname shorter than
  80 bytes for the Unix-domain socket case. The only initial entry is
  `special-fixtures/`, also caller-owned mode0700.
- `special-fixtures/wrong-owner.bin`: nonempty regular file owned by a different
  effective UID but readable by the test caller. The suite verifies a successful
  raw open/read first, so a general permission denial cannot fake owner coverage.
- `special-fixtures/device.bin`: real caller-owned readable character device
  that the test UID can open. A symlink to /dev/null or an SELinux-denied device
  does not satisfy the test. If the hosted target cannot provision this fixture,
  record the probe blocked; do not skip it into a passing suite.
- Materialized sysroot directories/files have the tested caller's ownership and
  a non-group/other-writable root. Installed adapter/backend ownership remains
  package/system-owned; no Next-owned native-library requirement is inferred.
- Execute as a nonroot Android UID with searchable ancestors. Use an independent
  hosted watchdog for FIFO/compiler hangs; adapter cooperative cancellation is
  not a wall-clock or process-kill guarantee.

## Pending checks and acceptance limits

No local build, test, syntax check, formatter, linter, analyzer, dependency/SDK
installation, artifact generation/download, Git write or CI control occurred.
Local operations were source reads/edits, Git inventories, byte hashes, allowed
Trellis context metadata and Herdr coordination only. No run ID or test PASS
exists for this P4 source freeze.

Coordinator-hosted work remains:

1. Compile the Rust adapter and C probe on both Android ABIs. Record selected
   NDK header hashes and static-assert results, source SHA, native input objects,
   native producer run/attempt and final native library hashes.
2. Execute the complete real C suite on hosted Android, including x86_64 API29
   and actual 16 KiB-page execution; keep arm64 build versus execution separate.
   P4 C ABI execution is not the separate two-APK Next-UID acceptance gate.
3. Execute unchanged old ABI/analysis/fs/debug suites on their supported OHOS
   targets. In particular, preserve source-parent/overflow behavior with real
   execution rather than legacy Android host refusal.
4. Add deterministic hosted mid-read growth and repeated-read/UTF-8-retry
   cumulative-accounting stress evidence. The authored post-create growth and
   aggregate fixtures do not claim that race or exact retry-count coverage.
   P5 owns 240-byte Unicode request paths, stdinPresent/oversize request rejection,
   malformed native-result handling, JSONL decoding and transport budgets.
5. P2 completes new-header producer copy and exact verifier chain. P5's receipt
   binds both headers and the actual selected adapter's old plus new symbols.
   Rebuild/select one exact native producer for product and extension; do not
   substitute a separately rebuilt runtime or weaken the baseline27 export tier.
6. Run driver lifecycle/capture/blocked-reader/deadline tests and the immutable
   Next/Core integration gates when their real green implementation pins arrive.
   Preserve confirmed process/stream cleanup, signer match/mismatch, same-run
   candidate/gate/promotion and central-signing evidence separately.

Profiles remain empty/unavailable. This freeze supplies no compiler sandbox,
Next-UID execution, capability availability, signed-package or release proof.
