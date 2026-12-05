# InstaSave - Instagram Photo & Video Downloader

A small full-stack project: paste a **public** Instagram post/reel link and download its photos/videos.

**Stack:** Python, FastAPI, instaloader, httpx, vanilla HTML/CSS/JS

# Live Link
https://instasave-vcn7.onrender.com

## Run locally

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000

## How it works

1. `POST /api/fetch` extracts the shortcode from the link and uses `instaloader` to read the public post (single photo, video/reel, or carousel).
2. `GET /api/media` streams the file from Instagram's CDN through the backend (avoids CORS/hotlink blocks) and sets a download header. Only Instagram CDN hosts are allowed.

## Limitations

- Public posts only. Private accounts need login and are not supported.
- Instagram rate-limits/blocks anonymous requests, so it can fail intermittently. Deploy on a host with a clean IP and don't hammer it.
- Stories and highlights need login, so they are not supported.

## Disclaimer

For personal and educational use. Respect creators' rights and Instagram's Terms of Service.

## Ideas to extend (good for a portfolio)

- Rate limiting per IP (`slowapi`)
- Download history with SQLite/MySQL
- Docker + deploy on Render/Railway
- Unit tests with `pytest` and mocked instaloader
