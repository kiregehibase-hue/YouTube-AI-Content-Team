"""
Reflection Module
Pulls YouTube analytics after 24-48h, compares KPIs to benchmarks,
and updates viral_strategy.md with learned lessons.
"""

import os
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
MEMORY_DIR = PROJECT_ROOT / 'memory'
STRATEGY_FILE = PROJECT_ROOT / 'viral_strategy.md'
LOG_FILE = MEMORY_DIR / 'bot_memory_log.json'

# Performance benchmarks from strategy
BENCHMARKS = {
    'ctr': {'good': 5.0, 'viral': 10.0},
    'avg_watch_pct': {'good': 50.0, 'viral': 70.0},
    'engagement_rate': {'good': 3.0, 'viral': 8.0},
    'shorts_views': {'good': 1000, 'viral': 100000}
}


@dataclass
class PostAnalytics:
    """Analytics data for a single post."""
    post_id: str
    video_id: str
    platform: str
    upload_date: str
    views: int = 0
    watch_time_minutes: float = 0.0
    avg_view_duration: float = 0.0
    likes: int = 0
    comments: int = 0
    subscribers_gained: int = 0
    ctr: float = 0.0
    avg_watch_pct: float = 0.0


@dataclass
class ReflectionLesson:
    """A lesson learned from reflection."""
    date: str
    post_id: str
    metric_improved: str
    lesson: str
    action_taken: str


