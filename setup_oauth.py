#!/usr/bin/env python3
"""
Simple OAuth setup script - run this in your terminal
"""
import json
import os
from google_auth_oauthlib.flow import InstalledAppFlow

# Load client secrets
with open('youtube_client_secret.json') as f:
    client_config = json.load(f)

flow = InstalledAppFlow.from_client_config(
    client_config,
    scopes=[
        'https://www.googleapis.com/auth/youtube',
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube.force-ssl',
        'https://www.googleapis.com/auth/youtubepartner',
        'https://www.googleapis.com/auth/yt-analytics.readonly',
        'https://www.googleapis.com/auth/yt-analytics-monetary.readonly',
    ]
)

# This will open a browser and get the token automatically
print("Opening browser for OAuth...")
print("Make sure you're logged into the correct Google account!")
print()

creds = flow.run_local_server(port=8080, prompt='consent', access_type='offline')

# Save the token
token_data = {
    'token': creds.token,
    'refresh_token': creds.refresh_token,
    'token_uri': creds.token_uri,
    'client_id': creds.client_id,
    'client_secret': creds.client_secret,
    'scopes': list(creds.scopes)
}

with open('token_youtube.json', 'w') as f:
    json.dump(token_data, f, indent=2)

print()
print("=" * 50)
print("SUCCESS! Token saved to token_youtube.json")
print("=" * 50)