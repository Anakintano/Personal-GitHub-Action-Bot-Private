import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import store
from analyze import collect_failure_logs
from github_client import GitHubClient, retry_429
from log_processor import trim_log
from ml.model import load_model, predict


class ReviewRegressions(unittest.TestCase):
    def test_missing_classifier_returns_no_hint(self):
        load_model.cache_clear()
        self.addCleanup(load_model.cache_clear)
        with patch("ml.model.joblib.load", side_effect=FileNotFoundError):
            self.assertIsNone(predict("error: missing library"))

    def test_retry_after_can_use_an_http_date(self):
        from datetime import UTC, datetime

        from httpx import Headers

        now = datetime(2026, 12, 19, 12, tzinfo=UTC)
        with (
            patch("github_client.datetime") as clock,
            patch("github_client.time.sleep") as sleep,
        ):
            clock.now.return_value = now
            self.assertTrue(retry_429(Headers({"Retry-After": "Sat, 19 Dec 2026 12:00:10 GMT"}), 0))
        sleep.assert_called_once_with(10)

    def test_github_annotation_prefix_is_removed_from_evidence(self):
        self.assertEqual(
            trim_log("2026-11-03T10:01:02.123Z ##[error]src/demo.ts: error TS2322"),
            "src/demo.ts: error TS2322",
        )

    def test_github_group_markers_do_not_pollute_evidence(self):
        log = "2026-11-03T10:01:02Z ##[group]Compile\nerror: missing header\n##[endgroup]"
        self.assertEqual(trim_log(log), "error: missing header")

    def test_overlapping_error_context_keeps_all_lines_once(self):
        lines = [f"context {number}" for number in range(160)]
        lines[52] = "error one"
        lines[105] = "error two"
        self.assertEqual(trim_log("\n".join(lines)), "\n".join(lines[2:156]))

    def test_private_key_is_removed_as_one_block(self):
        log = (
            "2026-11-03T10:01:02.123Z ERROR loading credentials\n"
            "2026-11-03T10:01:02.123Z -----BEGIN RSA PRIVATE KEY-----\n"
            "2026-11-03T10:01:02.123Z synthetic-private-key-material\n"
            "2026-11-03T10:01:02.123Z -----END RSA PRIVATE KEY-----\n"
            "2026-11-03T10:01:02.123Z exit code 1"
        )
        trimmed = trim_log(log)
        self.assertIn("ERROR loading credentials", trimmed)
        self.assertIn("exit code 1", trimmed)
        self.assertNotIn("synthetic-private-key-material", trimmed)

    def test_redacts_gitlab_and_python_package_tokens_from_ci_logs(self):
        for prefix in ("glpat-", "pypi-"):
            token = prefix + "x" * 24
            with self.subTest(prefix=prefix):
                self.assertEqual(trim_log("error: " + token), "error: [REDACTED]")

    def test_reuses_the_fallback_job_log_across_failed_steps(self):
        from httpx import Response

        client = GitHubClient("unused", "owner/repo", "app[bot]")
        steps = [
            {
                "number": number,
                "started_at": f"2026-11-03T10:01:0{number}+00:00",
                "completed_at": f"2026-11-03T10:01:0{number}+00:00",
            }
            for number in (1, 2)
        ]
        log = (
            "2026-11-03T10:01:01Z error one\n"
            "2026-11-03T10:01:02Z error two\n"
        )
        with (
            patch.object(client, "request", side_effect=[Response(404), Response(302), Response(404)]),
            patch.object(client, "download_log", return_value=log) as download,
        ):
            self.assertIn("error one", client.step_log(12, steps[0]))
            self.assertIn("error two", client.step_log(12, steps[1]))
        download.assert_called_once()

    def test_continues_collecting_when_one_step_log_is_unavailable(self):
        client = GitHubClient("unused", "owner/repo", "app[bot]")
        steps = [(12, {"number": 1}, "build"), (15, {"number": 2}, "type check")]
        with (
            patch.object(client, "failed_steps", return_value=iter(steps)),
            patch.object(client, "step_log", side_effect=[ValueError("expired"), "error: wrong type"]),
        ):
            self.assertEqual(
                collect_failure_logs(client, 31, 1),
                [("type check", "error: wrong type")],
            )

    def test_accepted_event_survives_reopening_sqlite(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            "os.environ", {"SQLITE_PATH": str(Path(directory) / "events.sqlite")}
        ):
            store.initialize()
            store.enqueue("1:2:1", '{"workflow_run":{"id":2}}')
            store.initialize()
            self.assertEqual(store.pending(), [("1:2:1", '{"workflow_run":{"id":2}}')])
            store.acknowledge("1:2:1")
            self.assertEqual(store.pending(), [])

    def test_success_watermark_rejects_an_older_attempt(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            "os.environ", {"SQLITE_PATH": str(Path(directory) / "events.sqlite")}
        ):
            store.initialize()
            with store.connect() as db:
                key = ("owner/repo", 12, 34)
                store.record_success(db, key, 56, 2)
                store.record_success(db, key, 56, 1)
                self.assertTrue(store.has_newer_success(db, key, 56, 1))
                self.assertFalse(store.has_newer_success(db, key, 57, 1))
