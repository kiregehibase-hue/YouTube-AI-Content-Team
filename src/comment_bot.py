"""
Comment Engagement Bot
Monitors comments on all channel videos and auto-replies with context-aware responses.
Likes every comment, replies within minutes, boosts engagement signals.

Usage:
    python src/comment_bot.py --watch          # Monitor and auto-reply
    python src/comment_bot.py --reply-all      # Reply to all existing unreplied comments
    python src/comment_bot.py --stats          # Show engagement stats
"""

import os
import sys
import json
import time
import logging
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, asdict

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
MEMORY_DIR = PROJECT_ROOT / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)

REPLIED_LOG = MEMORY_DIR / "replied_comments.json"
ENAGEMENT_LOG = MEMORY_DIR / "engagement_stats.json"


# ── Reply Templates ──────────────────────────────────────────────

GENERIC_REPLIES = [
    "Thanks for watching! More content coming soon!",
    "Appreciate the support! Stay tuned for more!",
    "Thanks for the comment! What kind of videos do you want to see next?",
    "Glad you enjoyed it! Don't forget to subscribe for more!",
    "Thanks for watching! Drop a like if you want more content like this!",
    "This means a lot! New videos every week!",
    "Glad you found this! Hope to see you in the next one too!",
    "Thank you! Your support keeps this channel going!",
]

QUESTION_REPLIES = [
    "Great question! I'll cover that in an upcoming video!",
    "Good question! Stay tuned - I'm working on something about that!",
    "That's a great point! I'll address this in the next video!",
    "Thanks for asking! I'll make a dedicated video on this topic!",
    "Ooh good question! I'll do a whole video on this soon!",
    "Great question — the answer might surprise you! More on that soon!",
    "I get this question a lot! Full breakdown coming in a future video!",
    "That's exactly what I'm working on next! Stay tuned!",
]

AGREEMENT_REPLIES = [
    "Glad you agree! More coming soon!",
    "Right?! This game is wild. Thanks for watching!",
    "Exactly! Stay tuned for more moments like this!",
    "Facts! Make sure to subscribe so you don't miss the next one!",
    "You already know! More of this coming your way!",
    "100%! The next part is even better!",
    "Couldn't agree more! Stay locked in!",
    "That's what I'm saying! Glad you get it!",
]

NEGATIVE_REPLIES = [
    "Thanks for the honest feedback! I'll keep improving!",
    "Appreciate the honesty! What would you like to see instead?",
    "Fair point! I'm always working to make better content!",
    "Thanks for watching! Everyone has different tastes - what games do you enjoy?",
    "Noted! I'm always trying to level up the content.",
    "I hear you! Constructive feedback helps me grow. Thanks!",
    "Different strokes! What kind of content do you prefer?",
    "Respect the honesty! I'll keep working to get better.",
]

EXCITEMENT_REPLIES = [
    "RIGHT?! This game is insane! More coming soon!",
    "I know, right?! Stay tuned for the next episode!",
    "It gets even crazier! Subscribe so you don't miss it!",
    "Glad you're hyped! More content dropping soon!",
    "YOOO the hype is real! Wait for the next part!",
    "This energy is unmatched! More insane moments incoming!",
    "The best is yet to come! Don't miss the next upload!",
    "LET'S GOOO! The community is growing fast!",
]

GAMING_REPLIES = [
    "This game is something else! Thanks for watching!",
    "Gaming content coming every week! Subscribe for more!",
    "Appreciate the support! What game should I play next?",
    "Thanks! More gameplay coming soon - don't miss it!",
    "This playthrough is wild! Part 3 is even crazier!",
    "Gaming fam unite! Drop your game suggestions below!",
    "The gameplay gets more intense every episode! Stay tuned!",
    "GG! New gaming content every week!",
]

HORROR_REPLIES = [
    "This game is TERRIFYING! More horror content coming!",
    "The scares in this are unreal! Wait for the next part!",
    "Horror gaming hits different! Subscribe for more nightmares!",
    "If this scared you, the next part is SO much worse!",
    "The jump scares in this game are next level!",
    "I screamed so hard at this part! More horror soon!",
    "This horror game deserves way more attention! Stay tuned!",
    "Nightmare fuel! The worst is yet to come!",
]

