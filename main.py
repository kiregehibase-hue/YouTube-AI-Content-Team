#!/usr/bin/env python3
"""
YouTube Viral Bot - Main Entry Point
Clean CLI interface for the automated viral content creation bot.

Usage:
    python main.py run --niche lifestyle --title "My Video" --hook POV
    python main.py run --resume
    python main.py research
    python main.py script --title "Cool Video" --hook WAIT
    python main.py seo --title "Cool Video" --niche tech
    python main.py thumbnail --title "Cool Video"
    python main.py reflect
    python main.py setup
"""

import os
import sys
import io
import argparse
from pathlib import Path
from datetime import datetime

# Fix Windows console encoding for emojis and special characters
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add src to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT / 'src'))

from loguru import logger
from config_loader import ConfigLoader, get_config

# Configure logging
LOG_DIR = PROJECT_ROOT / 'logs'
LOG_DIR.mkdir(exist_ok=True)
logger.add(
    LOG_DIR / f"viral_bot_{datetime.now().strftime('%Y%m%d')}.log",
    rotation="1 day",
    retention="7 days",
    level="INFO"
)
logger.add(sys.stderr, level="INFO")


def cmd_run(args):
    """Run the full pipeline."""
    from pipeline import run_pipeline

    config = get_config()
    niche = args.niche or config.niche

    run_pipeline(
        niche=niche,
        title=args.title,
        hook_type=args.hook,
        auto_edit=args.auto_edit,
        upload=args.upload,
        resume=args.resume
    )


def cmd_research(args):
    """Run trend research only."""
    from pipeline import Pipeline

    config = get_config()
    niche = args.niche or config.niche

    pipeline = Pipeline(niche=niche, title=args.title or "Research Run")
    result = pipeline.step_research()

    print(f"\nResearch complete. Saved to exports/")


def cmd_script(args):
    """Generate a video script."""
    from pipeline import Pipeline

    config = get_config()
    niche = args.niche or config.niche
    title = args.title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

    pipeline = Pipeline(niche=niche, title=title, hook_type=args.hook)

    # Run research first so the Script Writer can use its results.
    research_result = pipeline.step_research()
    pipeline.results["research"] = research_result

    result = pipeline.step_script()

    print(f"\nScript generated and saved to scripts/")


def cmd_seo(args):
    """Generate SEO assets (titles, descriptions, tags)."""
    from pipeline import Pipeline

    config = get_config()
    niche = args.niche or config.niche
    title = args.title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

    pipeline = Pipeline(niche=niche, title=title)
    result = pipeline.step_seo()

    print(f"\nSEO assets generated:")
    print(f"  Titles: {len(result.get('titles', []))}")
    print(f"  Tags: {len(result.get('tags', []))}")
    print(f"  Saved to seo/")


def cmd_thumbnail(args):
    """Generate a thumbnail plan."""
    from pipeline import Pipeline

    config = get_config()
    niche = args.niche or config.niche
    title = args.title or f"Viral {niche.title()} Content - {datetime.now().strftime('%Y-%m-%d')}"

    pipeline = Pipeline(niche=niche, title=title)
    result = pipeline.step_thumbnail()

    print(f"\nThumbnail plan generated:")
    print(f"  Primary text: {result.get('primary_text', 'N/A')}")
    print(f"  Saved to thumbnails/")


def cmd_reflect(args):
    """Run the reflection cycle."""
    from reflection import run_reflection_cycle
    from youtube_auth import YouTubeAuth

    config = get_config()
    oauth_paths = config.get_oauth_paths()

    # Try to authenticate
    try:
        auth = YouTubeAuth(
            client_secrets=oauth_paths['client_secrets'],
            token_file=oauth_paths['token_file']
        )
        if auth.authenticate():
            logger.info("YouTube authenticated for reflection")
            lessons = run_reflection_cycle(auth)
        else:
            logger.warning("YouTube auth failed, running reflection without analytics")
            lessons = run_reflection_cycle(None)
    except Exception as e:
        logger.warning(f"Could not authenticate: {e}. Running reflection without analytics.")
        lessons = run_reflection_cycle(None)

    print(f"\nReflection complete. Generated {len(lessons)} lessons.")


