# README language contract

The user-facing README set has three equivalent editions:

- `README.md`: English, the default edition.
- `docs/README.zh-CN.md`: Simplified Chinese.
- `docs/README.zh-TW.md`: Taiwan Traditional Chinese.

Use the same application name in all titles. Read the OHOS label, Android label
and application title; use the OHOS label if they differ and record the mismatch
in the task. Describe only features already present on main. Source code and
the actual release inventory determine capabilities and availability.

Each edition contains 40-100 lines with matching facts and section order:
title/language links/introduction, existing screenshot if available, 5-8
features, platforms, 3-5 in-app starting steps, privacy/permissions, at most five
unsupported items when needed, related projects, license and developer link.
Explain what users can do in ordinary language. Do not invent screenshots,
published releases or feature availability.

Place the exact language switch below each title:

```markdown
English | [简体中文](docs/README.zh-CN.md) | [繁體中文](docs/README.zh-TW.md)
[English](../README.md) | 简体中文 | [繁體中文](README.zh-TW.md)
[English](../README.md) | [简体中文](README.zh-CN.md) | 繁體中文
```

Keep builds, tests, CI, signing, environment variables, internal paths and
acceptance evidence in `docs/development.md`. Preserve displaced information
there in its original language, linking existing specifications instead of
duplicating them. The root README ends with
`Developer documentation: [docs/development.md](docs/development.md)`.
Translate this line in Chinese and use `development.md` as the relative link.
Resolve every other relative link from its own document's directory.

Use the ASD-STE100 skill's `中文-顺` mode for Chinese. Write active sentences,
one instruction per sentence and no semicolon-connected actions. Instructions
contain at most 25 characters and explanations at most 40. Keep connected facts
in natural sentences; do not split every clause into fragments. Remove nominalized
actions, stock phrases and marketing claims. Use Taiwan terms such as 程式,
檔案 and 設定 in Traditional Chinese. Do not put a space after a Chinese full
stop; separate Chinese from English words and numbers with spaces. Preserve
confidence where it carries factual meaning. English uses active voice, simple
present and explanations of at most 25 words.

Run the mechanical check on a GitHub-hosted Actions runner, never locally
(see [Cloud-only workspace](./cloud-only-workspace.md)):

```text
python scripts/ste-lint-zh.py docs/native-github-build.zh-CN.md docs/README.zh-CN.md docs/README.zh-TW.md
```

Resolve findings without disabling rules or raising the baseline. Review
instructions separately against the 25-character limit. The linter mainly
recognizes Simplified Chinese phrases, so manually review Traditional Chinese
for the equivalent prohibited phrases, term consistency and action count.
A clean linter result alone does not establish compliance.

Keep the native guide in this check and exclude English README.md from Chinese
lint. Review factual parity, user instructions and links manually. A clean
linter result does not establish feature or device acceptance.

Move existing editions with `git mv`, update live references, and retain dated
historical reports as evidence of their original paths and revisions. Commit
each README and the developer guide separately with the approved Conventional
Commit subjects and no attribution. Workflow path changes use a PR and require
successful hosted checks before merging. Temporary worktrees are detached and
moved to ARecyclerBin after integration and validation; do not delete files.
