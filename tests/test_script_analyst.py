import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from script_analyst import ScriptAnalyst


class TestScriptAnalyst(unittest.TestCase):

    def setUp(self):
        self.valid_report = {
            "overall_score": 85,
            "verdict": "PASS",
            "category_scores": {
                "hook": 90,
                "retention": 85,
                "storytelling": 80,
                "clarity": 90,
                "originality": 80,
                "cta": 85,
            },
            "strengths": ["Strong opening"],
            "weaknesses": [],
            "factual_claims_to_verify": [],
            "repetition_issues": [],
            "retention_improvements": [],
            "recommended_changes": [],
            "summary": "A strong script.",
        }

    def test_empty_script_returns_error(self):
        analyst = ScriptAnalyst(ai_client=Mock())

        result = analyst.analyze("   ")

        self.assertIn("error", result)

    def test_successful_analysis_returns_report(self):
        client = Mock()
        client.generate.return_value = __import__("json").dumps(
            self.valid_report
        )

        analyst = ScriptAnalyst(ai_client=client)
        result = analyst.analyze("This is a sample YouTube script.")

        self.assertEqual(result["overall_score"], 85)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["analyzed_word_count"], 6)
        client.generate.assert_called_once()

    def test_markdown_json_fence_is_supported(self):
        import json

        client = Mock()
        client.generate.return_value = (
            "```json\n" + json.dumps(self.valid_report) + "\n```"
        )

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")

        self.assertEqual(result["overall_score"], 85)

    def test_invalid_json_returns_error(self):
        client = Mock()
        client.generate.return_value = "This is not JSON."

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")

        self.assertIn("error", result)

    def test_non_object_json_returns_error(self):
        client = Mock()
        client.generate.return_value = '["not", "an", "object"]'

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")

        self.assertIn("error", result)

    def test_empty_ai_response_returns_error(self):
        client = Mock()
        client.generate.return_value = ""

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")

        self.assertIn("error", result)

    def test_ai_provider_exception_is_handled(self):
        client = Mock()
        client.generate.side_effect = RuntimeError("Provider unavailable")

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")

        self.assertIn("error", result)


    def test_score_above_100_is_rejected(self):
        import json
        report = dict(self.valid_report)
        report["overall_score"] = 101

        client = Mock()
        client.generate.return_value = json.dumps(report)

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")
        self.assertIn("error", result)

    def test_invalid_verdict_is_rejected(self):
        import json
        report = dict(self.valid_report)
        report["verdict"] = "MAYBE"

        client = Mock()
        client.generate.return_value = json.dumps(report)

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")
        self.assertIn("error", result)

    def test_missing_category_score_is_rejected(self):
        import json
        report = dict(self.valid_report)
        report["category_scores"] = dict(report["category_scores"])
        del report["category_scores"]["hook"]

        client = Mock()
        client.generate.return_value = json.dumps(report)

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")
        self.assertIn("error", result)

    def test_research_context_is_included_in_analysis_prompt(self):
        import json
        client = Mock()
        client.generate.return_value = json.dumps(self.valid_report)

        research = "A 2025 industry report states that AI adoption increased."
        ScriptAnalyst(ai_client=client).analyze(
            "Sample script",
            research_context=research,
        )

        prompt = client.generate.call_args.args[0]
        self.assertIn(research, prompt)
        self.assertIn("research", prompt.lower())

    def test_analysis_works_without_research_context(self):
        import json
        client = Mock()
        client.generate.return_value = json.dumps(self.valid_report)

        result = ScriptAnalyst(ai_client=client).analyze("Sample script")

        self.assertEqual(result["overall_score"], 85)
        prompt = client.generate.call_args.args[0]
        self.assertIn("no research", prompt.lower())
if __name__ == "__main__":
    unittest.main()


