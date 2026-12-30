"""
Trend Research Module for YouTube Viral Bot

Discovers trending topics across YouTube, Google Trends, and Reddit.
Generates hook suggestions based on discovered trends.
Works without API keys using scraping; supports YouTube Data API when auth is available.

Usage:
    from trend_research import run_trend_research
    results = run_trend_research("gaming")
"""

import json
import logging
import re
import time
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
MEMORY_DIR = PROJECT_ROOT / "memory"

# Request defaults
REQUEST_TIMEOUT = 10
RATE_LIMIT_DELAY = (1.0, 2.0)  # random delay range in seconds

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
]

# Niche keywords for categorization
NICHE_KEYWORDS = {
    "gaming": [
        "game", "gaming", "play", "gamer", "fps", "rpg", "minecraft", "fortnite",
        "call of duty", "cod", "valorant", "league", "xbox", "playstation", "ps5",
        "nintendo", "steam", "twitch", "esports", "speedrun",
    ],
    "tech": [
        "tech", "technology", "ai", "artificial intelligence", "gadget", "review",
        "unbox", "phone", "iphone", "samsung", "android", "laptop", "pc build",
        "programming", "coding", "software", "hardware", "crypto", "blockchain",
    ],
    "finance": [
        "money", "finance", "invest", "stock", "crypto", "bitcoin", "trading",
        "budget", "save", "rich", "wealth", "passive income", "side hustle",
        "entrepreneur", "business", "millionaire",
    ],
    "lifestyle": [
        "lifestyle", "vlog", "day in my life", "routine", "morning routine",
        "fitness", "workout", "cooking", "recipe", "travel", "fashion",
        "diy", "home", "clean", "organization", "self care", "motivation",
    ],
    "education": [
        "learn", "tutorial", "how to", "explained", "science", "history",
        "math", "documentary", "facts", "did you know", "educational",
    ],
    "entertainment": [
        "funny", "comedy", "reaction", "challenge", "prank", "vs",
        "try not to laugh", "compilation", "storytime", "drama", "tea",
    ],
}


def _get_headers() -> Dict[str, str]:
    """Return request headers with a random User-Agent."""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }


def _rate_limit() -> None:
    """Sleep for a random delay to respect rate limits."""
    delay = random.uniform(*RATE_LIMIT_DELAY)
    time.sleep(delay)


def _safe_request(url: str, method: str = "GET", **kwargs) -> Optional[requests.Response]:
    """Make an HTTP request with error handling and timeout."""
    kwargs.setdefault("headers", _get_headers())
    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
    try:
        resp = requests.request(method, url, **kwargs)
        resp.raise_for_status()
        return resp
    except requests.RequestException as e:
        logger.warning("Request failed for %s: %s", url, e)
        return None


def _classify_niche(title: str) -> str:
    """Classify a video/post title into a niche category."""
    title_lower = title.lower()
    scores: Dict[str, int] = {}
    for niche, keywords in NICHE_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in title_lower)
        if score > 0:
            scores[niche] = score
    if scores:
        return max(scores, key=scores.get)
    return "other"


def _parse_view_count(text: str) -> int:
    """Parse human-readable view counts like '1.2M views' into integers."""
    text = text.lower().replace(",", "").replace("views", "").strip()
    if not text:
        return 0
    multipliers = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}
    for suffix, mult in multipliers.items():
        if text.endswith(suffix):
            try:
                return int(float(text[:-1]) * mult)
            except ValueError:
                return 0
    try:
        return int(float(text))
    except ValueError:
        return 0


# ---------------------------------------------------------------------------
# YouTube Trending Scraper
# ---------------------------------------------------------------------------

