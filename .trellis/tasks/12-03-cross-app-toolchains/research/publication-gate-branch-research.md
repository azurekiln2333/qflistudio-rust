# Research: Existing orchestration support for PR branch publication

- Query: Can the existing orchestration gate publish Rust PR5 branch `feat/cross-app-toolchains-20261203` without changing or bypassing it?
- Scope: internal, read-only source inspection of `D:/MyNewProjects/_orchestra`. No gate, scheduler, Git operation or CI control was invoked.
- Date: 2026-12-05

## Findings

No. The inspected gate supports only `main`. No branch parameter or alternate
branch-capable gate exists in the inspected orchestration entry points and
their adjacent documented interfaces. It cannot publish the requested PR5
branch through its current supported interface.

| Exact source reference | Finding |
| --- | --- |
| `D:/MyNewProjects/_orchestra/orchestrate.py:30` | Rust maps to historical source `D:/MyNewProjects/qfli_rust`, not the active Temp worktree. |
| `orchestrate.py:234`, `:237`, `:239`, `:247` | Request reads `repo`, `commit`, and `allow`. Source is selected from the static `REPOS` mapping. No request branch/source/refspec selector is consumed. |
| `orchestrate.py:243` | Reads the mapped source's symbolic HEAD branch. |
| `orchestrate.py:245` | Any branch other than `main` adds a blocking problem. |
| `orchestrate.py:254` | Resolves the selected remote's `main` ref. |
| `orchestrate.py:255` | Requires the candidate to fast-forward that remote main. |
| `orchestrate.py:302` | Push occurs only when there are no problems. |
| `orchestrate.py:303` | Push refspec is fixed to `SHA:refs/heads/main`. |
| `orchestrate.py:304` | Post-push verification reads only `refs/heads/main`. |
| `orchestrate.py:317` | Queue processing calls the same `gate(path)`. |
| `orchestrate.py:490` | Scheduler calls that same queue processor. |
| `D:/MyNewProjects/_orchestra/patrol_once.py:11` | One-shot entry calls `o.process_push_requests(st)`; it is not an alternate publisher. |
| `D:/MyNewProjects/_orchestra/qfli-unified-migration.md:60` | Documented request schema contains only repo/commit/allow. |
| `qfli-unified-migration.md:63`, `:67` | Explicitly documents publication to GitHub main and requires the current branch to be main. |
| `D:/MyNewProjects/_orchestra/RESTART.md:11`, `:14` | Documents scheduler and one-shot patrol entry points, both using the same gate. |

Adding a `branch` property to a request does not change any of these operations.
Changing the source mapping alone would still leave the branch rejection, main
ancestry check, push refspec and verification hardcoded. Neither workaround is
a supported branch publication path. No such change was made.

The adjacent `decisions/core-pin-stable-branch.md:6` is a historical future
Core pin policy. It provides no implemented gate parameter or Rust PR
publication interface. The inspected control directory contains no control
file defining an alternate publisher. The other top-level Python helpers are
reporting/patrol/error-monitoring tools; the only publication call found is
`orchestrate.py:303`.

## Files found

- `D:/MyNewProjects/_orchestra/orchestrate.py`: sole migration publisher.
  24,214 bytes; SHA-256
  `fb5aea677e7e4aac1631421dd0eaa66e940db71dd53865a36d903e828c31f3e7`.
- `D:/MyNewProjects/_orchestra/patrol_once.py`: same gate plus lead supervision.
  2,164 bytes; SHA-256
  `3a4aaf3077c14d28bf89f836f3d4bd912f481c3796a3603539a0c957215699c4`.
- `D:/MyNewProjects/_orchestra/qfli-unified-migration.md`: request schema and main-only policy.
- `D:/MyNewProjects/_orchestra/RESTART.md`: documented scheduler/patrol invocation.
- `D:/MyNewProjects/_orchestra/decisions/qflistudio-rust.md`: historical migration rulings; no branch gate.
- `D:/MyNewProjects/_orchestra/decisions/core-pin-stable-branch.md`: historical future Core policy; no publisher implementation.

## External references and related specs

No external reference is needed for this local implementation finding. Related
Rust policy is `.trellis/spec/guides/cloud-only-workspace.md`, which requires
orchestration publication and coordinator ownership. The current AGENTS rules
require branch/PR CI before source changes merge to main. This research changes
neither requirement.

## Caveats / Not Found

- The negative result covers the named orchestration directory, top-level
  executable source and adjacent documented interfaces. It does not assert
  that no unrelated publisher exists elsewhere on the machine.
- The pending user direct-push exception is unanswered. This report supplies
  no authorization to bypass the gate or publish to main. The coordinator must
  resolve the existing permission question or obtain an approved branch-capable
  gate before publication.
- No source modification, gate invocation, request enqueue, import/execution
  of orchestration code, Git operation, CI write or local validation occurred.
  This research record is the only file authored, as required by the researcher
  role's persistence instruction.
