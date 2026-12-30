# YouTube Viral Bot

Automated YouTube content pipeline: research a trending topic, write a high-retention script, optimize SEO, plan the thumbnail, generate cross-platform captions, and upload — as one resumable workflow.

## Pipeline

Seven steps, each persisting state to `memory/workflow_state.json` so an interrupted run resumes where it left off:

```
Research → Script → SEO → Edit → Thumbnail → Cross-post → Upload
```

## Features

- **Trend research** — YouTube, Google Trends, and Reddit scraping with hook generation
- **Script writer** — high-retention script generator built on proven hook templates
- **SEO optimizer** — title scoring, description generation, tag optimization
- **Video editing** — FFmpeg-driven crop, trim, and text overlay
- **Thumbnail planner** — concepts, color palettes, and editing instructions
- **Cross-post generator** — captions for TikTok, Instagram, Facebook, X, and LinkedIn
- **Analytics reflection** — KPI tracking against configured benchmarks
- **YouTube upload** — OAuth 2.0 flow with the YouTube Data API

## Setup

```bash
pip install -r requirements.txt

# One-time OAuth setup (requires your own client secret from Google Cloud Console)
python setup_oauth.py

# Run the full pipeline
python main.py run --niche gaming

# Or run individual steps
python main.py research
python main.py script
python main.py seo
python main.py thumbnail
```

Configuration (niche, schedule, paths, hooks, benchmarks) lives in `config.yaml`.

## Credentials

Place your own `youtube_client_secret.json` (from Google Cloud Console) in the project root. It and the generated `token_youtube.json` are gitignored. The optional AI integration reads `XAI_API_KEY` from the environment.