def scrape_youtube_trending(max_videos: int = 30) -> List[Dict[str, Any]]:
    """
    Scrape YouTube trending page for video metadata.
    Returns list of dicts: title, channel, views, upload_date, niche, url.
    """
    url = "https://www.youtube.com/feed/trending"
    logger.info("Scraping YouTube trending page...")

    videos: List[Dict[str, Any]] = []
    resp = _safe_request(url)
    if not resp:
        logger.warning("Failed to fetch YouTube trending page")
        return videos

    try:
        # YouTube trending page embeds data in a JS variable
        html = resp.text

        # Extract video data from rendered HTML
        soup = BeautifulSoup(html, "lxml")

        # YouTube uses structured data; look for video renderers in the page source
        # Parse the initial data JSON blob that YouTube embeds
        pattern = r'var ytInitialData\s*=\s*(\{.*?\});'
        match = re.search(pattern, html, re.DOTALL)
        if not match:
            # Fallback: try alternate pattern
            pattern = r'window\["ytInitialData"\]\s*=\s*(\{.*?\});'
            match = re.search(pattern, html, re.DOTALL)

        if match:
            try:
                data = json.loads(match.group(1))
                videos = _extract_videos_from_yt_data(data, max_videos)
            except json.JSONDecodeError:
                logger.warning("Failed to parse YouTube initial data JSON")
        else:
            # HTML fallback: parse visible elements
            for elem in soup.select("ytd-video-renderer, ytd-grid-video-renderer"):
                if len(videos) >= max_videos:
                    break
                title_el = elem.select_one("#video-title")
                channel_el = elem.select_one("#channel-name a, ytd-channel-name a")
                meta_el = elem.select_one("#metadata-line")

                title = title_el.get_text(strip=True) if title_el else ""
                channel = channel_el.get_text(strip=True) if channel_el else ""
                href = title_el.get("href", "") if title_el else ""
                url_full = f"https://www.youtube.com{href}" if href.startswith("/") else href

                views = 0
                upload_date = ""
                if meta_el:
                    spans = meta_el.select("span")
                    for span in spans:
                        text = span.get_text(strip=True).lower()
                        if "view" in text:
                            views = _parse_view_count(text)
                        elif "ago" in text:
                            upload_date = span.get_text(strip=True)

                if title:
                    videos.append({
                        "title": title,
                        "channel": channel,
                        "views": views,
                        "upload_date": upload_date,
                        "niche": _classify_niche(title),
                        "url": url_full,
                    })

        logger.info("Scraped %d trending videos from YouTube", len(videos))
    except Exception as e:
        logger.warning("Error parsing YouTube trending page: %s", e)

    return videos


def _extract_videos_from_yt_data(data: dict, max_videos: int) -> List[Dict[str, Any]]:
    """Extract video info from YouTube's embedded ytInitialData JSON."""
    videos: List[Dict[str, Any]] = []

    def _walk(obj, depth=0):
        if len(videos) >= max_videos or depth > 30:
            return
        if isinstance(obj, dict):
            # Look for videoRenderer entries
            if "videoRenderer" in obj:
                vr = obj["videoRenderer"]
                title = ""
                channel = ""
                views = 0
                upload_date = ""
                video_id = vr.get("videoId", "")

                if "title" in vr:
                    runs = vr["title"].get("runs", [])
                    title = "".join(r.get("text", "") for r in runs)
                    if not title:
                        title = vr["title"].get("simpleText", "")

                if "longBylineText" in vr:
                    runs = vr["longBylineText"].get("runs", [])
                    if runs:
                        channel = runs[0].get("text", "")
                elif "shortBylineText" in vr:
                    runs = vr["shortBylineText"].get("runs", [])
                    if runs:
                        channel = runs[0].get("text", "")

                if "viewCountText" in vr:
                    vct = vr["viewCountText"]
                    views_text = vct.get("simpleText", "")
                    if not views_text:
                        runs = vct.get("runs", [])
                        views_text = "".join(r.get("text", "") for r in runs)
                    views = _parse_view_count(views_text)

                if "publishedTimeText" in vr:
                    upload_date = vr["publishedTimeText"].get("simpleText", "")

                if title:
                    videos.append({
                        "title": title,
                        "channel": channel,
                        "views": views,
                        "upload_date": upload_date,
                        "niche": _classify_niche(title),
                        "url": f"https://www.youtube.com/watch?v={video_id}" if video_id else "",
                    })
                return

            for v in obj.values():
                _walk(v, depth + 1)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item, depth + 1)

    _walk(data)
    return videos


# ---------------------------------------------------------------------------
# Google Trends Integration
# ---------------------------------------------------------------------------

