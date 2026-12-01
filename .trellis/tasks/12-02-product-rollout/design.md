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
