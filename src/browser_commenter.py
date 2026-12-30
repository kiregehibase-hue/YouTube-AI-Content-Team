"""
Browser-Based YouTube Commenter
Uses Playwright to automate commenting on other channels' videos.
Bypasses YouTube API restrictions on niche video commenting.

Usage:
    from browser_commenter import BrowserCommenter
    commenter = BrowserCommenter()
    commenter.comment_on_video(video_id, comment_text)
"""

import time
import random
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
COOKIES_FILE = PROJECT_ROOT / "cookies" / "youtube_cookies.json"


@dataclass
class BrowserCommentResult:
    """Result of a browser-based comment attempt."""
    video_id: str
    video_title: str
    comment_text: str
    success: bool
    error: Optional[str] = None


class BrowserCommenter:
    """
    Automates YouTube commenting via browser (Playwright).
    Used for commenting on other channels' videos where API is restricted.
    """

    def __init__(self, headless: bool = True, cookies_file: Optional[Path] = None):
        """
        Args:
            headless: Run browser in headless mode
            cookies_file: Path to saved YouTube cookies for authentication
        """
        self.headless = headless
        self.cookies_file = cookies_file or COOKIES_FILE
        self._browser = None
        self._context = None
        self._page = None

    def _ensure_playwright(self):
        """Ensure Playwright is installed."""
        try:
            from playwright.sync_api import sync_playwright
            return sync_playwright
        except ImportError:
            logger.error("Playwright not installed. Run: pip install playwright && playwright install chromium")
            raise

    def _load_cookies(self) -> List[Dict[str, Any]]:
        """Load YouTube cookies from file."""
        import json
        if self.cookies_file.exists():
            with open(self.cookies_file, 'r') as f:
                return json.load(f)
        return []

    def _save_cookies(self, cookies: List[Dict[str, Any]]) -> None:
        """Save YouTube cookies to file."""
        import json
        self.cookies_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.cookies_file, 'w') as f:
            json.dump(cookies, f, indent=2)
        logger.info(f"Cookies saved to {self.cookies_file}")

    def start_browser(self) -> None:
        """Start the browser and load YouTube with cookies."""
        sync_playwright = self._ensure_playwright()
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
        )

        # Load cookies if available
        cookies = self._load_cookies()
        if cookies:
            self._context.add_cookies(cookies)
            logger.info(f"Loaded {len(cookies)} cookies")

        self._page = self._context.new_page()
        logger.info("Browser started")

    def stop_browser(self) -> None:
        """Close the browser."""
        if self._page:
            self._page.close()
        if self._context:
            self._context.close()
        if self._browser:
            self._browser.close()
        if hasattr(self, '_playwright') and self._playwright:
            self._playwright.stop()
        logger.info("Browser stopped")

    def save_login_cookies(self) -> bool:
        """
        Open YouTube and wait for manual login, then save cookies.
        Returns True if cookies were saved.
        """
        sync_playwright = self._ensure_playwright()
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=False)  # Must be visible
        self._context = self._browser.new_context()
        self._page = self._context.new_page()

        logger.info("Opening YouTube for login...")
        self._page.goto("https://www.youtube.com", wait_until="networkidle")

        print("\n" + "=" * 60)
        print("  YOUTUBE BROWSER LOGIN")
        print("=" * 60)
        print("  1. Log in to your Google account in the browser")
        print("  2. Make sure you're on youtube.com")
        print("  3. Press ENTER here when logged in")
        print("=" * 60 + "\n")

        input("Press ENTER after logging in...")

        # Save cookies
        cookies = self._context.cookies()
        self._save_cookies(cookies)

        self.stop_browser()
        return len(cookies) > 0

    def comment_on_video(self, video_id: str, comment_text: str, wait_seconds: int = 5) -> BrowserCommentResult:
        """
        Post a comment on a YouTube video using browser automation.

        Args:
            video_id: YouTube video ID
            comment_text: Comment text to post
            wait_seconds: Seconds to wait between actions (anti-detection)

        Returns:
            BrowserCommentResult with success status
        """
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        video_title = ""

        try:
            if not self._page:
                self.start_browser()

            logger.info(f"Opening video: {video_url}")
            self._page.goto(video_url, wait_until="networkidle", timeout=30000)

            # Get video title
            try:
                title_elem = self._page.locator("h1.ytd-watch-metadata yt-formatted-string")
                video_title = title_elem.inner_text(timeout=5000)
                logger.info(f"Video: {video_title}")
            except Exception:
                video_title = f"Video {video_id}"

            # Wait for page to load
            time.sleep(wait_seconds)

            # Scroll to comments section
            self._page.evaluate("window.scrollTo(0, 600)")
            time.sleep(2)

            # Find and click the comment box
            try:
                # Try the simple comment box first
                comment_box = self._page.locator("#placeholder-area")
                comment_box.click(timeout=10000)
                time.sleep(1)

                # Type in the comment input
                comment_input = self._page.locator("#contenteditable-root")
                comment_input.fill(comment_text)
                time.sleep(2)

                # Click the comment button
                submit_button = self._page.locator("#submit-button")
                submit_button.click(timeout=5000)
                time.sleep(3)

                logger.info(f"  Comment posted on {video_id}: {comment_text[:50]}...")
                return BrowserCommentResult(
                    video_id=video_id,
                    video_title=video_title,
                    comment_text=comment_text,
                    success=True
                )

            except Exception as e:
                # Alternative selector approach
                try:
                    # Try aria-label selectors
                    comment_area = self._page.locator('[aria-label="Add a comment…"]')
                    comment_area.click(timeout=5000)
                    time.sleep(1)

                    comment_input = self._page.locator('[contenteditable="true"]').last
                    comment_input.fill(comment_text)
                    time.sleep(2)

                    submit = self._page.locator('button:has-text("Comment")').last
                    submit.click(timeout=5000)
                    time.sleep(3)

                    logger.info(f"  Comment posted (alt method) on {video_id}: {comment_text[:50]}...")
                    return BrowserCommentResult(
                        video_id=video_id,
                        video_title=video_title,
                        comment_text=comment_text,
                        success=True
                    )
                except Exception as e2:
                    error_msg = f"Could not post comment: {e2}"
                    logger.error(f"  {error_msg}")
                    return BrowserCommentResult(
                        video_id=video_id,
                        video_title=video_title,
                        comment_text=comment_text,
                        success=False,
                        error=error_msg
                    )

        except Exception as e:
            error_msg = f"Browser error: {e}"
            logger.error(f"  {error_msg}")
            return BrowserCommentResult(
                video_id=video_id,
                video_title=video_title or video_id,
                comment_text=comment_text,
                success=False,
                error=error_msg
            )

    def comment_on_multiple_videos(
        self,
        videos: List[Dict[str, Any]],
        comment_templates: List[str],
        delay_between: int = 30
    ) -> List[BrowserCommentResult]:
        """
        Post comments on multiple videos with delays.

        Args:
            videos: List of dicts with 'video_id' and 'title' keys
            comment_templates: List of comment templates to choose from
            delay_between: Seconds to wait between comments

        Returns:
            List of BrowserCommentResult
        """
        import random

        results = []
        try:
            self.start_browser()

            for i, video in enumerate(videos):
                video_id = video['video_id']
                comment_text = random.choice(comment_templates)

                logger.info(f"\n[{i+1}/{len(videos)}] Commenting on: {video.get('title', video_id)}")
                result = self.comment_on_video(video_id, comment_text)
                results.append(result)

                if result.success:
                    # Random delay between 20-40 seconds to avoid detection
                    actual_delay = random.randint(delay_between - 10, delay_between + 10)
                    logger.info(f"  Waiting {actual_delay}s before next comment...")
                    time.sleep(actual_delay)

        finally:
            self.stop_browser()

        # Summary
        success_count = sum(1 for r in results if r.success)
        logger.info(f"\nBrowser commenting complete: {success_count}/{len(videos)} successful")

        return results


# ── CLI ──────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Browser-based YouTube commenter")
    parser.add_argument("video_id", help="YouTube video ID to comment on")
    parser.add_argument("--comment", "-c", help="Comment text", default="This game looks INSANE! Just started my own series on this 🎮")
    parser.add_argument("--login", action="store_true", help="Save login cookies first")
    parser.add_argument("--headed", action="store_true", help="Show browser window")
    args = parser.parse_args()

    commenter = BrowserCommenter(headless=not args.headed)

    if args.login:
        if commenter.save_login_cookies():
            print("Cookies saved! You can now use browser commenting.")
        return

    result = commenter.comment_on_video(args.video_id, args.comment)
    if result.success:
        print(f"Success! Comment posted on: {result.video_title}")
    else:
        print(f"Failed: {result.error}")


if __name__ == "__main__":
    main()