def cmd_shorts(args):
    """Auto-generate Shorts from a long video."""
    from auto_shorts import AutoShortsEngine

    video = args.video
    if not video:
        # Try to find a video in raw_footage
        footage_dir = PROJECT_ROOT / 'raw_footage'
        videos = list(footage_dir.glob('*.mp4')) + list(footage_dir.glob('*.mkv'))
        if videos:
            video = str(max(videos, key=lambda p: p.stat().st_mtime))
            print(f"  Using: {video}")
        else:
            print("  Error: No video found. Use --video <path>")
            sys.exit(1)

    engine = AutoShortsEngine()
    shorts = engine.create_shorts(
        video_path=video,
        count=args.count,
        game_name=args.game or "",
        channel_name=args.channel or "",
        upload=args.upload,
    )

    print(f"\n  Created {len(shorts)} Shorts:")
    for i, s in enumerate(shorts, 1):
        print(f"    {i}. {s.title}")
        print(f"       {s.file_path}")


def cmd_remotion_edit(args):
    """Run the Remotion editing pipeline (analyze -> condense -> compose -> shorts)."""
    from pipeline import Pipeline

    config = get_config()
    niche = args.niche or config.niche

    pipeline = Pipeline(
        niche=niche,
        title=args.title or "Reanimal Part 2",
        hook_type=args.hook,
        auto_edit=True,
        upload=args.upload,
    )

    # Run only the Remotion-related steps
    results = {}
    steps = ['analyze', 'condense', 'remotion_edit', 'remotion_shorts']

    if args.seo:
        steps.insert(0, 'seo')
    if args.thumbnail:
        steps.extend(['thumbnail'])

    for step_name in steps:
        print(f"\n{'='*50}")
        print(f"Running: {step_name}")
        print(f"{'='*50}")

        step_func = getattr(pipeline, f'step_{step_name}', None)
        if step_func:
            result = step_func()
            pipeline.results[step_name] = result
            pipeline._save_state(step_name, result)
            results[step_name] = result

            if 'error' in result:
                print(f"Error in {step_name}: {result['error']}")
                if not args.continue_on_error:
                    break

    # Print summary
    print(f"\n{'='*50}")
    print("REMOTION PIPELINE COMPLETE")
    print(f"{'='*50}")

    if 'remotion_edit' in results and results['remotion_edit'].get('longform_video'):
        print(f"Long-form: {results['remotion_edit']['longform_video']}")

    if 'remotion_shorts' in results:
        shorts = results['remotion_shorts'].get('shorts', [])
        print(f"Shorts: {len(shorts)} created")
        for s in shorts:
            print(f"  - {s}")

    if 'seo' in results:
        seo = results['seo']
        if seo.get('best_title'):
            print(f"\nBest title: {seo['best_title']}")

    if 'thumbnail' in results:
        print(f"\nThumbnail plan saved to exports/")

    return results


def cmd_comments(args):
    """Comment engagement bot - auto-reply to comments."""
    from youtube_auth import YouTubeAuth
    from comment_bot import CommentBot

    config = get_config()
    oauth_paths = config.get_oauth_paths()

    auth = YouTubeAuth(
        client_secrets=oauth_paths['client_secrets'],
        token_file=oauth_paths['token_file']
    )
    if not auth.authenticate():
        print("  Auth failed. Run: python main.py setup")
        sys.exit(1)

    bot = CommentBot(auth)

    if args.reply_all:
        bot.reply_to_all_unreplied()
    elif args.watch:
        bot.watch_comments(interval=args.interval, max_cycles=args.cycles)
    elif args.stats:
        bot.show_stats()
    elif args.boost:
        if args.own_only:
            bot.boost_own_videos()
        elif args.niche_only:
            bot.boost_niche_engagement()
        else:
            bot.full_engagement_boost()
    else:
        bot.reply_to_all_unreplied()


def cmd_push(args):
    """Batch Shorts push: folder of videos -> YouTube Shorts + TikTok cross-post."""
    from push_pipeline import PushPipeline

    config = get_config()
    niche = args.niche or config.niche

    pipeline = PushPipeline(
        shorts_per_video=args.shorts_per_video,
        tiktok_enabled=args.tiktok,
        dry_run=args.dry_run,
        privacy=args.privacy,
        category_id=config.get('push.default_category_id', '24'),
        niche=niche,
        min_duration=args.min_duration,
        max_duration=args.max_duration,
        tiktok_headless=not args.headed,
    )
    pipeline.run(args.folder)


