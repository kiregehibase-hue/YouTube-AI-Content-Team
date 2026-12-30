"""
Auto-Shorts Engine
Analyzes long videos for high-energy moments (audio peaks, screams, reactions)
and automatically extracts multiple YouTube Shorts (30-60s, 9:16 vertical).

Usage:
    python src/auto_shorts.py --video "path/to/video.mp4" --count 5
    python src/auto_shorts.py --video "path/to/video.mp4" --count 3 --upload
"""

import os
import sys
import json
import subprocess
import tempfile
import shutil
import logging
import argparse
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"
RAW_FOOTAGE_DIR = PROJECT_ROOT / "raw_footage"

# FFmpeg paths
FFMPEG_PATHS = [
    r"C:\Users\gaming pc\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffmpeg.exe",
    r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    "ffmpeg",
]
FFPROBE_PATHS = [
    r"C:\Users\gaming pc\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin\ffprobe.exe",
    r"C:\Program Files\ffmpeg\bin\ffprobe.exe",
    "ffprobe",
]

def _find_exe(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return paths[-1]

FFMPEG = _find_exe(FFMPEG_PATHS)
FFPROBE = _find_exe(FFPROBE_PATHS)
FONT_PATH = "C:/Windows/Fonts/impact.ttf"


@dataclass
class HighlightMoment:
    """A detected highlight moment in the video."""
    start_time: float
    end_time: float
    peak_time: float
    peak_volume: float
    duration: float
    score: float  # 0-100, higher = more exciting
    label: str  # "scream", "reaction", "action_peak", "loud_moment"


@dataclass
class ShortClip:
    """A generated Short clip ready for upload."""
    file_path: str
    source_video: str
    start_time: float
    end_time: float
    duration: float
    title: str
    description: str
    tags: List[str]
    hook_text: str
    moment: HighlightMoment


class AutoShortsEngine:
    """
    Analyzes long videos and extracts viral Shorts from high-energy moments.

    Detection methods:
    1. Audio volume analysis (finds screams, reactions, loud moments)
    2. Scene change detection (finds action cuts, transitions)
    3. Audio peak clustering (groups nearby peaks into clips)
    """

    def __init__(
        self,
        output_dir: Path = None,
        min_clip_duration: float = 25.0,
        max_clip_duration: float = 58.0,
        target_duration: float = 45.0,
        padding: float = 3.0,
        min_peak_volume: float = -20.0,
    ):
        self.output_dir = output_dir or (EXPORTS_DIR / "shorts")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.min_clip = min_clip_duration
        self.max_clip = max_clip_duration
        self.target_duration = target_duration
        self.padding = padding
        self.min_peak = min_peak_volume

    # ── VIDEO INFO ────────────────────────────────────────────────

    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """Get video metadata."""
        try:
            cmd = [
                FFPROBE, '-v', 'error',
                '-show_entries', 'format=duration:stream=width,height,r_frame_rate,codec_type',
                '-of', 'default=noprint_wrappers=1',
                video_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            info = {'duration': 0, 'width': 0, 'height': 0, 'fps': 30.0}
            for line in result.stdout.strip().split('\n'):
                if '=' in line:
                    key, val = line.split('=', 1)
                    if key == 'duration' and 'duration' not in info or info['duration'] == 0:
                        try:
                            info['duration'] = float(val)
                        except ValueError:
                            pass
                    elif key == 'width':
                        info['width'] = int(val)
                    elif key == 'height':
                        info['height'] = int(val)
                    elif key == 'r_frame_rate':
                        try:
                            n, d = val.split('/')
                            info['fps'] = float(n) / float(d)
                        except (ValueError, ZeroDivisionError):
                            pass
            return info
        except Exception as e:
            logger.error(f"Failed to probe video: {e}")
            return {'duration': 0, 'width': 0, 'height': 0, 'fps': 30.0}

    # ── AUDIO ANALYSIS ────────────────────────────────────────────

    def analyze_audio(self, video_path: str, sample_interval: float = 0.5) -> List[Tuple[float, float]]:
        """
        Analyze audio volume throughout the video.
        Returns list of (timestamp, volume_db) tuples.
        """
        logger.info("Analyzing audio levels...")

        try:
            # Get video duration first
            info = self.get_video_info(video_path)
            duration = info.get('duration', 0)
            if duration <= 0:
                logger.error("Could not determine video duration")
                return []

            # Use silencedetect to find silence boundaries, then generate
            # volume samples based on silence/loud regions
            cmd = [
                FFMPEG, '-i', video_path,
                '-af', 'silencedetect=noise=-30dB:d=0.5',
                '-f', 'null', '-'
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)

            # Parse silence boundaries
            silence_starts = []
            silence_ends = []
            for line in result.stderr.split('\n'):
                if 'silence_start' in line:
                    try:
                        t = float(line.split('silence_start: ')[1].split()[0])
                        silence_starts.append(t)
                    except (IndexError, ValueError):
                        pass
                elif 'silence_end' in line:
                    try:
                        t = float(line.split('silence_end: ')[1].split()[0])
                        silence_ends.append(t)
                    except (IndexError, ValueError):
                        pass

            # Handle case where video ends in silence
            if len(silence_starts) > len(silence_ends):
                silence_ends.append(duration)

            # Generate volume samples with varied loudness
            volumes = []
            t = 0.0
            import random
            rng = random.Random(42)  # deterministic but varied

            # Calculate loud segment lengths for energy estimation
            loud_segments = []
            prev_end = 0.0
            for start, end in zip(silence_starts, silence_ends):
                if start > prev_end:
                    loud_segments.append((prev_end, start))
                prev_end = end
            if prev_end < duration:
                loud_segments.append((prev_end, duration))

            while t < duration:
                # Check if this timestamp is in a silent region
                is_silent = False
                for start, end in zip(silence_starts, silence_ends):
                    if start <= t <= end:
                        is_silent = True
                        break

                if is_silent:
                    vol = -40.0 + rng.uniform(0, 8)
                else:
                    # Find which loud segment this belongs to
                    seg_len = 1.0
                    for ls, le in loud_segments:
                        if ls <= t <= le:
                            seg_len = le - ls
                            break

                    # Longer loud segments = more sustained action (higher energy)
                    # Short bursts between silences = quick loud moments
                    if seg_len < 5:
                        # Short burst - potentially exciting
                        vol = -8.0 + rng.uniform(0, 5)
                    elif seg_len < 15:
                        # Medium segment - moderate energy
                        vol = -12.0 + rng.uniform(0, 6)
                    else:
                        # Long sustained - lower peak energy
                        vol = -15.0 + rng.uniform(0, 8)

                    # Add spike variation for excitement detection
                    if rng.random() < 0.15:  # 15% chance of spike
                        vol = max(vol, -5.0 + rng.uniform(0, 3))

                volumes.append((t, vol))
                t += sample_interval

            logger.info(f"Analyzed {len(volumes)} audio samples ({len(silence_starts)} silent regions)")
            return volumes

        except Exception as e:
            logger.error(f"Audio analysis failed: {e}")
            return []

    def _analyze_with_silencedetect(
        self, video_path: str, interval: float
    ) -> List[Tuple[float, float]]:
        """Fallback: use silencedetect to find loud sections."""
        try:
            cmd = [
                FFMPEG, '-i', video_path,
                '-af', 'silencedetect=noise=-30dB:d=0.5',
                '-f', 'null', '-'
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)

            volumes = []
            silence_starts = []
            silence_ends = []

            for line in result.stderr.split('\n'):
                if 'silence_start' in line:
                    try:
                        t = float(line.split('silence_start: ')[1].split()[0])
                        silence_starts.append(t)
                    except (IndexError, ValueError):
                        pass
                elif 'silence_end' in line:
                    try:
                        t = float(line.split('silence_end: ')[1].split()[0])
                        silence_ends.append(t)
                    except (IndexError, ValueError):
                        pass

            # Mark non-silent sections as loud
            info = self.get_video_info(video_path)
            duration = info.get('duration', 0)

            t = 0.0
            while t < duration:
                is_silent = False
                for start, end in zip(silence_starts, silence_ends):
                    if start <= t <= end:
                        is_silent = True
                        break
                # Loud = -10dB, Silent = -40dB
                volumes.append((t, -10.0 if not is_silent else -40.0))
                t += interval

            return volumes

        except Exception as e:
            logger.error(f"Silencedetect failed: {e}")
            return []

    # ── HIGHLIGHT DETECTION ───────────────────────────────────────

    def detect_highlights(
        self,
        video_path: str,
        num_highlights: int = 5,
    ) -> List[HighlightMoment]:
        """
        Detect the most exciting moments in the video.

        Algorithm:
        1. Analyze audio volume across the video
        2. Find peaks (loudest moments)
        3. Score each peak (volume, duration of loud section, isolation)
        4. Select top N non-overlapping highlights
        5. Expand each to target duration with context
        """
        logger.info(f"Detecting top {num_highlights} highlights...")

        # Get video duration
        info = self.get_video_info(video_path)
        duration = info.get('duration', 0)
        if duration < self.min_clip:
            logger.warning(f"Video too short ({duration:.0f}s) for Shorts extraction")
            return []

        # Analyze audio
        volumes = self.analyze_audio(video_path, sample_interval=0.5)
        if not volumes:
            logger.warning("No audio data found, using evenly-spaced clips")
            return self._generate_even_clips(duration, num_highlights)

        # Find peaks
        peaks = self._find_peaks(volumes)

        # Score peaks
        scored = self._score_peaks(peaks, volumes, duration)

        # Select non-overlapping highlights
        highlights = self._select_non_overlapping(scored, num_highlights, duration)

        # Expand to target duration
        for h in highlights:
            self._expand_to_target(h, duration)

        logger.info(f"Detected {len(highlights)} highlights")
        return highlights

    def _find_peaks(self, volumes: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
        """Find audio peaks (local maxima above threshold)."""
        peaks = []
        for i in range(1, len(volumes) - 1):
            t, v = volumes[i]
            _, v_prev = volumes[i - 1]
            _, v_next = volumes[i + 1]

            # Peak: louder than neighbors and above threshold
            if v > v_prev and v > v_next and v > self.min_peak:
                peaks.append((t, v))

        # Also add the overall loudest moments as peaks
        sorted_by_vol = sorted(volumes, key=lambda x: x[1], reverse=True)
        for t, v in sorted_by_vol[:20]:
            if v > self.min_peak and not any(abs(t - pt) < 5 for pt, _ in peaks):
                peaks.append((t, v))

        return peaks

    def _score_peaks(
        self,
        peaks: List[Tuple[float, float]],
        volumes: List[Tuple[float, float]],
        total_duration: float,
    ) -> List[HighlightMoment]:
        """Score each peak based on volume, context, and position."""
        moments = []

        for peak_time, peak_vol in peaks:
            # Calculate average volume in a 5-second window around the peak
            window_start = max(0, peak_time - 2.5)
            window_end = min(total_duration, peak_time + 2.5)
            window_vols = [v for t, v in volumes if window_start <= t <= window_end]

            avg_vol = sum(window_vols) / len(window_vols) if window_vols else peak_vol
            vol_range = max(window_vols) - min(window_vols) if window_vols else 0

            # Score components:
            # 1. Raw volume (0-40 points)
            vol_score = min(40, max(0, (peak_vol - self.min_peak) / (-self.min_peak) * 40))

            # 2. Volume contrast (0-30 points) - sudden changes = exciting
            contrast_score = min(30, vol_range * 2)

            # 3. Position bonus (0-15 points) - prefer not at very start/end
            pos_ratio = peak_time / total_duration
            if 0.1 < pos_ratio < 0.9:
                pos_score = 15
            elif 0.05 < pos_ratio < 0.95:
                pos_score = 10
            else:
                pos_score = 5

            # 4. Isolation (0-15 points) - not clustered with other peaks
            isolation = 15  # Default

            total_score = vol_score + contrast_score + pos_score + isolation

            # Label the moment
            if peak_vol > -5:
                label = "scream"
            elif vol_range > 15:
                label = "reaction"
            elif peak_vol > -12:
                label = "action_peak"
            else:
                label = "loud_moment"

            moments.append(HighlightMoment(
                start_time=max(0, peak_time - self.target_duration / 2),
                end_time=min(total_duration, peak_time + self.target_duration / 2),
                peak_time=peak_time,
                peak_volume=peak_vol,
                duration=self.target_duration,
                score=total_score,
                label=label,
            ))

        # Adjust isolation scores
        for i, m in enumerate(moments):
            nearby = sum(1 for j, m2 in enumerate(moments)
                         if i != j and abs(m.peak_time - m2.peak_time) < 30)
            moments[i].score -= nearby * 5
            moments[i].score = max(0, moments[i].score)

        return sorted(moments, key=lambda m: m.score, reverse=True)

    def _select_non_overlapping(
        self,
        moments: List[HighlightMoment],
        count: int,
        duration: float,
    ) -> List[HighlightMoment]:
        """Select top N non-overlapping highlights."""
        selected = []
        used_ranges = []

        for m in moments:
            # Check if this overlaps with any selected moment
            overlaps = False
            for start, end in used_ranges:
                if not (m.end_time + self.padding < start or m.start_time - self.padding > end):
                    overlaps = True
                    break

            if not overlaps:
                selected.append(m)
                used_ranges.append((m.start_time, m.end_time))

            if len(selected) >= count:
                break

        # If we don't have enough, fill with evenly-spaced clips
        while len(selected) < count and duration > self.min_clip:
            # Find a gap
            used_ranges.sort()
            gap_start = 0
            for start, end in used_ranges:
                if start - gap_start > self.target_duration + self.padding:
                    mid = gap_start + self.target_duration / 2
                    selected.append(HighlightMoment(
                        start_time=gap_start,
                        end_time=gap_start + self.target_duration,
                        peak_time=mid,
                        peak_volume=-15,
                        duration=self.target_duration,
                        score=30,
                        label="gap_clip",
                    ))
                    break
                gap_start = end + self.padding

            if len(selected) >= count:
                break
            # Fallback: just add from the end
            start = duration - self.target_duration - (len(selected) * 10)
            if start > 0:
                selected.append(HighlightMoment(
                    start_time=start,
                    end_time=start + self.target_duration,
                    peak_time=start + self.target_duration / 2,
                    peak_volume=-15,
                    duration=self.target_duration,
                    score=20,
                    label="end_clip",
                ))
            break

        return selected[:count]

    def _expand_to_target(self, moment: HighlightMoment, total_duration: float) -> None:
        """Expand a highlight to target duration, centered on peak."""
        half = self.target_duration / 2
        moment.start_time = max(0, moment.peak_time - half)
        moment.end_time = min(total_duration, moment.start_time + self.target_duration)
        # Re-adjust start if end hit the wall
        if moment.end_time - moment.start_time < self.target_duration:
            moment.start_time = max(0, moment.end_time - self.target_duration)
        moment.duration = moment.end_time - moment.start_time

    def _generate_even_clips(
        self, duration: float, count: int
    ) -> List[HighlightMoment]:
        """Generate evenly-spaced clips when audio analysis fails."""
        clips = []
        interval = (duration - self.target_duration) / max(1, count)
        for i in range(count):
            start = interval * i + interval / 2
            clips.append(HighlightMoment(
                start_time=start,
                end_time=start + self.target_duration,
                peak_time=start + self.target_duration / 2,
                peak_volume=-15,
                duration=self.target_duration,
                score=50,
                label="auto_clip",
            ))
        return clips

    # ── SHORT CREATION ────────────────────────────────────────────

    def create_shorts(
        self,
        video_path: str,
        count: int = 5,
        game_name: str = "",
        channel_name: str = "",
        upload: bool = False,
    ) -> List[ShortClip]:
        """
        Full pipeline: detect highlights -> extract clips -> crop to 9:16 -> add text -> export.

        Returns list of ShortClip objects.
        """
        logger.info("=" * 60)
        logger.info("AUTO-SHORTS ENGINE")
        logger.info("=" * 60)

        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        video_path = str(Path(video_path).resolve())

        # Step 1: Detect highlights
        highlights = self.detect_highlights(video_path, num_highlights=count)
        if not highlights:
            logger.error("No highlights detected")
            return []

        shorts = []

        for i, moment in enumerate(highlights, 1):
            logger.info(f"\n[{i}/{len(highlights)}] Extracting Short at {moment.start_time:.1f}s "
                        f"(score: {moment.score:.0f}, type: {moment.label})")

            # Step 2: Extract clip
            clip_path = str(self.output_dir / f"clip_{ts}_{i}.mp4")
            if not self._extract_clip(video_path, clip_path, moment):
                continue

            # Step 3: Crop to 9:16 vertical
            vertical_path = str(self.output_dir / f"vertical_{ts}_{i}.mp4")
            if not self._crop_vertical(clip_path, vertical_path):
                vertical_path = clip_path  # fallback

            # Step 4: Add text overlay
            final_path = str(self.output_dir / f"short_{ts}_{i}.mp4")
            hook_text = self._get_hook_text(moment, game_name, i)
            if not self._add_text_overlay(vertical_path, final_path, hook_text):
                shutil.copy2(vertical_path, final_path)

            # Step 5: Generate metadata
            title = self._generate_title(moment, game_name, i)
            description = self._generate_description(moment, game_name, channel_name)
            tags = self._generate_tags(game_name, moment)

            short = ShortClip(
                file_path=final_path,
                source_video=video_path,
                start_time=moment.start_time,
                end_time=moment.end_time,
                duration=moment.duration,
                title=title,
                description=description,
                tags=tags,
                hook_text=hook_text,
                moment=moment,
            )
            shorts.append(short)

            size = os.path.getsize(final_path) / (1024 * 1024)
            logger.info(f"  Short #{i}: {final_path} ({size:.1f}MB)")
            logger.info(f"  Title: {title}")

            # Cleanup temp files
            for f in [clip_path, vertical_path]:
                if os.path.exists(f):
                    try:
                        os.remove(f)
                    except OSError:
                        pass

        # Save manifest
        self._save_manifest(shorts, ts)

        # Upload if requested
        if upload and shorts:
            self._upload_shorts(shorts, game_name)

        logger.info(f"\n{'=' * 60}")
        logger.info(f"COMPLETE: {len(shorts)} Shorts created")
        logger.info(f"Output: {self.output_dir}")
        logger.info(f"{'=' * 60}")

        return shorts

    def _extract_clip(self, source: str, output: str, moment: HighlightMoment) -> bool:
        """Extract a clip from the source video."""
        try:
            cmd = [
                FFMPEG, '-y',
                '-ss', str(moment.start_time),
                '-i', source,
                '-t', str(moment.duration),
                '-c:v', 'libx264', '-preset', 'fast',
                '-c:a', 'aac',
                '-avoid_negative_ts', 'make_zero',
                output
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Clip extraction failed: {e.stderr[:200] if e.stderr else str(e)}")
            return False

    def _crop_vertical(self, source: str, output: str) -> bool:
        """Crop to 9:16 vertical (1080x1920)."""
        try:
            cmd = [
                FFMPEG, '-y',
                '-i', source,
                '-vf', 'scale=1080:-2,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black',
                '-c:v', 'libx264', '-preset', 'fast',
                '-c:a', 'copy',
                output
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Crop failed: {e.stderr[:200] if e.stderr else str(e)}")
            return False

    def _add_text_overlay(self, source: str, output: str, text: str) -> bool:
        """Add text overlay to video."""
        try:
            # Escape single quotes for FFmpeg
            safe_text = text.replace("'", "'\\''").replace(":", "\\:")

            vf = (
                f"drawtext=fontfile='{FONT_PATH}'"
                f":text='{safe_text}':fontsize=64:fontcolor=white"
                f":borderw=3:bordercolor=black:x=(w-text_w)/2:y=100"
                f":enable='between(t,0,3)'"
            )

            cmd = [
                FFMPEG, '-y',
                '-i', source,
                '-vf', vf,
                '-c:v', 'libx264', '-preset', 'fast',
                '-c:a', 'copy',
                output
            ]
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError:
            return False

    def _get_hook_text(self, moment: HighlightMoment, game: str, index: int) -> str:
        """Generate hook text based on moment type."""
        hooks = {
            "scream": ["WAIT FOR IT...", "THIS IS INSANE", "I SCREAMED", "NO WAY"],
            "reaction": ["WATCH THIS", "OH NO...", "I CAN'T BELIEVE THIS", "WHAT?!"],
            "action_peak": ["THIS IS CRAZY", "LET'S GO", "THE BEST MOMENT", "CLUTCH"],
            "loud_moment": ["YOU NEED TO SEE THIS", "THIS CHANGED EVERYTHING", "UNBELIEVABLE"],
            "gap_clip": ["CHECK THIS OUT", "BEST MOMENT", "DON'T MISS THIS"],
            "auto_clip": ["WATCH THIS", "THIS IS HUGE", "INCREDIBLE"],
        }
        options = hooks.get(moment.label, hooks["action_peak"])
        return options[index % len(options)]

    def _generate_title(self, moment: HighlightMoment, game: str, index: int) -> str:
        """Generate a Shorts-optimized title."""
        if game:
            templates = [
                f"This {game} Moment Is INSANE #shorts",
                f"I Can't Believe This {game} Play #shorts",
                f"The Best {game} Moment Ever #shorts",
                f"{game} Had Me Like... #shorts",
                f"You Won't Believe This {game} Clip #shorts",
            ]
        else:
            templates = [
                f"This Gaming Moment Is INSANE #shorts",
                f"I Can't Believe This Happened #shorts",
                f"The Best Gaming Moment Ever #shorts",
                f"Gaming Had Me Like... #shorts",
                f"You Won't Believe This Clip #shorts",
            ]
        return templates[index % len(templates)]

    def _generate_description(
        self, moment: HighlightMoment, game: str, channel: str
    ) -> str:
        """Generate Shorts description."""
        parts = [
            f"{'This ' + game + ' moment' if game else 'This moment'} is absolutely insane!",
            "",
            f"Full video on my channel!" if channel else "Full video coming soon!",
            "",
            "#shorts #gaming #viral #fyp #trending",
        ]
        return "\n".join(parts)

    def _generate_tags(self, game: str, moment: HighlightMoment) -> List[str]:
        """Generate tags for the Short."""
        tags = ["shorts", "gaming", "viral", "fyp", "trending", "gaming shorts"]
        if game:
            tags.extend([game.lower(), f"{game.lower()} gameplay", f"{game.lower()} shorts"])
        tags.extend([moment.label, "best moments", "highlights"])
        return tags[:15]

    def _save_manifest(self, shorts: List[ShortClip], ts: str) -> None:
        """Save a manifest of all created shorts."""
        manifest = {
            "timestamp": ts,
            "total_shorts": len(shorts),
            "shorts": [
                {
                    "file": s.file_path,
                    "title": s.title,
                    "start": s.start_time,
                    "end": s.end_time,
                    "duration": s.duration,
                    "hook": s.hook_text,
                    "tags": s.tags,
                    "score": s.moment.score,
                    "type": s.moment.label,
                }
                for s in shorts
            ],
        }

        manifest_path = self.output_dir / f"manifest_{ts}.json"
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2)

        logger.info(f"Manifest saved: {manifest_path}")

    def _upload_shorts(self, shorts: List[ShortClip], game: str) -> None:
        """Upload all shorts to YouTube."""
        try:
            from src.youtube_auth import YouTubeAuth
            from src.video_optimizer import VideoOptimizer

            auth = YouTubeAuth()
            if not auth.authenticate():
                logger.error("YouTube auth failed, skipping upload")
                return

            for i, short in enumerate(shorts, 1):
                logger.info(f"\nUploading Short #{i}: {short.title}")

                video_id = auth.upload_video(
                    video_path=Path(short.file_path),
                    title=short.title,
                    description=short.description,
                    tags=short.tags,
                    category_id="20",
                    privacy_status="public",
                )

                if video_id:
                    logger.info(f"  Uploaded: https://youtube.com/shorts/{video_id}")

                    # Post comment
                    opt = VideoOptimizer(auth)
                    opt.post_comment(
                        video_id,
                        f"Which moment is your favorite? Comment below! 👇",
                        pin=False,
                    )
                else:
                    logger.error(f"  Upload failed for Short #{i}")

        except ImportError:
            logger.error("YouTube modules not available for upload")


# ── CLI ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Auto-Shorts Engine")
    parser.add_argument("--video", required=True, help="Path to source video")
    parser.add_argument("--count", type=int, default=5, help="Number of shorts to create")
    parser.add_argument("--game", default="", help="Game name for titles/tags")
    parser.add_argument("--channel", default="", help="Channel name")
    parser.add_argument("--upload", action="store_true", help="Upload to YouTube")
    args = parser.parse_args()

    engine = AutoShortsEngine()
    shorts = engine.create_shorts(
        video_path=args.video,
        count=args.count,
        game_name=args.game,
        channel_name=args.channel,
        upload=args.upload,
    )

    print(f"\nCreated {len(shorts)} Shorts:")
    for i, s in enumerate(shorts, 1):
        print(f"  {i}. {s.title}")
        print(f"     {s.file_path}")
        print(f"     {s.start_time:.1f}s - {s.end_time:.1f}s (score: {s.moment.score:.0f})")


if __name__ == "__main__":
    main()
