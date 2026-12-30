"""
YouTube Viral Content Creation Bot
Main entry point for automated viral video creation, uploading, and cross-posting.

Usage:
    python main.py run --niche lifestyle --title "My Video" --hook POV
    python main.py reflect
    python main.py research
    python main.py setup
"""

import os
import sys
import json
import logging
import argparse
import io
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

# Fix Windows console encoding for emojis
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add src to path for imports
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

# Configure logging
from loguru import logger

# Import config loader
from config_loader import ConfigLoader, get_config

# Import modules
from youtube_auth import YouTubeAuth, get_authenticated_service
from davinci_instructions import generate_instructions, DavinciInstructions
from cross_post_generator import generate_cross_post_content, CrossPostGenerator
from reflection import run_reflection_cycle
from video_editor import VideoEditor, create_short_from_footage

# Load configuration
_config = get_config()

# Configure loguru
LOG_DIR = _config.get_path('directories.logs')
LOG_DIR.mkdir(exist_ok=True)
logger.add(
    LOG_DIR / f"viral_bot_{datetime.now().strftime('%Y%m%d')}.log",
    rotation="1 day",
    retention="7 days",
    level="INFO"
)
logger.add(sys.stderr, level="INFO")

# Constants loaded from config
MEMORY_FILE = _config.get_path('directories.memory') / 'bot_memory_log.json'
STRATEGY_FILE = PROJECT_ROOT / 'viral_strategy.md'
RAW_FOOTAGE_DIR = _config.get_path('directories.raw_footage')
EXPORTS_DIR = _config.get_path('directories.exports')
THUMBNAILS_DIR = _config.get_path('directories.thumbnails')


