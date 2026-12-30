"""
FFmpeg Video Editor - Automated Viral Short Creation
Uses FFmpeg (subprocess) to automatically edit footage into viral Shorts.
"""

import os
import sys
import logging
import subprocess
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / 'exports'

# FFmpeg paths for Windows
FFMPEG_PATHS = [
    r"C:\Users\gaming pc\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffmpeg.exe",
    r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    "ffmpeg"
]
FFPROBE_PATHS = [
    r"C:\Users\gaming pc\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffprobe.exe",
    r"C:\Program Files\ffmpeg\bin\ffprobe.exe",
    "ffprobe"
]

def find_executable(paths: List[str]) -> str:
    for path in paths:
        if os.path.exists(path):
            return path
    # Return last option (default from PATH)
    return paths[-1]

FFMPEG = find_executable(FFMPEG_PATHS)
FFPROBE = find_executable(FFPROBE_PATHS)


class VideoEditor:
    """Automated video editing using FFmpeg for viral short creation."""

    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or EXPORTS_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """Get video metadata using ffprobe."""
        try:
            cmd = [
                FFPROBE,
                '-v', 'error',
                '-show_entries', 'format=duration:stream=width,height,r_frame_rate',
                '-of', 'default=noprint_wrappers=1',
                video_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)

            info = {}
            for line in result.stdout.strip().split('\n'):
                if '=' in line:
                    key, val = line.split('=', 1)
                    if key == 'duration':
                        info['duration'] = float(val)
                    elif key == 'width':
                        info['width'] = int(val)
                    elif key == 'height':
                        info['height'] = int(val)
                    elif key == 'r_frame_rate':
                        info['fps'] = self._parse_fps(val)

            return info
        except Exception as e:
            logger.error(f"Failed to probe video: {e}")
            return {}

    def _parse_fps(self, fps_str: str) -> float:
        try:
            num, denom = fps_str.split('/')
            return float(num) / float(denom)
        except:
            return 30.0

    def run_ffmpeg(self, args: List[str]) -> bool:
        """Run FFmpeg command."""
        try:
            cmd = [FFMPEG, '-y'] + args
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg error: {e.stderr.decode() if e.stderr else str(e)}")
            return False
        except Exception as e:
            logger.error(f"FFmpeg failed: {e}")
            return False

    def crop_to_vertical(self, input_path: str, output_path: str) -> bool:
        """Crop video to 9:16 vertical format."""
        try:
            info = self.get_video_info(input_path)
            if not info:
                return False

            width = info['width']
            height = info['height']

            # Calculate 9:16 crop from center
            target_aspect = 9 / 16
            current_aspect = width / height

            if current_aspect > target_aspect:
                # Video is wider - crop sides
                new_width = int(height * target_aspect)
                x_offset = (width - new_width) // 2
                crop_str = f'{new_width}:{height}:{x_offset}:0'
            else:
                # Video is taller - crop top/bottom
                new_height = int(width / target_aspect)
                y_offset = (height - new_height) // 2
                crop_str = f'{width}:{new_height}:0:{y_offset}'

            return self.run_ffmpeg([
                '-i', input_path,
                '-vf', f'crop={crop_str}',
                '-c:a', 'copy',
                output_path
            ])

        except Exception as e:
            logger.error(f"Crop failed: {e}")
            return False

    def trim_video(self, input_path: str, output_path: str, duration: float = 60) -> bool:
        """Trim video to specified duration."""
        try:
            return self.run_ffmpeg([
                '-i', input_path,
                '-t', str(duration),
                '-c:a', 'copy',
                output_path
            ])
        except Exception as e:
            logger.error(f"Trim failed: {e}")
            return False

    def add_text_overlay(self, input_path: str, output_path: str, text: str) -> bool:
        """Add text overlay to video."""
        try:
            # Escape text for FFmpeg
            text = text.replace("'", "\\'").replace(":", "\\:")

            return self.run_ffmpeg([
                '-i', input_path,
                '-vf', f"drawtext=text='{text}':fontsize=48:fontcolor=white:x=(w-text_w)/2:y=h-150:borderw=2:bordercolor=black",
                '-c:a', 'copy',
                output_path
            ])
        except Exception as e:
            logger.error(f"Text overlay failed: {e}")
            return False

    def create_viral_short(
        self,
        input_path: str,
        output_path: str = None,
        niche: str = 'gaming',
        hook_text: str = None
    ) -> Optional[str]:
        """Create a complete viral short from raw footage."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_path = output_path or str(self.output_dir / f'short_{timestamp}.mp4')

        # Temp files
        temp_cropped = str(self.output_dir / f'temp_cropped_{timestamp}.mp4')
        temp_trimmed = str(self.output_dir / f'temp_trimmed_{timestamp}.mp4')

        try:
            # Get video info
            info = self.get_video_info(input_path)
            if not info:
                logger.error("Could not read input video")
                return None

            logger.info(f"Input: {info['width']}x{info['height']}, {info['duration']:.1f}s")

            # Step 1: Crop to 9:16 vertical
            logger.info("Step 1: Cropping to 9:16...")
            if not self.crop_to_vertical(input_path, temp_cropped):
                return None

            # Step 2: Trim to 30-60 seconds
            target_duration = min(60, max(30, info.get('duration', 60)))
            logger.info(f"Step 2: Trimming to {target_duration}s...")
            if not self.trim_video(temp_cropped, temp_trimmed, target_duration):
                return None

            # Step 3: Add hook text
            if hook_text:
                logger.info("Step 3: Adding hook text...")
                if not self.add_text_overlay(temp_trimmed, output_path, hook_text):
                    # If text fails, just copy
                    import shutil
                    shutil.copy(temp_trimmed, output_path)
            else:
                import shutil
                shutil.copy(temp_trimmed, output_path)

            # Cleanup temp files
            for f in [temp_cropped, temp_trimmed]:
                if os.path.exists(f):
                    try:
                        os.remove(f)
                    except:
                        pass

            logger.info(f"Viral short created: {output_path}")
            return output_path

        except Exception as e:
            logger.error(f"Failed to create viral short: {e}")
            for f in [temp_cropped, temp_trimmed]:
                if os.path.exists(f):
                    try:
                        os.remove(f)
                    except:
                        pass
            return None


    def condense_video(
        self,
        input_path: str,
        segments: List[Dict[str, float]],
        output_path: str = None,
        audio_output: str = None,
    ) -> Dict[str, str]:
        """
        Condense a long video by extracting and concatenating the best segments.

        Args:
            input_path: Path to source video
            segments: List of dicts with 'start' and 'end' keys (in seconds)
            output_path: Path for condensed video output
            audio_output: Path for extracted audio WAV

        Returns:
            Dict with 'video' and 'audio' output paths
        """
        if output_path is None:
            output_path = str(EXPORTS_DIR / "condensed.mp4")
        if audio_output is None:
            audio_output = str(EXPORTS_DIR / "audio.wav")

        # Step 1: Create segment files and concat list
        concat_file = str(EXPORTS_DIR / "_concat_list.txt")
        segment_files = []

        for i, seg in enumerate(segments):
            seg_path = str(EXPORTS_DIR / f"_segment_{i:03d}.mp4")
            segment_files.append(seg_path)

            self.run_ffmpeg([
                '-ss', str(seg['start']),
                '-to', str(seg['end']),
                '-i', input_path,
                '-c', 'copy',
                '-avoid_negative_ts', 'make_zero',
                '-y',
                seg_path
            ])

        # Step 2: Write concat file
        with open(concat_file, 'w') as f:
            for seg_path in segment_files:
                f.write(f"file '{seg_path}'\n")

        # Step 3: Concatenate segments
        self.run_ffmpeg([
            '-f', 'concat',
            '-safe', '0',
            '-i', concat_file,
            '-c', 'copy',
            '-y',
            output_path
        ])

        # Step 4: Extract audio as WAV
        self.run_ffmpeg([
            '-i', output_path,
            '-vn',
            '-acodec', 'pcm_s16le',
            '-ar', '16000',
            '-ac', '1',
            '-y',
            audio_output
        ])

        # Step 5: Clean up temp files
        for seg_path in segment_files:
            if os.path.exists(seg_path):
                os.remove(seg_path)
        if os.path.exists(concat_file):
            os.remove(concat_file)

        return {
            'video': output_path,
            'audio': audio_output,
        }


    def mix_background_music(
        self,
        input_path: str,
        music_path: str,
        output_path: str,
        music_volume: float = 0.12,
        fade_out_seconds: float = 2.5,
    ) -> Optional[str]:
        """Mix background music while preserving the video's original audio."""
        video = Path(input_path).resolve()
        music = Path(music_path).resolve()
        output = Path(output_path).resolve()

        if not video.is_file() or not music.is_file():
            raise FileNotFoundError("Video or music file does not exist.")
        if output in (video, music):
            raise ValueError("Output must be a separate file.")
        if output.exists():
            raise FileExistsError(f"Refusing to overwrite: {output}")
        if not 0.0 <= music_volume <= 1.0:
            raise ValueError("music_volume must be between 0 and 1.")

        info = self.get_video_info(str(video))
        duration = float(info.get("duration") or 0)
        if duration <= 0:
            raise ValueError("Could not determine video duration.")

        probe = subprocess.run(
            [FFPROBE, "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=codec_type", "-of", "csv=p=0",
             str(video)],
            capture_output=True, text=True, check=False,
        )
        if probe.returncode != 0:
            raise RuntimeError("FFprobe could not inspect the video audio.")

        has_audio = bool(probe.stdout.strip())
        fade = min(max(0.0, fade_out_seconds), duration)
        fade_start = max(0.0, duration - fade)
        music_filter = (
            f"volume={music_volume},"
            f"atrim=duration={duration:.3f},"
            f"afade=t=out:st={fade_start:.3f}:d={fade:.3f}"
        )

        if has_audio:
            filter_graph = (
                f"[1:a]{music_filter}[music];"
                "[0:a][music]amix=inputs=2:duration=first:"
                "dropout_transition=2:normalize=0[aout]"
            )
        else:
            filter_graph = f"[1:a]{music_filter}[aout]"

        output.parent.mkdir(parents=True, exist_ok=True)
        args = [
            "-i", str(video),
            "-stream_loop", "-1", "-i", str(music),
            "-filter_complex", filter_graph,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{duration:.3f}",
            "-movflags", "+faststart",
            str(output),
        ]

        if self.run_ffmpeg(args) and output.is_file():
            return str(output)
        return None

def create_short_from_footage(
    footage_path: str,
    niche: str = 'gaming',
    hook: str = None
) -> Optional[str]:
    """Factory function to create viral short from footage."""
    hooks = {
        'gaming': 'WAIT FOR THIS...',
        'tech': 'POV: First look...',
        'finance': 'Money hack revealed...',
        'lifestyle': 'Day in my life...'
    }

    if not hook:
        hook = hooks.get(niche, 'WAIT FOR THIS...')

    editor = VideoEditor()
    return editor.create_viral_short(
        input_path=footage_path,
        niche=niche,
        hook_text=hook
    )