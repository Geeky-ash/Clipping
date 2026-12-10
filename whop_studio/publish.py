"""Metadata & Postiz social scheduling helper for YouTube Shorts, Instagram Reels, TikTok & X."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

TOPIC_HASHTAGS = {
    "gta6": ["#GTA6", "#GTA6Game", "#ViceCity", "#RockstarGames", "#GTA6Clips", "#Gaming", "#Shorts", "#Reels"],
    "podcast": ["#Podcast", "#PodcastClips", "#Clips", "#Viral", "#Motivation", "#Shorts", "#Reels"],
    "fanvue_lucia": ["#GTA6", "#GTAVI", "#Lucia", "#Gaming", "#GTA6Edits", "#Reels", "#Shorts"],
    "gattouz_1win": ["#GTA6", "#GTAVI", "#ViceCity", "#Gattouz", "#Kick", "#Gaming", "#Reels", "#ad"],
    "foltyn_gta6": ["#GTA6", "#GTAVI", "#Foltyn", "#Gaming", "#GTA6Clips", "#GamingReels", "#Shorts"],
}

FANVUE_COMMENT_CTAS = [
    "she's AI btw. you can make your own on creatorinseconds.com",
    "i literally made my own ai lucia in like 10 seconds 😭 creatorinseconds.com",
    "you can make your own AI Lucia in seconds 👉 creatorinseconds.com",
]

FANVUE_IG_BIO_LINK = "https://creatorinseconds.com/?utm_source=Instagram&utm_medium=Clipping&utm_campaign=GTA"


def build_post_metadata(
    clip_path: Path,
    *,
    topic: str = "gta6",
    hook: str = "",
    title: str = "",
    cta_handle: str = "",
    whop_campaign: str = "",
) -> dict[str, Any]:
    """Generate and persist social captions, hashtags, and campaign checklists."""
    tkey = topic.lower()
    tags = TOPIC_HASHTAGS.get(tkey, TOPIC_HASHTAGS["gta6"])
    headline = title.strip() or hook.strip() or clip_path.stem.replace("_", " ")
    yt_title = headline[:95]
    if "#Shorts" not in yt_title and len(yt_title) <= 87:
        yt_title = f"{yt_title} #Shorts"

    lines = [headline]
    if tkey == "gattouz_1win":
        lines.append("Live on kick.com/gattouz0 | @goattouze #ad")
    elif tkey == "foltyn_gta6":
        ig_caption = f"@realfoltyn {headline}\n\n{' '.join(tags)}"
        raw_yt = f"@FoltynFamily {headline}"
        if len(raw_yt) > 91:
            raw_yt = raw_yt[:91].rsplit(" ", 1)[0]
        yt_title = raw_yt if "#Shorts" in raw_yt else f"{raw_yt} #Shorts"
        yt_desc = f"@FoltynFamily {headline}\n\n{' '.join(tags)}"
        tt_caption = f"@klfoltyn {headline}\n\n{' '.join(tags)}"
        meta = {
            "video_path": str(clip_path),
            "topic": topic,
            "instagram_caption": ig_caption,
            "youtube_title": yt_title,
            "youtube_description": yt_desc,
            "tiktok_caption": tt_caption,
            "hashtags": tags,
            "whop_campaign": whop_campaign,
        }
        extra_notes = (
            "\n--- FOLTYN GTA 6 CAMPAIGN CHECKLIST ---\n"
            "1. FIRST LINE tag is already placed: @realfoltyn (IG) / @FoltynFamily (YT) / @klfoltyn (TT).\n"
            "2. NO negativity toward Foltyn, NO external logos, NO Story Share / Collab posts.\n"
            "3. Minimum 0.75% engagement required; T1 audience recommended.\n"
        )
        clip_path.with_suffix(".post.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        clip_path.with_suffix(".caption.txt").write_text(
            f"=== INSTAGRAM REELS ===\n{ig_caption}\n\n"
            f"=== YOUTUBE SHORTS TITLE ===\n{yt_title}\n\n"
            f"=== YOUTUBE SHORTS DESCRIPTION ===\n{yt_desc}\n\n"
            f"=== TIKTOK ===\n{tt_caption}\n"
            f"{extra_notes}",
            encoding="utf-8",
        )
        return meta
    else:
        if cta_handle:
            lines.append(f"Watch live: {cta_handle}")
        if whop_campaign and tkey != "fanvue_lucia":
            lines.append(f"Campaign: {whop_campaign}")
    lines.append(" ".join(tags))
    ig_caption = "\n\n".join(lines)

    meta: dict[str, Any] = {
        "video_path": str(clip_path),
        "topic": topic,
        "youtube_title": yt_title,
        "youtube_description": ig_caption,
        "instagram_caption": ig_caption,
        "hashtags": tags,
        "whop_campaign": whop_campaign,
    }

    extra_notes = ""
    if tkey == "fanvue_lucia":
        meta["comment_ctas"] = FANVUE_COMMENT_CTAS
        meta["instagram_bio_link"] = FANVUE_IG_BIO_LINK
        extra_notes = (
            "\n--- FANVUE AI LUCIA CAMPAIGN CHECKLIST ---\n"
            "1. Comment immediately after posting (Instagram: comment & PIN; TikTok: comment first; X: reply immediately):\n"
            + "\n".join(f"   - {c}" for c in FANVUE_COMMENT_CTAS)
            + f"\n2. Instagram Bio Link: {FANVUE_IG_BIO_LINK}\n"
            "3. Submit link on Content Rewards within 30 minutes of posting.\n"
        )

    elif tkey == "gattouz_1win":
        extra_notes = (
            "\n--- GATTOUZ x GTA VI x 1WIN CAMPAIGN CHECKLIST ---\n"
            "1. Post on TikTok or Instagram Reels ONLY (public gaming/streaming/comedy account, comments & likes ON).\n"
            "2. Confirm original 1WIN branding stays clearly visible & unobstructed for the whole clip.\n"
            "3. Tag Gattouz's official account and include sponsorship disclosure (#ad / paid partnership where applicable).\n"
            "4. Submit the direct public post link in the Whop campaign and keep live at least 7 days.\n"
        )

    meta_path = clip_path.with_suffix(".post.json")
    txt_path = clip_path.with_suffix(".caption.txt")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    txt_path.write_text(
        f"YT Title:\n{yt_title}\n\nCaption / Description:\n{ig_caption}\n{extra_notes}",
        encoding="utf-8",
    )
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
