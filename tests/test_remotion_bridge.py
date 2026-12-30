
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from remotion_bridge import RemotionBridge


class TestRemotionBridge(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.project = self.root / "remotion-project"
        self.exports = self.root / "exports"

    def tearDown(self):
        self.temp.cleanup()

    def make_project(self):
        self.project.mkdir(parents=True)
        (self.project / "src").mkdir()
        (self.project / "package.json").write_text(
            json.dumps({"name": "test-remotion", "scripts": {}}),
            encoding="utf-8",
        )
        (self.project / "src" / "Root.tsx").write_text(
            "export const Root = () => null;",
            encoding="utf-8",
        )
        return RemotionBridge(
            remotion_dir=self.project,
            exports_dir=self.exports,
        )

    def test_missing_project_is_rejected(self):
        bridge = RemotionBridge(
            remotion_dir=self.project,
            exports_dir=self.exports,
        )
        valid, message = bridge.validate_project()

        self.assertFalse(valid)
        self.assertIn("missing", message.lower())
        self.assertFalse(self.project.exists())

    def test_missing_package_json_is_rejected(self):
        self.project.mkdir(parents=True)
        (self.project / "src").mkdir()
        (self.project / "src" / "Root.tsx").write_text(
            "export const Root = () => null;",
            encoding="utf-8",
        )

        bridge = RemotionBridge(
            remotion_dir=self.project,
            exports_dir=self.exports,
        )
        valid, message = bridge.validate_project()

        self.assertFalse(valid)
        self.assertIn("package.json", message)

    def test_missing_entry_point_is_rejected(self):
        self.project.mkdir(parents=True)
        (self.project / "package.json").write_text(
            '{"name": "test-remotion"}',
            encoding="utf-8",
        )

        bridge = RemotionBridge(
            remotion_dir=self.project,
            exports_dir=self.exports,
        )
        valid, message = bridge.validate_project()

        self.assertFalse(valid)
        self.assertIn("Root.tsx", message)

    def test_valid_project_passes_validation(self):
        bridge = self.make_project()

        valid, message = bridge.validate_project()

        self.assertTrue(valid, message)

    def test_install_refuses_missing_project_without_running_npm(self):
        bridge = RemotionBridge(
            remotion_dir=self.project,
            exports_dir=self.exports,
        )

        with patch("remotion_bridge.subprocess.run") as run:
            result = bridge.install_dependencies()

        self.assertFalse(result)
        run.assert_not_called()
        self.assertFalse(self.project.exists())

    def test_dependencies_require_node_modules(self):
        bridge = self.make_project()

        self.assertFalse(bridge.check_npm_installed())

        (self.project / "node_modules").mkdir()

        self.assertTrue(bridge.check_npm_installed())

    def test_invalid_package_json_is_rejected(self):
        self.project.mkdir(parents=True)
        (self.project / "src").mkdir()
        (self.project / "src" / "Root.tsx").write_text(
            "export const Root = () => null;",
            encoding="utf-8",
        )
        (self.project / "package.json").write_text(
            "{invalid json",
            encoding="utf-8",
        )

        bridge = RemotionBridge(
            remotion_dir=self.project,
            exports_dir=self.exports,
        )
        valid, message = bridge.validate_project()

        self.assertFalse(valid)
        self.assertTrue(message)

    def test_get_video_fps_detects_average_frame_rate(self):
        bridge = self.make_project()

        mock_result = type(
            "Result",
            (),
            {
                "returncode": 0,
                "stdout": '{"streams": [{"avg_frame_rate": "60/1", "r_frame_rate": "60/1"}]}',
                "stderr": "",
            },
        )()

        with patch("remotion_bridge.subprocess.run", return_value=mock_result):
            fps = bridge._get_video_fps("test.mp4")

        self.assertEqual(fps, 60.0)

    def test_get_video_fps_rejects_missing_video_stream(self):
        bridge = self.make_project()

        mock_result = type(
            "Result",
            (),
            {
                "returncode": 0,
                "stdout": '{"streams": []}',
                "stderr": "",
            },
        )()

        with patch("remotion_bridge.subprocess.run", return_value=mock_result):
            with self.assertRaisesRegex(ValueError, "No video stream"):
                bridge._get_video_fps("test.mp4")

    def test_prepare_props_preserves_supplied_source_fps(self):
        bridge = self.make_project()

        with patch.object(
            bridge,
            "_prepare_video_file",
            return_value="test.mp4",
        ), patch.object(
            bridge,
            "_get_video_fps",
        ) as detect_fps:
            prepared = bridge._prepare_props(
                {
                    "videoSrc": "test.mp4",
                    "sourceFps": 30.0,
                }
            )

        self.assertEqual(prepared["sourceFps"], 30.0)
        detect_fps.assert_not_called()
if __name__ == "__main__":
    unittest.main()