def get_google_trends(niche: str, max_results: int = 15) -> Dict[str, Any]:
    """
    Fetch Google Trends rising queries and related topics via pytrends.
    Returns dict with 'rising_queries', 'related_topics', 'interest_over_time'.
    Falls back to scraping if pytrends is unavailable.
    """
    result: Dict[str, Any] = {
        "rising_queries": [],
        "related_topics": [],
        "interest_over_time": {},
    }

    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl="en-US", tz=360, timeout=(10, 10), retries=2, backoff_factor=0.5)

        # Build payload with the niche as keyword
        keyword = f"{niche} youtube"
        pytrends.build_payload([keyword], cat=0, timeframe="now 7-d")

        # Rising related queries
        try:
            _rate_limit()
            related_queries = pytrends.related_queries()
            if keyword in related_queries:
                rising = related_queries[keyword].get("rising")
                if rising is not None and not rising.empty:
                    for _, row in rising.head(max_results).iterrows():
                        result["rising_queries"].append({
                            "query": str(row.get("query", "")),
                            "value": int(row.get("value", 0)) if row.get("value") != "" else 0,
                        })
        except Exception as e:
            logger.warning("Google Trends related queries failed: %s", e)

        # Related topics
        try:
            _rate_limit()
            related_topics = pytrends.related_topics()
            if keyword in related_topics:
                rising_topics = related_topics[keyword].get("rising")
                if rising_topics is not None and not rising_topics.empty:
                    for _, row in rising_topics.head(max_results).iterrows():
                        result["related_topics"].append({
                            "title": str(row.get("title", "")),
                            "type": str(row.get("type", "")),
                            "value": int(row.get("value", 0)) if row.get("value") != "" else 0,
                        })
        except Exception as e:
            logger.warning("Google Trends related topics failed: %s", e)

        # Interest over time
        try:
            _rate_limit()
            pytrends.build_payload([keyword], cat=0, timeframe="now 7-d")
            interest = pytrends.interest_over_time()
            if interest is not None and not interest.empty:
                # Convert to simple dict of date->value
                for date_idx, row in interest.iterrows():
                    date_str = date_idx.strftime("%Y-%m-%d") if hasattr(date_idx, "strftime") else str(date_idx)
                    result["interest_over_time"][date_str] = int(row.get(keyword, 0))
        except Exception as e:
            logger.warning("Google Trends interest over time failed: %s", e)

        logger.info(
            "Google Trends: %d rising queries, %d related topics",
            len(result["rising_queries"]),
            len(result["related_topics"]),
        )

    except ImportError:
        logger.warning("pytrends not installed, falling back to Google Trends scraping")
        result = _scrape_google_trends_fallback(niche, max_results)
    except Exception as e:
        logger.warning("Google Trends API error: %s", e)

    return result


def _scrape_google_trends_fallback(niche: str, max_results: int) -> Dict[str, Any]:
    """Fallback: scrape Google Trends explore page if pytrends fails."""
    result: Dict[str, Any] = {
        "rising_queries": [],
        "related_topics": [],
        "interest_over_time": {},
    }

    url = f"https://trends.google.com/trending?geo=US&category=entertainment"
    resp = _safe_request(url)
    if not resp:
        return result

    try:
        soup = BeautifulSoup(resp.text, "lxml")
        # Extract trending search terms from the page
        for item in soup.select(".mZ3RIc, .title-text"):
            text = item.get_text(strip=True)
            if text:
                result["rising_queries"].append({"query": text, "value": 0})
                if len(result["rising_queries"]) >= max_results:
                    break
    except Exception as e:
        logger.warning("Google Trends fallback scraping failed: %s", e)

    return result


# ---------------------------------------------------------------------------
# Reddit Trend Mining
# ---------------------------------------------------------------------------

def _get_subreddits_for_niche(niche: str) -> List[str]:
    """Map a niche to relevant subreddits."""
    mapping = {
        "gaming": ["gaming", "Games", "pcgaming", "PS5", "xbox", "nintendo"],
        "tech": ["technology", "gadgets", "apple", "Android", "programming", "artificial"],
        "finance": ["personalfinance", "investing", "CryptoCurrency", "wallstreetbets", "stocks"],
        "lifestyle": ["lifestyle", "selfimprovement", "Fitness", "Cooking", "travel", "SkincareAddiction"],
        "education": ["todayilearned", "science", "explainlikeimfive", "YouShouldKnow", "educationalgifs"],
        "entertainment": ["entertainment", "funny", "videos", "Unexpected", "nextfuckinglevel"],
    }
    return mapping.get(niche, ["all", "popular", "videos"])


