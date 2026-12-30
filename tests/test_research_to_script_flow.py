import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pipeline


class TestResearchToScriptFlow(unittest.TestCase):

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

        self.pipeline.exports_dir = self.root / "exports"
        self.pipeline.scripts_dir = self.root / "scripts"
        self.pipeline.memory_dir = self.root / "memory"
        self.pipeline.thumbnails_dir = self.root / "thumbnails"
        self.pipeline.seo_dir = self.root / "seo"

        for folder in [
            self.pipeline.exports_dir,
            self.pipeline.scripts_dir,
            self.pipeline.memory_dir,
            self.pipeline.thumbnails_dir,
            self.pipeline.seo_dir,
        ]:
            folder.mkdir(parents=True, exist_ok=True)

        self.pipeline.state_file = self.root / "state.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_research_to_script_handoff(self):
        source = {
            "source_title": "AI Research Article",
            "page_title": "AI Research Article",
            "source_url": "https://example.com/ai-research",
            "published_date": "2026-12-01",
            "fetch_status": "content_extracted",
            "evidence_status": "unverified",
            "extracted_text": "Extracted research text for AI in everyday life.",
        }

        research = {
            "recommended_topics": [
                {"topic": "AI in Everyday Life"}
            ],
            "top_hooks": [],
        }

        generated_script = {
            "script_text": "A mocked script based on extracted research.",
            "hook": "Test hook",
            "word_count": 100,
            "editing_cues": [],
            "metadata": {"research_provided": True},
        }

        with patch.object(
            pipeline, "run_trend_research", return_value=research
        ), patch.object(
            pipeline, "search_topic_sources", return_value=[source]
        ), patch.object(
            pipeline, "extract_topic_source", return_value=source
        ), patch.object(
            pipeline, "write_script", return_value=generated_script
        ) as mock_writer:

            research_result = self.pipeline.step_research()

            self.pipeline.results["research"] = research_result

            script_result = self.pipeline.step_script()

        mock_writer.assert_called_once()

        writer_args = mock_writer.call_args.kwargs

        self.assertEqual(
            writer_args["topic"],
            "AI in Everyday Life",
        )

        self.assertEqual(
            writer_args["niche"],
            "tech",
        )

        self.assertEqual(
            len(writer_args["research_context"]),
            1,
        )

        self.assertEqual(
            writer_args["research_context"][0]["extracted_text"],
            source["extracted_text"],
        )

        self.assertEqual(
            script_result["script_text"],
            generated_script["script_text"],
        )

        self.assertEqual(
            len(research_result["topic_research"]),
            1,
        )

        saved_scripts = list(self.pipeline.scripts_dir.glob("script_*.json"))
        saved_research = list(self.pipeline.exports_dir.glob("research_*.json"))

        self.assertEqual(len(saved_scripts), 1)
        self.assertEqual(len(saved_research), 1)

        self.assertTrue(
            self.pipeline.scripts_dir.joinpath(saved_scripts[0].name).exists()
        )


if __name__ == "__main__":
    unittest.main()
