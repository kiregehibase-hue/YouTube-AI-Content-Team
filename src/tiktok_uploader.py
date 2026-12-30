"""
TikTok Uploader
Browser-based TikTok video uploading via Playwright.
Session persisted via saved browser state (cookies/localStorage).

Usage:
    python src/tiktok_uploader.py --setup        # First-time login
    python src/tiktok_uploader.py --check        # Verify session
    python src/tiktok_uploader.py --video path.mp4 --caption "Title" --hashtags "#fyp,#viral"
"""

import json
import time
import random
import logging
import argparse
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass

from loguru import logger

PROJECT_ROOT = Path(__file__).parent.parent
MEMORY_DIR = PROJECT_ROOT / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class UploadResult:
    """Result of a TikTok upload attempt."""
    success: bool
    video_url: Optional[str] = None
    error: Optional[str] = None


class TikTokUploader:
    """
    Automates TikTok video uploads via Playwright browser.

    Session is persisted via storage_state() to the configured
    browser_state file. Re-runs load saved session — no re-login
    unless the session expires.
    """

    def __init__(self, headless: bool = True, browser_state: Optional[Path] = None):
        self.headless = headless
        self.browser_state = browser_state or (MEMORY_DIR / "tiktok_browser_state.json")
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    def _ensure_playwright(self):
        """Import Playwright, raise clear error if missing."""
        try:
            from playwright.sync_api import sync_playwright
            return sync_playwright
        except ImportError:
            raise RuntimeError(
                "Playwright not installed. Run:\n"
                "  pip install playwright\n"
                "  playwright install chromium"
            )

    # ── SESSION MANAGEMENT ────────────────────────────────────────

    def setup(self) -> bool:
        """
        Open a visible browser for manual TikTok login.
        Waits for user to log in, then saves session.
        Returns True if session was saved.
        """
        sync_playwright = self._ensure_playwright()
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=False)
        self._context = self._browser.new_context(
            viewport={"width": 1440, "height": 900},
        )
        self._page = self._context.new_page()

        logger.info("Opening TikTok for login...")
        self._page.goto("https://www.tiktok.com/login", wait_until="domcontentloaded", timeout=60000)
        self._page.wait_for_timeout(3000)

        print("\n" + "=" * 60)
        print("  TIKTOK BROWSER LOGIN")
        print("=" * 60)
        print("  1. Log in to your TikTok account in the browser")
        print("  2. Complete any 2FA or captcha prompts")
        print("  3. Make sure you land on tiktok.com (logged in)")
        print("  4. Press ENTER here when done")
        print("=" * 60 + "\n")

        input("Press ENTER after logging in...")

        # Save storage state (cookies + localStorage)
        state = self._context.storage_state()
        self.browser_state.parent.mkdir(parents=True, exist_ok=True)
        with open(self.browser_state, "w") as f:
            json.dump(state, f, indent=2)

        logger.info(f"Session saved to {self.browser_state}")
        self._cleanup()
        return True

    def is_logged_in(self) -> bool:
        """Check if a saved session exists and appears valid."""
        if not self.browser_state.exists():
            return False

        try:
            sync_playwright = self._ensure_playwright()
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=True)
            self._context = self._browser.new_context(storage_state=str(self.browser_state))
            self._page = self._context.new_page()

            self._page.goto("https://www.tiktok.com/upload", wait_until="domcontentloaded", timeout=30000)
            self._page.wait_for_timeout(3000)

            # Check if we're on the upload page (logged in) or redirected to login
            current_url = self._page.url
            is_valid = "/login" not in current_url and "/upload" in current_url

            self._cleanup()
            return is_valid

        except Exception as e:
            logger.warning(f"Session check failed: {e}")
            self._cleanup()
            return False

    # ── UPLOAD ────────────────────────────────────────────────────

    def upload_video(
        self,
        video_path: str,
        caption: str,
        hashtags: Optional[List[str]] = None,
        privacy: str = "public",
        timeout: int = 120,
    ) -> UploadResult:
        """
        Upload a video to TikTok.

        Args:
            video_path: Path to the video file
            caption: Caption text
            hashtags: List of hashtag strings (e.g. ["#fyp", "#viral"])
            privacy: "public", "friends", or "private"
            timeout: Upload timeout in seconds

        Returns:
            UploadResult with success status and video URL or error
        """
        video_file = Path(video_path)
        if not video_file.exists():
            return UploadResult(success=False, error=f"Video not found: {video_path}")

        if not self.browser_state.exists():
            return UploadResult(
                success=False,
                error="No saved session. Run: python main.py tiktok --setup"
            )

        # Build full caption with hashtags
        full_caption = caption
        if hashtags:
            full_caption = caption + "\n\n" + " ".join(hashtags)

        try:
            sync_playwright = self._ensure_playwright()
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=self.headless)
            self._context = self._browser.new_context(
                storage_state=str(self.browser_state),
                viewport={"width": 1440, "height": 900},
            )
            self._page = self._context.new_page()

            # Navigate to upload page
            logger.info("Opening TikTok upload page...")
            self._page.goto("https://www.tiktok.com/upload", wait_until="domcontentloaded", timeout=60000)
            self._page.wait_for_timeout(3000)

            # Check for login redirect
            if "/login" in self._page.url:
                self._cleanup()
                return UploadResult(
                    success=False,
                    error="Session expired. Run: python main.py tiktok --setup"
                )

            # Wait for upload page to fully load
            self._page.wait_for_timeout(2000)

            # ── Upload file ──
            logger.info(f"Uploading: {video_file.name}")

            # Look for file input element (hidden)
            file_input = self._page.locator('input[type="file"][accept="video/*"]')
            if file_input.count() == 0:
                file_input = self._page.locator('input[type="file"]')

            if file_input.count() == 0:
                # Try clicking the upload area first to reveal the input
                upload_area = self._page.locator('[class*="upload"], [class*="Upload"]').first
                if upload_area.count() > 0:
                    upload_area.click()
                    self._page.wait_for_timeout(1000)
                    file_input = self._page.locator('input[type="file"]')

            if file_input.count() == 0:
                self._cleanup()
                return UploadResult(success=False, error="Could not find file upload input")

            file_input.first.set_input_files(str(video_file))
            logger.info("File selected, waiting for upload processing...")

            # Wait for video to process (can take 10-30s)
            self._page.wait_for_timeout(15000)

            # ── Set caption ──
            self._set_caption(full_caption)

            # Random delay to appear human
            self._page.wait_for_timeout(random.randint(1000, 3000))

            # ── Set privacy ──
            self._set_privacy(privacy)

            # Random delay
            self._page.wait_for_timeout(random.randint(1000, 2000))

            # ── Click Post/Publish ──
            self._click_publish()

            # Wait for upload to complete
            logger.info("Waiting for upload to complete...")
            result = self._wait_for_upload_complete(timeout)

            self._cleanup()
            return result

        except Exception as e:
            logger.error(f"TikTok upload failed: {e}")
            self._cleanup()
            return UploadResult(success=False, error=f"Upload failed: {e}")

    # ── PRIVATE HELPERS ───────────────────────────────────────────

    def _set_caption(self, text: str) -> None:
        """Fill the caption/description field."""
        try:
            # Look for caption editor — TikTok uses a contenteditable div
            caption_editor = self._page.locator(
                '[data-e2e="caption-input"], '
                '[role="textbox"], '
                'div[contenteditable="true"]'
            ).first

            if caption_editor.count() > 0:
                caption_editor.click()
                self._page.wait_for_timeout(500)
                # Clear existing text and type new caption
                caption_editor.fill("")
                self._page.wait_for_timeout(300)
                caption_editor.type(text, delay=random.randint(20, 50))
                logger.info("Caption set")
            else:
                logger.warning("Could not find caption editor")
        except Exception as e:
            logger.warning(f"Failed to set caption: {e}")

    def _set_privacy(self, privacy: str) -> None:
        """Select privacy setting."""
        try:
            # TikTok privacy is usually a dropdown or radio group
            privacy_option = self._page.locator(
                f'[data-e2e="visibility-{privacy}"], '
                f'text="{privacy.title()}"'
            ).first

            if privacy_option.count() > 0:
                privacy_option.click()
                self._page.wait_for_timeout(500)
                logger.info(f"Privacy set to: {privacy}")
        except Exception as e:
            logger.warning(f"Failed to set privacy: {e}")

    def _click_publish(self) -> None:
        """Click the Post/Publish button."""
        try:
            # Look for post button with various selectors
            post_btn = self._page.locator(
                '[data-e2e="post-btn"], '
                'button:has-text("Post"), '
                'button:has-text("Publish")'
            ).first

            if post_btn.count() > 0:
                post_btn.click()
                logger.info("Clicked Post button")
            else:
                logger.warning("Could not find Post button")
        except Exception as e:
            logger.warning(f"Failed to click Post: {e}")

    def _wait_for_upload_complete(self, timeout: int) -> UploadResult:
        """Wait for upload to finish, return result."""
        start = time.time()

        while time.time() - start < timeout:
            self._page.wait_for_timeout(3000)

            # Check for success indicators
            try:
                # Success: redirected to video page or "uploaded" message
                url = self._page.url
                if "/video/" in url:
                    return UploadResult(success=True, video_url=url)

                # Check for success text on page
                success_text = self._page.locator('text=/uploaded|success|published/i')
                if success_text.count() > 0:
                    return UploadResult(success=True, video_url=url)

                # Check for error indicators
                error_text = self._page.locator('text=/error|failed|try again/i')
                if error_text.count() > 0:
                    error_msg = error_text.first.inner_text()
                    return UploadResult(success=False, error=f"TikTok error: {error_msg}")

            except Exception:
                pass

        return UploadResult(success=False, error=f"Upload timed out after {timeout}s")

    def _cleanup(self) -> None:
        """Close browser resources."""
        try:
            if self._page:
                self._page.close()
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None