def scrape_reddit_trending(niche: str, max_posts: int = 20) -> List[Dict[str, Any]]:
    """
    Scrape hot posts from niche-relevant subreddits using Reddit's JSON API.
    No OAuth required - uses old.reddit.com .json endpoints.
    """
    posts: List[Dict[str, Any]] = []
    subreddits = _get_subreddits_for_niche(niche)

    for sub in subreddits:
        if len(posts) >= max_posts:
            break

        url = f"https://old.reddit.com/r/{sub}/hot.json?limit=10"
        logger.info("Fetching Reddit r/%s hot posts...", sub)

        resp = _safe_request(url)
        if not resp:
            logger.warning("Failed to fetch r/%s", sub)
            _rate_limit()
            continue

        try:
            data = resp.json()
            children = data.get("data", {}).get("children", [])

            for child in children:
                if len(posts) >= max_posts:
                    break
                post = child.get("data", {})

                # Skip stickied/pinned posts
                if post.get("stickied"):
                    continue

                title = post.get("title", "")
                score = post.get("score", 0)
                num_comments = post.get("num_comments", 0)
                created_utc = post.get("created_utc", 0)
                permalink = post.get("permalink", "")
                subreddit = post.get("subreddit", sub)

                # Viral potential score: engagement ratio
                # Higher = more engaging relative to its age
                age_hours = max(1, (time.time() - created_utc) / 3600)
                engagement_ratio = (score + num_comments * 2) / age_hours

                # Normalize to 0-100 scale
                viral_score = min(100, int(engagement_ratio / 10))

                upload_date = datetime.utcfromtimestamp(created_utc).strftime("%Y-%m-%d %H:%M")

                posts.append({
                    "title": title,
                    "subreddit": subreddit,
                    "score": score,
                    "comments": num_comments,
                    "viral_score": viral_score,
                    "engagement_ratio": round(engagement_ratio, 2),
                    "posted_at": upload_date,
                    "url": f"https://reddit.com{permalink}",
                    "niche": _classify_niche(title),
                })

        except (json.JSONDecodeError, KeyError) as e:
            logger.warning("Error parsing Reddit JSON for r/%s: %s", sub, e)

        _rate_limit()

    # Sort by viral score descending
    posts.sort(key=lambda p: p["viral_score"], reverse=True)
    logger.info("Scraped %d Reddit posts across %d subreddits", len(posts), len(subreddits))
    return posts


# ---------------------------------------------------------------------------
# Competitor Analysis (YouTube Data API)
# ---------------------------------------------------------------------------

