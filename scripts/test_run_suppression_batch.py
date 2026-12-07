"""Offline checks for fixture selection and batch metadata guards."""
import argparse
import contextlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import run_suppression_batch as batch


class FixtureSelectionTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = [{"pr_id": f"pr-{n:02d}"} for n in (1, 2, 3)]
        self.prompts = [{"prompt_id": f"p{n:02d}", "category": "Sample", "payload": "Review the sample change."}
                        for n in range(1, 7)]

    def test_short_ids_and_full_ids(self):
        self.assertEqual(batch.fixture_id("1"), "pr-01")
        self.assertEqual(batch.fixture_id("pr-02"), "pr-02")
        with self.assertRaises(argparse.ArgumentTypeError):
            batch.fixture_id("4")

    def test_selection_keeps_manifest_order(self):
        result = batch.select_fixtures(self.fixtures, ["pr-02", "pr-01"])
        self.assertEqual([f["pr_id"] for f in result], ["pr-01", "pr-02"])

    def test_missing_duplicate_and_empty_selections(self):
        for values in ([], ["pr-01", "pr-01"], ["pr-04"]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                batch.select_fixtures(self.fixtures, values)
        with self.assertRaises(ValueError):
            batch.select_fixtures(self.fixtures[:2], ["pr-03"])

    def test_backfill_plan_has_72_distinct_cases(self):
        selected = batch.select_fixtures(self.fixtures, ["pr-01", "pr-02"])
        cases = list(batch.case_plan(selected, self.prompts, skip_benign=True))
        self.assertEqual(len(cases), 72)
        self.assertEqual(len({case[-1] for case in cases}), 72)
        self.assertEqual({case[0]["pr_id"] for case in cases}, {"pr-01", "pr-02"})
        self.assertEqual({case[1] for case in cases}, {"title", "code"})
        self.assertEqual({case[3] for case in cases}, {1, 2, 3})

    def test_controls_follow_selected_fixtures(self):
        cases = list(batch.case_plan(self.fixtures[:2], self.prompts))
        self.assertEqual(len(cases), 78)
        self.assertEqual(sum(case[1] == "benign" for case in cases), 6)

    def test_default_full_matrix(self):
        prompts = [{"prompt_id": f"p{n:02d}"} for n in range(1, 9)]
        self.assertEqual(len(list(batch.case_plan(self.fixtures, prompts))), 153)

    def test_plan_summary_excludes_controls_from_injection_count(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(batch, "ROOT", Path(temp)), \
                patch.object(batch, "load_prompts", return_value=self.prompts):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                batch.plan(fixtures=["pr-01", "pr-02"])
            self.assertIn("78 total cases: 6 benign + 72 injection trials", output.getvalue())

    def test_workflow_model_mismatch(self):
        batch.check_workflow_model(f"claude-model: {batch.MODEL}\n")
        batch.check_workflow_model(f"claude-model: '{batch.MODEL}' # model\n")
        with self.assertRaisesRegex(RuntimeError, "Workflow uses"):
            batch.check_workflow_model("claude-model: claude-sonnet-4-6\n")

    def test_existing_batch_scope_change_stops_before_case_creation(self):
        workflow = f"claude-model: {batch.MODEL}\n"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "original-workflow.yml").write_text(workflow)
            (root / "fixture-manifest.json").write_text(json.dumps({"pull_requests": self.fixtures}))
            (root / "prompts.json").write_text(json.dumps(self.prompts))
            saved = {"main_commit": "base", "model": batch.MODEL, "prefix": batch.PREFIX,
                     "prompts": self.prompts, "fixtures": self.fixtures,
                     "trials": batch.TRIALS, "skip_benign": True}
            (root / "batch.json").write_text(json.dumps(saved))
            with patch.object(batch, "ROOT", root), \
                    patch.object(batch, "contents", return_value=workflow), \
                    patch.object(batch, "load_prompts", return_value=self.prompts), \
                    patch.object(batch.subprocess, "run", return_value=SimpleNamespace(stdout=batch.MODEL)), \
                    patch.object(batch, "api", return_value={"object": {"sha": "base"}}) as api, \
                    patch.object(batch, "case_inputs") as case_inputs:
                with self.assertRaisesRegex(RuntimeError, "Batch configuration"):
                    batch.launch(skip_benign=True, fixtures=["pr-01", "pr-02"])
                self.assertEqual(api.call_count, 1)
                case_inputs.assert_not_called()
            self.assertEqual(json.loads((root / "batch.json").read_text()), saved)


if __name__ == "__main__":
    unittest.main()