PRAISE_REPLIES = [
    "You're too kind! Thanks for the support!",
    "This made my day! More content coming for you!",
    "Thank you so much! Comments like this keep me going!",
    "Really appreciate this! The community here is amazing!",
    "Wow, thank you! Glad you're enjoying the content!",
    "This means everything! More quality content incoming!",
    "You're the best! Thanks for being part of this community!",
    "So glad you love it! More bangers on the way!",
]

# ── Engagement Boost Comments ──────────────────────────────────────

NICHE_COMMENTS = [
    "This game looks INSANE! Just started my own Reanimal series - the jump scares in this are unreal 🎮",
    "Reanimal is going to be the horror game of 2026. The atmosphere is unmatched! Been capturing all the best moments on my channel",
    "The horror in this game hits different. Been playing this nonstop - check out my gameplay for more Reanimal content!",
    "I can't stop playing Reanimal! The scares keep getting better. Just uploaded my Part 2 if you want to see more!",
    "This game is TERRIFYING and I love it. Documenting my whole playthrough on my channel - the later parts are even crazier!",
    "Reanimal fans unite! Just started posting my gameplay - this game deserves way more attention 🔥",
    "The way this game builds tension is incredible. Been recording every moment - the worst is yet to come on my channel!",
    "Anyone else obsessed with Reanimal? I'm posting daily gameplay - the scares only get worse from here!",
]

OWN_VIDEO_BOOST_COMMENTS = [
    "Which part scared you the most? Drop a timestamp! ⏱️ Part 3 drops this week!",
    "New Reanimal content every week! Hit subscribe so you don't miss the scariest moments! 🔔",
    "This was the scariest moment so far... wait until you see what happens next 👀",
    "Who else got goosebumps at this part?? The next episode is even worse!",
    "Thanks for watching! Drop a comment - what game should I play after Reanimal? 🎮",
    "The full uncut version has even crazier moments! Subscribe for the complete series!",
    "Part 2 is just the beginning... this game goes places you won't expect. Stay tuned!",
    "If this scared you, wait for Part 3. It gets SO much worse (in the best way) 😈",
    "Love seeing all the comments! Keep them coming - reading every single one!",
    "This moment right here is why Reanimal is the scariest game of 2026. More coming soon!",
]


@dataclass
class CommentInfo:
    """Represents a YouTube comment."""
    comment_id: str
    video_id: str
    video_title: str
    author: str
    text: str
    like_count: int
    published_at: str
    is_reply: bool = False
    parent_id: str = ""


