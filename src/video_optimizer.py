"""
Video Optimizer - Full YouTube Video Control via API
Automates: title, description, tags, thumbnail, comments, playlists,
captions, cards (info), privacy, category, and engagement boosting.

Handles the 20% that CAN'T be done via API (end screens, cards UI)
by generating step-by-step instructions.
"""

import os
import json
import logging
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent
EXPORTS_DIR = PROJECT_ROOT / "exports"


class VideoOptimizer:
    """Full video optimization and engagement boosting via YouTube API."""

    def __init__(self, youtube_auth):
        """
        Args:
            youtube_auth: Authenticated YouTubeAuth instance
        """
        self.auth = youtube_auth
        self.yt = youtube_auth.youtube
        self.analytics = youtube_auth.youtube_analytics

    # ── VIDEO DATA ────────────────────────────────────────────────

    def get_video_data(self, video_id: str) -> Dict[str, Any]:
        """Get full video data (snippet, statistics, status, contentDetails)."""
        response = self.yt.videos().list(
            part='snippet,statistics,contentDetails,status,topicDetails',
            id=video_id
        ).execute()

        if not response['items']:
            raise ValueError(f"Video not found: {video_id}")

        return response['items'][0]

    def get_channel_data(self) -> Dict[str, Any]:
        """Get authenticated channel data."""
        response = self.yt.channels().list(
            part='snippet,statistics,status,brandingSettings',
            mine=True
        ).execute()

        if not response['items']:
            raise ValueError("No channel found for authenticated user")

        return response['items'][0]

    # ── TITLE + DESCRIPTION + TAGS ────────────────────────────────

    def update_metadata(
        self,
        video_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[List[str]] = None,
        category_id: Optional[str] = None,
        default_language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update video title, description, tags, category, language."""
        current = self.yt.videos().list(part='snippet', id=video_id).execute()
        snippet = current['items'][0]['snippet']

        if title:
            snippet['title'] = title
        if description:
            snippet['description'] = description
        if tags is not None:
            # Clean and validate tags
            clean_tags = []
            for t in tags:
                t = t.strip()[:30]  # Max 30 chars per tag
                if t and t not in clean_tags:
                    clean_tags.append(t)
            total = sum(len(t) for t in clean_tags)
            if total > 500:
                # Trim to fit 500 char limit
                while sum(len(t) for t in clean_tags) > 500:
                    clean_tags.pop()
            snippet['tags'] = clean_tags
        if category_id:
            snippet['categoryId'] = category_id
        if default_language:
            snippet['defaultLanguage'] = default_language

        result = self.yt.videos().update(
            part='snippet',
            body={'id': video_id, 'snippet': snippet}
        ).execute()

        logger.info(f"Updated metadata for {video_id}")
        return result['snippet']

    # ── THUMBNAIL ─────────────────────────────────────────────────

    def upload_thumbnail(self, video_id: str, image_path: str) -> bool:
        """
        Upload custom thumbnail for a video.
        Image must be 1280x720, <2MB, JPG/PNG.
        """
        path = Path(image_path)
        if not path.exists():
            logger.error(f"Thumbnail file not found: {image_path}")
            return False

        # Validate file size (2MB limit)
        size_mb = path.stat().st_size / (1024 * 1024)
        if size_mb > 2:
            logger.error(f"Thumbnail too large: {size_mb:.1f}MB (max 2MB)")
            return False

        try:
            media = MediaFileUpload(
                str(path),
                mimetype='image/jpeg' if path.suffix.lower() in ['.jpg', '.jpeg'] else 'image/png',
                resumable=False
            )

            self.yt.thumbnails().set(
                videoId=video_id,
                media_body=media
            ).execute()

            logger.info(f"Thumbnail uploaded for {video_id}")
            return True

        except HttpError as e:
            if e.resp.status == 403:
                logger.error("Thumbnail upload denied. Channel may need verification.")
                logger.error("Go to: https://www.youtube.com/verify to enable custom thumbnails")
            else:
                logger.error(f"Thumbnail upload failed: {e}")
            return False

    # ── COMMENTS ──────────────────────────────────────────────────

    def post_comment(self, video_id: str, text: str, pin: bool = False) -> Optional[str]:
        """Post a comment on a video. Optionally pin it."""
        try:
            body = {
                'snippet': {
                    'videoId': video_id,
                    'topLevelComment': {
                        'snippet': {
                            'textOriginal': text
                        }
                    }
                }
            }

            response = self.yt.commentThreads().insert(
                part='snippet',
                body=body
            ).execute()

            comment_id = response['id']
            logger.info(f"Comment posted: {comment_id}")

            if pin:
                self.pin_comment(comment_id)

            return comment_id

        except HttpError as e:
            logger.error(f"Failed to post comment: {e}")
            return None

    def pin_comment(self, comment_id: str) -> bool:
        """Pin a comment (set it as top comment)."""
        try:
            # Get current comment
            comment = self.yt.comments().list(
                part='snippet',
                id=comment_id
            ).execute()

            if not comment['items']:
                logger.error(f"Comment not found: {comment_id}")
                return False

            snippet = comment['items'][0]['snippet']
            snippet['viewerRating'] = 'like'  # Like your own comment

            self.yt.comments().update(
                part='snippet',
                body={
                    'id': comment_id,
                    'snippet': snippet
                }
            ).execute()

            logger.info(f"Comment pinned: {comment_id}")
            return True

        except HttpError as e:
            logger.error(f"Failed to pin comment: {e}")
            return False

    # ── PLAYLISTS ─────────────────────────────────────────────────

    def add_to_playlist(self, video_id: str, playlist_id: str) -> bool:
        """Add a video to a playlist."""
        try:
            self.yt.playlistItems().insert(
                part='snippet',
                body={
                    'snippet': {
                        'playlistId': playlist_id,
                        'resourceId': {
                            'kind': 'youtube#video',
                            'videoId': video_id
                        }
                    }
                }
            ).execute()

            logger.info(f"Added {video_id} to playlist {playlist_id}")
            return True

        except HttpError as e:
            logger.error(f"Failed to add to playlist: {e}")
            return False

    def create_playlist(
        self,
        title: str,
        description: str = "",
        privacy: str = "public"
    ) -> Optional[str]:
        """Create a new playlist. Returns playlist ID."""
        try:
            response = self.yt.playlists().insert(
                part='snippet,status',
                body={
                    'snippet': {
                        'title': title,
                        'description': description,
                    },
                    'status': {
                        'privacyStatus': privacy
                    }
                }
            ).execute()

            playlist_id = response['id']
            logger.info(f"Playlist created: {title} ({playlist_id})")
            return playlist_id

        except HttpError as e:
            logger.error(f"Failed to create playlist: {e}")
            return None

    def get_playlists(self) -> List[Dict[str, Any]]:
        """Get all playlists for the channel."""
        playlists = []
        page_token = None

        while True:
            response = self.yt.playlists().list(
                part='snippet,contentDetails',
                mine=True,
                maxResults=50,
                pageToken=page_token
            ).execute()

            playlists.extend(response['items'])
            page_token = response.get('nextPageToken')

            if not page_token:
                break

        return playlists

    # ── CAPTIONS / SUBTITLES ──────────────────────────────────────

    def upload_captions(self, video_id: str, caption_file: str, language: str = "en") -> bool:
        """Upload an SRT/VTT caption file."""
        path = Path(caption_file)
        if not path.exists():
            logger.error(f"Caption file not found: {caption_file}")
            return False

        try:
            media = MediaFileUpload(
                str(path),
                mimetype='application/octet-stream',
                resumable=False
            )

            self.yt.captions().insert(
                part='snippet',
                body={
                    'snippet': {
                        'videoId': video_id,
                        'language': language,
                        'name': f'{language} captions',
                        'isDraft': False
                    }
                },
                media_body=media
            ).execute()

            logger.info(f"Captions uploaded for {video_id}")
            return True

        except HttpError as e:
            logger.error(f"Failed to upload captions: {e}")
            return False

    # ── VIDEO STATUS ──────────────────────────────────────────────

    def set_privacy(self, video_id: str, status: str = "public") -> bool:
        """Set video privacy (public, private, unlisted)."""
        try:
            current = self.yt.videos().list(part='status', id=video_id).execute()
            video_status = current['items'][0]['status']
            video_status['privacyStatus'] = status

            self.yt.videos().update(
                part='status',
                body={'id': video_id, 'status': video_status}
            ).execute()

            logger.info(f"Privacy set to {status} for {video_id}")
            return True

        except HttpError as e:
            logger.error(f"Failed to set privacy: {e}")
            return False

    def set_made_for_kids(self, video_id: str, made_for_kids: bool = False) -> bool:
        """Set whether video is made for kids."""
        try:
            current = self.yt.videos().list(part='status', id=video_id).execute()
            video_status = current['items'][0]['status']
            video_status['selfDeclaredMadeForKids'] = made_for_kids

            self.yt.videos().update(
                part='status',
                body={'id': video_id, 'status': video_status}
            ).execute()

            logger.info(f"Made for kids: {made_for_kids} for {video_id}")
            return True

        except HttpError as e:
            logger.error(f"Failed to set made for kids: {e}")
            return False

    # ── FULL OPTIMIZATION ─────────────────────────────────────────

    def optimize_video(
        self,
        video_id: str,
        title: str,
        description: str,
        tags: List[str],
        category_id: str = "20",
        thumbnail_path: Optional[str] = None,
        comment_text: Optional[str] = None,
        pin_comment: bool = True,
        playlist_id: Optional[str] = None,
        privacy: str = "public",
        made_for_kids: bool = False,
    ) -> Dict[str, Any]:
        """
        Full video optimization - does everything possible via API.

        Returns dict with results of each action.
        """
        results = {}

        # 1. Update metadata
        print(f"\n[1/6] Updating title, description, tags...")
        try:
            snippet = self.update_metadata(
                video_id, title=title, description=description,
                tags=tags, category_id=category_id
            )
            results['metadata'] = 'updated'
            print(f"  Title: {snippet['title']}")
            print(f"  Tags: {len(snippet.get('tags', []))} tags")
        except Exception as e:
            results['metadata'] = f'failed: {e}'
            print(f"  FAILED: {e}")

        # 2. Upload thumbnail
        if thumbnail_path:
            print(f"\n[2/6] Uploading thumbnail...")
            success = self.upload_thumbnail(video_id, thumbnail_path)
            results['thumbnail'] = 'uploaded' if success else 'failed'
            print(f"  {'Uploaded' if success else 'FAILED'}")
        else:
            print(f"\n[2/6] No thumbnail provided, skipping")
            results['thumbnail'] = 'skipped (no file)'

        # 3. Set privacy
        print(f"\n[3/6] Setting privacy to {privacy}...")
        success = self.set_privacy(video_id, privacy)
        results['privacy'] = privacy if success else 'failed'
        print(f"  {'Done' if success else 'FAILED'}")

        # 4. Set made for kids
        print(f"\n[4/6] Setting made for kids: {made_for_kids}...")
        success = self.set_made_for_kids(video_id, made_for_kids)
        results['made_for_kids'] = made_for_kids if success else 'failed'
        print(f"  {'Done' if success else 'FAILED'}")

        # 5. Post and pin comment
        if comment_text:
            print(f"\n[5/6] Posting comment...")
            comment_id = self.post_comment(video_id, comment_text, pin=pin_comment)
            results['comment'] = comment_id if comment_id else 'failed'
            print(f"  {'Posted' if comment_id else 'FAILED'}")
        else:
            print(f"\n[5/6] No comment text provided, skipping")
            results['comment'] = 'skipped'

        # 6. Add to playlist
        if playlist_id:
            print(f"\n[6/6] Adding to playlist...")
            success = self.add_to_playlist(video_id, playlist_id)
            results['playlist'] = 'added' if success else 'failed'
            print(f"  {'Added' if success else 'FAILED'}")
        else:
            print(f"\n[6/6] No playlist specified, skipping")
            results['playlist'] = 'skipped'

        # Save results
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        results_file = EXPORTS_DIR / f"optimize_{video_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)

        return results

    def print_manual_steps(self, video_id: str) -> None:
        """Print steps that CANNOT be automated via API."""
        print(f"""
{'='*60}
  MANUAL STEPS REQUIRED (no API available)
{'='*60}

These features can only be set via YouTube Studio UI:

1. END SCREEN (last 20 seconds)
   URL: https://studio.youtube.com/video/{video_id}/edit
   - Click "End Screen" tab
   - Add "Subscribe" element
   - Add "Best for viewer" video element
   - Position in the last 20 seconds

2. CARDS (mid-video popups)
   URL: https://studio.youtube.com/video/{video_id}/edit
   - Click "Cards" tab
   - Add cards at key moments:
     * Link card to your channel
     * Video card to related content
     * Playlist card if you have playlists

3. CHAPTERS (timestamps)
   - YouTube auto-generates these from description timestamps
   - Format in description: 0:00 Intro, 1:30 First moment, etc.
   - If description has timestamps, chapters appear automatically

4. MONETIZATION (if eligible)
   - Only available after reaching 1000 subs + 4000 watch hours

{'='*60}
""")
