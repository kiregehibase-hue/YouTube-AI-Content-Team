import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pipeline import Pipeline


class TestMusicPipeline(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.pipeline = Pipeline.__new__(Pipeline)
        self.pipeline.exports_dir = self.root

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_music_is_generated_and_mixed_into_available_videos(self):
        longform = self.root / "longform.mp4"
        short = self.root / "short.mp4"
        longform.touch()
        short.touch()

        self.pipeline.results = {
            "remotion_edit": {"longform_video": str(longform)},
            "remotion_shorts": {"shorts": [str(short)]},
        }

        music_result = {"wav": str(self.root / "music.wav")}

        with patch("pipeline.MusicEmployee") as music_class:
            with patch("pipeline.VideoEditor") as editor_class:
                music_class.return_value.generate_instrumental.return_value = music_result
                editor_class.return_value.get_video_info.return_value = {
                    "duration": 60
                }
                editor_class.return_value.mix_background_music.side_effect = (
                    lambda input_path, music_path, output_path: output_path
                )

                result = self.pipeline.step_music()

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["music"], music_result)
        self.assertEqual(set(result["mixed_outputs"]), {"longform", "short_1"})
        self.assertEqual(len(result["failures"]), 0)
        music_class.return_value.generate_instrumental.assert_called_once()
        self.assertEqual(
            editor_class.return_value.mix_background_music.call_count, 2
        )

    def test_music_is_skipped_when_no_remotion_videos_exist(self):
        self.pipeline.results = {
            "remotion_edit": {},
            "remotion_shorts": {"shorts": []},
        }

        with patch("pipeline.MusicEmployee") as music_class:
            result = self.pipeline.step_music()

        self.assertEqual(result["status"], "skipped")
        music_class.assert_not_called()

    def test_music_stage_reports_failure_when_mixing_returns_no_output(self):
        longform = self.root / "longform.mp4"
        longform.touch()

        self.pipeline.results = {
            "remotion_edit": {"longform_video": str(longform)},
            "remotion_shorts": {"shorts": []},
        }

        with patch("pipeline.MusicEmployee") as music_class:
            with patch("pipeline.VideoEditor") as editor_class:
                music_class.return_value.generate_instrumental.return_value = {
                    "wav": str(self.root / "music.wav")
                }
                editor_class.return_value.get_video_info.return_value = {
                    "duration": 60
                }
                editor_class.return_value.mix_background_music.return_value = None

                with self.assertRaisesRegex(
                    RuntimeError, "Background music mixing failed"
                ):
                    self.pipeline.step_music()


if __name__ == "__main__":
    unittest.main()