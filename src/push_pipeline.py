"""
Push Pipeline — Batch Shorts Processing
Takes a folder of raw videos, generates Shorts from each, uploads to YouTube,
cross-posts to TikTok, and tracks processed files in .shortignore.

Usage:
    from push_pipeline import PushPipeline
    pipeline = PushPipeline(shorts_per_video=3, tiktok_enabled=True)
    result = pipeline.run("raw_footage/gaming/")
"""

import hashlib
import json
import time
import random
import logging
import argparse
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"

VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm', '.flv', '.wmv'}

HOOK_TEXTS = [
    "WAIT FOR THIS...",
    "THIS IS INSANE",
    "NO WAY...",
    "WATCH THIS",
    "IT GETS WORSE",
    "I CAN'T BELIEVE THIS",
    "YOU WON'T EXPECT THIS",
    "THIS CHANGES EVERYTHING",
]


@dataclass
class ShortResult:
    """Result of processing a single Short."""
    clip_path: str
    start_sec: float
    end_sec: float
    duration_sec: float
    hook_text: str
    youtube_id: Optional[str] = None
    youtube_url: Optional[str] = None
    tiktok_uploaded: bool = False
    tiktok_error: Optional[str] = None
    youtube_error: Optional[str] = None


@dataclass
class VideoResult:
    """Result of processing a single source video."""
    source_file: str
    shorts: List[ShortResult] = field(default_factory=list)
    youtube_uploads: int = 0
    tiktok_uploads: int = 0
    errors: List[str] = field(default_factory=list)


@dataclass
class PushResult:
    """Overall result of the batch push."""
    folder: str
    videos_found: int = 0
    videos_processed: int = 0
    videos_skipped: int = 0
    total_shorts: int = 0
    youtube_uploads: int = 0
    tiktok_uploads: int = 0
    errors: List[str] = field(default_factory=list)
    video_results: List[VideoResult] = field(default_factory=list)


