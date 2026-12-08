"""Metadata & Postiz social scheduling helper for YouTube Shorts and Instagram Reels."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

TOPIC_HASHTAGS = {
    "gta6": ["#GTA6", "#GTA6Game", "#ViceCity", "#RockstarGames", "#GTA6Clips", "#Gaming", "#Shorts", "#Reels"],
    "podcast": ["#Podcast", "#PodcastClips", "#Clips", "#Viral", "#Motivation", "#Shorts", "#Reels"],
}


def build_post_metadata(
    clip_path: Path,
    *,
    topic: str = "gta6",
    hook: str = "",
    title: str = "",
    cta_handle: str = "",
    whop_campaign: str = "",
) -> dict[str, Any]:
    """Generate and persist YouTube Shorts & Instagram Reels caption/hashtag metadata."""
    tags = TOPIC_HASHTAGS.get(topic.lower(), TOPIC_HASHTAGS["gta6"])
    headline = title.strip() or hook.strip() or clip_path.stem.replace("_", " ")
    yt_title = headline[:95]
    if "#Shorts" not in yt_title and len(yt_title) <= 87:
        yt_title = f"{yt_title} #Shorts"

    lines = [headline]
    if cta_handle:
        lines.append(f"Watch live: {cta_handle}")
    if whop_campaign:
        lines.append(f"Campaign: {whop_campaign}")
    lines.append(" ".join(tags))
    ig_caption = "\n\n".join(lines)

    meta = {
        "video_path": str(clip_path),
        "topic": topic,
        "youtube_title": yt_title,
        "youtube_description": ig_caption,
        "instagram_caption": ig_caption,
        "hashtags": tags,
        "whop_campaign": whop_campaign,
    }
    meta_path = clip_path.with_suffix(".post.json")
    txt_path = clip_path.with_suffix(".caption.txt")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    txt_path.write_text(f"YT Title:\n{yt_title}\n\nCaption / Description:\n{ig_caption}\n", encoding="utf-8")
    return meta


def post_via_postiz(
    video_path: Path,
    caption: str,
    integration_ids: list[str],
    *,
    schedule_iso: str | None = None,
    postiz_url: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Upload a rendered clip to Postiz and schedule/publish to the given integration IDs."""
    base = (postiz_url or os.environ.get("POSTIZ_URL") or "https://api.postiz.com/public/v1").rstrip("/")
    key = api_key or os.environ.get("POSTIZ_API_KEY", "").strip()
    if not key:
        raise RuntimeError("POSTIZ_API_KEY is not set. Add it to your environment or .env.")
    if not integration_ids:
        raise RuntimeError("Provide at least one Postiz integration_id (YouTube or Instagram).")

    headers = {"Authorization": key}
    with httpx.Client(timeout=120) as client:
        with video_path.open("rb") as fh:
            up = client.post(
                f"{base}/upload",
                headers=headers,
                files={"file": (video_path.name, fh, "video/mp4")},
            )
            up.raise_for_status()
            media = up.json()

        payload: dict[str, Any] = {
            "type": "schedule" if schedule_iso else "now",
            "shortLink": False,
            "tags": [],
            "posts": [
                {
                    "integration": {"id": iid},
                    "value": [{"content": caption, "image": [media]}],
                }
                for iid in integration_ids
            ],
        }
        if schedule_iso:
            payload["date"] = schedule_iso

        res = client.post(f"{base}/posts", headers=headers, json=payload)
        res.raise_for_status()
        return res.json()
