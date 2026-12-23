import json
import unittest
from unittest.mock import patch

import upstream_diff as upstream


class UpstreamDiffTests(unittest.TestCase):
    def test_registry_bases_have_source_evidence(self):
        sources = json.loads(upstream.REGISTRY.read_text())
        refs = upstream.REGISTRY.parent
        records = {"matt": "matt-pocock-integration.md", "pstack": "pstack-integration.md",
                   "tstack": "tstack-integration.md", "oil-dev-skills": "oil-dev-integration.md",
                   "plannotator": "plannotator-integration.md",
                   "codex-token-skills": "../../joy-token/references/sources.md",
                   "hero-anti-overdefense": "hero-integration.md",
                   "gstack": "gstack-integration.md"}
        self.assertEqual(set(records), set(sources))
        for name, filename in records.items():
            with self.subTest(name=name):
                source = sources[name]
                evidence = (refs / filename).read_text()
                self.assertIn(upstream.full_sha(source["base_commit"]), evidence)
                self.assertIn("github.com/" + source["repository"], evidence)

    def test_comparison_uses_the_resolved_sha_and_leaves_base_unchanged(self):
        base, head = "1" * 40, "2" * 40
        source = {"repository": "sample/plugins", "base_commit": base, "path": "plugin"}
        with patch.object(upstream, "github", side_effect=[
            head, json.dumps({"status": "ahead", "ahead_by": 3, "merge_base": base})
        ]) as api:
            result = upstream.review_range(source)
        self.assertEqual(api.call_args_list[1].args[0], f"repos/sample/plugins/compare/{base}...{head}?per_page=1")
        self.assertEqual(result["repository_commits_ahead"], 3)
        self.assertEqual(result["path"], "plugin")
        self.assertEqual(source["base_commit"], base)

    def test_pinned_target_cannot_silently_rebase_divergent_history(self):
        source = {"repository": "sample/plugins", "base_commit": "1" * 40}
        with patch.object(upstream, "github", return_value=json.dumps(
                {"status": "diverged", "ahead_by": 1, "merge_base": "3" * 40})) as api:
            with self.assertRaisesRegex(ValueError, "does not continue"):
                upstream.review_range(source, "2" * 40)
            api.assert_called_once()
