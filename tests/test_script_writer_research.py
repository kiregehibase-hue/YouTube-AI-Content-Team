import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from script_writer import ScriptWriter


def research_source(
    title="Test Research Article",
    text="Verified extraction text for testing research integration.",
    status="content_extracted",
):
    return {
        "page_title": title,
        "source_title": title,
        "source_url": "https://example.com/research",
        "published_date": "2026-12-01",
        "fetch_status": status,
        "evidence_status": "unverified",
        "extracted_text": text,
    }


class FakeAI:
    def __init__(self, responses):
        self.responses = list(responses)
        self.prompts = []

    def generate(self, prompt, system=None):
        self.prompts.append({
            "prompt": prompt,
            "system": system,
        })
        if not self.responses:
            return None
        return self.responses.pop(0)


class TestScriptWriterResearch(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.export_dir = Path(self.temp_dir.name) / "exports"

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_writer(self, ai=None):
        return ScriptWriter(
            export_dir=self.export_dir,
            ai_client=ai,
        )

    @staticmethod
    def long_script():
        return " ".join(["useful"] * 410)

    def test_ai_prompt_receives_research_context(self):
        ai = FakeAI([self.long_script()])
        writer = self.make_writer(ai)

        result = writer.write_script(
            "Test Topic",
            "tech",
            duration_min=3,
            research_context=[research_source()],
        )

        self.assertTrue(result.metadata["ai_generated"])
        self.assertTrue(result.metadata["research_provided"])
        self.assertEqual(result.metadata["research_source_count"], 1)
        self.assertIn("Test Research Article", ai.prompts[0]["prompt"])
        self.assertIn("https://example.com/research", ai.prompts[0]["prompt"])
        self.assertIn(
            "Verified extraction text",
            ai.prompts[0]["prompt"],
        )

    def test_successful_expansion_preserves_research_context(self):
        ai = FakeAI([
            " ".join(["short"] * 20),
            self.long_script(),
        ])
        writer = self.make_writer(ai)

        result = writer.write_script(
            "Test Topic",
            "tech",
            duration_min=3,
            research_context=[research_source()],
        )

        self.assertEqual(len(ai.prompts), 2)
        self.assertIn("Test Research Article", ai.prompts[1]["prompt"])
        self.assertIn(
            "Verified extraction text",
            ai.prompts[1]["prompt"],
        )
        self.assertTrue(result.metadata["expansion_attempted"])
        self.assertTrue(result.metadata["meets_minimum_word_count"])
        self.assertEqual(result.word_count, 410)

    def test_empty_expansion_response_still_records_attempt(self):
        ai = FakeAI([
            " ".join(["short"] * 20),
            "",
        ])
        writer = self.make_writer(ai)

        result = writer.write_script(
            "Test Topic",
            "tech",
            duration_min=3,
            research_context=[research_source()],
        )

        self.assertEqual(len(ai.prompts), 2)
        self.assertTrue(result.metadata["expansion_attempted"])
        self.assertFalse(result.metadata["meets_minimum_word_count"])
        self.assertEqual(result.word_count, 20)

    def test_shorter_expansion_response_still_records_attempt(self):
        ai = FakeAI([
            " ".join(["short"] * 20),
            " ".join(["shorter"] * 10),
        ])
        writer = self.make_writer(ai)

        result = writer.write_script(
            "Test Topic",
            "tech",
            duration_min=3,
            research_context=[research_source()],
        )

        self.assertTrue(result.metadata["expansion_attempted"])
        self.assertEqual(result.word_count, 20)

    def test_long_initial_script_does_not_attempt_expansion(self):
        ai = FakeAI([self.long_script()])
        writer = self.make_writer(ai)

        result = writer.write_script(
            "Test Topic",
            "tech",
            duration_min=3,
            research_context=[research_source()],
        )

        self.assertEqual(len(ai.prompts), 1)
        self.assertFalse(result.metadata["expansion_attempted"])
        self.assertTrue(result.metadata["meets_minimum_word_count"])

    def test_fallback_preserves_only_usable_research_metadata(self):
        writer = self.make_writer()
        writer._get_ai = lambda: None

        result = writer.write_script(
            "Test Topic",
            "tech",
            duration_min=3,
            research_context=[
                research_source(),
                research_source(
                    title="Failed Article",
                    status="request_failed",
                ),
                research_source(
                    title="Empty Article",
                    text="",
                ),
            ],
        )

        self.assertFalse(result.metadata.get("ai_generated", False))
        self.assertTrue(result.metadata["research_provided"])
        self.assertEqual(result.metadata["research_source_count"], 1)
        self.assertEqual(
            result.metadata["research_evidence_status"],
            "extracted_unverified",
        )
        self.assertEqual(
            result.metadata["research_sources"][0]["title"],
            "Test Research Article",
        )


if __name__ == "__main__":
    unittest.main()