class ReflectionModule:
    """Handles analytics, reflection, and strategy updates."""

    def __init__(self, memory_log_path: Path = None, strategy_path: Path = None):
        self.memory_log_path = memory_log_path or LOG_FILE
        self.strategy_path = strategy_path or STRATEGY_FILE
        self.memory_data = self._load_memory()

    def _load_memory(self) -> Dict[str, Any]:
        """Load memory log from JSON file."""
        if self.memory_log_path.exists():
            with open(self.memory_log_path, 'r') as f:
                return json.load(f)
        return {
            'version': '1.0',
            'created': datetime.now().strftime('%Y-%m-%d'),
            'last_updated': datetime.now().strftime('%Y-%m-%d'),
            'posts': [],
            'analytics_history': [],
            'reflection_log': []
        }

    def _save_memory(self) -> None:
        """Save memory log to JSON file."""
        self.memory_data['last_updated'] = datetime.now().strftime('%Y-%m-%d')
        with open(self.memory_log_path, 'w') as f:
            json.dump(self.memory_data, f, indent=2)

    def get_posts_ready_for_reflection(self, hours_wait: int = 24) -> List[Dict[str, Any]]:
        """Get posts that are ready for analytics reflection."""
        now = datetime.now()
        ready_posts = []

        for post in self.memory_data.get('posts', []):
            upload_date = datetime.strptime(post.get('upload_date', ''), '%Y-%m-%d')
            hours_since_upload = (now - upload_date).total_seconds() / 3600

            if hours_since_upload >= hours_wait:
                # Check if already reflected
                already_reflected = any(
                    r.get('post_id') == post.get('id')
                    for r in self.memory_data.get('reflection_log', [])
                )
                if not already_reflected:
                    ready_posts.append(post)

        return ready_posts

    def analyze_post(self, post_data: Dict[str, Any], analytics: Dict[str, Any]) -> PostAnalytics:
        """Analyze a post and calculate KPIs."""
        views = analytics.get('views', 0)
        watch_time = analytics.get('estimated_minutes_watched', 0)
        avg_duration = analytics.get('average_view_duration', 0)
        likes = analytics.get('likes', 0)
        comments = analytics.get('comments', 0)
        subs = analytics.get('subscribers_gained', 0)

        # Calculate derived metrics
        avg_watch_pct = (avg_duration / 60 / (post_data.get('duration_sec', 600) / 60) * 100) if post_data.get('duration_sec') else 0

        # Estimate CTR (YouTube doesn't give exact CTR in basic analytics)
        # Using impressions proxy if available, otherwise use a placeholder
        ctr = 0.0  # Would need impression data for real CTR

        # Engagement rate: (likes + comments) / views * 100
        engagement_rate = ((likes + comments) / views * 100) if views > 0 else 0

        return PostAnalytics(
            post_id=post_data.get('id', ''),
            video_id=post_data.get('youtube_id', ''),
            platform='youtube',
            upload_date=post_data.get('upload_date', ''),
            views=views,
            watch_time_minutes=watch_time,
            avg_view_duration=avg_duration,
            likes=likes,
            comments=comments,
            subscribers_gained=subs,
            ctr=ctr,
            avg_watch_pct=avg_watch_pct
        )

    def compare_to_benchmarks(self, analytics: PostAnalytics) -> Dict[str, Any]:
        """Compare analytics to viral strategy benchmarks."""
        results = {}

        # Watch percentage
        watch_status = 'below'
        if analytics.avg_watch_pct >= BENCHMARKS['avg_watch_pct']['viral']:
            watch_status = 'viral'
        elif analytics.avg_watch_pct >= BENCHMARKS['avg_watch_pct']['good']:
            watch_status = 'good'

        results['avg_watch_pct'] = {
            'value': analytics.avg_watch_pct,
            'status': watch_status,
            'benchmark': BENCHMARKS['avg_watch_pct']
        }

        # Views (for shorts)
        if analytics.avg_view_duration < 60:  # Short
            view_status = 'below'
            if analytics.views >= BENCHMARKS['shorts_views']['viral']:
                view_status = 'viral'
            elif analytics.views >= BENCHMARKS['shorts_views']['good']:
                view_status = 'good'

            results['shorts_views'] = {
                'value': analytics.views,
                'status': view_status,
                'benchmark': BENCHMARKS['shorts_views']
            }

        # Engagement
        engagement_status = 'below'
        if analytics.views > 0:
            engagement = (analytics.likes + analytics.comments) / analytics.views * 100
            if engagement >= BENCHMARKS['engagement_rate']['viral']:
                engagement_status = 'viral'
            elif engagement >= BENCHMARKS['engagement_rate']['good']:
                engagement_status = 'good'

            results['engagement_rate'] = {
                'value': engagement,
                'status': engagement_status,
                'benchmark': BENCHMARKS['engagement_rate']
            }

        return results

    def generate_lesson(self, post_data: Dict[str, Any], benchmark_results: Dict[str, Any]) -> Optional[ReflectionLesson]:
        """Generate a lesson based on benchmark comparison."""
        lessons = []

        for metric, result in benchmark_results.items():
            status = result.get('status', 'below')
            value = result.get('value', 0)

            if status == 'viral':
                lessons.append(f"✅ {metric}: PERFORMING VIRALLY ({value})")
            elif status == 'good':
                lessons.append(f"✓ {metric}: Good performance ({value})")
            else:
                lessons.append(f"❌ {metric}: Needs improvement ({value})")

        if not lessons:
            return None

        # Generate action item based on worst performing metric
        worst = min(benchmark_results.items(), key=lambda x: x[1].get('value', 0))
        metric_name = worst[0]

        action_map = {
            'avg_watch_pct': 'Improve hook - cut to most engaging moment in first 3 seconds',
            'engagement_rate': 'Add more text overlays and CTAs throughout video',
            'shorts_views': 'Optimize Short hook - test trending audio and formats',
            'ctr': 'Improve thumbnail - brighter colors, bigger text, emotional reaction'
        }

        lesson_text = " | ".join(lessons)
        action_text = action_map.get(metric_name, 'Review and optimize content')

        return ReflectionLesson(
            date=datetime.now().strftime('%Y-%m-%d'),
            post_id=post_data.get('id', ''),
            metric_improved=metric_name,
            lesson=lesson_text,
            action_taken=action_text
        )

    def update_strategy_with_lesson(self, lesson: ReflectionLesson) -> None:
        """Append lesson to viral_strategy.md."""
        if not self.strategy_path.exists():
            logger.warning(f"Strategy file not found: {self.strategy_path}")
            return

        # Read current content
        with open(self.strategy_path, 'r') as f:
            content = f.read()

        # Find reflection log section
        new_entry = f"""
### {lesson.date} - Post {lesson.post_id}
**Metric Focus:** {lesson.metric_improved}
- {lesson.lesson}
**Action:** {lesson.action_taken}
"""

        if '## Lesson Log' in content:
            # Append to existing log
            content = content.replace(
                '## Lesson Log',
                f'## Lesson Log{new_entry}'
            )
        else:
            # Add new log section
            content += f'\n## Lesson Log{new_entry}'

        # Write back
        with open(self.strategy_path, 'w') as f:
            f.write(content)

        logger.info(f"Updated strategy with lesson: {lesson.date}")

    def run_reflection(self, youtube_auth=None) -> List[ReflectionLesson]:
        """
        Main reflection runner.
        Pulls analytics for posts ready after 24h, generates lessons, updates strategy.
        Returns list of generated lessons.
        """
        logger.info("Starting reflection cycle...")

        ready_posts = self.get_posts_ready_for_reflection(hours_wait=24)

        if not ready_posts:
            logger.info("No posts ready for reflection yet")
            return []

        lessons = []

        for post in ready_posts:
            logger.info(f"Reflecting on post: {post.get('id')}")

            # If we have a YouTube auth, fetch real analytics
            if youtube_auth and post.get('youtube_id'):
                try:
                    start_date = post.get('upload_date')
                    end_date = datetime.now().strftime('%Y-%m-%d')

                    analytics = youtube_auth.get_analytics(
                        video_id=post['youtube_id'],
                        start_date=start_date,
                        end_date=end_date
                    )

                    if analytics:
                        # Save analytics to memory
                        self.memory_data['analytics_history'].append({
                            'post_id': post.get('id'),
                            'date': datetime.now().strftime('%Y-%m-%d'),
                            'data': analytics
                        })

                        # Analyze
                        post_analytics = self.analyze_post(post, analytics)
                        benchmark_results = self.compare_to_benchmarks(post_analytics)
                        lesson = self.generate_lesson(post, benchmark_results)

                        if lesson:
                            self.memory_data['reflection_log'].append(asdict(lesson))
                            self.update_strategy_with_lesson(lesson)
                            lessons.append(lesson)

                            logger.info(f"Generated lesson: {lesson.metric_improved}")
                    else:
                        logger.warning(f"No analytics data for post {post.get('id')}")

                except Exception as e:
                    logger.error(f"Error fetching analytics for {post.get('id')}: {e}")
            else:
                # No auth - use placeholder lesson
                logger.info(f"No YouTube auth - using placeholder reflection for {post.get('id')}")
                lesson = ReflectionLesson(
                    date=datetime.now().strftime('%Y-%m-%d'),
                    post_id=post.get('id', ''),
                    metric_improved='manual_review',
                    lesson='Manual review needed - set up YouTube OAuth for automated analytics',
                    action_taken='Run with authenticated YouTube account'
                )
                self.memory_data['reflection_log'].append(asdict(lesson))
                lessons.append(lesson)

        # Save memory
        self._save_memory()

        logger.info(f"Reflection complete. Generated {len(lessons)} lessons")
        return lessons

    def print_reflection_summary(self, lessons: List[ReflectionLesson]) -> None:
        """Pretty print reflection results."""
        print("\n" + "=" * 60)
        print("📊 REFLECTION CYCLE COMPLETE")
        print("=" * 60)

        if not lessons:
            print("No posts ready for reflection (need 24h+ after upload)")
            return

        for lesson in lessons:
            print(f"\n📅 {lesson.date} - Post {lesson.post_id}")
            print(f"   Focus: {lesson.metric_improved}")
            print(f"   {lesson.lesson}")
            print(f"   → Action: {lesson.action_taken}")

        print("\n" + "=" * 60)
        print("Updated viral_strategy.md with new lessons")
        print("=" * 60 + "\n")


def run_reflection_cycle(youtube_auth=None) -> List[ReflectionLesson]:
    """Factory function to run reflection cycle."""
    reflection = ReflectionModule()
    lessons = reflection.run_reflection(youtube_auth)
    reflection.print_reflection_summary(lessons)
    return lessons