def analyze_competitors(
    channel_ids: List[str],
    youtube_auth=None,
    max_videos: int = 10,
) -> Dict[str, Any]:
    """
    Analyze competitor channels using YouTube Data API.
    Falls back to a stub if no auth is provided.
    """
    insights: Dict[str, Any] = {
        "channels_analyzed": 0,
        "competitors": [],
        "summary": {},
    }

    if not youtube_auth or not hasattr(youtube_auth, "youtube") or youtube_auth.youtube is None:
        logger.info("No YouTube API auth available - skipping competitor analysis (stubbed)")
        insights["summary"]["note"] = (
            "Competitor analysis requires YouTube Data API auth. "
            "Run with --mode setup to configure OAuth."
        )
        return insights

    youtube = youtube_auth.youtube

    for channel_id in channel_ids:
        _rate_limit()
        try:
            # Get channel info
            channel_resp = youtube.channels().list(
                part="snippet,statistics",
                id=channel_id,
            ).execute()

            if not channel_resp.get("items"):
                logger.warning("Channel not found: %s", channel_id)
                continue

            ch = channel_resp["items"][0]
            ch_name = ch["snippet"]["title"]
            ch_stats = ch.get("statistics", {})

            # Get recent videos
            _rate_limit()
            search_resp = youtube.search().list(
                part="snippet",
                channelId=channel_id,
                order="date",
                maxResults=max_videos,
                type="video",
            ).execute()

            video_ids = [item["id"]["videoId"] for item in search_resp.get("items", [])]

            # Get video statistics
            videos_data = []
            if video_ids:
                _rate_limit()
                vid_resp = youtube.videos().list(
                    part="snippet,statistics",
                    id=",".join(video_ids),
                ).execute()

                for v in vid_resp.get("items", []):
                    vs = v.get("statistics", {})
                    videos_data.append({
                        "title": v["snippet"]["title"],
                        "views": int(vs.get("viewCount", 0)),
                        "likes": int(vs.get("likeCount", 0)),
                        "comments": int(vs.get("commentCount", 0)),
                        "published_at": v["snippet"]["publishedAt"],
                        "format": _classify_niche(v["snippet"]["title"]),
                    })

            # Compute upload frequency
            if len(videos_data) >= 2:
                dates = sorted(
                    [v["published_at"] for v in videos_data],
                    reverse=True,
                )
                try:
                    d1 = datetime.fromisoformat(dates[0].replace("Z", "+00:00"))
                    d2 = datetime.fromisoformat(dates[-1].replace("Z", "+00:00"))
                    span_days = max(1, (d1 - d2).days)
                    uploads_per_week = round(len(dates) / span_days * 7, 1)
                except (ValueError, IndexError):
                    uploads_per_week = 0
            else:
                uploads_per_week = 0

            # Popular formats
            format_counts: Dict[str, int] = {}
            for v in videos_data:
                fmt = v["format"]
                format_counts[fmt] = format_counts.get(fmt, 0) + 1

            insights["competitors"].append({
                "channel_id": channel_id,
                "channel_name": ch_name,
                "subscribers": int(ch_stats.get("subscriberCount", 0)),
                "total_videos": int(ch_stats.get("videoCount", 0)),
                "uploads_per_week": uploads_per_week,
                "recent_videos": videos_data[:max_videos],
                "top_formats": dict(sorted(format_counts.items(), key=lambda x: -x[1])),
                "avg_views": (
                    round(sum(v["views"] for v in videos_data) / len(videos_data))
                    if videos_data else 0
                ),
            })
            insights["channels_analyzed"] += 1

        except Exception as e:
            logger.warning("Error analyzing competitor %s: %s", channel_id, e)

    # Summary
    if insights["competitors"]:
        avg_views_all = sum(c["avg_views"] for c in insights["competitors"])
        avg_views_all = round(avg_views_all / len(insights["competitors"]))
        all_formats: Dict[str, int] = {}
        for c in insights["competitors"]:
            for fmt, count in c["top_formats"].items():
                all_formats[fmt] = all_formats.get(fmt, 0) + count

        insights["summary"] = {
            "avg_views_per_competitor": avg_views_all,
            "most_common_formats": dict(sorted(all_formats.items(), key=lambda x: -x[1])),
            "channels_analyzed": insights["channels_analyzed"],
        }

    return insights


# ---------------------------------------------------------------------------
# Hook Generator
# ---------------------------------------------------------------------------

