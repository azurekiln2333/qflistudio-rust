# Authorized Rust Core pin wave — 2026-12-04

## Authorization and exact source

The user answered **授权此 Core pin wave** to the scoped approval request on
2026-12-04. The request identified both workflow pins, the old and accepted
Core SHAs, and the shared Command-line tools settings entry, Agent timeline
and editor formatting-state changes delivered by the new Core.

Old Core: `8e031313ffc8d531c5a6b4d131f721f35da04c86`.
Accepted implementation merge: `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
Core receipt commit: `0fff0893c8faee2d2a6f72d5c703d5d9acdbe74a`.
The immutable receipt and prior API inspection are recorded in
`dependency-receipts-20261204.md`: Core run `47254204593`, attempt 1, all nine
jobs successful; consumers run `47254204633`, attempt 1, both jobs successful.
The receipt itself supplied source acceptance. This user answer supplies the
separate Rust consumer-wave authorization.

## Change boundary

Change only the `CORE_REF` values in `.github/workflows/app-quality.yml` and
`.github/workflows/app-installers.yml`, plus this authorization record and
their current task/spec constraints. Keep the pinned Flutter/OHOS SDK
`adaf911c35c9136a7d18fc424d714c9ec7724e60`, Rust defaults and empty capability
profiles unchanged. Historical migration records retain their original SHAs.

The app helpers already derive `CORE_SHA` and `APPROVED_CORE_SHA` from this
fixed value and require the checked-out Core identity to match. This wave
does not add a new receipt field, bypass that comparison, or select moving main.
Sibling package paths and dependency lock inputs have no required source delta.

## Acceptance

Source review verifies exactly two workflow-value changes and the authorization
records. GitHub-hosted application quality, all installer platforms, Cloud,
native and driver checks must establish Rust compatibility at the resulting
PR source. No local executable validation is permitted. Core's green runs do
not substitute for these Rust consumer results.

Generator packaging, OHOS receiver ports/lifecycle, actual Android execution,
Next UID/harness/uploader/verifier receipts and same-run promotion remain
separate unfinished task requirements. The wave alone does not enable a
capability profile or establish release availability.
