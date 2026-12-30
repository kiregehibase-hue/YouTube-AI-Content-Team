import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from script_reviser import ScriptReviser


class TestScriptReviser(unittest.TestCase):

    def setUp(self):
        self.script = (
            "A sample documentary script about renewable energy. "
            "It explains solar power, wind energy, and future challenges."
        )

        self.analysis = {
            "overall_score": 65,
            "verdict": "NEEDS_REVISION",
            "category_scores": {
                "hook": 60,
                "retention": 65,
                "storytelling": 70,
                "clarity": 75,
                "originality": 60,
                "cta": 65,
            },
            "strengths": ["Clear explanation"],
            "weaknesses": ["Opening needs improvement"],
            "repetition_issues": ["Repeated explanation"],
            "retention_improvements": ["Add a stronger transition"],
            "recommended_changes": ["Improve the opening"],
            "factual_claims_to_verify": ["Verify the energy statistic"],
            "summary": "The script needs some improvements.",
        }

    def test_successful_revision_returns_complete_script(self):
        client = Mock()
        client.generate.return_value = (
            "Improved renewable energy documentary script."
        )

        reviser = ScriptReviser(ai_client=client)
        result = reviser.revise(self.script, self.analysis)

        self.assertEqual(
            result,
            "Improved renewable energy documentary script."
        )
        client.generate.assert_called_once()

    def test_analyst_feedback_is_included_in_prompt(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
        )

        prompt = client.generate.call_args.args[0]

        self.assertIn("NEEDS_REVISION", prompt)
        self.assertIn("Opening needs improvement", prompt)
        self.assertIn("Verify the energy statistic", prompt)
        self.assertIn("Improve the opening", prompt)

    def test_research_context_is_included(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        research = "A research source describes renewable energy trends."

        ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
            research_context=research,
        )

        prompt = client.generate.call_args.args[0]

        self.assertIn(research, prompt)
        self.assertIn("RESEARCH CONTEXT", prompt)

    def test_research_context_is_limited_to_12000_characters(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        research = "R" * 15000

        ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
            research_context=research,
        )

        prompt = client.generate.call_args.args[0]

        self.assertIn("R" * 12000, prompt)
        self.assertNotIn("R" * 12001, prompt)

    def test_revision_works_without_research_context(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        result = ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
        )

        prompt = client.generate.call_args.args[0]

        self.assertEqual(result, "Improved script.")
        self.assertIn("No research context was supplied", prompt)

    def test_empty_script_is_rejected(self):
        reviser = ScriptReviser(ai_client=Mock())

        with self.assertRaises(ValueError):
            reviser.revise("   ", self.analysis)

    def test_non_string_script_is_rejected(self):
        reviser = ScriptReviser(ai_client=Mock())

        with self.assertRaises(ValueError):
            reviser.revise(None, self.analysis)

    def test_invalid_analysis_is_rejected(self):
        reviser = ScriptReviser(ai_client=Mock())

        with self.assertRaises(ValueError):
            reviser.revise(self.script, None)

    def test_analysis_error_is_rejected(self):
        reviser = ScriptReviser(ai_client=Mock())

        with self.assertRaises(ValueError):
            reviser.revise(
                self.script,
                {"error": "Analysis failed"},
            )

    def test_missing_ai_provider_is_rejected(self):
        reviser = ScriptReviser(ai_client=Mock())
        reviser.ai = None

        with self.assertRaises(RuntimeError):
            reviser.revise(self.script, self.analysis)

    def test_empty_ai_response_is_rejected(self):
        client = Mock()
        client.generate.return_value = ""

        reviser = ScriptReviser(ai_client=client)

        with self.assertRaises(RuntimeError):
            reviser.revise(self.script, self.analysis)

    def test_non_string_ai_response_is_rejected(self):
        client = Mock()
        client.generate.return_value = None

        reviser = ScriptReviser(ai_client=client)

        with self.assertRaises(RuntimeError):
            reviser.revise(self.script, self.analysis)

    def test_ai_provider_exception_is_propagated(self):
        client = Mock()
        client.generate.side_effect = RuntimeError(
            "Provider unavailable"
        )

        reviser = ScriptReviser(ai_client=client)

        with self.assertRaisesRegex(
            RuntimeError,
            "Provider unavailable",
        ):
            reviser.revise(self.script, self.analysis)

    def test_prompt_is_not_tied_to_old_video_topic(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
        )

        system_prompt = client.generate.call_args.kwargs["system"]

        self.assertIn("any topic", system_prompt.lower())
        self.assertNotIn("Keep Maya", system_prompt)
        self.assertNotIn("1,900-2,100", system_prompt)

    def test_original_script_word_count_is_provided(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
        )

        prompt = client.generate.call_args.args[0]

        self.assertIn(
            f"ORIGINAL WORD COUNT: {len(self.script.split())}",
            prompt,
        )

    def test_generation_settings_are_reasonable(self):
        client = Mock()
        client.generate.return_value = "Improved script."

        ScriptReviser(ai_client=client).revise(
            self.script,
            self.analysis,
        )

        kwargs = client.generate.call_args.kwargs

        self.assertEqual(kwargs["temperature"], 0.3)
        self.assertEqual(kwargs["max_tokens"], 8000)


if __name__ == "__main__":
    unittest.main()