def cmd_tiktok(args):
    """TikTok CLI: setup, check session, or upload a video."""
    from tiktok_uploader import TikTokUploader

    uploader = TikTokUploader(headless=not args.headed)

    if args.setup:
        if uploader.setup():
            print("TikTok session saved! You can now upload via pipeline or CLI.")
        else:
            print("Setup failed.")
        return

    if args.check:
        if uploader.is_logged_in():
            print("TikTok session is valid.")
        else:
            print("Session expired or missing. Run: python main.py tiktok --setup")
        return

    if args.video:
        hashtags = [h.strip() for h in args.hashtags.split(",") if h.strip()] if args.hashtags else []
        result = uploader.upload_video(
            video_path=args.video,
            caption=args.caption or "",
            hashtags=hashtags,
            privacy=args.privacy,
        )
        if result.success:
            print(f"Uploaded: {result.video_url}")
        else:
            print(f"Failed: {result.error}")
        return

    print("Use --setup, --check, or --video <path>")


def cmd_wide_push(args):
    """Wide-scale push: Shorts variants + cross-platform captions + engagement comments."""
    from wide_scale_push import WideScalePushEngine

    video_id = args.video_id
    title = args.title or "Viral Video"
    description = args.description or ""
    raw_footage = args.footage or "reanimal_part2.mp4"
    niche = args.niche or "gaming"
    num_shorts = args.shorts or 30

    engine = WideScalePushEngine()

    results = engine.run_full_push(
        main_video_id=video_id,
        title=title,
        description=description,
        raw_footage_path=raw_footage,
        niche=niche,
        num_shorts=num_shorts,
    )

    print(f"\n{'=' * 60}")
    print("WIDE-SCALE PUSH COMPLETE")
    print(f"{'=' * 60}")
    print(f"  Video: https://youtube.com/watch?v={video_id}")
    print(f"  Shorts variants: {results['shorts_variants']}")
    print(f"  Platforms: {results['platforms']}")
    print(f"  Shorts instructions: {results['shorts_instructions']}")
    print(f"  Platform captions: {results['captions_file']}")
    print(f"{'=' * 60}")