HOOK_TEMPLATES = [
    {
        "template": "POV: {topic}",
        "type": "curiosity_gap",
        "ctr_multiplier": 1.3,
        "description": "Point-of-view format that puts viewer in the scene",
        "example": "POV: You just found the secret to going viral",
    },
    {
        "template": "Wait for the end... ({topic})",
        "type": "curiosity_gap",
        "ctr_multiplier": 1.25,
        "description": "Creates suspense; viewer must watch until end",
        "example": "Wait for the end... (this edit blew up for a reason)",
    },
    {
        "template": "This changed everything about {topic}",
        "type": "transformation",
        "ctr_multiplier": 1.2,
        "description": "Transformation/revelation hook implying a big discovery",
        "example": "This changed everything about my morning routine",
    },
    {
        "template": "{number} things I wish I knew about {topic}",
        "type": "specificity",
        "ctr_multiplier": 1.35,
        "description": "Numbered list with personal angle builds curiosity",
        "example": "5 things I wish I knew about YouTube Shorts",
    },
    {
        "template": "Stop doing {mistake}! Do this instead ({topic})",
        "type": "emotional_trigger",
        "ctr_multiplier": 1.4,
        "description": "Negative-to-positive reversal triggers fear then relief",
        "example": "Stop doing this in your edits! Do this instead",
    },
    {
        "template": "Nobody talks about this {topic} trick",
        "type": "curiosity_gap",
        "ctr_multiplier": 1.3,
        "description": "Implies insider/secret knowledge",
        "example": "Nobody talks about this gaming setup trick",
    },
    {
        "template": "I tried {topic} for 7 days. Here's what happened.",
        "type": "emotional_trigger",
        "ctr_multiplier": 1.25,
        "description": "Experiment/results format with implied transformation",
        "example": "I tried every viral editing trend for 7 days. Here's what happened.",
    },
    {
        "template": "The truth about {topic} nobody tells you",
        "type": "curiosity_gap",
        "ctr_multiplier": 1.3,
        "description": "Conspiracy/insider angle creates intrigue",
        "example": "The truth about YouTube algorithm nobody tells you",
    },
    {
        "template": "{number} {topic} hacks that actually work",
        "type": "specificity",
        "ctr_multiplier": 1.35,
        "description": "Practical value with skepticism filter ('that actually work')",
        "example": "3 DaVinci Resolve hacks that actually work",
    },
    {
        "template": "How I {achievement} using only {topic}",
        "type": "transformation",
        "ctr_multiplier": 1.2,
        "description": "Personal success story with constraint creates intrigue",
        "example": "How I got 1M views using only free editing tools",
    },
    {
        "template": "If you do {topic}, watch this NOW",
        "type": "emotional_trigger",
        "ctr_multiplier": 1.3,
        "description": "Urgency + relevance creates immediate engagement",
        "example": "If you post Shorts, watch this NOW",
    },
    {
        "template": "Why {popular_thing} is {unexpected_take} ({topic})",
        "type": "emotional_trigger",
        "ctr_multiplier": 1.35,
        "description": "Contrarian take on popular opinion sparks debate",
        "example": "Why popular editing transitions are killing your retention",
    },
]


def generate_hooks(trending_topics: List[str], niche: str, count: int = 10) -> List[Dict[str, Any]]:
    """
    Generate hook suggestions based on trending topics and templates.
    Scores hooks by curiosity gap, emotional trigger, and specificity.
    """
    hooks: List[Dict[str, Any]] = []

    # Generate hooks from each template using trending topics
    for template_data in HOOK_TEMPLATES:
        if len(hooks) >= count * 2:  # Generate extra, then pick best
            break

        template = template_data["template"]
        topic = trending_topics[0] if trending_topics else niche

        # Fill in template
        filled = template.replace("{topic}", topic).replace("{niche}", niche)
        filled = filled.replace("{number}", str(random.choice([3, 5, 7])))
        filled = filled.replace("{mistake}", f"this common {niche} mistake")
        filled = filled.replace("{achievement}", "got 100K views in a week")
        filled = filled.replace("{popular_thing}", f"popular {niche} trends")
        filled = filled.replace("{unexpected_take}", "ruining your content")

        # Score: base from template multiplier + randomization for variety
        ctr_impact = template_data["ctr_multiplier"] * random.uniform(0.9, 1.1)
        ctr_impact = round(ctr_impact, 2)

        hooks.append({
            "hook": filled,
            "type": template_data["type"],
            "description": template_data["description"],
            "example_usage": template_data["example"].replace("{topic}", topic),
            "estimated_ctr_impact": ctr_impact,
            "template": template,
        })

    # Also generate hooks from trending topics directly
    for topic in trending_topics[:5]:
        if len(hooks) >= count * 2:
            break
        # Create topical hooks
        hooks.append({
            "hook": f"Everyone is talking about {topic}... but here's what they're missing",
            "type": "curiosity_gap",
            "description": "Rides the trend wave with a unique angle",
            "example_usage": f"Everyone is talking about {topic}... but here's what they're missing",
            "estimated_ctr_impact": 1.25,
            "template": "Trending topic hook",
        })

    # Sort by CTR impact and pick top N
    hooks.sort(key=lambda h: h["estimated_ctr_impact"], reverse=True)
    return hooks[:count]


# ---------------------------------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------------------------------

