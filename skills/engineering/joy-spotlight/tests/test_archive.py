import json
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from PIL import Image


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "archive.py"


class ArchiveTest(unittest.TestCase):
    def run_archive(self, root, *args, ok=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(root), *args],
            capture_output=True, text=True,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_save_and_find_private_screenshot(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "spotlight"
            image = base / "source.png"
            Image.new("RGB", (64, 32), "white").save(image)
            saved = json.loads(self.run_archive(
                root, "save", "--input", str(image), "--project", "sample-app",
                "--task", "storage setup", "--step", "预发写读删通过",
                "--environment", "pre", "--outcome", "success",
                "--captured-at", "2026-11-12",
                "--repository", "owner/sample-app", "--branch", "main",
                "--commit-sha", "abc123", "--page-title", "Storage settings",
                "--viewport", "1280x720", "--capture-group-id", "storage-flow",
                "--state", "result", "--sequence-index", "2",
                "--what-visible", "The completed storage settings screen",
                "--what-proves", "The write-read-delete check succeeded",
                "--why-captured", "Keep evidence for a storage reliability article",
                "--known-gaps", "Production was not tested",
                "--suggested-caption", "Storage verification completed in pre-production",
                "--article-topic", "storage reliability",
            ).stdout)
            target = Path(saved["image"])
            self.assertIn("预发写读删通过", target.name)
            self.assertEqual(target.read_bytes(), image.read_bytes())
            self.assertEqual(saved["width"], 64)
            self.assertEqual(saved["height"], 32)
            self.assertIn("archived_at", saved)
            self.assertEqual(saved["captured_at"], "2026-11-12")
            self.assertEqual(os.stat(root).st_mode & 0o777, 0o700)
            self.assertEqual(os.stat(target).st_mode & 0o777, 0o600)
            self.assertEqual(os.stat(target.with_suffix(".json")).st_mode & 0o777, 0o600)
            database = root / "spotlight.sqlite3"
            self.assertTrue(database.is_file())
            self.assertEqual(os.stat(database).st_mode & 0o777, 0o600)
            found = json.loads(self.run_archive(root, "find", "--project", "sample", "--query", "写读删", "--verify", "--json").stdout)
            self.assertEqual([item["image"] for item in found], [str(target)])
            self.assertEqual(found[0]["what_proves"], "The write-read-delete check succeeded")
            self.assertEqual(found[0]["article_topics"], ["storage reliability"])
            by_context = json.loads(self.run_archive(
                root, "find", "--query", "storage reliability article", "--json",
            ).stdout)
            self.assertEqual([item["capture_id"] for item in by_context], [saved["capture_id"]])
            self.assertEqual(json.loads(self.run_archive(root, "find", "--since", "2026-11-13", "--json").stdout), [])
            self.assertEqual(json.loads(self.run_archive(root, "find", "--task", "ACL", "--json").stdout), [])

    def test_migrates_legacy_sidecars_idempotently(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "spotlight"
            folder = root / "2026" / "11" / "12"
            folder.mkdir(parents=True)
            image = folder / "legacy.png"
            Image.new("RGB", (20, 10), "white").save(image)
            sha256 = hashlib.sha256(image.read_bytes()).hexdigest()
            sidecar = image.with_suffix(".json")
            sidecar.write_text(json.dumps({
                "version": 1,
                "captured_at": "2026-11-12",
                "archived_at": "2026-11-12T10:00:00+08:00",
                "project": "legacy-project",
                "task": "legacy migration",
                "step": "visible result",
                "environment": "local",
                "outcome": "success",
                "source_url": "http://localhost:3000/",
                "note": "legacy note",
                "privacy": "private; review before sharing",
                "image": str(image),
                "width": 20,
                "height": 10,
                "sha256": sha256,
            }), encoding="utf-8")

            first = json.loads(self.run_archive(root, "migrate", "--verify").stdout)
            second = json.loads(self.run_archive(root, "migrate", "--verify").stdout)

            self.assertEqual(first["inserted"], 1)
            self.assertEqual(first["total"], 1)
            self.assertEqual(second["inserted"], 0)
            self.assertEqual(second["updated"], 1)
            self.assertEqual(second["total"], 1)
            found = json.loads(self.run_archive(root, "find", "--query", "legacy migration", "--json").stdout)
            self.assertEqual(len(found), 1)
            self.assertTrue(found[0]["capture_id"].startswith("legacy_"))
            self.assertEqual(found[0]["what_proves"], "")

    def test_records_flow_relations_and_article_usage(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "spotlight"

            def save_capture(name, step, state, index):
                image = base / name
                Image.new("RGB", (16, 8), "white").save(image)
                return json.loads(self.run_archive(
                    root, "save", "--input", str(image), "--project", "sample-app",
                    "--task", "checkout", "--step", step, "--outcome", "success",
                    "--capture-group-id", "checkout-flow", "--state", state,
                    "--sequence-index", str(index),
                ).stdout)

            before = save_capture("before.png", "before checkout", "before", 1)
            result = save_capture("result.png", "checkout complete", "result", 2)
            relation = json.loads(self.run_archive(
                root, "relate", "--source", before["capture_id"], "--target", result["capture_id"],
                "--type", "result", "--note", "Result after submission",
            ).stdout)
            usage = json.loads(self.run_archive(
                root, "use", "--capture-id", result["capture_id"], "--article-id", "article-1",
                "--article-path", "content/posts/checkout.md", "--placement", "verification",
                "--caption", "Checkout completed successfully",
            ).stdout)

            self.assertEqual(relation["relation_type"], "result")
            self.assertEqual(usage["article_id"], "article-1")
            connection = sqlite3.connect(root / "spotlight.sqlite3")
            try:
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM capture_relations").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT COUNT(*) FROM article_usages").fetchone()[0], 1)
            finally:
                connection.close()

    def test_rejects_invalid_image_and_symlink_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            invalid = base / "capture.png"
            invalid.write_text("not a screenshot")
            result = self.run_archive(
                base / "archive", "save", "--input", str(invalid),
                "--project", "test", "--task", "task", "--step", "result",
                "--outcome", "success", ok=False,
            )
            self.assertIn("cannot identify image", result.stderr)
            archive = base / "archive"
            archive.symlink_to(base / "elsewhere", target_is_directory=True)
            image = base / "source.png"
            Image.new("RGB", (8, 8), "white").save(image)
            result = self.run_archive(
                archive, "save", "--input", str(image),
                "--project", "test", "--task", "task", "--step", "result",
                "--outcome", "success", ok=False,
            )
            self.assertIn("must not be a symlink", result.stderr)

    def test_rejects_sensitive_url_query(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            image = base / "source.png"
            Image.new("RGB", (8, 8), "white").save(image)
            result = self.run_archive(
                base / "archive", "save", "--input", str(image),
                "--project", "test", "--task", "task", "--step", "result",
                "--outcome", "success", "--url", "https://example.com/page?token=secret",
                ok=False,
            )
            self.assertIn("must omit query and fragment", result.stderr)


if __name__ == "__main__":
    unittest.main()
