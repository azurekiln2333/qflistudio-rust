# Design

## Change boundary

The application installer pipeline currently packages OHOS HAP. Extend its
existing build/package/report path to produce APP as well, using the pinned
Hvigor tooling and the same unsigned product. Preserve strict runtime archive,
core/SDK and package-content validation. Android already has a release build;
verify its artifact path and signing mode before adding any code.

## Ownership

Coordinator owns task planning, AGENTS.md, commits/pushes/PR merge and branch
closeout. Pi p2 owns OHOS build/package implementation and directly associated
helper tests. Pi p3 owns only .github/workflows/* and .github/release-artifacts.json.
Pi p4 owns Rust UI/l10n edits and its audit report. Pi p5 owns portable Trellis
audit, source review and branch inventory reports; request approval from the
coordinator before changing Trellis tooling. All workers share this checkout,
preserve other edits and make no Git mutations.

After completing its UI audit, p4 owns only the three README editions and
docs/development.md in E:/MyNewProjects/Temp/qflistudio-rust-readme-20261202.
The coordinator has moved the old editions with git mv and owns one commit
per document plus integration. P5 also owns the app_build resolver block,
the new test_runtime_source.py and quality resolver delegation/tests. P2 retains
the surrounding installer/build/package paths. The coordinator owns the
ci_support.py package-name addition and spec/task updates.

## Runtime source identity

Native PR builds use the ordinary pull_request event and default merge
checkout. Both jobs verify HEAD equals GITHUB_SHA. Installer and quality
consumers share a bounded selector: 120 minutes, polling every 30 seconds.
Main accepts only successful same-repository main push/dispatch producers
with exact native tree, scripts tree and native workflow blob identities.

PR consumers parse bounded GITHUB_EVENT_PATH data and verify the current
merge commit's ordered parents through the immutable Git commit API. Parents
must be the event's base and head. A producer must match that PR/repository
and run.head_sha must equal the event head. selection.sourceCommit binds to
the verified merge GITHUB_SHA, not the REST run head. Retain archive ci-build
source/run/attempt validation and exact input object comparisons. Reject
matching terminal failures and record timeout/incompatible candidate details.

Do not reuse artifacts across changed PR heads. The REST pull_requests head
projection is mutable and cannot establish an old run's actual checkout.
An identical verified merge may reuse an existing successful producer.
Installer timeout is 240 minutes and quality timeout is 210 minutes, retaining
their build budgets after the bounded wait. All final PR checks must succeed
at a stable reviewed source before merge.

## README preservation

Use the UI's product label, main's source-backed capabilities, matching
sections and exact relative language links. Move technical material into
docs/development.md with links to existing specs. The Chinese editions use
the approved skill's Chinese-顺 mode. Preserve the original editions in Git
history and preserve displaced information in the developer guide. Update
live references while retaining dated historical evidence as history.

## Publication

Use the user's current product-rollout branch/PR publication authorization.
The historical migration gate is not a route for merging untested workflow
changes to main. Documentation can publish directly; product changes publish
to a task branch and open PR. Keep separate logical commits. Source identity
checks must bind the exact checkout selected for each PR event. Do not weaken
provenance checks merely to obtain green checks.

## Validation and recovery

Existing Python helper contracts, source policy, application quality and seven
installer targets run on GitHub-hosted runners. Native workflow PR trigger
must retain its intended build selection and validate its contracts. Read gh
logs/metadata; keep build artifacts on GitHub. Correct failures in scoped
commits and repeat affected workflows. Revert through normal commits/PR if
required. No local build, tests, analysis, lint, restore or package generation.
