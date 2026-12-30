"""
Wide-Scale Push Engine
Generates mass Shorts variants, Metricool-ready captions, and engagement-pulling comments.
One-call max engagement assault for any video.
"""

import os
import json
import time
import random
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


class WideScalePushEngine:
    """Mass engagement engine: Shorts variants + cross-platform captions + comment engagement."""

    def __init__(self, youtube_auth=None):
        self.youtube = youtube_auth.youtube if youtube_auth else None
        self.exports_dir = EXPORTS_DIR
        logger.success("WideScalePushEngine initialized")

    # ── SHORTS VARIANT GENERATION ──────────────────────────────────

    def generate_short_variants(
        self,
        main_video_id: str,
        raw_footage_path: str,
        num_variants: int = 30,
        niche: str = "gaming",
    ) -> List[Dict[str, Any]]:
        """Generate DaVinci Resolve instructions for mass Shorts that link back to main video."""

        hooks = [
            "The one mistake 99% make...",
            "This changed everything...",
            "Watch till the end →",
            "POV: You finally get it...",
            "Nobody is talking about this...",
            "Wait for it...",
            "THIS is why you're stuck...",
            "The secret nobody tells you...",
            "I wish I knew this sooner...",
            "This hits different at 3am...",
        ]

        if niche == "gaming":
            hooks.extend([
                "WAIT FOR THIS JUMPSCARE...",
                "This game broke me...",
                "NO WAY this just happened...",
                "The scariest moment in gaming...",
                "I screamed so loud...",
            ])

        variants = []
        for i in range(num_variants):
            hook = random.choice(hooks)
            duration = random.randint(15, 60)
            zoom_style = random.choice(["fast zoom", "slow pan", "shake cam", "cut every 2s"])

            variant = {
                "index": i + 1,
                "hook": hook,
                "duration_seconds": duration,
                "zoom_style": zoom_style,
                "footage": raw_footage_path,
                "main_video_id": main_video_id,
                "instructions": f"""
=== SHORT VARIANT {i + 1} ===
Hook: "{hook}"
Duration: {duration}s
Zoom Style: {zoom_style}

1. Import raw_footage/{raw_footage_path}
2. Create 9:16 timeline ({duration}s)
3. 0-3s: BIG TEXT: "{hook}" (zoom in, bold overlay)
4. Apply {zoom_style} transitions every 2-4s
5. End screen (last 3s): "Full video on my channel" + {main_video_id}
6. Export as Short_{i + 1}.mp4 to exports/shorts/
""",
            }
            variants.append(variant)

        logger.info(f"Generated {num_variants} Shorts variants")
        return variants

    def save_short_instructions(self, variants: List[Dict[str, Any]], filename: str = None) -> str:
        """Save DaVinci instructions to exports."""
        filename = filename or f"davinci_short_instructions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = self.exports_dir / filename

        instructions = [v["instructions"] for v in variants]
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n\n".join(instructions))

        logger.info(f"Saved {len(variants)} variant instructions to {filepath}")
        return str(filepath)

    # ── CROSS-PLATFORM CAPTIONS ────────────────────────────────────

    def push_to_metricool(
        self,
        video_url: str,
        title: str,
        description: str,
        niche: str = "gaming",
    ) -> Dict[str, str]:
        """Generate ready-to-paste captions for Metricool/Buffer across platforms."""

        hashtags_map = {
            "gaming": "#Gaming #Shorts #Reanimal #HorrorGaming #Viral #FYP #2026",
            "tech": "#Tech #Shorts #AI #TechTips #Viral #FYP #2026",
            "lifestyle": "#Lifestyle #Shorts #Daily #Motivation #Viral #FYP #2026",
            "finance": "#Finance #Shorts #Money #Investing #Viral #FYP #2026",
        }

        hashtags = hashtags_map.get(niche, "#Shorts #Viral #FYP #2026")

        platforms = [
            "TikTok",
            "Instagram Reels",
            "Facebook Reels",
            "X",
            "LinkedIn",
            "YouTube Shorts",
            "Reddit",
        ]

        captions = {}
        for plat in platforms:
            desc_short = description[:150] if len(description) > 150 else description

            if plat == "Reddit":
                captions[plat] = f"""
{title}

{description}

Full video: {video_url}

What do you think? Drop your thoughts below! 👇
"""
            elif plat == "LinkedIn":
                captions[plat] = f"""
{title}

{desc_short}

Full breakdown: {video_url}

What's your take on this?
"""
            elif plat == "X":
                captions[plat] = f"""
{title}

{desc_short}...

{video_url}

{hashtags}
🔥 if this hit different
"""
            else:
                captions[plat] = f"""
{title} 🔥

{desc_short}...

Full video on my YouTube 👉 {video_url}

{hashtags}

Drop a 🔥 if this hit
"""

        logger.success(f"Generated captions for {len(platforms)} platforms")
        return captions

    def save_metricool_captions(self, captions: Dict[str, str], filename: str = None) -> str:
        """Save platform captions to exports."""
        filename = filename or f"metricool_captions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = self.exports_dir / filename

        with open(filepath, "w", encoding="utf-8") as f:
            for plat, cap in captions.items():
                f.write(f"[{plat}]\n{cap.strip()}\n{'─' * 40}\n\n")

        logger.info(f"Saved captions to {filepath}")
        return str(filepath)

    # ── COMMENT ENGAGEMENT ─────────────────────────────────────────

    def generate_engagement_comments(
        self,
        main_video_id: str,
        title: str,
        count: int = 50,
    ) -> List[str]:
        """Generate engagement-pulling comments for use on niche videos."""

        templates = [
            f"Just dropped a full breakdown of this — check it out on my channel 👉 youtube.com/watch?v={main_video_id}",
            f"This reminds me of my video on this topic! Full version: {main_video_id} 🔥",
            f"I made a whole video about this — link on my channel if anyone's interested",
            f"The full story is even crazier — I covered it on my channel {main_video_id}",
            f"Been playing this nonstop and documented everything — full series on my channel!",
            f"This game is INSANE. I've got the whole playthrough on my channel!",
            f"If you liked this wait till you see my full gameplay series 🎮",
            f"I went DEEP into this — full video on my profile",
        ]

        comments = []
        for i in range(count):
            comment = random.choice(templates)
            # Vary with emojis
            if random.random() < 0.5:
                emojis = random.choice(["🔥", "😱", "🎮", "💀", "👀", "🎬"])
                comment += f" {emojis}"
            comments.append(comment)

        logger.info(f"Generated {count} engagement comments")
        return comments

    # ── FULL PUSH WORKFLOW ─────────────────────────────────────────

    def run_full_push(
        self,
        main_video_id: str,
        title: str,
        description: str,
        raw_footage_path: str,
        niche: str = "gaming",
        num_shorts: int = 30,
    ) -> Dict[str, Any]:
        """One-call max engagement assault."""
        logger.success(f"WIDE-SCALE PUSH: {title} ({main_video_id})")
        logger.info("=" * 60)

        results = {}

        # 1. Generate Shorts variants
        logger.info("[1/4] Generating Shorts variants...")
        variants = self.generate_short_variants(
            main_video_id, raw_footage_path, num_variants=num_shorts, niche=niche
        )
        instructions_path = self.save_short_instructions(variants)
        results["shorts_variants"] = num_shorts
        results["shorts_instructions"] = instructions_path

        # 2. Metricool captions
        logger.info("[2/4] Generating cross-platform captions...")
        video_url = f"https://youtube.com/watch?v={main_video_id}"
        captions = self.push_to_metricool(video_url, title, description, niche=niche)
        captions_path = self.save_metricool_captions(captions)
        results["platforms"] = len(captions)
        results["captions_file"] = captions_path

        # 3. Engagement comments
        logger.info("[3/4] Generating engagement comments...")
        comments = self.generate_engagement_comments(main_video_id, title, count=50)
        comments_path = self.exports_dir / f"engagement_comments_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(comments_path, "w") as f:
            json.dump({"video_id": main_video_id, "title": title, "comments": comments}, f, indent=2)
        results["engagement_comments"] = str(comments_path)

        # 4. Summary
        logger.info("[4/4] Summary...")
        summary = {
            "video_url": video_url,
            "title": title,
            "shorts_variants": num_shorts,
            "platforms": list(captions.keys()),
            "generated_at": datetime.now().isoformat(),
            "files": {
                "shorts_instructions": instructions_path,
                "platform_captions": captions_path,
                "engagement_comments": str(comments_path),
            },
        }

        summary_path = self.exports_dir / f"push_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2)

        results["summary"] = str(summary_path)

        logger.success("=" * 60)
        logger.success("WIDE-SCALE PUSH COMPLETE")
        logger.success(f"  Shorts variants: {num_shorts}")
        logger.success(f"  Platforms: {len(captions)}")
        logger.success(f"  Engagement comments: {len(comments)}")
        logger.success(f"  Files saved to: {self.exports_dir}")
        logger.success("=" * 60)

        return results
