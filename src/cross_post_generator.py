"""
Cross-Post Generator
Generates platform-specific captions, hashtags, and posting schedules
for TikTok, Instagram Reels, Facebook, X (Twitter), and LinkedIn.
Designed to work with free tools like Metricool or Buffer.
"""

import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent

# Best posting times by platform (local time)
POSTING_SCHEDULE = {
    'youtube': {
        'best_times': ['15:00', '16:00', '17:00', '21:00', '22:00'],
        'timezone': 'local',
        'notes': 'Peak commute + evening scroll'
    },
    'tiktok': {
        'best_times': ['12:00', '13:00', '19:00', '20:00', '21:00', '22:00'],
        'timezone': 'local',
        'notes': 'Lunch break + evening scroll'
    },
    'instagram': {
        'best_times': ['09:00', '10:00', '11:00', '19:00', '20:00', '21:00'],
        'timezone': 'local',
        'notes': 'Morning + evening prime time'
    },
    'facebook': {
        'best_times': ['13:00', '14:00', '15:00', '16:00'],
        'timezone': 'local',
        'notes': 'Afternoon engagement peak'
    },
    'x': {
        'best_times': ['09:00', '10:00', '11:00', '17:00', '18:00', '19:00'],
        'timezone': 'local',
        'notes': 'Morning news + commute'
    },
    'linkedin': {
        'best_times': ['08:00', '09:00', '10:00', '12:00'],
        'timezone': 'local',
        'notes': 'Professional hours'
    }
}

# Platform-specific caption length limits
CAPTION_LIMITS = {
    'youtube': {'max': 5000, 'optimal': 200},
    'tiktok': {'max': 2200, 'optimal': 150},
    'instagram': {'max': 2200, 'optimal': 150},
    'facebook': {'max': 63206, 'optimal': 80},
    'x': {'max': 280, 'optimal': 200},
    'linkedin': {'max': 3000, 'optimal': 150}
}

# Hashtag recommendations
NICHE_HASHTAGS = {
    'gaming': ['#gaming', '#gamer', '#playstation', '#xbox', '#pcgaming', '#gamingcommunity',
               '#videogames', '#gaminglife', '#esports', '#streaming'],
    'tech': ['#tech', '#technology', '#innovation', '#technews', '#gadgets', '#ai',
             '#futuretech', '#startup', '#engineering', '#coding'],
    'finance': ['#finance', '#investing', '#money', '#cryptocurrency', '#stocks',
                '#wealth', '#financialfreedom', '#entrepreneur', '#business', '#moneytips'],
    'lifestyle': ['#lifestyle', '#life', '#motivation', '#inspiration', '#success',
                  '#mindset', '#goals', '#hustle', '#daily', '#viral'],
    'education': ['#education', '#learning', '#knowledge', '#tutorial', '#howto',
                  '#study', '#skills', '#career', '#growth', '#teaching'],
    'entertainment': ['#entertainment', '#viral', '#trending', '#funny', '#comedy',
                      '#memes', '#fun', '#humor', '#laugh', '#contentcreator']
}


@dataclass
class PostContent:
    """Represents generated post content for a platform."""
    platform: str
    caption: str
    hashtags: List[str]
    scheduled_time: str
    content_warnings: Optional[str] = None