class ViralBot:
    """Main bot orchestrator for viral content creation."""

    def __init__(self, config: Optional[ConfigLoader] = None):
        self.config_loader = config or get_config()
        self.config: Dict[str, Any] = self.config_loader.get_all()
        self.youtube_auth: Optional[YouTubeAuth] = None
        self.memory_data = self._load_memory()

    def _load_memory(self) -> Dict[str, Any]:
        """Load memory log."""
        if MEMORY_FILE.exists():
            with open(MEMORY_FILE, 'r') as f:
                return json.load(f)
        return {
            'version': '1.0',
            'created': datetime.now().strftime('%Y-%m-%d'),
            'posts': [],
            'settings': {
                'auto_reflection': True,
                'niche': self.config_loader.niche
            }
        }

    def _save_memory(self) -> None:
        """Save memory log."""
        self.memory_data['last_updated'] = datetime.now().strftime('%Y-%m-%d')
        MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(MEMORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.memory_data, f, indent=2)

    def authenticate_youtube(self, force: bool = False) -> bool:
        """Authenticate with YouTube OAuth."""
        logger.info("Authenticating with YouTube...")
        self.youtube_auth = YouTubeAuth()
        success = self.youtube_auth.authenticate(force_refresh=force)
        if success:
            logger.info("✓ YouTube authentication successful")
        else:
            logger.warning("✗ YouTube authentication failed")
        return success

    def research_trends(self) -> Dict[str, Any]:
        """Run trend research (simulated for now)."""
        logger.info("=" * 60)
        logger.info("🔍 TREND RESEARCH")
        logger.info("=" * 60)

        # Simulated research output
        research = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'queries_suggested': [
                "latest viral YouTube Shorts hooks March 2026",
                "trending DaVinci Resolve sounds TikTok",
                "top performing gaming keywords 2026",
                "viral video formats short form content"
            ],
            'top_hooks': [
                "POV: [relatable scenario]...",
                "Wait for the end...",
                "This changed everything...",
                "Stop doing [X]! Do this instead..."
            ],
            'recommended_niches': ['gaming', 'tech', 'finance', 'lifestyle'],
            'trending_formats': [
                "60-second Shorts with rapid cuts",
                "Before/After transformations",
                "List format (5 things...)",
                "Reaction compilation"
            ],
            'music_recommendations': [
                "Use trending TikTok sounds (check FYP)",
                "Royalty-free: YouTube Audio Library",
                "Avoid copyrighted music to prevent strikes"
            ]
        }

        print("\n📊 RECOMMENDED SEARCH QUERIES (Run in browser):")
        for q in research['queries_suggested']:
            print(f"  • {q}")

        print("\n🔥 TOP HOOK FORMATS:")
        for i, hook in enumerate(research['top_hooks'], 1):
            print(f"  {i}. {hook}")

        print(f"\n💡 NICHE RECOMMENDATION: {self.memory_data.get('settings', {}).get('niche', 'lifestyle')}")
        print("\n📹 TRENDING FORMATS:")
        for fmt in research['trending_formats']:
            print(f"  • {fmt}")

        print("\n" + "=" * 60)

        return research

    def generate_davinci_instructions(
        self,
        video_title: str,
        niche: str,
        hook_type: str = "POV"
    ) -> Dict[str, Any]:
        """Generate step-by-step DaVinci Resolve instructions."""
        logger.info(f"Generating DaVinci instructions for: {video_title}")

        instructions = generate_instructions(
            video_title=video_title,
            niche=niche,
            hook_type=hook_type,
            target_duration=10
        )

        # Save instructions to file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        instructions_file = EXPORTS_DIR / f"instructions_{timestamp}.txt"
        instructions_file.parent.mkdir(parents=True, exist_ok=True)

        with open(instructions_file, 'w', encoding='utf-8') as f:
            f.write(instructions['main_video']['instructions'])
            f.write("\n\n" + "=" * 60 + "\n\n")
            f.write(instructions['short']['instructions'])
            f.write("\n\n" + "=" * 60 + "\n\n")
            f.write(instructions['thumbnail']['instructions'])

        logger.info(f"✓ Instructions saved to: {instructions_file}")

        # Print warning about prohibited features
        print(instructions['warning'])

        return instructions

    def upload_to_youtube(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: list,
        thumbnail_path: Optional[Path] = None,
        privacy: str = "private"
    ) -> Optional[str]:
        """Upload video to YouTube."""
        if not self.youtube_auth:
            logger.error("Not authenticated with YouTube")
            return None

        logger.info(f"Uploading: {title}")

        video_id = self.youtube_auth.upload_video(
            video_path=video_path,
            title=title,
            description=description,
            tags=tags,
            thumbnail_path=thumbnail_path,
            privacy_status=privacy
        )

        if video_id:
            logger.info(f"✓ Uploaded successfully: https://youtube.com/watch?v={video_id}")

            # Log to memory
            post_record = {
                'id': f"post_{datetime.now().strftime('%Y%m%d%H%M%S')}",
                'youtube_id': video_id,
                'title': title,
                'upload_date': datetime.now().strftime('%Y-%m-%d'),
                'platforms': ['youtube'],
                'status': 'uploaded'
            }
            self.memory_data['posts'].append(post_record)
            self._save_memory()

            return video_id
        else:
            logger.error("✗ Upload failed")
            return None

    def auto_edit_video(self, niche: str = 'gaming') -> Optional[str]:
        """
        Automatically edit raw footage into a viral short using FFmpeg.
        """
        # Find footage
        footage_path = self._find_raw_footage()
        if not footage_path:
            logger.error("No video found in raw_footage/")
            return None

        logger.info(f"Found footage: {footage_path}")

        # Create viral short
        editor = VideoEditor()
        short_path = editor.create_viral_short(
            input_path=footage_path,
            niche=niche
        )

        return short_path

    def _find_raw_footage(self) -> Optional[str]:
        """Find the first video in raw_footage directory."""
        video_extensions = ['.mp4', '.mov', '.avi', '.mkv', '.webm']

        for ext in video_extensions:
            videos = list(RAW_FOOTAGE_DIR.glob(f'*{ext}'))
            if videos:
                # Return most recently modified
                latest = max(videos, key=lambda x: x.stat().st_mtime)
                return str(latest)

        return None

    def generate_script(
        self,
        video_title: str = None,
        niche: str = None,
        hook_type: str = "POV"
    ) -> Dict[str, Any]:
        """Generate a video script with structure and hook."""
        niche = niche or self.config_loader.niche
        video_title = video_title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

        logger.info(f"Generating script for: {video_title}")

        hook_config = self.config_loader.get_hook_config(hook_type)
        hook_template = hook_config.get('template', '{topic}')
        examples = hook_config.get('examples', [])

        script = {
            'title': video_title,
            'niche': niche,
            'hook_type': hook_type,
            'hook': hook_template.format(
                topic=niche,
                scenario=f"learning about {niche}",
                mistake=f"common {niche} mistakes",
                number="5",
                result=f"{niche} expert"
            ),
            'hook_examples': examples,
            'hook_retention_target': hook_config.get('retention_pct', 60),
            'sections': [
                {
                    'name': 'Hook',
                    'duration': '0-3 seconds',
                    'content': hook_template.format(
                        topic=niche,
                        scenario=f"discovering {niche}",
                        mistake=f"typical {niche} errors",
                        number="5",
                        result=f"{niche} success"
                    ),
                    'notes': 'CRITICAL: First 3 seconds determine retention'
                },
                {
                    'name': 'Intro/Context',
                    'duration': '3-15 seconds',
                    'content': f"Quick context about why this {niche} topic matters",
                    'notes': 'Keep it fast, no long intros'
                },
                {
                    'name': 'Main Content',
                    'duration': '15-80% of video',
                    'content': f"Core {niche} content with cuts every 3-5 seconds",
                    'notes': 'Text overlays on every cut, beat-synced edits'
                },
                {
                    'name': 'CTA/Outro',
                    'duration': 'Last 10 seconds',
                    'content': 'Like & Subscribe for more! Watch next video.',
                    'notes': 'End screen with next video thumbnail'
                }
            ],
            'total_duration_target': '8-15 minutes (main) + 60 seconds (short)',
            'text_overlays': 'Add Text+ on every cut with context/reaction text',
            'music_notes': 'Use free DaVinci audio library, match beats'
        }

        # Save script
        scripts_dir = self.config_loader.get_path('directories.scripts')
        scripts_dir.mkdir(parents=True, exist_ok=True)
        script_file = scripts_dir / f"script_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(script_file, 'w', encoding='utf-8') as f:
            json.dump(script, f, indent=2)

        logger.info(f"Script saved to: {script_file}")
        print(f"\n  Script generated:")
        print(f"  Hook: {script['hook']}")
        print(f"  Sections: {len(script['sections'])}")
        print(f"  Saved to: {script_file}")

        return script

    def generate_seo(
        self,
        video_title: str = None,
        niche: str = None
    ) -> Dict[str, Any]:
        """Generate SEO assets: titles, descriptions, tags."""
        niche = niche or self.config_loader.niche
        video_title = video_title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

        logger.info(f"Generating SEO for: {video_title}")

        titles = [
            f"{video_title}",
            f"I Tried {niche.title()} for 30 Days - Here's What Happened",
            f"The Ultimate {niche.title()} Guide You NEED to See",
            f"5 {niche.title()} Secrets Nobody Tells You",
            f"Stop Making These {niche.title()} Mistakes!",
            f"POV: You Discover {niche.title()} for the First Time"
        ]

        description = (
            f"In this video, we cover everything about {niche}.\n\n"
            f"Learn the best tips, tricks, and strategies for {niche}.\n\n"
            f"What you'll learn:\n"
            f"- Top {niche} tips\n"
            f"- Common mistakes to avoid\n"
            f"- Viral strategies that actually work\n\n"
            f"Timestamps:\n"
            f"0:00 - Hook\n"
            f"0:15 - Main Content\n"
            f"# {niche} #viral #shorts\n\n"
            f"Subscribe for more {niche} content!\n"
        )

        base_tags = [niche, f"{niche} tips", f"{niche} guide",
                     "viral", "shorts", "trending", "2026"]
        platform_tags = ["youtube shorts", "tiktok", "content creator"]
        all_tags = base_tags + platform_tags

        seo = {
            'titles': titles,
            'description': description,
            'tags': all_tags,
            'primary_title': titles[0],
            'niche': niche,
            'hashtag_block': ' '.join([f'#{tag.replace(" ", "")}' for tag in all_tags[:10]]),
            'thumbnail_text_suggestions': [
                video_title.upper()[:30],
                f"TOP {niche.upper()} TIPS",
                "YOU WON'T BELIEVE THIS",
                "WATCH THIS NOW",
                f"{niche.upper()} SECRETS"
            ]
        }

        # Save SEO
        seo_dir = self.config_loader.get_path('directories.seo_output')
        seo_dir.mkdir(parents=True, exist_ok=True)
        seo_file = seo_dir / f"seo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(seo_file, 'w', encoding='utf-8') as f:
            json.dump(seo, f, indent=2)

        logger.info(f"SEO saved to: {seo_file}")
        print(f"\n  SEO generated:")
        print(f"  Titles: {len(titles)}")
        print(f"  Tags: {len(all_tags)}")
        print(f"  Saved to: {seo_file}")

        return seo

    def generate_thumbnail_plan(
        self,
        video_title: str = None,
        niche: str = None
    ) -> Dict[str, Any]:
        """Generate a thumbnail creation plan."""
        niche = niche or self.config_loader.niche
        video_title = video_title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

        logger.info(f"Generating thumbnail plan for: {video_title}")

        thumbnail_texts = [
            video_title.upper()[:30],
            f"TOP {niche.upper()} TIPS",
            "YOU WON'T BELIEVE THIS",
            "WATCH THIS NOW",
            f"{niche.upper()} SECRETS"
        ]

        thumbnail_plan = {
            'title': video_title,
            'niche': niche,
            'text_options': thumbnail_texts,
            'primary_text': thumbnail_texts[0],
            'style_guide': {
                'font': 'Bold sans-serif (Impact, Montserrat Black)',
                'text_color': 'White with black stroke outline',
                'background': 'High-contrast frame from video',
                'composition': 'Subject on left 1/3, text on right 2/3',
                'colors': 'Saturated, high contrast, warm tones',
                'arrows_circles': 'Use red/yellow arrows to draw attention',
                'emotion': 'Use frame with strong facial expression if applicable'
            },
            'steps': [
                "1. Find the most visually striking frame in the video",
                "2. Export frame at 1280x720 resolution",
                "3. Add bold text overlay (primary text option above)",
                "4. Boost saturation and contrast",
                "5. Add red/yellow arrow or circle highlight",
                "6. Test readability at small size (mobile preview)",
                "7. Export as JPG"
            ],
            'export_path': str(THUMBNAILS_DIR / f"thumb_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
        }

        # Save thumbnail plan
        plan_file = THUMBNAILS_DIR / f"thumbnail_plan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(plan_file, 'w', encoding='utf-8') as f:
            json.dump(thumbnail_plan, f, indent=2)

        logger.info(f"Thumbnail plan saved to: {plan_file}")
        print(f"\n  Thumbnail plan generated:")
        print(f"  Primary text: {thumbnail_plan['primary_text']}")
        print(f"  Text options: {len(thumbnail_texts)}")
        print(f"  Saved to: {plan_file}")

        return thumbnail_plan

    def generate_cross_posts(
        self,
        video_title: str,
        main_idea: str,
        youtube_url: str,
        niche: str = None
    ) -> Dict[str, Any]:
        """Generate cross-post content."""
        niche = niche or self.memory_data.get('settings', {}).get('niche', 'lifestyle')
        logger.info(f"Generating cross-post content for niche: {niche}")

        posts = generate_cross_post_content(
            video_title=video_title,
            main_idea=main_idea,
            youtube_url=youtube_url,
            niche=niche
        )

        # Print summary
        generator = CrossPostGenerator(niche)
        generator.print_post_summary(posts)

        # Save to file
        cross_post_file = EXPORTS_DIR / f"crosspost_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(cross_post_file, 'w', encoding='utf-8') as f:
            f.write(generator.generate_metricool_import(posts))
            f.write("\n\n" + "=" * 60 + "\n\n")
            f.write(generator.generate_buffer_import(posts))

        logger.info(f"✓ Cross-post content saved to: {cross_post_file}")

        return posts

    def run_daily_workflow(
        self,
        video_title: str = None,
        niche: str = None,
        hook_type: str = "POV",
        upload: bool = False,
        auto_edit: bool = False
    ) -> Dict[str, Any]:
        """Execute the full daily workflow."""
        logger.info("=" * 60)
        logger.info("🚀 STARTING DAILY WORKFLOW")
        logger.info("=" * 60)

        niche = niche or self.memory_data.get('settings', {}).get('niche', 'lifestyle')
        video_title = video_title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

        results = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'niche': niche,
            'video_title': video_title,
            'auto_edited': False
        }

        # Step 1: Research
        logger.info("\n[1/5] Running trend research...")
        research = self.research_trends()
        results['research'] = research

        # Step 2: Auto-edit video (if enabled)
        if auto_edit:
            logger.info("\n[2/5] Auto-editing video with FFmpeg...")
            edited_video = self.auto_edit_video(niche)
            if edited_video:
                results['edited_video'] = edited_video
                results['auto_edited'] = True
                logger.info(f"✓ Edited video: {edited_video}")
            else:
                logger.warning("Auto-edit failed, generating manual instructions instead")
                instructions = self.generate_davinci_instructions(video_title, niche, hook_type)
                results['instructions_file'] = str(EXPORTS_DIR / f"instructions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        else:
            # Step 2: Generate instructions (manual editing)
            logger.info("\n[2/5] Generating DaVinci instructions...")
            instructions = self.generate_davinci_instructions(video_title, niche, hook_type)
            results['instructions_file'] = str(EXPORTS_DIR / f"instructions_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")

        # Step 3: Cross-post content
        logger.info("\n[3/5] Generating cross-post content...")
        main_idea = f"Learn how to create viral {niche} content with these tips!"
        youtube_url = "https://youtube.com/@yourchannel"  # Placeholder
        cross_posts = self.generate_cross_posts(video_title, main_idea, youtube_url, niche)
        results['cross_post_file'] = str(EXPORTS_DIR / f"crosspost_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")

        # Step 4: Upload (if requested)
        if upload:
            logger.info("\n[4/5] Authenticating YouTube...")
            if self.authenticate_youtube():
                # Placeholder for actual upload - would use generated video
                logger.info("📤 Uploading video...")
                # video_id = self.upload_to_youtube(...)
                logger.info("⚠️  Upload skipped - no video file in raw_footage/")
            else:
                logger.warning("⚠️  YouTube upload requires OAuth setup")
        else:
            logger.info("\n[4/5] Skipping upload (use --upload to enable)")

        # Step 5: Summary
        logger.info("\n[5/5] Daily workflow complete!")
        print("\n" + "=" * 60)
        print("📋 WORKFLOW SUMMARY")
        print("=" * 60)
        print(f"Video Title: {video_title}")
        print(f"Niche: {niche}")
        print(f"Instructions: {results.get('instructions_file')}")
        print(f"Cross-posts: {results.get('cross_post_file')}")
        print("\n⚠️  NEXT STEPS:")
        print("1. Follow instructions to edit video in DaVinci Resolve")
        print("2. Export video to exports/ folder")
        print("3. Run: python src/viral_bot.py --mode upload --video <path>")
        print("4. Schedule cross-posts via Metricool/Buffer")
        print("=" * 60 + "\n")

        return results

    def run_reflection(self) -> None:
        """Run reflection cycle."""
        logger.info("Running reflection cycle...")

        # Try to authenticate
        if self.authenticate_youtube():
            lessons = run_reflection_cycle(self.youtube_auth)
        else:
            lessons = run_reflection_cycle(None)

        print("\n✅ Reflection complete!")

    def setup_oauth(self) -> bool:
        """Initial OAuth setup flow."""
        logger.info("Starting OAuth setup...")
        print("\n" + "=" * 60)
        print("🔐 YOUTUBE OAUTH SETUP")
        print("=" * 60)
        print("""
This will open a browser window for YouTube authentication.

Steps:
1. A browser tab will open at localhost:8080
2. Sign in to your Google account
3. Grant permissions for:
   - YouTube upload
   - YouTube management
   - YouTube Analytics

The token will be saved to token_youtube.json
        """)
        print("=" * 60 + "\n")
        print("Starting OAuth flow...")

        return self.authenticate_youtube(force=True)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="YouTube Viral Content Creation Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python src/viral_bot.py --mode daily
  python src/viral_bot.py --mode daily --upload
  python src/viral_bot.py --mode reflect
  python src/viral_bot.py --mode research
  python src/viral_bot.py --mode setup
        """
    )

    parser.add_argument(
        '--mode',
        choices=['daily', 'reflect', 'research', 'setup', 'upload'],
        default='daily',
        help='Operation mode (default: daily)'
    )
    parser.add_argument(
        '--title',
        type=str,
        help='Video title for daily workflow'
    )
    parser.add_argument(
        '--niche',
        type=str,
        default='lifestyle',
        help='Content niche (gaming, tech, finance, lifestyle, etc.)'
    )
    parser.add_argument(
        '--hook',
        type=str,
        default='POV',
        help='Hook type (POV, WAIT, STOP, LIST)'
    )
    parser.add_argument(
        '--upload',
        action='store_true',
        help='Enable video upload (requires video file)'
    )
    parser.add_argument(
        '--auto-edit',
        action='store_true',
        help='Auto-edit footage into viral Short using FFmpeg'
    )
    parser.add_argument(
        '--video',
        type=str,
        help='Path to video file for upload'
    )
    parser.add_argument(
        '--force-auth',
        action='store_true',
        help='Force re-authentication'
    )

    args = parser.parse_args()

    # Initialize bot
    bot = ViralBot()

    # Route to appropriate mode
    if args.mode == 'setup':
        success = bot.setup_oauth()
        sys.exit(0 if success else 1)

    elif args.mode == 'research':
        bot.research_trends()

    elif args.mode == 'reflect':
        bot.run_reflection()

    elif args.mode == 'upload':
        if not args.video:
            print("Error: --video required for upload mode")
            sys.exit(1)
        bot.authenticate_youtube(force=args.force_auth)

    elif args.mode == 'daily':
        bot.run_daily_workflow(
            video_title=args.title,
            niche=args.niche,
            hook_type=args.hook,
            upload=args.upload,
            auto_edit=args.auto_edit
        )


if __name__ == '__main__':
    main()