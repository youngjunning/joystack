"""Local model ledger records only metadata and avoids unsupported savings claims."""

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).with_name("ledger.py")


class LocalModelLedgerTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.env = {**os.environ, "JOYSTACK_HOME": self.home.name}

    def call(self, *args, payload=None):
        return subprocess.run([sys.executable, str(CLI), "local-model", *args,
                               *(["--purpose", "归纳公开资料要点"] if args and args[0] == "record" and "--purpose" not in args else [])],
                              input=json.dumps(payload) if payload is not None else None,
                              text=True, capture_output=True, env=self.env)

    def test_record_and_summary_do_not_persist_content_or_invent_savings(self):
        payload = {"status": "ok", "attempted": True, "model": "local:1b",
                   "response": "SECRET-RESPONSE", "prompt_eval_count": 40,
                   "eval_count": 10, "total_duration_ms": 1000}
        saved = self.call("record", "--kind", "semantic-grouping", "--review", "accepted",
                          payload=payload)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        db = Path(self.home.name) / "state" / "joystack.sqlite3"
        self.assertTrue(db.is_file())
        self.assertNotIn(b"SECRET-RESPONSE", db.read_bytes())
        with sqlite3.connect(db) as connection:
            self.assertEqual(connection.execute("SELECT purpose FROM local_model_decisions").fetchone()[0],
                             "归纳公开资料要点")
        summary = json.loads(self.call("summary", "--kind", "semantic-grouping").stdout)
        self.assertEqual(summary["accepted"], 1)
        self.assertEqual(summary["ollama_usage"]["prompt_eval_count"], 40)
        self.assertIsNone(summary["ollama_usage"]["prompt_eval_cached_count"])
        self.assertIsNone(summary["codex_measured_net_tokens"])
        self.assertIsNone(summary["codex_estimated_net_tokens_per_decision"])

    def test_paired_host_usage_and_invalid_pair(self):
        payload = {"status": "ok", "attempted": True, "model": "local:1b"}
        invalid = self.call("record", "--kind", "bounded-draft", "--review", "accepted",
                            "--baseline-codex-tokens", "100", payload=payload)
        self.assertNotEqual(invalid.returncode, 0)
        for _ in range(3):
            saved = self.call("record", "--kind", "bounded-draft", "--review", "accepted",
                              "--cohort", "hostA-local1-task-v1",
                              "--final-quality-matched",
                              "--baseline-codex-tokens", "100",
                              "--routed-codex-tokens", "80", payload=payload)
            self.assertEqual(saved.returncode, 0, saved.stderr)
        summary = json.loads(self.call("summary", "--kind", "bounded-draft",
                                       "--cohort", "hostA-local1-task-v1",
                                       "--planned-slices", "5").stdout)
        self.assertEqual(summary["codex_measured_net_tokens"], 60)
        self.assertEqual(summary["codex_estimated_net_tokens_per_decision"], 20)
        self.assertEqual(summary["codex_projected_net_tokens"], 100)
        self.assertEqual(summary["estimate_status"], "calibrated")
        mixed = json.loads(self.call("summary", "--kind", "bounded-draft").stdout)
        self.assertIsNone(mixed["codex_estimated_net_tokens_per_decision"])

    def test_mixed_local_models_do_not_calibrate_one_cohort(self):
        for model in ("first", "first", "second"):
            saved = self.call("record", "--kind", "bounded-draft",
                              "--cohort", "experiment1", "--final-quality-matched",
                              "--baseline-codex-tokens", "100",
                              "--routed-codex-tokens", "80",
                              payload={"status": "ok", "attempted": True, "model": model})
            self.assertEqual(saved.returncode, 0, saved.stderr)
        summary = json.loads(self.call("summary", "--kind", "bounded-draft",
                                       "--cohort", "experiment1").stdout)
        self.assertEqual(summary["estimate_status"], "mixed-local-models")

    def test_uninitialized_read_does_not_create_database(self):
        result = self.call("summary")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((Path(self.home.name) / "state" / "joystack.sqlite3").exists())

    def test_purpose_is_required_and_single_line(self):
        payload = {"status": "ok", "attempted": True, "model": "local:1b"}
        missing = subprocess.run([sys.executable, str(CLI), "local-model", "record",
                                  "--kind", "other"], input=json.dumps(payload), text=True,
                                 capture_output=True, env=self.env)
        self.assertNotEqual(missing.returncode, 0)
        invalid = self.call("record", "--kind", "other", "--purpose", "secret\nline",
                            payload=payload)
        self.assertNotEqual(invalid.returncode, 0)

    def test_record_upgrades_existing_ledger_without_rewriting_old_purpose(self):
        payload = {"status": "ok", "attempted": True, "model": "local:1b"}
        first = self.call("record", "--kind", "other", payload=payload)
        self.assertEqual(first.returncode, 0, first.stderr)
        db = Path(self.home.name) / "state" / "joystack.sqlite3"
        with sqlite3.connect(db) as connection:
            connection.execute("ALTER TABLE local_model_decisions DROP COLUMN purpose")
        second = self.call("record", "--kind", "other", "--purpose", "提取公开规范边界",
                           payload=payload)
        self.assertEqual(second.returncode, 0, second.stderr)
        with sqlite3.connect(db) as connection:
            purposes = connection.execute("SELECT purpose FROM local_model_decisions ORDER BY observed_at").fetchall()
        self.assertEqual(purposes, [(None,), ("提取公开规范边界",)])

    def test_rejects_unattempted_success_and_keeps_failed_usage(self):
        invalid = self.call("record", "--kind", "other", payload={"status": "ok"})
        self.assertNotEqual(invalid.returncode, 0)
        failed = self.call("record", "--kind", "other", payload={
            "status": "skipped", "attempted": True, "model": "local:1b",
            "prompt_eval_count": 30, "eval_count": 12})
        self.assertEqual(failed.returncode, 0, failed.stderr)
        summary = json.loads(self.call("summary", "--kind", "other").stdout)
        self.assertEqual(summary["attempts"], 1)
        self.assertEqual(summary["completed"], 0)
        self.assertEqual(summary["ollama_usage"]["eval_count"], 12)

    def test_compact_retry_counts_both_generations_in_one_decision(self):
        result = self.call("record", "--kind", "source-digest", "--review", "accepted",
                           payload={"status": "ok", "attempted": True, "model": "local:1b",
                                    "generation_attempts": 2, "prompt_eval_count": 44,
                                    "eval_count": 1030, "response": "SECRET-COMPACT"})
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(self.call("summary", "--kind", "source-digest").stdout)
        self.assertEqual(summary["decisions"], 1)
        self.assertEqual(summary["attempts"], 2)
        self.assertEqual(summary["ollama_usage"]["eval_count"], 1030)
        self.assertNotIn(b"SECRET-COMPACT", (Path(self.home.name) /
                                             "state/joystack.sqlite3").read_bytes())

    def test_extended_kinds_and_model_filter(self):
        kinds = ("semantic-extraction", "bounded-rewrite", "code-candidate",
                 "log-triage", "source-digest")
        for kind in kinds:
            saved = self.call("record", "--kind", kind, "--review", "accepted",
                              payload={"status": "ok", "attempted": True,
                                       "model": "local:27b", "eval_count": 2})
            self.assertEqual(saved.returncode, 0, saved.stderr)
        report = json.loads(self.call("summary", "--model", "local:27b").stdout)
        self.assertEqual(report["attempts"], len(kinds))
        self.assertEqual(report["ollama_usage"]["eval_count"], 2 * len(kinds))
        empty = json.loads(self.call("summary", "--model", "other:4b").stdout)
        self.assertEqual(empty["attempts"], 0)

    def test_model_filter_never_projects_savings_without_fallbacks(self):
        cohort = "one-routing-experiment"
        for _ in range(3):
            saved = self.call("record", "--kind", "bounded-draft", "--cohort", cohort,
                              "--review", "accepted", "--final-quality-matched",
                              "--baseline-codex-tokens", "100",
                              "--routed-codex-tokens", "80",
                              payload={"status": "ok", "attempted": True,
                                       "model": "local:27b"})
            self.assertEqual(saved.returncode, 0, saved.stderr)
        fallback = self.call("record", "--kind", "bounded-draft", "--cohort", cohort,
                             "--final-quality-matched", "--baseline-codex-tokens", "100",
                             "--routed-codex-tokens", "150",
                             payload={"status": "skipped", "attempted": True})
        self.assertEqual(fallback.returncode, 0, fallback.stderr)
        full = json.loads(self.call("summary", "--kind", "bounded-draft",
                                    "--cohort", cohort).stdout)
        self.assertEqual(full["codex_measured_net_tokens"], 10)
        filtered = json.loads(self.call("summary", "--kind", "bounded-draft",
                                        "--cohort", cohort, "--model", "local:27b").stdout)
        self.assertEqual(filtered["attempts"], 3)
        self.assertEqual(filtered["estimate_status"], "model-filter-usage-only")
        self.assertIsNone(filtered["codex_measured_net_tokens"])
        self.assertIsNone(filtered["codex_estimated_net_tokens_per_decision"])


if __name__ == "__main__":
    unittest.main()