# ── CLI ───────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="TikTok Uploader (Playwright)")
    parser.add_argument("--setup", action="store_true", help="Save login session")
    parser.add_argument("--check", action="store_true", help="Verify saved session")
    parser.add_argument("--video", type=str, help="Video file path")
    parser.add_argument("--caption", type=str, default="", help="Caption text")
    parser.add_argument("--hashtags", type=str, default="", help="Comma-separated hashtags")
    parser.add_argument("--privacy", type=str, default="public", choices=["public", "friends", "private"])
    parser.add_argument("--headed", action="store_true", help="Show browser window")
    args = parser.parse_args()

    uploader = TikTokUploader(headless=not args.headed)

    if args.setup:
        if uploader.setup():
            print("Session saved! You can now upload via CLI or pipeline.")
        else:
            print("Setup failed.")
        return

    if args.check:
        if uploader.is_logged_in():
            print("Session is valid.")
        else:
            print("Session expired or missing. Run: python main.py tiktok --setup")
        return

    if args.video:
        hashtags = [h.strip() for h in args.hashtags.split(",") if h.strip()] if args.hashtags else []
        result = uploader.upload_video(
            video_path=args.video,
            caption=args.caption,
            hashtags=hashtags,
            privacy=args.privacy,
        )
        if result.success:
            print(f"Uploaded: {result.video_url}")
        else:
            print(f"Failed: {result.error}")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
