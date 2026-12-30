"""
YouTube OAuth 2.0 Authentication Module
Handles secure authentication, token refresh, and API credential management.
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger(__name__)

# OAuth scopes for YouTube (full control)
SCOPES = [
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/youtube.readonly',
    'https://www.googleapis.com/auth/yt-analytics.readonly',
    'https://www.googleapis.com/auth/yt-analytics-monetary.readonly',
]

# Default paths
PROJECT_ROOT = Path(__file__).parent.parent
CLIENT_SECRETS_FILE = PROJECT_ROOT / 'youtube_client_secret.json'
TOKEN_FILE = PROJECT_ROOT / 'token_youtube.json'


class YouTubeAuth:
    """Manages YouTube OAuth 2.0 authentication and API access."""

    def __init__(self, client_secrets: Optional[Path] = None, token_file: Optional[Path] = None):
        self.client_secrets = client_secrets or CLIENT_SECRETS_FILE
        self.token_file = token_file or TOKEN_FILE
        self.credentials: Optional[Credentials] = None
        self.youtube: Optional[Any] = None
        self.youtube_analytics: Optional[Any] = None

    def authenticate(self, force_refresh: bool = False) -> bool:
        """
        Perform OAuth 2.0 authentication flow.
        Returns True if authentication successful.
        """
        try:
            self.credentials = self._load_credentials()

            if force_refresh or not self.credentials or not self.credentials.valid:
                if self.credentials and self.credentials.expired and self.credentials.refresh_token:
                    logger.info("Token expired, refreshing...")
                    self._refresh_token()
                else:
                    logger.info("Starting new OAuth flow...")
                    self._run_oauth_flow()

            # Build API services
            self.youtube = build('youtube', 'v3', credentials=self.credentials)
            self.youtube_analytics = build('youtubeAnalytics', 'v2', credentials=self.credentials)

            logger.info("YouTube API authenticated successfully")
            return True

        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            return False

    def _load_credentials(self) -> Optional[Credentials]:
        """Load credentials from token file."""
        if not self.token_file.exists():
            return None

        try:
            with open(self.token_file, 'r') as f:
                token_data = json.load(f)

            credentials = Credentials(
                token=token_data.get('token'),
                refresh_token=token_data.get('refresh_token'),
                token_uri=token_data.get('token_uri', 'https://oauth2.googleapis.com/token'),
                client_id=token_data.get('client_id'),
                client_secret=token_data.get('client_secret'),
                scopes=token_data.get('scopes', SCOPES)
            )
            return credentials

        except Exception as e:
            logger.warning(f"Failed to load credentials: {e}")
            return None

    def _save_credentials(self) -> None:
        """Save credentials to token file securely."""
        if not self.credentials:
            return

        token_data = {
            'token': self.credentials.token,
            'refresh_token': self.credentials.refresh_token,
            'token_uri': self.credentials.token_uri,
            'client_id': self.credentials.client_id,
            'client_secret': self.credentials.client_secret,
            'scopes': list(self.credentials.scopes) if self.credentials.scopes else SCOPES
        }

        # Secure file permissions (owner only)
        with open(self.token_file, 'w') as f:
            json.dump(token_data, f, indent=2)

        os.chmod(self.token_file, 0o600)
        logger.info("Credentials saved securely")

    def _refresh_token(self) -> None:
        """Refresh expired OAuth token."""
        try:
            self.credentials.refresh(Request())
            self._save_credentials()
            logger.info("Token refreshed successfully")
        except Exception as e:
            logger.warning(f"Token refresh failed, need re-auth: {e}")
            self._run_oauth_flow()

    def _run_oauth_flow(self) -> None:
        """Run the OAuth 2.0 installed application flow."""
        if not self.client_secrets.exists():
            raise FileNotFoundError(
                f"Client secrets file not found: {self.client_secrets}\n"
                "Please download from Google Cloud Console."
            )

        # Load client secrets
        with open(self.client_secrets, 'r') as f:
            client_config = json.load(f)

        # Handle both 'web' and 'installed' application types
        if 'web' in client_config:
            client_config = {'installed': client_config['web']}
        elif 'installed' not in client_config:
            raise ValueError("Client secrets must contain 'installed' or 'web' configuration")

        flow = InstalledAppFlow.from_client_config(
            client_config,
            scopes=SCOPES
        )

        # Run local server for OAuth (or use alternative method)
        try:
            self.credentials = flow.run_local_server(
                port=8080,
                prompt='consent',
                access_type='offline'
            )
        except Exception as e:
            # Fallback: generate authorization URL and let user copy it
            print("\nBrowser-based auth failed. Using alternative method...")
            authorization_url, _ = flow.authorization_url(
                access_type='offline',
                prompt='consent'
            )
            print(f"\nAuthorization URL:\n{authorization_url}")
            print("\nAfter authorizing, you'll be redirected to a localhost URL.")
            print("Copy the full URL (including 'code=' parameter) and paste here.")
            print("\nOr press Ctrl+C to exit and run manually.")
            raise e

        self._save_credentials()

    def upload_video(
        self,
        video_path: Path,
        title: str,
        description: str,
        tags: list[str],
        category_id: str = "22",  # People & Blogs
        privacy_status: str = "private",
        thumbnail_path: Optional[Path] = None
    ) -> Optional[str]:
        """
        Upload video to YouTube.
        Returns video ID if successful, None otherwise.
        """
        if not self.youtube:
            raise RuntimeError("Not authenticated. Call authenticate() first.")

        try:
            # Prepare request body
            body = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'tags': tags,
                    'categoryId': category_id,
                    'defaultLanguage': 'en'
                },
                'status': {
                    'privacyStatus': privacy_status,
                    'selfDeclaredMadeForKids': False
                }
            }

            # Create media upload object
            media = MediaFileUpload(
                str(video_path),
                chunksize=-1,
                resumable=True
            )

            # Execute upload
            request = self.youtube.videos().insert(
                part='snippet,status',
                body=body,
                media_body=media
            )

            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    logger.info(f"Upload progress: {int(status.progress() * 100)}%")

            video_id = response['id']
            logger.info(f"Video uploaded successfully: {video_id}")

            # Upload thumbnail if provided
            if thumbnail_path and thumbnail_path.exists():
                self._upload_thumbnail(video_id, thumbnail_path)

            return video_id

        except HttpError as e:
            logger.error(f"HTTP error uploading video: {e.error_details}")
            return None
        except Exception as e:
            logger.error(f"Error uploading video: {e}")
            return None

    def _upload_thumbnail(self, video_id: str, thumbnail_path: Path) -> bool:
        """Upload thumbnail for a video."""
        try:
            self.youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path))
            ).execute()
            logger.info(f"Thumbnail uploaded for video {video_id}")
            return True
        except Exception as e:
            logger.warning(f"Failed to upload thumbnail: {e}")
            return False

    def get_analytics(
        self,
        video_id: str,
        start_date: str,
        end_date: str
    ) -> Optional[Dict[str, Any]]:
        """
        Fetch analytics data for a video.
        Returns analytics dict or None on failure.
        """
        if not self.youtube_analytics:
            raise RuntimeError("Not authenticated. Call authenticate() first.")

        try:
            # Get channel ID first
            channel_response = self.youtube.channels().list(
                mine=True,
                part='id'
            ).execute()

            channel_id = channel_response['items'][0]['id']

            # Query analytics
            response = self.youtube_analytics.reports().query(
                ids=f'channel=={channel_id}',
                startDate=start_date,
                endDate=end_date,
                metrics='views,estimatedMinutesWatched,averageViewDuration,likes,comments,subscribersGained',
                dimensions='video',
                filters=f'video=={video_id}'
            ).execute()

            if response.get('rows'):
                row = response['rows'][0]
                return {
                    'video_id': video_id,
                    'views': row[1],
                    'estimated_minutes_watched': row[2],
                    'average_view_duration': row[3],
                    'likes': row[4],
                    'comments': row[5],
                    'subscribers_gained': row[6]
                }

            return None

        except HttpError as e:
            logger.error(f"Analytics query failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Error fetching analytics: {e}")
            return None

    def set_video_privacy(self, video_id: str, privacy_status: str = "public") -> bool:
        """Update video privacy status."""
        if not self.youtube:
            return False

        try:
            self.youtube.videos().update(
                part='status',
                body={
                    'id': video_id,
                    'status': {'privacyStatus': privacy_status}
                }
            ).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to update privacy: {e}")
            return False


def get_authenticated_service() -> Optional[YouTubeAuth]:
    """Factory function to get authenticated YouTube service."""
    auth = YouTubeAuth()
    if auth.authenticate():
        return auth
    return None