class PushPipeline:
    """
    Batch Shorts processing pipeline.

    Discovers videos in a folder, filters via .shortignore,
    generates Shorts via AutoShortsEngine, uploads to YouTube,
    and optionally cross-posts to TikTok.
    """

    def __init__(
        self,
        shorts_per_video: int = 3,
        tiktok_enabled: bool = False,
        dry_run: bool = False,
        privacy: str = "public",
        category_id: str = "24",
        niche: str = "gaming",
        min_duration: float = 15.0,
        max_duration: float = 60.0,
        ignore_file: Optional[Path] = None,
        tiktok_headless: bool = True,
    ):
        self.shorts_per_video = shorts_per_video
        self.tiktok_enabled = tiktok_enabled
        self.dry_run = dry_run
        self.privacy = privacy
        self.category_id = category_id
        self.niche = niche
        self.min_duration = min_duration
        self.max_duration = max_duration
        self.ignore_file = ignore_file  # Set per-run
        self.tiktok_headless = tiktok_headless

        self._ignore_hashes: Set[str] = set()
        self._ignore_path: Optional[Path] = None

    # ── IDEMPOTENCY ───────────────────────────────────────────────

    def _hash_file(self, filepath: Path) -> str:
        """SHA256 hash of a file (first 8MB for speed on large videos)."""
        h = hashlib.sha256()
        with open(filepath, "rb") as f:
            chunk = f.read(8 * 1024 * 1024)
            h.update(chunk)
        return h.hexdigest()

    def _load_ignore_list(self, folder: Path) -> Set[str]:
        """Load .shortignore file."""
        if self.ignore_file:
            path = self.ignore_file
        else:
            path = folder / ".shortignore"

        self._ignore_path = path
        hashes = set()

        if path.exists():
            with open(path, "r") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        parts = line.split(None, 1)
                        if parts:
                            hashes.add(parts[0])

        self._ignore_hashes = hashes
        return hashes

    def _save_ignore_list(self) -> None:
        """Append newly processed files to .shortignore."""
        if not self._ignore_path:
            return

        # Read existing entries
        existing = set()
        if self._ignore_path.exists():
            with open(self._ignore_path, "r") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        parts = line.split(None, 1)
                        if parts:
                            existing.add(parts[0])

        # Write new entries
        with open(self._ignore_path, "a") as f:
            for entry in self._pending_ignore:
                if entry[0] not in existing:
                    f.write(f"{entry[0]}  {entry[1]}\n")
                    existing.add(entry[0])

    def _record_processed(self, filepath: Path) -> None:
        """Record a file as processed for next run."""
        file_hash = self._hash_file(filepath)
        self._pending_ignore.append((file_hash, str(filepath.relative_to(self._ignore_path.parent))))

    # ── VIDEO DISCOVERY ───────────────────────────────────────────

    def _discover_videos(self, folder: Path) -> List[Path]:
        """Find all video files in the folder (non-recursive)."""
        videos = []
        for f in sorted(folder.iterdir()):
            if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS:
                videos.append(f)
        return videos

    def _filter_unprocessed(self, videos: List[Path]) -> List[Path]:
        """Filter out videos already in .shortignore."""
        unprocessed = []
        for v in videos:
            file_hash = self._hash_file(v)
            if file_hash not in self._ignore_hashes:
                unprocessed.append(v)
        return unprocessed

    # ── SHORTS GENERATION ─────────────────────────────────────────

    def _generate_shorts(self, video_path: Path) -> List[ShortResult]:
        """
        Generate Shorts from a video using AutoShortsEngine.
        Returns a list of ShortResult objects.
        """
        from auto_shorts import AutoShortsEngine

        engine = AutoShortsEngine(
            output_dir=EXPORTS_DIR / "shorts",
            min_clip_duration=self.min_duration,
            max_clip_duration=self.max_duration,
        )

        # Detect highlights (request extras to pick best N)
        highlights = engine.detect_highlights(
            str(video_path),
            num_highlights=self.shorts_per_video * 3,
        )

        if not highlights:
            logger.warning(f"No highlights detected in {video_path.name}")
            return []

        # Select top non-overlapping highlights
        sorted_hl = sorted(highlights, key=lambda h: h.score, reverse=True)
        selected = []
        for h in sorted_hl:
            too_close = False
            for sel in selected:
                if abs(h.peak_time - sel.peak_time) < 30:
                    too_close = True
                    break
            if not too_close:
                selected.append(h)
            if len(selected) >= self.shorts_per_video:
                break

        # Use create_shorts to do the heavy lifting
        clips = engine.create_shorts(
            video_path=str(video_path),
            count=len(selected),
            game_name=self.niche,
            channel_name="",
            upload=False,
        )

        shorts = []
        for i, clip in enumerate(clips):
            hook = HOOK_TEXTS[i % len(HOOK_TEXTS)]
            shorts.append(ShortResult(
                clip_path=clip.file_path,
                start_sec=clip.start_time,
                end_sec=clip.end_time,
                duration_sec=clip.duration,
                hook_text=hook,
            ))

        return shorts

    # ── YOUTUBE UPLOAD ────────────────────────────────────────────

    def _upload_youtube(self, short: ShortResult, video_name: str) -> None:
        """Upload a Short to YouTube."""
        try:
            from youtube_auth import YouTubeAuth
            from config_loader import get_config

            config = get_config()
            oauth_paths = config.get_oauth_paths()

            auth = YouTubeAuth(
                client_secrets=oauth_paths['client_secrets'],
                token_file=oauth_paths['token_file']
            )

            if not auth.authenticate():
                short.youtube_error = "YouTube auth failed"
                return

            # Build title from hook + niche
            title = f"{short.hook_text} #{self.niche} #shorts"
            if len(title) > 100:
                title = title[:97] + "..."

            description = (
                f"{short.hook_text}\n\n"
                f"#{self.niche} #shorts #viral #fyp"
            )

            tags = [self.niche, "shorts", "viral", "fyp"]

            video_id = auth.upload_video(
                video_path=Path(short.clip_path),
                title=title,
                description=description,
                tags=tags,
                category_id=self.category_id,
                privacy_status=self.privacy,
            )

            if video_id:
                short.youtube_id = video_id
                short.youtube_url = f"https://youtube.com/shorts/{video_id}"
                logger.info(f"  YouTube: {short.youtube_url}")
            else:
                short.youtube_error = "Upload returned no video ID"

        except Exception as e:
            short.youtube_error = str(e)
            logger.error(f"  YouTube upload failed: {e}")

    # ── TIKTOK CROSS-POST ─────────────────────────────────────────

    def _crosspost_tiktok(self, short: ShortResult) -> None:
        """Cross-post a Short to TikTok."""
        try:
            from tiktok_uploader import TikTokUploader

            uploader = TikTokUploader(headless=self.tiktok_headless)

            if not uploader.is_logged_in():
                short.tiktok_error = "TikTok session expired"
                return

            caption = short.hook_text
            hashtags = [f"#{self.niche}", "#shorts", "#fyp", "#viral"]

            result = uploader.upload_video(
                video_path=short.clip_path,
                caption=caption,
                hashtags=hashtags,
                privacy="public",
                timeout=120,
            )

            if result.success:
                short.tiktok_uploaded = True
                logger.info(f"  TikTok: uploaded")
            else:
                short.tiktok_error = result.error
                logger.warning(f"  TikTok: {result.error}")

        except Exception as e:
            short.tiktok_error = str(e)
            logger.warning(f"  TikTok upload failed: {e}")

    # ── MAIN PIPELINE ─────────────────────────────────────────────

    def run(self, folder_path: str) -> PushResult:
        """
        Run the batch push pipeline.

        Args:
            folder_path: Path to folder containing raw video files

        Returns:
            PushResult with full stats and per-video results
        """
        folder = Path(folder_path).resolve()
        if not folder.is_dir():
            return PushResult(folder=str(folder), errors=[f"Not a directory: {folder}"])

        logger.info("=" * 60)
        logger.info("BATCH SHORTS PUSH")
        logger.info("=" * 60)

        # Discover videos
        all_videos = self._discover_videos(folder)
        logger.info(f"Videos found: {len(all_videos)}")

        if not all_videos:
            return PushResult(
                folder=str(folder),
                videos_found=0,
                errors=["No video files found in folder"]
            )

        # Filter via .shortignore
        self._load_ignore_list(folder)
        unprocessed = self._filter_unprocessed(all_videos)
        skipped = len(all_videos) - len(unprocessed)

        logger.info(f"Already processed: {skipped}")
        logger.info(f"To process: {len(unprocessed)}")

        if not unprocessed:
            logger.info("Nothing to process. All videos already in .shortignore.")
            return PushResult(
                folder=str(folder),
                videos_found=len(all_videos),
                videos_skipped=skipped,
            )

        # Initialize pending ignore list
        self._pending_ignore: List[tuple] = []

        result = PushResult(
            folder=str(folder),
            videos_found=len(all_videos),
            videos_skipped=skipped,
        )

        if self.dry_run:
            logger.info("\n--- DRY RUN ---")
            for v in unprocessed:
                logger.info(f"  Would process: {v.name}")
            logger.info(f"\nWould generate up to {len(unprocessed) * self.shorts_per_video} Shorts")
            logger.info(f"  YouTube upload: yes")
            logger.info(f"  TikTok cross-post: {'yes' if self.tiktok_enabled else 'no'}")
            return result

        # Process each video
        for i, video_path in enumerate(unprocessed, 1):
            logger.info(f"\n[{i}/{len(unprocessed)}] Processing: {video_path.name}")

            video_result = VideoResult(source_file=str(video_path))

            # Generate Shorts
            shorts = self._generate_shorts(video_path)
            logger.info(f"  Generated {len(shorts)} Shorts")

            for j, short in enumerate(shorts, 1):
                logger.info(f"  [{j}/{len(shorts)}] {short.duration_sec:.0f}s clip "
                           f"({short.start_sec:.0f}s → {short.end_sec:.0f}s)")

                # Upload to YouTube
                logger.info(f"    Uploading to YouTube...")
                self._upload_youtube(short, video_path.stem)
                if short.youtube_id:
                    video_result.youtube_uploads += 1

                # Cross-post to TikTok
                if self.tiktok_enabled:
                    logger.info(f"    Cross-posting to TikTok...")
                    # Random delay between uploads (20-40s)
                    delay = random.randint(20, 40)
                    if j > 1:
                        logger.info(f"    Waiting {delay}s (anti-detection)...")
                        time.sleep(delay)
                    self._crosspost_tiktok(short)
                    if short.tiktok_uploaded:
                        video_result.tiktok_uploads += 1

                video_result.shorts.append(short)

                # Track errors
                if short.youtube_error:
                    video_result.errors.append(f"YouTube: {short.youtube_error}")
                if short.tiktok_error:
                    video_result.errors.append(f"TikTok: {short.tiktok_error}")

            # Record as processed
            self._record_processed(video_path)

            result.videos_processed += 1
            result.total_shorts += len(shorts)
            result.youtube_uploads += video_result.youtube_uploads
            result.tiktok_uploads += video_result.tiktok_uploads
            result.errors.extend(video_result.errors)
            result.video_results.append(video_result)

        # Save .shortignore
        self._save_ignore_list()

        # Print summary
        self._print_summary(result)

        return result

    def _print_summary(self, result: PushResult) -> None:
        """Print batch push summary."""
        print(f"\n{'=' * 60}")
        print(f"  PUSH COMPLETE")
        print(f"{'=' * 60}")
        print(f"  Videos processed: {result.videos_processed}/{result.videos_found}")
        print(f"  Shorts created: {result.total_shorts}")
        print(f"  YouTube uploads: {result.youtube_uploads}")
        if self.tiktok_enabled:
            print(f"  TikTok uploads: {result.tiktok_uploads}")
        if result.videos_skipped:
            print(f"  Skipped (already processed): {result.videos_skipped}")
        if result.errors:
            print(f"\n  ERRORS ({len(result.errors)}):")
            for err in result.errors[:10]:
                print(f"    - {err}")
            if self.tiktok_enabled and any("session expired" in e.lower() for e in result.errors):
                print(f"\n  TikTok session expired. Re-login:")
                print(f"    python main.py tiktok --setup")
        print(f"{'=' * 60}")


# ── CLI ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Batch Shorts Push Pipeline")
    parser.add_argument("folder", type=str, help="Folder containing raw videos")
    parser.add_argument("--shorts-per-video", type=int, default=3, help="Shorts per source video (default: 3)")
    parser.add_argument("--tiktok", action="store_true", help="Cross-post to TikTok")
    parser.add_argument("--privacy", type=str, default="public", choices=["public", "private", "unlisted"])
    parser.add_argument("--dry-run", action="store_true", help="Show plan without uploading")
    parser.add_argument("--niche", type=str, default="gaming", help="Content niche")
    parser.add_argument("--headed", action="store_true", help="Show browser window for TikTok")
    args = parser.parse_args()

    pipeline = PushPipeline(
        shorts_per_video=args.shorts_per_video,
        tiktok_enabled=args.tiktok,
        dry_run=args.dry_run,
        privacy=args.privacy,
        niche=args.niche,
        tiktok_headless=not args.headed,
    )
    pipeline.run(args.folder)


if __name__ == "__main__":
    main()
