# Runtime source resolution

- **PR source:** the consumer binds selection to its current pull-request event and merge SHA. It verifies that the merge commit has exactly two ordered parents: base SHA, then head SHA. It compares the merge checkout's exact Git objects for `native/`, `scripts/`, and `.github/workflows/native-runtime.yml` with the app inputs. A producer must match the PR head and those same input objects. The packaged payload must match the selected source commit, producer run ID, and run attempt.
- **Main source:** consumers accept only successful `main` push or `workflow_dispatch` producers whose `native/`, `scripts/`, and workflow Git objects exactly match the app inputs. A pending matching producer blocks fallback to an older run.
- **Fail-closed, bounded selection:** reject mismatched, missing, failed, malformed, or incompatible sources. Poll every 30 seconds for at most 120 minutes, then fail.
- **Offline guard:** verifies the current event/source binding without GitHub API or token access. It does not check artifact expiry; expiry and artifact metadata are checked during online source selection.
- **Review and tests:** commit `8924a03` is on the PR branch only. The coordinator reviewed the source. `tool/ci/test_runtime_source.py` had not been run before publication. The branch has not passed on `main`.
- **Hosted evidence:** pending. Record the exact tested SHA, run ID, and job conclusion when available.