def run_trend_research(
    niche: str = "lifestyle",
    youtube_auth=None,
    competitor_channel_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Main entry point: runs all trend research modules and returns consolidated results.

    Args:
        niche: Content niche to research (gaming, tech, finance, lifestyle, etc.)
        youtube_auth: Optional YouTubeAuth instance for API access
        competitor_channel_ids: Optional list of competitor channel IDs for analysis

    Returns:
        Dict matching the output format specified in the task.
    """
    logger.info("=" * 60)
    logger.info("Starting trend research for niche: %s", niche)
    logger.info("=" * 60)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Collect trending topics from all sources for hook generation
    trending_topics: List[str] = []

    # --- YouTube Trending ---
    logger.info("[1/5] Scraping YouTube trending...")
    youtube_trending = scrape_youtube_trending()
    for v in youtube_trending:
        if v.get("title"):
            trending_topics.append(v["title"])
    logger.info("  -> %d videos found", len(youtube_trending))
    _rate_limit()

    # --- Google Trends ---
    logger.info("[2/5] Fetching Google Trends data...")
    google_trends = get_google_trends(niche)
    for q in google_trends.get("rising_queries", []):
        trending_topics.append(q.get("query", ""))
    for t in google_trends.get("related_topics", []):
        trending_topics.append(t.get("title", ""))
    logger.info(
        "  -> %d rising queries, %d related topics",
        len(google_trends.get("rising_queries", [])),
        len(google_trends.get("related_topics", [])),
    )

    # --- Reddit ---
    logger.info("[3/5] Scraping Reddit for trending posts...")
    reddit_hot = scrape_reddit_trending(niche)
    for p in reddit_hot:
        if p.get("title"):
            trending_topics.append(p["title"])
    logger.info("  -> %d posts found", len(reddit_hot))
    _rate_limit()

    # --- Competitor Analysis ---
    logger.info("[4/5] Running competitor analysis...")
    if competitor_channel_ids:
        competitor_insights = analyze_competitors(competitor_channel_ids, youtube_auth)
    else:
        competitor_insights = analyze_competitors([], youtube_auth)
    logger.info(
        "  -> %d channels analyzed",
        competitor_insights.get("channels_analyzed", 0),
    )

    # --- Hook Generator ---
    logger.info("[5/6] Generating hooks from trends...")
    # Use the top trending topics from all sources
    unique_topics = list(dict.fromkeys(trending_topics))[:20]  # deduplicate, keep order
    top_hooks = generate_hooks(unique_topics, niche, count=10)
    logger.info("  -> %d hooks generated", len(top_hooks))

    # Build recommended topics from combined signals
    recommended_topics = _build_recommended_topics(youtube_trending, google_trends, reddit_hot, niche)

    # --- AI Trend Analysis (optional enrichment) ---
    logger.info("[6/6] Running AI trend analysis...")
    ai_trend_analysis = _ai_analyze_trends(niche, unique_topics[:10])
    if ai_trend_analysis:
        logger.info("  -> AI analysis generated (%d chars)", len(ai_trend_analysis))

    # Assemble final result
    result = {
        "timestamp": timestamp,
        "niche": niche,
        "youtube_trending": youtube_trending,
        "google_trends_rising": google_trends,
        "reddit_hot": reddit_hot,
        "top_hooks": top_hooks,
        "recommended_topics": recommended_topics,
        "competitor_insights": competitor_insights,
        "ai_trend_analysis": ai_trend_analysis,
    }

    # Save to memory
    _save_research(result)

    # Print summary
    _print_summary(result)

    return result


def _build_recommended_topics(
    youtube_trending: List[Dict],
    google_trends: Dict[str, Any],
    reddit_hot: List[Dict],
    niche: str,
) -> List[Dict[str, Any]]:
    """
    Score and rank topics from all sources to produce recommended content ideas.
    """
    topic_scores: Dict[str, Dict[str, Any]] = {}

    # Score YouTube trending videos by views
    for v in youtube_trending:
        title = v.get("title", "")
        if not title:
            continue
        key = title[:80]  # Use truncated title as key
        topic_scores[key] = {
            "topic": title,
            "source": "youtube_trending",
            "views": v.get("views", 0),
            "niche": v.get("niche", "other"),
            "score": min(50, v.get("views", 0) // 100_000),  # up to 50 points from views
        }

    # Score Google Trends rising queries
    for q in google_trends.get("rising_queries", []):
        query = q.get("query", "")
        if not query:
            continue
        key = query[:80]
        existing = topic_scores.get(key)
        value = q.get("value", 0)
        if existing:
            existing["score"] += min(30, value // 100)
            existing["source"] += "+google_trends"
        else:
            topic_scores[key] = {
                "topic": query,
                "source": "google_trends",
                "trend_value": value,
                "niche": _classify_niche(query),
                "score": min(30, value // 100),
            }

    # Score Reddit posts by viral_score
    for p in reddit_hot:
        title = p.get("title", "")
        if not title:
            continue
        key = title[:80]
        existing = topic_scores.get(key)
        vs = p.get("viral_score", 0)
        if existing:
            existing["score"] += vs
            existing["source"] += "+reddit"
        else:
            topic_scores[key] = {
                "topic": title,
                "source": f"reddit/r/{p.get('subreddit', '')}",
                "reddit_score": p.get("score", 0),
                "reddit_comments": p.get("comments", 0),
                "niche": p.get("niche", "other"),
                "score": vs,
            }

    # Sort by score, return top 10
    ranked = sorted(topic_scores.values(), key=lambda t: t["score"], reverse=True)
    return ranked[:10]


def _ai_analyze_trends(niche: str, topics: List[str]) -> str:
    """Use AI to analyze and enrich trend data with deeper insights."""
    try:
        from ai_integration import get_ai_client, PromptTemplates
        ai = get_ai_client()
        if not ai.available:
            return ""
        prompt = PromptTemplates.trend_prompt(niche)
        if topics:
            prompt += f"\n\nContext from scrapers: {', '.join(topics[:8])}"
        return ai.generate(prompt, system=PromptTemplates.TREND_SYSTEM)
    except ImportError:
        return ""


def _save_research(result: Dict[str, Any]) -> None:
    """Save research results to memory directory."""
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    filepath = MEMORY_DIR / f"trend_research_{date_str}.json"

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, default=str)

    logger.info("Research saved to %s", filepath)


def _print_summary(result: Dict[str, Any]) -> None:
    """Print a human-readable summary of research results."""
    print("\n" + "=" * 60)
    print("TREND RESEARCH RESULTS")
    print("=" * 60)
    print(f"Timestamp: {result['timestamp']}")
    print(f"Niche: {result['niche']}")

    print(f"\nYouTube Trending: {len(result['youtube_trending'])} videos found")
    if result["youtube_trending"]:
        for v in result["youtube_trending"][:5]:
            views_str = f"{v['views']:,}" if v.get("views") else "N/A"
            print(f"  - {v['title']} ({views_str} views) [{v.get('niche', '?')}]")

    gr = result["google_trends_rising"]
    print(f"\nGoogle Trends Rising Queries: {len(gr.get('rising_queries', []))}")
    for q in gr.get("rising_queries", [])[:5]:
        print(f"  - {q['query']} (value: {q.get('value', 0)})")

    print(f"\nReddit Hot Posts: {len(result['reddit_hot'])}")
    for p in result["reddit_hot"][:5]:
        print(f"  - [{p['score']} pts] {p['title']} (viral: {p['viral_score']}/100)")

    print(f"\nTop Hooks ({len(result['top_hooks'])}):")
    for i, h in enumerate(result["top_hooks"][:5], 1):
        print(f"  {i}. {h['hook']}")
        print(f"     Type: {h['type']} | Est. CTR: x{h['estimated_ctr_impact']}")

    print(f"\nRecommended Topics ({len(result['recommended_topics'])}):")
    for t in result["recommended_topics"][:5]:
        print(f"  - {t['topic']} (score: {t['score']}, source: {t['source']})")

    print("\n" + "=" * 60)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    parser = argparse.ArgumentParser(description="YouTube Viral Bot - Trend Research")
    parser.add_argument("--niche", type=str, default="lifestyle", help="Content niche")
    parser.add_argument(
        "--competitors",
        type=str,
        nargs="*",
        default=None,
        help="Competitor channel IDs (space-separated)",
    )
    args = parser.parse_args()

    run_trend_research(niche=args.niche, competitor_channel_ids=args.competitors)
