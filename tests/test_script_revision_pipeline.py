import sys
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pipeline


class TestScriptRevisionPipeline(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.patcher = patch.object(
            pipeline, "get_ai_client", return_value=None
        )
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

        self.pipeline = pipeline.Pipeline(
            niche="tech",
            title="AI in Everyday Life",
            upload=False,
            auto_edit=False,
        )

        self.pipeline.scripts_dir = self.root / "scripts"
        self.pipeline.script_analysis_dir = self.pipeline.scripts_dir / "analysis"
        self.pipeline.script_revisions_dir = self.pipeline.scripts_dir / "revisions"

        self.pipeline.script_analysis_dir.mkdir(parents=True, exist_ok=True)
        self.pipeline.script_revisions_dir.mkdir(parents=True, exist_ok=True)

        self.original_script = "Original script about artificial intelligence."
        self.candidate_script = "Improved script about artificial intelligence."

        self.pipeline.results = {
            "script": {
                "script_text": self.original_script,
                "word_count": len(self.original_script.split())
            },
            "research": {
                "topic_research": [
                    {
                        "topic": "AI in Everyday Life",
                        "sources": [
                            {
                                "title": "Relevant source",
                                "url": "https://example.com/ai",
                                "fetch_status": "content_extracted",
                                "extracted_text": "Relevant research evidence."
                            }
                        ]
                    }
                ]
            }
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def analysis_report(self, verdict="NEEDS_REVISION"):
        return {
            "overall_score": 85,
            "verdict": verdict,
            "category_scores": {
                "hook": 85,
                "retention": 80,
                "storytelling": 85,
                "clarity": 90,
                "originality": 80,
                "cta": 85
            },
            "strengths": ["Clear introduction"],
            "weaknesses": ["Improve the transition"],
            "factual_claims_to_verify": [],
            "repetition_issues": [],
            "retention_improvements": [],
            "recommended_changes": ["Improve the transition"],
            "summary": "The script needs a small improvement."
        }

    def test_initial_pass_skips_revision(self):
        self.pipeline.results["script_analysis"] = self.analysis_report("PASS")

        with patch.object(pipeline, "ScriptReviser") as mock_reviser:
            result = self.pipeline.step_script_revision()

        mock_reviser.assert_not_called()
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(
            self.pipeline.results["script"]["script_text"],
            self.original_script
        )

    def test_revision_creates_candidate_without_changing_original(self):
        self.pipeline.results["script_analysis"] = self.analysis_report()

        with patch.object(pipeline, "ScriptReviser") as mock_reviser:
            mock_reviser.return_value.revise.return_value = self.candidate_script
            result = self.pipeline.step_script_revision()

        mock_reviser.return_value.revise.assert_called_once()
        self.assertEqual(result["status"], "candidate_ready")
        self.assertEqual(result["candidate_script"], self.candidate_script)
        self.assertTrue(Path(result["candidate_file"]).is_file())

        # The original must not be replaced during revision.
        self.assertEqual(
            self.pipeline.results["script"]["script_text"],
            self.original_script
        )

    def test_revision_receives_matching_research_context(self):
        self.pipeline.results["script_analysis"] = self.analysis_report()

        with patch.object(pipeline, "ScriptReviser") as mock_reviser:
            mock_reviser.return_value.revise.return_value = self.candidate_script
            self.pipeline.step_script_revision()

        call_args = mock_reviser.return_value.revise.call_args.kwargs
        self.assertIn("Relevant research evidence.", call_args["research_context"])

    def test_revision_error_does_not_change_original(self):
        self.pipeline.results["script_analysis"] = self.analysis_report()

        with patch.object(pipeline, "ScriptReviser") as mock_reviser:
            mock_reviser.return_value.revise.side_effect = RuntimeError(
                "Simulated revision failure"
            )

            with self.assertRaises(RuntimeError):
                self.pipeline.step_script_revision()

        self.assertEqual(
            self.pipeline.results["script"]["script_text"],
            self.original_script
        )

    def test_reanalysis_pass_promotes_candidate(self):
        candidate_file = self.pipeline.script_revisions_dir / "candidate.txt"
        candidate_file.write_text(self.candidate_script, encoding="utf-8")

        self.pipeline.results["script_revision"] = {
            "status": "candidate_ready",
            "candidate_script": self.candidate_script,
            "candidate_file": str(candidate_file)
        }

        with patch.object(pipeline, "ScriptAnalyst") as mock_analyst:
            mock_analyst.return_value.analyze.return_value = (
                self.analysis_report("PASS")
            )
            result = self.pipeline.step_script_reanalysis()

        self.assertEqual(result["verdict"], "PASS")
        self.assertTrue(result["revision_accepted"])
        self.assertEqual(
            self.pipeline.results["script"]["script_text"],
            self.candidate_script
        )
        self.assertTrue(
            Path(result["approved_script_file"]).is_file()
        )

        with open(result["approved_script_file"], "r", encoding="utf-8") as file:
            saved_script = json.load(file)

        self.assertEqual(saved_script["script_text"], self.candidate_script)

    def test_reanalysis_failure_keeps_original(self):
        candidate_file = self.pipeline.script_revisions_dir / "candidate.txt"
        candidate_file.write_text(self.candidate_script, encoding="utf-8")

        self.pipeline.results["script_revision"] = {
            "status": "candidate_ready",
            "candidate_script": self.candidate_script,
            "candidate_file": str(candidate_file)
        }

        with patch.object(pipeline, "ScriptAnalyst") as mock_analyst:
            mock_analyst.return_value.analyze.return_value = (
                self.analysis_report("NEEDS_REVISION")
            )
            result = self.pipeline.step_script_reanalysis()

        self.assertFalse(result["revision_accepted"])
        self.assertEqual(
            self.pipeline.results["script"]["script_text"],
            self.original_script
        )

    def test_reanalysis_skips_when_initial_script_passed(self):
        self.pipeline.results["script_revision"] = {
            "status": "skipped",
            "reason": "initial_analysis_passed"
        }

        with patch.object(pipeline, "ScriptAnalyst") as mock_analyst:
            result = self.pipeline.step_script_reanalysis()

        mock_analyst.assert_not_called()
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(result["verdict"], "PASS")

    def test_reanalysis_rejects_missing_candidate(self):
        self.pipeline.results["script_revision"] = {
            "status": "candidate_ready"
        }

        with self.assertRaises(RuntimeError):
            self.pipeline.step_script_reanalysis()

        self.assertEqual(
            self.pipeline.results["script"]["script_text"],
            self.original_script
        )


if __name__ == "__main__":
    unittest.main()
