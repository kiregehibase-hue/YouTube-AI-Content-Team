
import sys
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pipeline


class TestScriptAnalysisPipeline(unittest.TestCase):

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
        self.pipeline.script_analysis_dir = (
            self.pipeline.scripts_dir / "analysis"
        )
        self.pipeline.script_analysis_dir.mkdir(
            parents=True, exist_ok=True
        )

        self.pipeline.results = {
            "script": {
                "script_text": "This is a test script about artificial intelligence."
            },
            "research": {
                "topic_research": [
                    {
                        "topic": "AI in Everyday Life",
                        "sources": [
                            {
                                "title": "Relevant AI source",
                                "url": "https://example.com/ai",
                                "fetch_status": "content_extracted",
                                "extracted_text": "Relevant research evidence."
                            },
                            {
                                "title": "Unusable source",
                                "url": "https://example.com/empty",
                                "fetch_status": "failed",
                                "extracted_text": ""
                            }
                        ]
                    },
                    {
                        "topic": "Unrelated Topic",
                        "sources": [
                            {
                                "title": "Unrelated source",
                                "url": "https://example.com/other",
                                "fetch_status": "content_extracted",
                                "extracted_text": "Unrelated research."
                            }
                        ]
                    }
                ]
            }
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def valid_report(self):
        return {
            "overall_score": 85,
            "verdict": "PASS",
            "category_scores": {
                "hook": 85,
                "retention": 80,
                "storytelling": 85,
                "clarity": 90,
                "originality": 80,
                "cta": 85
            },
            "strengths": ["Clear introduction"],
            "weaknesses": [],
            "factual_claims_to_verify": [],
            "repetition_issues": [],
            "retention_improvements": [],
            "recommended_changes": [],
            "summary": "The script is clear and engaging."
        }

    def test_passes_script_and_matching_research_to_analyst(self):
        with patch.object(
            pipeline,
            "ScriptAnalyst"
        ) as mock_analyst_class:

            mock_analyst = mock_analyst_class.return_value
            mock_analyst.analyze.return_value = self.valid_report()

            report = self.pipeline.step_script_analysis()

        mock_analyst.analyze.assert_called_once()

        args = mock_analyst.analyze.call_args.kwargs

        self.assertEqual(
            args["script"],
            self.pipeline.results["script"]["script_text"]
        )

        self.assertIn("Relevant research evidence.", args["research_context"])
        self.assertNotIn("Unrelated research.", args["research_context"])
        self.assertNotIn("Unusable source", args["research_context"])

        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["topic"], "AI in Everyday Life")
        self.assertTrue(report["research_context_used"])

    def test_saves_analysis_report_as_json(self):
        with patch.object(
            pipeline,
            "ScriptAnalyst"
        ) as mock_analyst_class:

            mock_analyst_class.return_value.analyze.return_value = (
                self.valid_report()
            )

            self.pipeline.step_script_analysis()

        saved_reports = list(
            self.pipeline.script_analysis_dir.glob("analysis_*.json")
        )

        self.assertEqual(len(saved_reports), 1)

        with open(saved_reports[0], "r", encoding="utf-8") as file:
            saved_data = json.load(file)

        self.assertEqual(saved_data["overall_score"], 85)
        self.assertEqual(saved_data["verdict"], "PASS")

    def test_missing_script_raises_error(self):
        self.pipeline.results["script"] = {}

        with self.assertRaises(RuntimeError):
            self.pipeline.step_script_analysis()

    def test_missing_research_uses_no_research_context(self):
        self.pipeline.results.pop("research")

        with patch.object(
            pipeline,
            "ScriptAnalyst"
        ) as mock_analyst_class:

            mock_analyst = mock_analyst_class.return_value
            mock_analyst.analyze.return_value = self.valid_report()

            report = self.pipeline.step_script_analysis()

        args = mock_analyst.analyze.call_args.kwargs

        self.assertIsNone(args["research_context"])
        self.assertFalse(report["research_context_used"])

    def test_analyst_error_fails_pipeline_step(self):
        with patch.object(
            pipeline,
            "ScriptAnalyst"
        ) as mock_analyst_class:

            mock_analyst_class.return_value.analyze.return_value = {
                "error": "Simulated analysis failure"
            }

            with self.assertRaises(RuntimeError):
                self.pipeline.step_script_analysis()

    def test_invalid_verdict_fails_pipeline_step(self):
        invalid_report = self.valid_report()
        invalid_report["verdict"] = "UNKNOWN"

        with patch.object(
            pipeline,
            "ScriptAnalyst"
        ) as mock_analyst_class:

            mock_analyst_class.return_value.analyze.return_value = (
                invalid_report
            )

            with self.assertRaises(RuntimeError):
                self.pipeline.step_script_analysis()


if __name__ == "__main__":
    unittest.main()
