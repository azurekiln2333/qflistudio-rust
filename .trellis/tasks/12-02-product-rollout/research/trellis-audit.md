# Trellis portability audit — 2026-12-02

## Conclusion and disposition

No existing portable Trellis files are missing from Git in this checkout.
The coordinator approved keeping updater hash state local and making no
Trellis tooling changes. This audit adds only its report, not a generated
`chore(trellis)` change with no source difference.

The 14 section 1.1 collaboration bullets match the newest approved next PRD
exactly after normalizing CRLF/LF. The section 5.6 README bullet is also present
in `AGENTS.md:95`. Earlier project rules remain in place.

## Scope and source identity

- Task: `.trellis/tasks/12-02-product-rollout`.
- Worker: Herdr `w6C:p5`; coordinator: `w6C:p1`.
- Repository: `E:/MyNewProjects/QFLIProjects/qflistudio-rust`.
- Reviewed source: `18d92ac9bacbbced2cdc5ffd81f7021c1298a21f`.
- GitHub/main baseline: `87179759f7ec9c0dfd958d5d318499d31d5f6f1f`.
- Authorizing next PRD latest file commit:
  `9b727ecb26fdaba4bcca2a5294e620ad3e971588`.
- Scope: file content and Git tracking inventory, not a Trellis reinstall,
  updater invocation, hook execution, build, test, formatter or analyzer run.

Read the task PRD/design/implementation plan, both JSONL manifests, cloud-only
policy, application/native CI specs, frontend index, workflow and generated-file
reference. No files in sibling repositories were changed.

## Portable inventory

Counts were measured before creating these two rollout audit reports.

| Source class | Local / tracked | Disposition |
| --- | --- | --- |
| `.trellis/.version` | `0.6.17`, tracked | Already committed on main; no edit |
| `.trellis/.gitignore` | Tracked, no diff | Preserve local-state exclusions |
| `.trellis/workflow.md`, `config.yaml` | Tracked, no diff | Existing cloud-only and coordinator-only Git rules remain |
| `.agents/skills` | 46 files / 46 tracked | Twelve reviewed Markdown skill directories; no gap |
| `.codex` | 8 files / 8 tracked | Config, hook declaration, three hooks and three agent profiles; no gap |
| `.codex/skills` | Empty local directory | No file content to commit; Git does not track empty directories |
| Complete `.trellis` | 463 local files / 446 tracked | All 446 tracked files present; 17 local-only files classified below |

`git diff --name-status HEAD -- .trellis .agents .codex` and
`git ls-files --others --exclude-standard -- .trellis .agents .codex` returned
no paths at this snapshot. Main and the rollout branch have identical objects
for the pre-existing portable directories and key metadata:

| Path | Git object |
| --- | --- |
| `.agents` tree | `860869972702f1a0ac3fc732e8b90e199597b9c2` |
| `.codex` tree | `2b9d268b4f4094dbacbcd68e92716dd1403acea5` |
| `.trellis/.version` blob | `ec92ab1e18e3217b31e12a016b84b20ab60faa34` |
| `.trellis/.gitignore` blob | `b2af347432b0a76fbbca578725224a9b8cd5aa16` |
| `.trellis/config.yaml` blob | `7ec1b052a6d91c14a08a0d38d88dfe8c6193b5ae` |
| `.trellis/workflow.md` blob | `290338c23287b597a1c652517118cb9526947f3d` |

The earlier migration already committed the portability work, including the
version marker and explicit Markdown allowlist (`c859677`). Its source rationale
is retained in `../11-26-github-workspace-migration/research/source-portability.md`.

## Local-only state and genuine omissions

The 17 untracked Trellis files are one developer identity, one updater hash
file, one session pointer and 14 existing Python cache files. No other
untracked portable file appeared in the scoped inventory.

- `.trellis/.developer`: ignored by `.trellis/.gitignore:2`.
- `.trellis/.runtime/`: ignored by `.trellis/.gitignore:8`.
- `.trellis/scripts/common/__pycache__/`: ignored by
  `.trellis/.gitignore:37-38` and the root cache patterns.
- `.trellis/.template-hashes.json`: ignored by `.gitignore:133`.
  It contains updater baseline hashes, not authored project instructions.
  The schema is `__version: 2`; it is not the installed Trellis version marker.

`cloud-only-workspace.md:53-57` explicitly preserves `.version` and keeps
`.template-hashes.json` local. The generated-file reference explains that
hashes record the last written template, and project customizations need not
rewrite them. The coordinator approved this disposition for the broader
section 1.2 request. Do not force-add or rewrite this file.

The root `.agents` allowlist at `.gitignore:89-128` deliberately exposes only
reviewed Markdown skills/references. There were no hidden additional skill
assets in this checkout. Keep future non-Markdown assets subject to review.
The `.codex` source is already portable; runtime hook acceptance remains a
separate migration follow-up, not established by this inventory.

`session_auto_commit: false` remains at `.trellis/config.yaml:35`. Workers
made no staging, commit, push, merge, checkout, reset or cleanup mutations.
Existing cache/state files and the user's `icon/QFLIRustCore.png` remain intact.

## Exact AGENTS review

The expected block is the fenced Markdown in next PRD section 1.1
(`prd.md:18-39`). An in-memory comparison of committed text normalized only
CRLF/LF and returned:

```text
COLLABORATION_BLOCK_EQUAL_IGNORING_EOL=True
EXPECTED_BULLETS=14
README_RULE_PRESENT=True
```

The content is at `AGENTS.md:79-95`. Commit
`c76c1e9d488e1b0969889a9baab88249cc31c575` adds the collaboration block.
Commit `18d92ac9bacbbced2cdc5ffd81f7021c1298a21f` adds the exact approved
README rule. The resulting AGENTS blob is
`022834081839231ddd76f401dcb1f68ef1227e68`.

## Evidence boundary

This report establishes scoped source/tracking inventory only. No local
executable validation, install, restore, download, artifact generation or WSL
operation ran. No updater or hook was executed. GitHub-hosted workflow results,
application packaging, signing and device acceptance remain separate gates.