def cmd_setup(args):
    """Run initial OAuth setup."""
    from youtube_auth import YouTubeAuth

    config = get_config()
    oauth_paths = config.get_oauth_paths()

    print("\n" + "=" * 60)
    print("  YOUTUBE OAUTH SETUP")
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

  The token will be saved to your configured token file.
    """)
    print("=" * 60 + "\n")

    try:
        auth = YouTubeAuth(
            client_secrets=oauth_paths['client_secrets'],
            token_file=oauth_paths['token_file']
        )
        success = auth.authenticate(force_refresh=True)

        if success:
            print("\n  OAuth setup complete! Token saved.")
            logger.info("OAuth setup successful")
        else:
            print("\n  OAuth setup failed. Check your client secrets file.")
            logger.error("OAuth setup failed")
            sys.exit(1)
    except FileNotFoundError as e:
        print(f"\n  Error: {e}")
        print(f"  Place your youtube_client_secret.json in: {PROJECT_ROOT}")
        sys.exit(1)
    except Exception as e:
        print(f"\n  Setup failed: {e}")
        logger.error(f"OAuth setup error: {e}")
        sys.exit(1)


def main():
    """Main CLI entry point."""
    # Load config to get available niches
    config = get_config()
    available_niches = config.available_niches

    parser = argparse.ArgumentParser(
        prog='main.py',
        description="YouTube Viral Content Creation Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Commands:
  run            Run the full automated pipeline (research -> upload)
  research       Run trend research only
  script         Generate a video script
  seo            Generate SEO assets (titles, descriptions, tags)
  thumbnail      Generate a thumbnail plan
  reflect        Run reflection cycle (analytics + lessons)
  setup          Set up YouTube OAuth authentication
  shorts         Auto-generate Shorts from a long video
  comments       Comment engagement bot - auto-reply to comments
  push           Batch Shorts: folder -> YouTube + TikTok
  tiktok         TikTok: setup, check session, or upload a video
  wide-push      Legacy wide-scale push (by video ID)
  remotion-edit  Edit video with Remotion (long-form + shorts)

Available niches: {', '.join(available_niches)}

Global flags:
  --grok-key KEY   Set Grok/xAI API key (or use XAI_API_KEY env var)
  --no-ai          Disable AI, use templates only

Examples:
  python main.py --grok-key xai-abc123 run --niche gaming --hook POV
  python main.py run --niche lifestyle --title "Day in My Life" --hook POV
  python main.py --no-ai run --niche tech --auto-edit
  python main.py research --niche gaming
  python main.py script --title "5 Money Tips" --hook LIST --niche finance
        """
    )

    # Global flags
    parser.add_argument('--grok-key', type=str, default=None,
                        help='Grok/xAI API key (or set XAI_API_KEY env var)')
    parser.add_argument('--no-ai', action='store_true',
                        help='Disable AI generation, use templates only')

    subparsers = parser.add_subparsers(dest='command', help='Command to run')

    # ── run command ──
    run_parser = subparsers.add_parser('run', help='Run the full automated pipeline')
    run_parser.add_argument('--niche', type=str, default=None,
                            help=f'Content niche (default from config: {config.niche})')
    run_parser.add_argument('--title', type=str, default=None,
                            help='Video title')
    run_parser.add_argument('--hook', type=str, default='POV',
                            choices=['POV', 'WAIT', 'STOP', 'LIST', 'TRANSFORMATION'],
                            help='Hook type (default: POV)')
    run_parser.add_argument('--auto-edit', action='store_true',
                            help='Auto-edit footage with FFmpeg instead of DaVinci instructions')
    run_parser.add_argument('--upload', action='store_true',
                            help='Upload to YouTube after editing')
    run_parser.add_argument('--resume', action='store_true',
                            help='Resume pipeline from last completed step')

    # ── research command ──
    research_parser = subparsers.add_parser('research', help='Run trend research')
    research_parser.add_argument('--niche', type=str, default=None, help='Content niche')
    research_parser.add_argument('--title', type=str, default=None, help='Video title for context')

    # ── script command ──
    script_parser = subparsers.add_parser('script', help='Generate a video script')
    script_parser.add_argument('--title', type=str, default=None, help='Video title')
    script_parser.add_argument('--niche', type=str, default=None, help='Content niche')
    script_parser.add_argument('--hook', type=str, default='POV',
                               choices=['POV', 'WAIT', 'STOP', 'LIST', 'TRANSFORMATION'],
                               help='Hook type (default: POV)')

    # ── seo command ──
    seo_parser = subparsers.add_parser('seo', help='Generate SEO assets')
    seo_parser.add_argument('--title', type=str, default=None, help='Video title')
    seo_parser.add_argument('--niche', type=str, default=None, help='Content niche')

    # ── thumbnail command ──
    thumb_parser = subparsers.add_parser('thumbnail', help='Generate thumbnail plan')
    thumb_parser.add_argument('--title', type=str, default=None, help='Video title')
    thumb_parser.add_argument('--niche', type=str, default=None, help='Content niche')

    # ── reflect command ──
    subparsers.add_parser('reflect', help='Run reflection cycle (analytics + lessons)')

    # ── setup command ──
    subparsers.add_parser('setup', help='Set up YouTube OAuth authentication')

    # ── shorts command ──
    shorts_parser = subparsers.add_parser('shorts', help='Auto-generate Shorts from a long video')
    shorts_parser.add_argument('--video', type=str, default=None, help='Path to source video (auto-detects from raw_footage)')
    shorts_parser.add_argument('--count', type=int, default=5, help='Number of Shorts to create (default: 5)')
    shorts_parser.add_argument('--game', type=str, default=None, help='Game name for titles/tags')
    shorts_parser.add_argument('--channel', type=str, default=None, help='Channel name')
    shorts_parser.add_argument('--upload', action='store_true', help='Upload Shorts to YouTube')

    # ── comments command ──
    comments_parser = subparsers.add_parser('comments', help='Comment engagement bot - auto-reply to comments')
    comments_parser.add_argument('--reply-all', action='store_true', help='Reply to all existing unreplied comments')
    comments_parser.add_argument('--watch', action='store_true', help='Watch for new comments and auto-reply')
    comments_parser.add_argument('--stats', action='store_true', help='Show engagement statistics')
    comments_parser.add_argument('--boost', action='store_true', help='Boost engagement by commenting on niche + own videos')
    comments_parser.add_argument('--niche-only', action='store_true', help='Only comment on niche videos (with --boost)')
    comments_parser.add_argument('--own-only', action='store_true', help='Only comment on own videos (with --boost)')
    comments_parser.add_argument('--interval', type=int, default=60, help='Watch interval in seconds (default: 60)')
    comments_parser.add_argument('--cycles', type=int, default=0, help='Max watch cycles (0=infinite)')

    # ── push command (batch Shorts from folder) ──
    push_parser = subparsers.add_parser('push', help='Batch Shorts: folder -> YouTube + TikTok')
    push_parser.add_argument('folder', type=str, help='Folder containing raw video files')
    push_parser.add_argument('--shorts-per-video', type=int, default=3, help='Shorts per source video (default: 3)')
    push_parser.add_argument('--tiktok', action='store_true', help='Also cross-post to TikTok')
    push_parser.add_argument('--privacy', type=str, default='public', choices=['public', 'private', 'unlisted'], help='YouTube privacy (default: public)')
    push_parser.add_argument('--dry-run', action='store_true', help='Show plan without uploading')
    push_parser.add_argument('--niche', '-n', type=str, default=None, help='Content niche for captions/tags')
    push_parser.add_argument('--min-duration', type=float, default=15.0, help='Min highlight duration (seconds)')
    push_parser.add_argument('--max-duration', type=float, default=60.0, help='Max highlight duration (seconds)')
    push_parser.add_argument('--headed', action='store_true', help='Show browser window for TikTok')

    # ── tiktok command ──
    tiktok_parser = subparsers.add_parser('tiktok', help='TikTok: setup, check session, or upload')
    tiktok_parser.add_argument('--setup', action='store_true', help='Save TikTok login session')
    tiktok_parser.add_argument('--check', action='store_true', help='Verify saved session')
    tiktok_parser.add_argument('--video', type=str, help='Video file to upload')
    tiktok_parser.add_argument('--caption', type=str, default='', help='Caption text')
    tiktok_parser.add_argument('--hashtags', type=str, default='', help='Comma-separated hashtags')
    tiktok_parser.add_argument('--privacy', type=str, default='public', choices=['public', 'friends', 'private'])
    tiktok_parser.add_argument('--headed', action='store_true', help='Show browser window')

    # ── wide-push command (legacy) ──
    wide_push_parser = subparsers.add_parser('wide-push', help='Legacy wide-scale push: video ID -> Shorts + captions')
    wide_push_parser.add_argument('video_id', type=str, help='YouTube video ID to push')
    wide_push_parser.add_argument('--title', '-t', type=str, default=None, help='Video title')
    wide_push_parser.add_argument('--description', '-d', type=str, default="", help='Video description')
    wide_push_parser.add_argument('--footage', '-f', type=str, default=None, help='Raw footage filename')
    wide_push_parser.add_argument('--niche', '-n', type=str, default=None, help='Content niche')
    wide_push_parser.add_argument('--shorts', '-s', type=int, default=30, help='Number of Shorts variants (default: 30)')

    # ── remotion-edit command ──
    parser_remotion = subparsers.add_parser('remotion-edit', help='Edit video with Remotion (long-form + shorts)')
    parser_remotion.add_argument('--video', '-v', type=str, default=None, help='Path to source video (auto-detects from raw_footage/)')
    parser_remotion.add_argument('--title', '-t', type=str, default=None, help='Video title')
    parser_remotion.add_argument('--niche', '-n', type=str, default=None, help='Content niche')
    parser_remotion.add_argument('--hook', type=str, default='WAIT', help='Hook type (default: WAIT)')
    parser_remotion.add_argument('--upload', action='store_true', help='Upload to YouTube after rendering')
    parser_remotion.add_argument('--seo', action='store_true', help='Include SEO generation')
    parser_remotion.add_argument('--thumbnail', action='store_true', help='Include thumbnail plan')
    parser_remotion.add_argument('--continue-on-error', action='store_true', help='Continue pipeline on step failure')
    parser_remotion.set_defaults(func=cmd_remotion_edit)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    # Apply global AI settings
    if args.grok_key:
        os.environ['XAI_API_KEY'] = args.grok_key
        os.environ['GROK_API_KEY'] = args.grok_key
        logger.info("Grok API key set from CLI argument")
    if args.no_ai:
        cfg = get_config()
        cfg._data.setdefault('ai', {})['enabled'] = False
        try:
            from ai_integration import reset_ai_client
            reset_ai_client()
        except ImportError:
            pass
        logger.info("AI generation disabled via --no-ai flag")

    # Route to command handlers
    commands = {
        'run': cmd_run,
        'research': cmd_research,
        'script': cmd_script,
        'seo': cmd_seo,
        'thumbnail': cmd_thumbnail,
        'reflect': cmd_reflect,
        'setup': cmd_setup,
        'shorts': cmd_shorts,
        'comments': cmd_comments,
        'push': cmd_push,
        'tiktok': cmd_tiktok,
        'wide-push': cmd_wide_push,
        'remotion-edit': cmd_remotion_edit,
    }

    handler = commands.get(args.command)
    if handler:
        handler(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()
