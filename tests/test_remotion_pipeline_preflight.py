
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pipeline import Pipeline


class TestRemotionPipelinePreflight(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.pipeline = Pipeline.__new__(Pipeline)
        self.pipeline.exports_dir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_longform_stops_when_project_is_missing(self):
        self.pipeline.results = {
            "analyze": {"video_path": "input.mp4"},
            "condense": {"segments": []},
        }

        with patch("remotion_bridge.RemotionBridge") as bridge_class:
            with patch("pipeline.VideoEditor") as editor_class:
                bridge_class.return_value.validate_project.return_value = (
                    False, "project directory is missing"
                )

                result = self.pipeline.step_remotion_edit()

                self.assertEqual(result["status"], "unavailable")
                editor_class.assert_not_called()

    def test_shorts_stops_when_project_is_missing(self):
        self.pipeline.results = {
            "analyze": {
                "video_path": "input.mp4",
                "highlights": [
                    {
                        "score": 90,
                        "peak_time": 20,
                        "start_time": 10,
                        "end_time": 25,
                    }
                ],
            }
        }

        with patch("remotion_bridge.RemotionBridge") as bridge_class:
            bridge = bridge_class.return_value
            bridge.validate_project.return_value = (
                False, "project directory is missing"
            )

            result = self.pipeline.step_remotion_shorts()

            self.assertEqual(result["status"], "unavailable")
            bridge.render_all_shorts.assert_not_called()

    def test_longform_does_not_install_missing_dependencies(self):
        self.pipeline.results = {
            "analyze": {"video_path": "input.mp4"},
            "condense": {"segments": []},
        }

        with patch("remotion_bridge.RemotionBridge") as bridge_class:
            with patch("pipeline.VideoEditor") as editor_class:
                bridge = bridge_class.return_value
                bridge.validate_project.return_value = (True, "Project valid")
                bridge.check_npm_installed.return_value = False

                result = self.pipeline.step_remotion_edit()

                self.assertEqual(result["status"], "dependencies_missing")
                bridge.install_dependencies.assert_not_called()
                editor_class.assert_not_called()

    def test_shorts_does_not_install_missing_dependencies(self):
        self.pipeline.results = {
            "analyze": {
                "video_path": "input.mp4",
                "highlights": [
                    {
                        "score": 90,
                        "peak_time": 20,
                        "start_time": 10,
                        "end_time": 25,
                    }
                ],
            }
        }

        with patch("remotion_bridge.RemotionBridge") as bridge_class:
            bridge = bridge_class.return_value
            bridge.validate_project.return_value = (True, "Project valid")
            bridge.check_npm_installed.return_value = False

            result = self.pipeline.step_remotion_shorts()

            self.assertEqual(result["status"], "dependencies_missing")
            bridge.install_dependencies.assert_not_called()
            bridge.render_all_shorts.assert_not_called()

    def test_short_render_failures_are_returned(self):
        failures = [{"index": 2, "error": "Simulated render failure"}]

        self.pipeline.results = {
            "analyze": {
                "video_path": "input.mp4",
                "highlights": [
                    {
                        "score": 90,
                        "peak_time": 20,
                        "start_time": 10,
                        "end_time": 25,
                    }
                ],
            }
        }

        with patch("remotion_bridge.RemotionBridge") as bridge_class:
            bridge = bridge_class.return_value
            bridge.validate_project.return_value = (True, "Project valid")
            bridge.check_npm_installed.return_value = True
            bridge.render_all_shorts.return_value = ["short1.mp4"]
            bridge.short_failures = failures

            result = self.pipeline.step_remotion_shorts()

            self.assertEqual(result["short_failures"], failures)


if __name__ == "__main__":
    unittest.main()
