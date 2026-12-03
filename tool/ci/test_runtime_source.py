"""Hosted regression contracts for exact native-runtime source selection."""

import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import app_build as app


def setUpModule():
    app.require_hosted_runner()


class RuntimeSourceSelectionTests(unittest.TestCase):
    repository = "owner/rust"
    merge_sha = "a" * 40
    base_sha = "b" * 40
    head_sha = "c" * 40
    producer_sha = head_sha
    inputs = {"native": "1" * 40, "scripts": "2" * 40,
              app.NATIVE_WORKFLOW: "3" * 40}

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.event_path = self.root / "event.json"
        self.write_event()
        self.environment = mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_TEMP": str(self.root), "GITHUB_REPOSITORY": self.repository,
            "GITHUB_SHA": self.merge_sha, "GITHUB_REF": "refs/pull/17/merge",
            "GITHUB_EVENT_NAME": "pull_request", "GITHUB_EVENT_PATH": str(self.event_path),
            "GITHUB_RUN_ID": "900", "GITHUB_RUN_ATTEMPT": "2",
            "GITHUB_BASE_REF": "main", "GITHUB_HEAD_REF": "feature",
            "GH_TOKEN": "test-only-token",
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def side(self, ref, sha):
        return {"ref": ref, "sha": sha, "repo": {"full_name": self.repository}}

    def event(self):
        return {"number": 17, "repository": {"full_name": self.repository},
                "pull_request": {"number": 17, "base": self.side("main", self.base_sha),
                                 "head": self.side("feature", self.head_sha)}}

    def write_event(self, value=None):
        self.event_path.write_text(json.dumps(self.event() if value is None else value), encoding="utf-8")

    def source(self):
        return {"repository": self.repository, "commit": self.merge_sha,
                "ref": "refs/pull/17/merge", "event": "pull_request",
                "runId": "900", "runAttempt": "2"}

    def context(self):
        return app.runtime_source_context(self.repository, self.source())

    def projection(self):
        return {"number": 17,
                "base": {"ref": "main", "sha": self.base_sha,
                         "repo": {"full_name": self.repository}},
                "head": {"ref": "feature", "sha": self.head_sha,
                         "repo": {"full_name": self.repository}}}

    def runtime_run(self, *, run_id=41, status="completed", conclusion="success"):
        return {"id": run_id, "run_attempt": 3, "status": status, "conclusion": conclusion,
                "repository": {"full_name": self.repository},
                "head_repository": {"full_name": self.repository}, "event": "pull_request",
                "head_branch": "feature", "head_sha": self.producer_sha,
                "path": app.NATIVE_WORKFLOW,
                "html_url": f"https://github.com/{self.repository}/actions/runs/{run_id}",
                "pull_requests": [self.projection()]}

    def artifact_rows(self):
        return [{"id": 501, "name": "native-runtime-ohos-arm64", "expired": False,
                 "size_in_bytes": 100, "digest": "sha256:fixture",
                 "created_at": "2026-12-02T00:00:00Z",
                 "expires_at": "2099-01-01T00:00:00Z"}]

    def selector(self, *, explicit=None, run_rows=None, identities=None, merge_parents=None):
        queued = list(run_rows or [self.runtime_run()])
        observed = []

        def api(path):
            observed.append(path)
            if path == f"/repos/{self.repository}/git/commits/{self.merge_sha}":
                parents = merge_parents or [self.base_sha, self.head_sha]
                return {"sha": self.merge_sha, "parents": [{"sha": value} for value in parents]}
            if path.startswith(f"/repos/{self.repository}/actions/workflows/native-runtime.yml/runs?"):
                return {"workflow_runs": [copy.deepcopy(row) for row in queued]}
            if path == f"/repos/{self.repository}/actions/runs/{explicit}":
                return copy.deepcopy(queued.pop(0))
            if path.startswith(f"/repos/{self.repository}/actions/runs/") and "/artifacts?" in path:
                return {"artifacts": self.artifact_rows(), "total_count": 1}
            raise AssertionError(f"Unexpected GitHub API request: {path}")

        identity_by_commit = identities or {self.merge_sha: self.inputs, self.producer_sha: self.inputs}

        def input_identity(repository, commit):
            self.assertEqual(repository, self.repository)
            self.assertIn(commit, identity_by_commit)
            return identity_by_commit[commit]

        api_mock = mock.patch.object(app, "api_json", side_effect=api)
        identity_mock = mock.patch.object(app, "runtime_input_identity", side_effect=input_identity)
        api_mock.start()
        identity_mock.start()
        self.addCleanup(api_mock.stop)
        self.addCleanup(identity_mock.stop)
        selection = app.select_runtime_source(
            self.repository, self.inputs, ("ohos-arm64",), explicit,
            self.root / "runtime-rejections.json", self.source())
        return selection, observed

    def test_pr_selection_binds_merge_sha_and_preserves_exact_producer_identity(self):
        selection, requests = self.selector()
        self.assertEqual(selection["sourceCommit"], self.merge_sha)
        self.assertEqual(selection["runId"], "41")
        self.assertEqual(selection["runAttempt"], "3")
        self.assertEqual(selection["inputCompatibility"], {
            "method": "exact_git_objects", "objects": self.inputs})
        self.assertEqual(selection["artifacts"][0]["id"], 501)
        self.assertEqual(selection["sourceBinding"], app.runtime_source_binding(self.context()))
        self.assertIn(f"/git/commits/{self.merge_sha}", requests[0])
        self.assertTrue(any("event=pull_request" in path and f"head_sha={self.head_sha}" in path
                            for path in requests))
        self.assertNotIn("status=success", "&".join(requests))

    def test_explicit_run_uses_the_same_pr_source_and_artifact_checks(self):
        selection, requests = self.selector(explicit="41")
        self.assertEqual(selection["runId"], "41")
        self.assertEqual(selection["sourceCommit"], self.merge_sha)
        self.assertIn(f"/repos/{self.repository}/actions/runs/41", requests)
        self.assertFalse(any("/actions/workflows/" in path for path in requests))

    def test_manifest_source_cannot_replace_current_event_identity(self):
        for field, value in (("repository", "fork/rust"), ("commit", self.head_sha),
                             ("ref", "refs/heads/main"), ("event", "push"),
                             ("runId", "901"), ("runAttempt", "3")):
            with self.subTest(field=field), mock.patch.object(app, "api_json") as api:
                source = {**self.source(), field: value}
                with self.assertRaisesRegex(RuntimeError, "manifest source differs"):
                    app.runtime_source_context(self.repository, source, verify_merge=True)
                api.assert_not_called()

    def test_mutable_pr_projection_is_only_a_consistency_check(self):
        row = self.runtime_run()
        row["pull_requests"][0]["base"]["sha"] = "d" * 40
        with mock.patch.object(app, "api_json") as api, \
                self.assertRaisesRegex(RuntimeError, "projection head/base"):
            app.runtime_run_source(row, self.repository, self.context())
        api.assert_not_called()

    def test_foreign_or_mismatched_pr_candidates_fail_explicit_selection_promptly(self):
        mutations = {
            "head_sha": lambda row: row.update(head_sha="d" * 40),
            "base_sha": lambda row: row["pull_requests"][0]["base"].update(sha="d" * 40),
            "head_ref": lambda row: row.update(head_branch="other"),
            "repository": lambda row: row["head_repository"].update(full_name="fork/rust"),
            "projection_number": lambda row: row["pull_requests"][0].update(number=18),
            "projection_head_repo": lambda row: row["pull_requests"][0]["head"]["repo"].update(full_name="fork/rust"),
        }
        for name, mutate in mutations.items():
            with self.subTest(candidate=name):
                row = self.runtime_run(run_id=41)
                mutate(row)
                with mock.patch.object(app, "api_json", side_effect=lambda path: {
                    f"/repos/{self.repository}/git/commits/{self.merge_sha}": {
                        "sha": self.merge_sha,
                        "parents": [{"sha": self.base_sha}, {"sha": self.head_sha}]},
                    f"/repos/{self.repository}/actions/runs/41": row,
                }[path]), mock.patch.object(app, "runtime_input_identity", return_value=self.inputs) as identity, \
                        mock.patch.object(app.time, "sleep") as sleep:
                    with self.assertRaises(RuntimeError):
                        app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), "41",
                                                  self.root / "reject.json", self.source())
                sleep.assert_not_called()
                identity.assert_called_once_with(self.repository, self.merge_sha)

    def test_event_repository_ref_head_base_and_merge_parent_mismatches_are_rejected(self):
        changes = {
            "event_repository": lambda value: value["repository"].update(full_name="fork/rust"),
            "head_repository": lambda value: value["pull_request"]["head"]["repo"].update(full_name="fork/rust"),
            "base_repository": lambda value: value["pull_request"]["base"]["repo"].update(full_name="fork/rust"),
            "head_ref": lambda value: value["pull_request"]["head"].update(ref="other"),
            "base_ref": lambda value: value["pull_request"]["base"].update(ref="release"),
        }
        for name, mutate in changes.items():
            with self.subTest(event=name):
                event = self.event()
                mutate(event)
                self.write_event(event)
                with mock.patch.object(app, "api_json") as api:
                    with self.assertRaises(RuntimeError):
                        app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), None,
                                                  self.root / "reject.json", self.source())
                api.assert_not_called()
        for side in ("base", "head"):
            with self.subTest(changed_event_sha=side):
                event = self.event()
                event["pull_request"][side]["sha"] = "d" * 40
                self.write_event(event)
                with mock.patch.object(app, "api_json", return_value={
                        "sha": self.merge_sha, "parents": [{"sha": self.base_sha}, {"sha": self.head_sha}]}) as api:
                    with self.assertRaisesRegex(RuntimeError, "merge commit parents"):
                        app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), None,
                                                  self.root / "reject.json", self.source())
                api.assert_called_once_with(f"/repos/{self.repository}/git/commits/{self.merge_sha}")
        self.write_event()
        with mock.patch.object(app, "api_json", return_value={
                "sha": self.merge_sha, "parents": [{"sha": self.head_sha}, {"sha": self.base_sha}]}) as api:
            with self.assertRaisesRegex(RuntimeError, "merge commit parents"):
                app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), None,
                                          self.root / "reject.json", self.source())
        api.assert_called_once()

    def test_changed_merge_input_objects_and_invalid_explicit_run_fail_closed(self):
        def api(path):
            if path == f"/repos/{self.repository}/git/commits/{self.merge_sha}":
                return {"sha": self.merge_sha,
                        "parents": [{"sha": self.base_sha}, {"sha": self.head_sha}]}
            raise AssertionError(f"Unexpected GitHub API request: {path}")

        with mock.patch.object(app, "api_json", side_effect=api), \
                mock.patch.object(app, "runtime_input_identity",
                                  return_value={**self.inputs, "native": "f" * 40}), \
                mock.patch.object(app.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "native/scripts/workflow Git objects differ"):
                app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), "41",
                                          self.root / "reject.json", self.source())
        sleep.assert_not_called()

        with mock.patch.object(app, "api_json") as api, mock.patch.object(app.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "positive integer"):
                app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), "not-a-run",
                                          self.root / "reject.json", self.source())
        api.assert_not_called()
        sleep.assert_not_called()

    def test_newer_success_supersedes_older_failed_or_pending_run_in_either_api_order(self):
        for status, conclusion in (("completed", "failure"), ("in_progress", None)):
            for newest_first in (False, True):
                with self.subTest(older_status=status, newest_first=newest_first), \
                        mock.patch.object(app.time, "sleep", side_effect=AssertionError(
                            "Newest successful producer must not wait")) as sleep:
                    older = self.runtime_run(run_id=99, status=status, conclusion=conclusion)
                    newer = self.runtime_run(run_id=100)
                    rows = [newer, older] if newest_first else [older, newer]
                    selection, requests = self.selector(run_rows=rows)
                    self.assertEqual(selection["runId"], "100")
                    self.assertEqual(selection["sourceCommit"], self.merge_sha)
                    self.assertIn(f"/repos/{self.repository}/actions/runs/100/artifacts?per_page=100&page=1",
                                  requests)
                    self.assertFalse(any("/actions/runs/99/artifacts?" in path for path in requests))
                    sleep.assert_not_called()

    def test_pending_matching_producer_waits_then_returns_successful_exact_run(self):
        pending = self.runtime_run(status="in_progress", conclusion=None)
        complete = self.runtime_run(status="completed", conclusion="success")
        with mock.patch.object(app, "api_json", side_effect=[
                {"sha": self.merge_sha, "parents": [{"sha": self.base_sha}, {"sha": self.head_sha}]},
                {"workflow_runs": [self.runtime_run(run_id=40), pending]},
                {"workflow_runs": [complete]},
                {"artifacts": self.artifact_rows(), "total_count": 1}]), \
                mock.patch.object(app, "runtime_input_identity", return_value=self.inputs), \
                mock.patch.object(app.time, "monotonic", return_value=0), \
                mock.patch.object(app.time, "sleep") as sleep:
            selection = app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), None,
                                                 self.root / "reject.json", self.source())
        self.assertEqual(selection["runId"], "41")
        self.assertEqual(selection["sourceCommit"], self.merge_sha)
        sleep.assert_called_once_with(app.RUNTIME_POLL_SECONDS)

    def test_matching_failed_cancelled_or_timed_out_producer_fails_without_fallback(self):
        for conclusion in ("failure", "cancelled", "timed_out"):
            with self.subTest(conclusion=conclusion):
                failed = self.runtime_run(run_id=42, status="completed", conclusion=conclusion)
                older_success = self.runtime_run(run_id=41)
                with mock.patch.object(app, "api_json", side_effect=[
                        {"sha": self.merge_sha, "parents": [{"sha": self.base_sha}, {"sha": self.head_sha}]},
                        {"workflow_runs": [older_success, failed]}]), \
                        mock.patch.object(app, "runtime_input_identity", return_value=self.inputs), \
                        mock.patch.object(app.time, "sleep") as sleep:
                    with self.assertRaisesRegex(RuntimeError, "completed with " + conclusion):
                        app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), None,
                                                  self.root / "reject.json", self.source())
                sleep.assert_not_called()

    def test_matching_pending_producer_times_out_with_bounded_injected_clock(self):
        pending = self.runtime_run(status="in_progress", conclusion=None)
        with mock.patch.object(app, "api_json", side_effect=[
                {"sha": self.merge_sha, "parents": [{"sha": self.base_sha}, {"sha": self.head_sha}]},
                {"workflow_runs": [pending]}, {"workflow_runs": [pending]}]), \
                mock.patch.object(app, "runtime_input_identity", return_value=self.inputs), \
                mock.patch.object(app.time, "monotonic", side_effect=[0, 0, app.RUNTIME_WAIT_SECONDS]), \
                mock.patch.object(app.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "Timed out waiting"):
                app.select_runtime_source(self.repository, self.inputs, ("ohos-arm64",), None,
                                          self.root / "reject.json", self.source())
        sleep.assert_called_once_with(app.RUNTIME_POLL_SECONDS)
        rejections = app.read_json(self.root / "reject.json")
        self.assertTrue(any(row["status"] == "timeout" for row in rejections))

    def test_offline_install_guard_checks_current_pr_binding_without_token_or_api(self):
        context = self.context()
        selection = {"sourceCommit": self.merge_sha, "sourceBinding": app.runtime_source_binding(context),
                     "runId": "41", "runAttempt": "3",
                     "inputCompatibility": {"method": "exact_git_objects", "objects": self.inputs}}
        with mock.patch.dict(os.environ, {"GH_TOKEN": "", "GITHUB_TOKEN": "", "ACTIONS_RUNTIME_TOKEN": ""}), \
                mock.patch.object(app, "api_json", side_effect=AssertionError("offline guard called GitHub")):
            self.assertEqual(app.validate_runtime_selection_source(selection, self.source()), context)
        for field, value in (("sourceCommit", self.head_sha), ("sourceBinding", {})):
            changed = copy.deepcopy(selection)
            changed[field] = value
            with mock.patch.object(app, "api_json", side_effect=AssertionError("offline guard called GitHub")):
                with self.assertRaisesRegex(RuntimeError, "PR source binding"):
                    app.validate_runtime_selection_source(changed, self.source())

    def test_expired_missing_and_input_incompatible_artifacts_are_rejected(self):
        context = self.context()
        cases = {
            "expired": [{**self.artifact_rows()[0], "expires_at": "2000-01-01T00:00:00Z"}],
            "missing": [],
            "duplicate": [self.artifact_rows()[0], {**self.artifact_rows()[0], "id": 502}],
        }
        for name, rows in cases.items():
            with self.subTest(case=name), \
                    mock.patch.object(app, "runtime_input_identity", return_value=self.inputs), \
                    mock.patch.object(app, "runtime_artifacts", return_value=rows):
                with self.assertRaises(RuntimeError):
                    app.validate_runtime_run(self.runtime_run(), self.repository, self.inputs,
                                             ("ohos-arm64",), context)
        changed = {**self.inputs, "scripts": "f" * 40}
        with mock.patch.object(app, "runtime_input_identity", return_value=changed), \
                self.assertRaisesRegex(RuntimeError, "Git objects differ"):
            app.validate_runtime_run(self.runtime_run(), self.repository, self.inputs,
                                     ("ohos-arm64",), context)

    def test_payload_still_rejects_selected_source_run_and_attempt_drift(self):
        host = "aarch64-unknown-linux-ohos"
        payload = self.root / "payload"
        app.write_json(payload / "assets/miri/manifest.ohos-arm64.json", {
            "schemaVersion": 1, "nativeHost": host, "rustVersion": app.RUST_VERSION,
            "rustCommit": app.RUST_COMMIT, "guestTarget": app.GUEST_TARGET})
        selection = {"sourceCommit": self.merge_sha, "runId": "41", "runAttempt": "3"}
        ci = {"schemaVersion": 1, "status": "packaged", "nativeHost": host,
              "rustVersion": app.RUST_VERSION, "rustCommit": app.RUST_COMMIT, **selection}
        for field, value in (("sourceCommit", self.head_sha), ("runId", "42"), ("runAttempt", "4")):
            with self.subTest(field=field):
                app.write_json(payload / "build-info/ci-build.json", {**ci, field: value})
                with self.assertRaisesRegex(RuntimeError, "Runtime CI source/run binding differs"):
                    app.verify_runtime_payload(payload, "ohos-arm64", selection)

    def test_main_source_keeps_historical_successful_producer_policy(self):
        source_commit = "d" * 40
        source = {"repository": self.repository, "commit": self.merge_sha, "ref": "refs/heads/main",
                  "event": "push", "runId": "900", "runAttempt": "2"}
        selection = {"sourceCommit": source_commit,
                     "inputCompatibility": {"method": "exact_git_objects", "objects": self.inputs}}
        with mock.patch.dict(os.environ, {"GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "push"}), \
                mock.patch.object(app, "api_json", side_effect=AssertionError("main guard called GitHub")):
            self.assertEqual(app.validate_runtime_selection_source(selection, source)["event"], "push")

    def test_runtime_event_is_size_bounded_and_json_object_only(self):
        self.event_path.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "JSON object"):
            app.runtime_event()
        self.event_path.write_bytes(b" " * (app.MAX_RUNTIME_EVENT_BYTES + 1))
        with self.assertRaisesRegex(RuntimeError, "exceeds metadata bound"):
            app.runtime_event()


if __name__ == "__main__":
    app.require_hosted_runner()
    unittest.main()
