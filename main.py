"""Instagram public post/reel downloader - FastAPI backend.

For personal / educational use only. Respect creators' rights and
Instagram's Terms of Service.
"""
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx
import instaloader
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="Insta Downloader")
BASE_DIR = Path(__file__).parent

# One shared instaloader instance (anonymous, public posts only)
loader = instaloader.Instaloader(
    download_pictures=False,
    download_videos=False,
    download_video_thumbnails=False,
    save_metadata=False,
    quiet=True,
)

SHORTCODE_RE = re.compile(
    r"instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)"
)
# Only allow proxying from Instagram's CDN (prevents open-proxy / SSRF abuse)
ALLOWED_HOST_SUFFIXES = ("cdninstagram.com", "fbcdn.net")


class FetchRequest(BaseModel):
    url: str


def extract_shortcode(url: str) -> str:
    match = SHORTCODE_RE.search(url)
    if not match:
        raise HTTPException(400, "That doesn't look like an Instagram post or reel link.")
    return match.group(1)


@app.post("/api/fetch")
def fetch_post(req: FetchRequest):
    shortcode = extract_shortcode(req.url.strip())
    try:
        post = instaloader.Post.from_shortcode(loader.context, shortcode)
    except instaloader.exceptions.QueryReturnedNotFoundException:
        raise HTTPException(404, "Post not found. It may be deleted or private.")
    except instaloader.exceptions.LoginRequiredException:
        raise HTTPException(403, "This post needs a login (private or restricted).")
    except instaloader.exceptions.ConnectionException:
        raise HTTPException(
            429, "Instagram blocked or rate-limited the request. Try again later."
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Could not fetch post: {exc}")

    items = []
    if post.typename == "GraphSidecar":  # carousel
        for i, node in enumerate(post.get_sidecar_nodes(), start=1):
            items.append(
                {
                    "type": "video" if node.is_video else "photo",
                    "thumb": node.display_url,
                    "url": node.video_url if node.is_video else node.display_url,
                    "filename": f"{shortcode}_{i}.{'mp4' if node.is_video else 'jpg'}",
                }
            )
    elif post.is_video:
        items.append(
            {
                "type": "video",
                "thumb": post.url,
                "url": post.video_url,
                "filename": f"{shortcode}.mp4",
            }
        )
    else:
        items.append(
            {
                "type": "photo",
                "thumb": post.url,
                "url": post.url,
                "filename": f"{shortcode}.jpg",
            }
        )

    return {
        "owner": post.owner_username,
        "caption": (post.caption or "")[:200],
        "items": items,
    }


@app.get("/api/media")
async def media(
    url: str = Query(...),
    filename: str = Query("instagram_media"),
    dl: int = Query(0),
):
    host = urlparse(url).hostname or ""
    if not host.endswith(ALLOWED_HOST_SUFFIXES):
        raise HTTPException(400, "URL host not allowed.")

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)[:80]
    client = httpx.AsyncClient(timeout=30, follow_redirects=True)
    req = client.build_request("GET", url)
    upstream = await client.send(req, stream=True)
    if upstream.status_code != 200:
        await upstream.aclose()
        await client.aclose()
        raise HTTPException(502, "Could not retrieve the media from Instagram.")

    async def body():
        try:
            async for chunk in upstream.aiter_bytes():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    headers = {}
    if dl:
        headers["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    return StreamingResponse(
        body(),
        media_type=upstream.headers.get("content-type", "application/octet-stream"),
        headers=headers,
    )


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "index.html")
