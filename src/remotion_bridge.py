
"""
Safe bridge between the Python pipeline and Remotion CLI.
Validates the Remotion project and verifies rendered MP4 files.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REMOTION_DIR = PROJECT_ROOT / "remotion-claude-video"
EXPORTS_DIR = PROJECT_ROOT / "exports"
ENTRY_POINT = "src/Root.tsx"


def _find_executable(names: List[str]) -> str:
    """Find an executable, including Windows command wrappers."""
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return names[-1]


NPX = _find_executable(["npx.cmd", "npx"])
NPM = _find_executable(["npm.cmd", "npm"])
FFPROBE = _find_executable(["ffprobe.exe", "ffprobe"])


class RemotionBridge:
    """Validates and invokes Remotion compositions."""

    def __init__(
        self,
        remotion_dir: Path = None,
        exports_dir: Path = None,
    ):
        self.remotion_dir = Path(remotion_dir or REMOTION_DIR)
        self.exports_dir = Path(exports_dir or EXPORTS_DIR)
        self.public_dir = self.remotion_dir / "public"
        self.short_failures: List[Dict[str, Any]] = []

        # Do not create project folders here. A missing project must
        # remain visibly missing rather than looking partially installed.
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    def validate_project(self) -> tuple[bool, str]:
        """Check that the expected Remotion project files exist."""
        if not self.remotion_dir.is_dir():
            return False, f"Remotion project directory is missing: {self.remotion_dir}"

        package_file = self.remotion_dir / "package.json"
        if not package_file.is_file():
            return False, f"Remotion package.json is missing: {package_file}"

        entry_file = self.remotion_dir / ENTRY_POINT
        if not entry_file.is_file():
            return False, f"Remotion entry point is missing: {entry_file}"

        try:
            with package_file.open("r", encoding="utf-8") as file:
                package = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            return False, f"Remotion package.json is invalid: {exc}"

        if not isinstance(package, dict):
            return False, "Remotion package.json must contain a JSON object."

        return True, "Remotion project structure is valid."

    def _require_project(self) -> None:
        valid, message = self.validate_project()
        if not valid:
            raise RuntimeError(message)

    def _get_video_fps(self, video_path: str) -> float:
        """Detect the source video's frame rate using FFprobe."""
        if not FFPROBE:
            raise RuntimeError("FFprobe is not available.")

        result = subprocess.run(
            [
                FFPROBE,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=avg_frame_rate,r_frame_rate",
                "-of", "json",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            raise RuntimeError(
                f"Could not detect video FPS: {result.stderr[:500]}"
            )

        data = json.loads(result.stdout or "{}")
        streams = data.get("streams", [])

        if not streams:
            raise ValueError("No video stream found.")

        for key in ("avg_frame_rate", "r_frame_rate"):
            value = streams[0].get(key, "")

            if value and value != "0/0":
                numerator, denominator = value.split("/")
                fps = float(numerator) / float(denominator)

                if fps > 0:
                    return fps

        raise ValueError("Could not determine a valid video frame rate.")
    def _prepare_video_file(self, video_path: str) -> str:
        """Copy a source media file into public/ and return its filename."""
        if not video_path:
            raise ValueError("A video or audio source path is required.")

        src = Path(video_path)
        if not src.is_absolute():
            src = PROJECT_ROOT / src

        if not src.is_file():
            raise FileNotFoundError(f"Media source does not exist: {src}")

        self._require_project()
        self.public_dir.mkdir(parents=True, exist_ok=True)

        dest = self.public_dir / src.name

        # Avoid copying a file onto itself.
        if src.resolve() != dest.resolve():
            if (
                not dest.exists()
                or dest.stat().st_mtime < src.stat().st_mtime
                or dest.stat().st_size != src.stat().st_size
            ):
                shutil.copy2(str(src), str(dest))

        return src.name

    def _prepare_props(self, props: Dict[str, Any]) -> Dict[str, Any]:
        """Convert media paths to Remotion public/ filenames."""
        if not isinstance(props, dict):
            raise TypeError("Render props must be a dictionary.")

        prepared = dict(props)

        if prepared.get("videoSrc"):
            source_video_path = Path(prepared["videoSrc"])

            if not source_video_path.is_absolute():
                source_video_path = PROJECT_ROOT / source_video_path

            if "sourceFps" not in prepared:
                prepared["sourceFps"] = self._get_video_fps(
                    str(source_video_path)
                )

            prepared["videoSrc"] = self._prepare_video_file(
                str(source_video_path)
            )
        if prepared.get("audioSrc"):
            prepared["audioSrc"] = self._prepare_video_file(
                prepared["audioSrc"]
            )

        if prepared.get("segments"):
            prepared["segments"] = [
                dict(segment) for segment in prepared["segments"]
            ]
            for segment in prepared["segments"]:
                if segment.get("src"):
                    segment["src"] = self._prepare_video_file(
                        segment["src"]
                    )

        return prepared

    def check_npm_installed(self) -> bool:
        """Check whether dependencies are installed in a valid project."""
        valid, _ = self.validate_project()
        return valid and (self.remotion_dir / "node_modules").is_dir()

    def install_dependencies(self) -> bool:
        """Install dependencies only when a valid Remotion project exists."""
        valid, message = self.validate_project()
        if not valid:
            print(f"Cannot install Remotion dependencies: {message}")
            return False

        try:
            result = subprocess.run(
                [NPM, "install"],
                cwd=str(self.remotion_dir),
                capture_output=True,
                text=True,
                timeout=600,
            )

            if result.returncode != 0:
                error = result.stderr or result.stdout or "Unknown npm error"
                print(f"Remotion dependency installation failed: {error[:1000]}")
                return False

            return (self.remotion_dir / "node_modules").is_dir()

        except subprocess.TimeoutExpired:
            print("Remotion dependency installation timed out.")
            return False
        except Exception as exc:
            print(f"Remotion dependency installation error: {exc}")
            return False

    def _validate_output(self, output_path: str) -> bool:
        """Verify that the output exists and contains a readable video stream."""
        output = Path(output_path)

        if not output.is_absolute():
            output = PROJECT_ROOT / output

        if not output.is_file() or output.stat().st_size <= 0:
            print(f"Render output is missing or empty: {output}")
            return False

        try:
            result = subprocess.run(
                [
                    FFPROBE,
                    "-v", "error",
                    "-select_streams", "v:0",
                    "-show_entries", "stream=codec_type",
                    "-of", "json",
                    str(output),
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                print(f"FFprobe could not validate output: {result.stderr[:500]}")
                return False

            data = json.loads(result.stdout or "{}")
            streams = data.get("streams", [])

            if not any(s.get("codec_type") == "video" for s in streams):
                print(f"Output has no valid video stream: {output}")
                return False

            return True

        except Exception as exc:
            print(f"Output validation failed: {exc}")
            return False

    def _run_render(
        self,
        cmd: List[str],
        output_path: str,
    ) -> Optional[str]:
        """Execute a render and verify its output."""
        valid, message = self.validate_project()
        if not valid:
            print(f"Render unavailable: {message}")
            return None

        if not self.check_npm_installed():
            print("Remotion dependencies are not installed.")
            return None

        try:
            result = subprocess.run(
                cmd,
                cwd=str(self.remotion_dir),
                capture_output=True,
                text=True,
                timeout=3600,
            )

            if result.returncode != 0:
                error = result.stderr or result.stdout or "Unknown render error"
                print(f"Render failed: {error[:1000]}")
                return None

            if not self._validate_output(output_path):
                print("Remotion exited successfully, but output validation failed.")
                return None

            print(f"Render complete and verified: {output_path}")
            return output_path

        except subprocess.TimeoutExpired:
            print(f"Render timed out: {output_path}")
            return None
        except Exception as exc:
            print(f"Render error: {exc}")
            return None

    def _render(
        self,
        composition_id: str,
        props: Dict[str, Any],
        output_name: str,
        props_filename: str,
        extra_args: Optional[List[str]] = None,
    ) -> Optional[str]:
        """Shared render implementation with guaranteed props cleanup."""
        self._require_project()

        if not self.check_npm_installed():
            raise RuntimeError(
                "Remotion dependencies are missing. "
                "Run install_dependencies() after validating the project."
            )

        if not output_name or Path(output_name).name != output_name:
            raise ValueError("Output name must be a filename, not a path.")

        prepared = self._prepare_props(props)
        props_file = self.remotion_dir / props_filename
        output_path = self.exports_dir / output_name
        relative_output = f"../exports/{output_name}"

        try:
            with props_file.open("w", encoding="utf-8") as file:
                json.dump(prepared, file, ensure_ascii=False)

            cmd = [
                NPX,
                "remotion", "render",
                ENTRY_POINT,
                composition_id,
                relative_output,
                "--codec=h264",
                f"--props={props_file}",
            ]

            if composition_id == "ReanimalLongForm":
                cmd.append("--concurrency=2")

            if extra_args:
                cmd.extend(extra_args)

            return self._run_render(cmd, str(output_path))

        finally:
            try:
                props_file.unlink(missing_ok=True)
            except OSError as exc:
                print(f"Could not remove temporary props file: {exc}")

    def render_longform(
        self,
        props: Dict[str, Any],
        output_name: str = "reanimal_part2_longform.mp4",
    ) -> Optional[str]:
        """Render the long-form composition."""
        return self._render(
            "ReanimalLongForm",
            props,
            output_name,
            "_render_props_longform.json",
        )

    def render_ai_documentary_short(
        self,
        props: Dict[str, Any],
        output_name: str = "ai_documentary_short_test.mp4",
    ) -> Optional[str]:
        """Render one AI documentary vertical Short."""
        required = ("videoSrc", "sourceFps", "startMs", "endMs")
        missing = [key for key in required if key not in props]
        if missing:
            raise ValueError(f"Missing AI documentary props: {missing}")

        return self._render(
            "AIDocumentaryShort",
            props,
            output_name,
            "_render_props_ai_documentary_short.json",
        )
    def render_short(
        self,
        short_index: int,
        props: Dict[str, Any],
        output_name: str = None,
    ) -> Optional[str]:
        """Render one Shorts composition."""
        if not isinstance(short_index, int) or short_index < 1:
            raise ValueError("short_index must be a positive integer.")

        output_name = output_name or f"reanimal_part2_short_{short_index}.mp4"

        return self._render(
            f"ReanimalShort-{short_index}",
            props,
            output_name,
            f"_render_props_short_{short_index}.json",
        )

    def render_all_shorts(
        self,
        shorts_props: List[Dict[str, Any]],
    ) -> List[str]:
        """Render Shorts and retain details of individual failures."""
        output_paths = []
        self.short_failures = []

        for index, props in enumerate(shorts_props, 1):
            try:
                path = self.render_short(index, props)
                if path:
                    output_paths.append(path)
                else:
                    self.short_failures.append({
                        "short_index": index,
                        "error": "Render failed; see preceding diagnostic."
                    })
            except Exception as exc:
                self.short_failures.append({
                    "short_index": index,
                    "error": str(exc),
                })
                print(f"Short {index} failed: {exc}")

        return output_paths