class CrossPostGenerator:
    """Generates platform-optimized content for cross-posting."""

    def __init__(self, niche: str = 'lifestyle'):
        self.niche = niche
        self.niche_hashtags = NICHE_HASHTAGS.get(niche, NICHE_HASHTAGS['lifestyle'])

    def generate_all_posts(
        self,
        video_title: str,
        main_idea: str,
        youtube_url: str,
        platforms: List[str] = None
    ) -> Dict[str, PostContent]:
        """Generate post content for all specified platforms."""
        if platforms is None:
            platforms = ['tiktok', 'instagram', 'facebook', 'x', 'linkedin']

        posts = {}

        for platform in platforms:
            try:
                post = self._generate_platform_post(
                    platform, video_title, main_idea, youtube_url
                )
                posts[platform] = post
            except Exception as e:
                logger.error(f"Failed to generate {platform} post: {e}")

        return posts

    def _generate_platform_post(
        self,
        platform: str,
        video_title: str,
        main_idea: str,
        youtube_url: str
    ) -> PostContent:
        """Generate optimized post for a specific platform."""
        caption_methods = {
            'tiktok': self._tiktok_caption,
            'instagram': self._instagram_caption,
            'facebook': self._facebook_caption,
            'x': self._x_caption,
            'linkedin': self._linkedin_caption
        }

        caption_func = caption_methods.get(platform, self._default_caption)
        caption = caption_func(video_title, main_idea, youtube_url)

        hashtags = self._generate_hashtags(platform)
        scheduled_time = self._get_best_post_time(platform)

        return PostContent(
            platform=platform,
            caption=caption,
            hashtags=hashtags,
            scheduled_time=scheduled_time
        )

    def _tiktok_caption(self, title: str, idea: str, url: str) -> str:
        """TikTok-specific caption (trendy, emoji-heavy)."""
        lines = [
            "⚡️ " + title.upper(),
            "",
            idea,
            "",
            "Watch the full video 👆",
            "",
            "🔔 Turn on notifications!",
            "",
            f"Link in bio ↗️"
        ]
        return '\n'.join(lines)

    def _instagram_caption(self, title: str, idea: str, url: str) -> str:
        """Instagram-specific caption (story-style)."""
        lines = [
            "💫 " + title,
            "",
            idea[:200],
            "",
            "👆 Tap to watch the full video!",
            "",
            "Double tap if you agree ❤️",
            "",
            "Follow for more 🔥"
        ]
        return '\n'.join(lines)

    def _facebook_caption(self, title: str, idea: str, url: str) -> str:
        """Facebook-specific caption (conversational)."""
        lines = [
            "This is " + title,
            "",
            idea,
            "",
            "Watch the full video here:",
            url,
            "",
            "Let me know your thoughts in the comments!",
            "",
            "#viral #trending #mustwatch"
        ]
        return '\n'.join(lines)

    def _x_caption(self, title: str, idea: str, url: str) -> str:
        """X/Twitter-specific caption (concise)."""
        # Need to fit in 280 chars
        truncated_idea = idea[:100] + "..." if len(idea) > 100 else idea
        return f"🔥 {title}\n\n{truncated_idea}\n\nWatch: {url}\n\n#viral #trending"

    def _linkedin_caption(self, title: str, idea: str, url: str) -> str:
        """LinkedIn-specific caption (professional)."""
        lines = [
            "🎯 " + title,
            "",
            idea,
            "",
            "Here's the full breakdown:",
            url,
            "",
            "What are your thoughts? Let's discuss in the comments.",
            "",
            "#ProfessionalDevelopment #IndustryInsights #Trending"
        ]
        return '\n'.join(lines)

    def _default_caption(self, title: str, idea: str, url: str) -> str:
        """Default caption for unrecognized platforms."""
        return f"{title}\n\n{idea}\n\nWatch: {url}"

    def _generate_hashtags(self, platform: str) -> List[str]:
        """Generate platform-appropriate hashtags."""
        base_tags = self.niche_hashtags[:5].copy()

        # Add platform-specific tags
        platform_tags = {
            'tiktok': ['#tiktok', '#fyp', '#viral'],
            'instagram': ['#instagram', '#reels', '#explore'],
            'facebook': ['#facebook', '#viralvideo'],
            'x': ['#twitter', '#viral', '#trending'],
            'linkedin': ['#linkedin', '#professional', '#career']
        }

        extra = platform_tags.get(platform, [])
        all_tags = base_tags + extra

        # Limit based on platform (some penalize too many hashtags)
        limits = {'x': 3, 'linkedin': 5, 'facebook': 5}
        max_tags = limits.get(platform, 10)

        return all_tags[:max_tags]

    def _get_best_post_time(self, platform: str) -> str:
        """Get optimal posting time for platform."""
        schedule = POSTING_SCHEDULE.get(platform, POSTING_SCHEDULE['tiktok'])
        # Return first best time (simplified - could calculate based on current time)
        return schedule['best_times'][0]

    def generate_metricool_import(
        self,
        posts: Dict[str, PostContent]
    ) -> str:
        """Generate ready-to-import format for Metricool (CSV-like)."""
        output = [
            "# METRICOOL IMPORT FORMAT",
            "# Platform | Date | Time | Caption | Hashtags | Media URL",
            "# Copy and paste into Metricool's bulk scheduler",
            ""
        ]

        for platform, post in posts.items():
            date_tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            hashtags_str = ' '.join(post.hashtags)

            output.append(f"{platform.upper()} | {date_tomorrow} | {post.scheduled_time} | "
                         f"{post.caption} | {hashtags_str} | [YOUR_VIDEO_URL]")

        return '\n'.join(output)

    def generate_buffer_import(
        self,
        posts: Dict[str, PostContent]
    ) -> str:
        """Generate ready-to-import format for Buffer."""
        default_post = PostContent('default', '', [], '')
        output = []

        output.append("# BUFFER IMPORT FORMAT")
        output.append("# For each platform, create a post in Buffer with:")
        output.append("")

        # TikTok
        tiktok = posts.get('tiktok', default_post)
        output.append("# === TIKTOK ===")
        output.append(tiktok.caption + "\n\n" + " ".join(tiktok.hashtags))

        # Instagram
        instagram = posts.get('instagram', default_post)
        output.append("")
        output.append("# === INSTAGRAM ===")
        output.append(instagram.caption + "\n\n" + " ".join(instagram.hashtags))

        # Facebook
        facebook = posts.get('facebook', default_post)
        output.append("")
        output.append("# === FACEBOOK ===")
        output.append(facebook.caption + "\n\n" + " ".join(facebook.hashtags))

        # X/Twitter
        x_post = posts.get('x', default_post)
        output.append("")
        output.append("# === X/TWITTER ===")
        output.append(x_post.caption + "\n\n" + " ".join(x_post.hashtags))

        # LinkedIn
        linkedin = posts.get('linkedin', default_post)
        output.append("")
        output.append("# === LINKEDIN ===")
        output.append(linkedin.caption + "\n\n" + " ".join(linkedin.hashtags))

        return '\n'.join(output)

    def print_post_summary(self, posts: Dict[str, PostContent]) -> None:
        """Pretty print all generated posts."""
        print("\n" + "=" * 60)
        print("📱 CROSS-POST CONTENT GENERATED")
        print("=" * 60)

        for platform, post in posts.items():
            print(f"\n📺 {platform.upper()}")
            print("-" * 40)
            print(f"Time: {post.scheduled_time}")
            print(f"\nCaption:\n{post.caption}")
            print(f"\nHashtags: {' '.join(post.hashtags)}")

        print("\n" + "=" * 60)
        print("📅 POSTING SCHEDULE")
        print("=" * 60)

        for platform, schedule in POSTING_SCHEDULE.items():
            if platform in posts:
                print(f"{platform}: {', '.join(schedule['best_times'])} ({schedule['notes']})")

        print("\n" + "=" * 60)
        print("🔧 IMPORT INSTRUCTIONS")
        print("=" * 60)
        print("1. Upload your video to each platform manually")
        print("2. Or use Metricool Free: https://metricool.com")
        print("3. Or use Buffer Free: https://buffer.com")
        print("4. Copy captions + hashtags, schedule at optimal times")
        print("=" * 60 + "\n")


def generate_cross_post_content(
    video_title: str,
    main_idea: str,
    youtube_url: str,
    niche: str = 'lifestyle',
    platforms: List[str] = None
) -> Dict[str, PostContent]:
    """Factory function to generate all cross-post content."""
    generator = CrossPostGenerator(niche)
    return generator.generate_all_posts(video_title, main_idea, youtube_url, platforms)