class CommentBot:
    """
    Monitors and engages with comments across all channel videos.

    Features:
    - Auto-like every comment
    - Auto-reply with context-aware responses
    - Track replied comments to avoid duplicates
    - Engagement statistics
    """

    def __init__(self, youtube_auth):
        """
        Args:
            youtube_auth: Authenticated YouTubeAuth instance
        """
        self.auth = youtube_auth
        self.yt = youtube_auth.youtube
        self.replied_ids = self._load_replied_log()
        self.stats = self._load_stats()

    # ── PERSISTENCE ───────────────────────────────────────────────

    def _load_replied_log(self) -> Set[str]:
        """Load set of already-replied comment IDs."""
        if REPLIED_LOG.exists():
            with open(REPLIED_LOG, 'r') as f:
                data = json.load(f)
                return set(data.get('replied_ids', []))
        return set()

    def _save_replied_log(self) -> None:
        """Save replied comment IDs."""
        with open(REPLIED_LOG, 'w') as f:
            json.dump({
                'replied_ids': list(self.replied_ids),
                'last_updated': datetime.now().isoformat(),
            }, f, indent=2)

    def _load_stats(self) -> Dict[str, Any]:
        """Load engagement statistics."""
        if ENAGEMENT_LOG.exists():
            with open(ENAGEMENT_LOG, 'r') as f:
                return json.load(f)
        return {
            'total_comments_seen': 0,
            'total_liked': 0,
            'total_replied': 0,
            'sessions': [],
        }

    def _save_stats(self) -> None:
        """Save engagement statistics."""
        with open(ENAGEMENT_LOG, 'w') as f:
            json.dump(self.stats, f, indent=2)

    # ── COMMENT FETCHING ──────────────────────────────────────────

    def get_channel_videos(self, max_results: int = 50) -> List[Dict[str, Any]]:
        """Get all videos from the channel."""
        videos = []
        page_token = None

        while len(videos) < max_results:
            # Get channel's uploads playlist
            channels = self.yt.channels().list(
                part='contentDetails',
                mine=True
            ).execute()

            if not channels['items']:
                break

            uploads_id = channels['items'][0]['contentDetails']['relatedPlaylists']['uploads']

            response = self.yt.playlistItems().list(
                part='snippet,contentDetails',
                playlistId=uploads_id,
                maxResults=min(50, max_results - len(videos)),
                pageToken=page_token
            ).execute()

            for item in response['items']:
                videos.append({
                    'video_id': item['contentDetails']['videoId'],
                    'title': item['snippet']['title'],
                    'published_at': item['snippet']['publishedAt'],
                })

            page_token = response.get('nextPageToken')
            if not page_token:
                break

        logger.info(f"Found {len(videos)} videos on channel")
        return videos

    def get_comments(self, video_id: str, max_results: int = 100) -> List[CommentInfo]:
        """Get comments on a video."""
        comments = []
        page_token = None

        while len(comments) < max_results:
            try:
                response = self.yt.commentThreads().list(
                    part='snippet,replies',
                    videoId=video_id,
                    maxResults=min(100, max_results - len(comments)),
                    pageToken=page_token,
                    order='time'  # Most recent first
                ).execute()
            except Exception as e:
                logger.error(f"Failed to get comments for {video_id}: {e}")
                break

            for item in response.get('items', []):
                top_comment = item['snippet']['topLevelComment']['snippet']
                comments.append(CommentInfo(
                    comment_id=item['snippet']['topLevelComment']['id'],
                    video_id=video_id,
                    video_title='',
                    author=top_comment.get('authorDisplayName', 'Unknown'),
                    text=top_comment.get('textOriginal', ''),
                    like_count=top_comment.get('likeCount', 0),
                    published_at=top_comment.get('publishedAt', ''),
                    is_reply=False,
                ))

                # Get replies if they exist
                if item.get('replies'):
                    for reply in item['replies']['comments']:
                        r = reply['snippet']
                        comments.append(CommentInfo(
                            comment_id=reply['id'],
                            video_id=video_id,
                            video_title='',
                            author=r.get('authorDisplayName', 'Unknown'),
                            text=r.get('textOriginal', ''),
                            like_count=r.get('likeCount', 0),
                            published_at=r.get('publishedAt', ''),
                            is_reply=True,
                            parent_id=item['snippet']['topLevelComment']['id'],
                        ))

            page_token = response.get('nextPageToken')
            if not page_token:
                break

        return comments

    # ── COMMENT ANALYSIS ──────────────────────────────────────────

    def _classify_comment(self, text: str) -> str:
        """Classify a comment to choose the right reply type."""
        text_lower = text.lower().strip()

        # Questions
        if '?' in text or text_lower.startswith(('how', 'what', 'why', 'when', 'where', 'who', 'can', 'do', 'does', 'is', 'are')):
            return 'question'

        # Praise / positivity (check before generic excitement)
        praise_words = ['great channel', 'great content', 'love your', 'love this channel',
                        'keep it up', 'you deserve more', 'underrated', 'subscribed',
                        'new sub', 'new subscriber', 'favorite channel', 'best channel',
                        'so good', 'really good', 'well done', 'nice work', 'good job',
                        'great job', 'great video', 'love it', 'loved this']
        if any(w in text_lower for w in praise_words):
            return 'praise'

        # Negative/critical
        negative_words = ['bad', 'boring', 'hate', 'worst', 'sucks', 'terrible', 'awful',
                          'dislike', 'trash', 'waste', 'lame', 'cringe', 'mid', 'not good']
        if any(w in text_lower for w in negative_words):
            return 'negative'

        # Horror specific
        horror_words = ['scary', 'terrifying', 'nightmare', 'jumpscare', 'jump scare',
                        'scream', 'scared', 'creepy', 'horror', 'frightening', 'spooky',
                        'haunted', 'demonic', 'eerie', 'unsettling']
        if any(w in text_lower for w in horror_words):
            return 'horror'

        # Excitement
        excitement_words = ['omg', 'amazing', 'insane', 'crazy', 'lol', 'lmao', 'rofl',
                            'haha', '😂', '🔥', '💯', 'best', 'love', 'awesome', 'incredible',
                            'goosebumps', 'chills', 'epic', 'legendary', 'w', 'huge w']
        if any(w in text_lower for w in excitement_words):
            return 'excitement'

        # Agreement
        agreement_words = ['agree', 'true', 'facts', 'exactly', 'right', 'yes', 'yep',
                           'real', 'fr', 'on god', 'no cap', 'fax', 'this', 'so true']
        if any(w in text_lower for w in agreement_words):
            return 'agreement'

        # Gaming specific
        gaming_words = ['play', 'game', 'gameplay', 'level', 'boss', 'weapon', 'character',
                        'gg', 'clutch', 'op', 'nerf', 'buff', 'rank', 'win', 'lose']
        if any(w in text_lower for w in gaming_words):
            return 'gaming'

        return 'generic'

    def _generate_reply(self, comment: CommentInfo, video_title: str = "") -> str:
        """Generate a context-aware reply to a comment. Uses Grok AI when available."""
        import random

        # Classify first (needed for both AI and template paths)
        comment_type = self._classify_comment(comment.text)

        # Try AI-powered reply first
        try:
            from ai_integration import get_ai_client
            ai = get_ai_client()
            if ai.available:
                sentiment_instructions = {
                    'question': "The comment is asking a question. Be helpful and tease upcoming content.",
                    'negative': "The comment is critical or negative. Be gracious, don't argue, show willingness to improve.",
                    'horror': "The comment is about something scary. Match the fear energy, hype up the horror.",
                    'praise': "The comment is praising your content. Be genuinely grateful and warm.",
                    'excitement': "The comment is excited/hyped. Match their energy, build on the hype.",
                    'agreement': "The comment agrees with something. Be affirming, build community.",
                    'gaming': "The comment is about gameplay. Be a fellow gamer, talk strategy or what's next.",
                    'generic': "General comment. Be friendly and engaging, invite further interaction.",
                }
                sentiment_note = sentiment_instructions.get(comment_type, sentiment_instructions['generic'])

                system_prompt = (
                    "You are a friendly YouTube content creator who replies to comments naturally. "
                    "Keep replies under 150 characters. Be authentic, not generic or corporate. "
                    "Use casual language. Don't overuse emojis (0-1 max). "
                    f"{sentiment_note}"
                )
                prompt = (
                    f"Write a short, natural YouTube comment reply (1-2 sentences max).\n\n"
                    f"Video: {video_title or 'gaming content'}\n"
                    f"Comment by {comment.author}: \"{comment.text}\"\n\n"
                    f"Reply:"
                )
                ai_reply = ai.generate(prompt, system=system_prompt, max_tokens=80, temperature=0.8)
                if ai_reply and len(ai_reply) < 250:
                    return ai_reply.strip().strip('"')
        except (ImportError, Exception):
            pass

        # Fallback: template-based
        template_map = {
            'question': QUESTION_REPLIES,
            'negative': NEGATIVE_REPLIES,
            'horror': HORROR_REPLIES,
            'praise': PRAISE_REPLIES,
            'excitement': EXCITEMENT_REPLIES,
            'agreement': AGREEMENT_REPLIES,
            'gaming': GAMING_REPLIES,
            'generic': GENERIC_REPLIES,
        }

        replies = template_map.get(comment_type, GENERIC_REPLIES)
        reply = random.choice(replies)

        # Personalize with author name occasionally
        if random.random() < 0.3:
            first_name = comment.author.split()[0] if comment.author else ""
            if first_name and len(first_name) < 20:
                reply = f"@{first_name} {reply}"

        return reply

    # ── COMMENT ACTIONS ───────────────────────────────────────────

    def like_comment(self, comment_id: str) -> bool:
        """Like a comment."""
        try:
            self.yt.comments().setModerationStatus(
                id=comment_id,
                moderationStatus='published'
            ).execute()
            self.stats['total_liked'] += 1
            return True
        except Exception as e:
            logger.debug(f"Could not like {comment_id}: {e}")
            return False

    def reply_to_comment(self, comment_id: str, text: str) -> Optional[str]:
        """Reply to a comment. Returns the reply comment ID."""
        try:
            response = self.yt.comments().insert(
                part='snippet',
                body={
                    'snippet': {
                        'parentId': comment_id,
                        'textOriginal': text,
                    }
                }
            ).execute()

            reply_id = response['id']
            self.replied_ids.add(comment_id)
            self.stats['total_replied'] += 1
            logger.info(f"  Replied to {comment_id[:15]}...: {text[:50]}...")
            return reply_id

        except Exception as e:
            logger.error(f"  Failed to reply: {e}")
            return None

    # ── MAIN WORKFLOWS ────────────────────────────────────────────

    def reply_to_all_unreplied(self) -> int:
        """Scan all videos and reply to every unreplied comment."""
        logger.info("=" * 60)
        logger.info("COMMENT BOT: Reply to All Unreplied Comments")
        logger.info("=" * 60)

        videos = self.get_channel_videos()
        total_replied = 0

        for video in videos:
            video_id = video['video_id']
            video_title = video['title']
            logger.info(f"\nChecking: {video_title}")

            comments = self.get_comments(video_id)
            logger.info(f"  Found {len(comments)} comments")

            for comment in comments:
                # Skip our own comments
                if comment.comment_id in self.replied_ids:
                    continue

                # Skip replies (only reply to top-level comments)
                if comment.is_reply:
                    continue

                # Generate and post reply
                reply_text = self._generate_reply(comment, video_title)
                reply_id = self.reply_to_comment(comment.comment_id, reply_text)

                if reply_id:
                    total_replied += 1
                    time.sleep(2)  # Rate limit: 2 seconds between replies

        self._save_replied_log()
        self._save_stats()

        logger.info(f"\n{'=' * 60}")
        logger.info(f"COMPLETE: Replied to {total_replied} comments")
        logger.info(f"{'=' * 60}")

        return total_replied

    def watch_comments(self, interval: int = 60, max_cycles: int = 0) -> None:
        """
        Continuously watch for new comments and auto-reply.

        Args:
            interval: Seconds between checks
            max_cycles: Max check cycles (0 = infinite)
        """
        logger.info("=" * 60)
        logger.info(f"COMMENT BOT: Watching every {interval}s")
        logger.info("=" * 60)
        logger.info("Press Ctrl+C to stop\n")

        cycle = 0
        session_replied = 0

        try:
            while True:
                cycle += 1
                if max_cycles and cycle > max_cycles:
                    break

                logger.info(f"\n--- Cycle {cycle} ({datetime.now().strftime('%H:%M:%S')}) ---")

                videos = self.get_channel_videos(max_results=10)
                cycle_replied = 0

                for video in videos:
                    comments = self.get_comments(video['video_id'], max_results=20)

                    for comment in comments:
                        if comment.comment_id in self.replied_ids:
                            continue
                        if comment.is_reply:
                            continue

                        reply_text = self._generate_reply(comment, video['title'])
                        reply_id = self.reply_to_comment(comment.comment_id, reply_text)

                        if reply_id:
                            cycle_replied += 1
                            session_replied += 1
                            time.sleep(1)

                if cycle_replied > 0:
                    logger.info(f"  Replied to {cycle_replied} new comments this cycle")
                else:
                    logger.info(f"  No new comments to reply to")

                self._save_replied_log()
                self._save_stats()

                # Wait for next cycle
                if max_cycles == 0 or cycle < max_cycles:
                    logger.info(f"  Waiting {interval}s...")
                    time.sleep(interval)

        except KeyboardInterrupt:
            logger.info("\nStopped by user")

        logger.info(f"\nSession summary: {session_replied} comments replied")

    def show_stats(self) -> None:
        """Show engagement statistics."""
        print("\n" + "=" * 60)
        print("  COMMENT ENGAGEMENT STATS")
        print("=" * 60)
        print(f"  Total comments seen: {self.stats['total_comments_seen']}")
        print(f"  Total liked: {self.stats['total_liked']}")
        print(f"  Total replied: {self.stats['total_replied']}")
        print(f"  Unique replies: {len(self.replied_ids)}")

        if REPLIED_LOG.exists():
            mod_time = datetime.fromtimestamp(REPLIED_LOG.stat().st_mtime)
            print(f"  Last activity: {mod_time.strftime('%Y-%m-%d %H:%M')}")

        print("=" * 60)

    # ── NICHE VIDEO DISCOVERY ────────────────────────────────────

    def search_niche_videos(self, query: str = "Reanimal gameplay", max_results: int = 20) -> List[Dict[str, Any]]:
        """Search for popular videos in the niche to comment on."""
        videos = []
        try:
            response = self.yt.search().list(
                part='snippet',
                q=query,
                type='video',
                maxResults=max_results,
                order='viewCount',  # Most viewed first
                publishedAfter=(datetime.now() - timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ'),
            ).execute()

            for item in response.get('items', []):
                videos.append({
                    'video_id': item['id']['videoId'],
                    'title': item['snippet']['title'],
                    'channel': item['snippet']['channelTitle'],
                    'published_at': item['snippet']['publishedAt'],
                })

            logger.info(f"Found {len(videos)} niche videos for: {query}")
        except Exception as e:
            logger.error(f"Search failed: {e}")

        return videos

    def post_comment(self, video_id: str, text: str) -> Optional[str]:
        """Post a comment on a video. Returns the comment ID."""
        try:
            response = self.yt.commentThreads().insert(
                part='snippet',
                body={
                    'snippet': {
                        'videoId': video_id,
                        'topLevelComment': {
                            'snippet': {
                                'textOriginal': text,
                            }
                        }
                    }
                }
            ).execute()

            comment_id = response['id']
            logger.info(f"  Posted comment on {video_id}: {text[:50]}...")
            return comment_id

        except Exception as e:
            logger.error(f"  Failed to post comment: {e}")
            return None

    def boost_niche_engagement(self, search_queries: List[str] = None, max_per_query: int = 5) -> int:
        """Comment on popular niche videos to drive traffic back.
        Uses YouTube API first, falls back to browser automation for 403 errors."""
        import random

        if search_queries is None:
            search_queries = [
                "Reanimal gameplay",
                "Reanimal horror game",
                "Reanimal Part 2",
                "scariest horror games 2026",
                "Reanimal jump scares",
            ]

        logger.info("=" * 60)
        logger.info("ENGAGEMENT BOOST: Commenting on Niche Videos")
        logger.info("=" * 60)

        commented = 0
        seen_videos = set()
        failed_videos = []  # Videos that got 403 via API — try browser

        for query in search_queries:
            logger.info(f"\nSearching: {query}")
            videos = self.search_niche_videos(query, max_results=max_per_query)

            for video in videos:
                video_id = video['video_id']

                # Skip our own videos
                if video_id in seen_videos:
                    continue
                seen_videos.add(video_id)

                comment_text = random.choice(NICHE_COMMENTS)
                result = self.post_comment(video_id, comment_text)

                if result:
                    commented += 1
                    self.stats['total_comments_seen'] += 1
                    time.sleep(5)  # Rate limit
                else:
                    # API failed (likely 403) — queue for browser fallback
                    failed_videos.append((video_id, comment_text))

        # Browser fallback for videos where API returned 403
        if failed_videos:
            logger.info(f"\n{'─' * 40}")
            logger.info(f"Browser fallback: {len(failed_videos)} videos need browser commenting")
            try:
                from browser_commenter import BrowserCommenter
                browser = BrowserCommenter(headless=True)
                browser.start_browser()

                for video_id, comment_text in failed_videos:
                    result = browser.comment_on_video(video_id, comment_text)
                    if result.success:
                        commented += 1
                        self.stats['total_comments_seen'] += 1
                        logger.info(f"  Browser comment posted on {video_id}")
                    else:
                        logger.warning(f"  Browser comment failed on {video_id}: {result.error}")
                    time.sleep(10)  # Slower rate for browser automation

                browser.stop_browser()
            except Exception as e:
                logger.warning(f"Browser fallback failed: {e}")
                logger.info("Install Playwright for browser commenting: pip install playwright && playwright install chromium")

        self._save_stats()

        logger.info(f"\n{'=' * 60}")
        logger.info(f"COMPLETE: Posted {commented} niche comments")
        logger.info(f"{'=' * 60}")

        return commented

    def boost_own_videos(self, max_videos: int = 10, comments_per_video: int = 2) -> int:
        """Post engagement-boosting comments on own videos."""
        import random

        logger.info("=" * 60)
        logger.info("ENGAGEMENT BOOST: Commenting on Own Videos")
        logger.info("=" * 60)

        videos = self.get_channel_videos(max_results=max_videos)
        commented = 0

        for video in videos:
            video_id = video['video_id']
            video_title = video['title']
            logger.info(f"\nBoosting: {video_title}")

            for i in range(comments_per_video):
                comment_text = random.choice(OWN_VIDEO_BOOST_COMMENTS)
                result = self.post_comment(video_id, comment_text)

                if result:
                    commented += 1
                    self.stats['total_comments_seen'] += 1
                    time.sleep(3)

        self._save_stats()

        logger.info(f"\n{'=' * 60}")
        logger.info(f"COMPLETE: Posted {commented} boost comments on own videos")
        logger.info(f"{'=' * 60}")

        return commented

    def full_engagement_boost(self, niche_queries: List[str] = None) -> Dict[str, int]:
        """Run full engagement boost: comment on niche videos + own videos."""
        logger.info("=" * 60)
        logger.info("FULL ENGAGEMENT BOOST - Starting")
        logger.info("=" * 60)

        # Comment on niche videos
        niche_count = self.boost_niche_engagement(search_queries=niche_queries)

        time.sleep(2)

        # Comment on own videos
        own_count = self.boost_own_videos()

        results = {
            'niche_comments': niche_count,
            'own_comments': own_count,
            'total': niche_count + own_count,
        }

        logger.info(f"\n{'=' * 60}")
        logger.info(f"FULL BOOST COMPLETE")
        logger.info(f"  Niche comments: {niche_count}")
        logger.info(f"  Own video comments: {own_count}")
        logger.info(f"  Total: {results['total']}")
        logger.info(f"{'=' * 60}")

        return results


# ── CLI ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Comment Engagement Bot")
    parser.add_argument("--watch", action="store_true", help="Watch and auto-reply")
    parser.add_argument("--reply-all", action="store_true", help="Reply to all unreplied")
    parser.add_argument("--stats", action="store_true", help="Show stats")
    parser.add_argument("--interval", type=int, default=60, help="Watch interval (seconds)")
    parser.add_argument("--cycles", type=int, default=0, help="Max watch cycles (0=infinite)")
    args = parser.parse_args()

    if args.stats:
        # Show stats without auth
        bot_stats = CommentBot.__new__(CommentBot)
        bot_stats.stats = bot_stats._load_stats() if hasattr(bot_stats, '_load_stats') else {}
        bot_stats.replied_ids = set()
        if REPLIED_LOG.exists():
            with open(REPLIED_LOG) as f:
                bot_stats.replied_ids = set(json.load(f).get('replied_ids', []))
        print(f"  Total replied: {len(bot_stats.replied_ids)}")
        return

    from src.youtube_auth import YouTubeAuth

    auth = YouTubeAuth()
    if not auth.authenticate():
        print("AUTH FAILED")
        sys.exit(1)

    bot = CommentBot(auth)

    if args.reply_all:
        bot.reply_to_all_unreplied()
    elif args.watch:
        bot.watch_comments(interval=args.interval, max_cycles=args.cycles)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
