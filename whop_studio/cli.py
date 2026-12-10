"""CLI entrypoint for Whop Content Rewards clip rendering & publishing."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from .composer import DEFAULT_FANVUE_ENDCARD, ClipSpec, _effective_clip_duration, probe_video, render_clip
from .publish import build_post_metadata, post_via_postiz
from .transcribe_bridge import load_words_json, transcribe_slice


def _check_fanvue_rules(dur: float, hook: str, callout: str, endcard: Path | None) -> None:
    if dur < 8.0 or dur > 20.0:
        print(f"[WARNING] Fanvue campaign requires 8-20s videos (current clip duration: {dur:.2f}s).")
    combined = f"{hook} {callout}".lower()
    if re.search(r"\$\s*\d+|\d+\s*(dollars|bucks|\$)", combined):
        print("[WARNING] Campaign rule: never write a dollar amount on screen!")
    if not any(k in combined for k in ("ai", "real", "make", "creator", "money", "character")):
        print("[WARNING] Campaign rule: every video MUST have on-screen text about making AI characters or making money with them.")
    if not endcard or not endcard.exists():
        print("[WARNING] Campaign rule: creatorinseconds end card missing! Place it at assets/endcards/creatorinseconds_endcard.mp4 or pass --endcard.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render 9:16 GTA 6, Fanvue AI Lucia, or Podcast clips styled for Whop Content Rewards."
    )
    parser.add_argument("--input", required=True, type=Path, help="Raw input video path")
    parser.add_argument("--output", type=Path, help="Output MP4 path (defaults into e:/Clipping/output/<topic>/)")
    parser.add_argument(
        "--preset",
        default="split_kick",
        choices=["split_kick", "blur_badge", "dual_cam_overlay", "podcast_split", "fanvue_blackbars", "fanvue_vs", "foltyn_split", "foltyn_dual"],
        help="Visual layout preset",
    )
    parser.add_argument("--topic", default="gta6", choices=["gta6", "podcast", "fanvue_lucia", "gattouz_1win", "foltyn_gta6"], help="Content category")
    parser.add_argument("--start", type=float, default=None, help="Clip start time in seconds")
    parser.add_argument("--end", type=float, default=None, help="Clip end time in seconds")
    parser.add_argument("--hook", default="", help="Hook headline text overlay")
    parser.add_argument("--title", default="", help="Optional custom post headline/caption text (separate from on-screen hook)")
    parser.add_argument("--subhook", default="", help="Optional outlined reaction line above the pill hook (with --hook-below-seam)")
    parser.add_argument("--hook-below-seam", action="store_true", help="Place hook below the CTA seam bar so top webcam/1WIN branding is 100% unobstructed")
    parser.add_argument("--hook-duration", type=float, default=0.0, help="Show hook only for first N seconds (0 = full clip)")
    parser.add_argument("--no-audio-boost", action="store_true", help="Disable -14 LUFS loudness normalization")
    parser.add_argument("--audio-gain-db", type=float, default=0.0, help="Extra audio gain in dB (e.g. 3.0)")
    parser.add_argument("--hook-style", default="auto", choices=["auto", "pill", "outline", "callout", "clean"])
    parser.add_argument("--callout", default="", help="Bottom line / callout text")
    parser.add_argument("--cta-badge", default="KICK", help="Seam badge text (e.g. KICK, TWITCH, WHOP)")
    parser.add_argument("--cta-handle", default="", help="Seam handle text (e.g. KICK.COM/N3ON)")
    parser.add_argument("--logo", type=Path, default=None, help="Optional PNG logo/watermark badge")
    parser.add_argument("--logo-pos", default="top-right", choices=["top-right", "top-left", "bottom-right", "bottom-left"])
    parser.add_argument("--cam-box", default="auto", help="Primary cam/speaker crop x,y,w,h (px or 0..1) or auto")
    parser.add_argument("--cam2-box", default="", help="Secondary cam/speaker crop x,y,w,h (px or 0..1)")
    parser.add_argument("--game-box", default="", help="Optional gameplay crop x,y,w,h to exclude corner webcam")
    parser.add_argument("--pip-video", type=Path, default=None, help="Second video (PiP for blur_badge or bottom clip for fanvue_vs)")
    parser.add_argument("--endcard", default="auto", help="Path to 3s end card MP4, 'auto' (enabled for fanvue_*), or 'none'")
    parser.add_argument("--endcard-y", type=int, default=0, help="Vertical offset in px for Screen-blended end card")
    parser.add_argument("--endcard-scale", type=float, default=1.0, help="Scale factor for end card (e.g. 0.85)")
    parser.add_argument("--end-zoom", action="store_true", help="Subtle 1.18x zoom-in over the last 3.5s (fanvue_blackbars)")
    parser.add_argument("--crop-y", type=float, default=None, help="Vertical crop bias 0.0 (top) .. 1.0 (bottom)")
    parser.add_argument("--subs", action="store_true", help="Force-enable burned-in word-pop captions")
    parser.add_argument("--no-subs", action="store_true", help="Disable burned-in word-pop captions")
    parser.add_argument("--words-json", type=Path, default=None, help="Precomputed word timestamps JSON")
    parser.add_argument("--lang", default="en", help="Spoken language code")
    parser.add_argument("--encoder", default="auto", choices=["auto", "nvenc", "libx264"])
    parser.add_argument("--crf", type=int, default=20)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--whop-campaign", default="", help="Optional Whop campaign name for metadata")
    parser.add_argument("--postiz-ids", default="", help="Comma-separated Postiz integration IDs to upload/schedule")
    parser.add_argument("--schedule", default=None, help="Optional ISO-8601 timestamp for Postiz scheduling")
    args = parser.parse_args()

    in_path = args.input.resolve()
    if not in_path.exists():
        raise FileNotFoundError(f"Input video not found: {in_path}")

    is_fanvue = args.preset.startswith("fanvue_") or args.topic == "fanvue_lucia"
    if args.topic == "gta6" and args.preset.startswith("fanvue_"):
        args.topic = "fanvue_lucia"

    endcard_path: Path | None = None
    if args.endcard == "auto":
        if is_fanvue and DEFAULT_FANVUE_ENDCARD.exists():
            endcard_path = DEFAULT_FANVUE_ENDCARD
    elif args.endcard not in ("none", "off", ""):
        endcard_path = Path(args.endcard).resolve()

    _, _, total_dur = probe_video(in_path)
    clip_dur = _effective_clip_duration(total_dur, args.start, args.end)
    if is_fanvue:
        _check_fanvue_rules(clip_dur, args.hook, args.callout, endcard_path)

    if args.output:
        out_path = args.output.resolve()
    else:
        root = Path(__file__).resolve().parent.parent
        sub = "podcasts" if args.topic == "podcast" else "gta6"
        out_dir = root / "output" / sub
        out_dir.mkdir(parents=True, exist_ok=True)
        suffix = f"_{int(args.start or 0)}_{int(args.end or 0)}" if (args.start is not None or args.end is not None) else ""
        out_path = out_dir / f"{in_path.stem}_{args.preset}{suffix}.mp4"

    want_subs = (not args.no_subs) and (args.subs or bool(args.words_json) or not is_fanvue)
    words = None
    if want_subs:
        if args.words_json:
            words = load_words_json(args.words_json)
        else:
            print("[whop_studio] Transcribing audio for word-pop captions...")
            words = transcribe_slice(in_path, start=args.start, end=args.end, lang=args.lang)

    spec = ClipSpec(
        input_path=in_path,
        output_path=out_path,
        preset=args.preset,
        start=args.start,
        end=args.end,
        hook=args.hook,
        hook_style=args.hook_style,
        subhook=args.subhook,
        hook_below_seam=args.hook_below_seam,
        hook_duration=args.hook_duration,
        callout=args.callout,
        cta_badge=args.cta_badge,
        cta_handle=args.cta_handle,
        logo_path=args.logo,
        logo_pos=args.logo_pos,
        cam_box=args.cam_box,
        cam2_box=args.cam2_box,
        game_box=args.game_box,
        pip_video=args.pip_video,
        endcard_path=endcard_path,
        endcard_y=args.endcard_y,
        endcard_scale=args.endcard_scale,
        end_zoom=args.end_zoom,
        crop_y=args.crop_y,
        audio_boost=not args.no_audio_boost,
        audio_gain_db=args.audio_gain_db,
        subtitles=want_subs,
        words=words,
        encoder=args.encoder,
        crf=args.crf,
        fps=args.fps,
    )

    print(f"[whop_studio] Rendering {out_path.name} (preset={args.preset}, dur={clip_dur:.2f}s, encoder={args.encoder})...")
    render_clip(spec)
    meta = build_post_metadata(
        out_path,
        topic=args.topic,
        hook=args.hook,
        title=args.title,
        cta_handle=args.cta_handle,
        whop_campaign=args.whop_campaign or ("Fanvue AI Lucia" if is_fanvue else ""),
    )
    print(f"[whop_studio] Done: {out_path}")
    print(f"[whop_studio] Metadata: {out_path.with_suffix('.post.json')}")

    if args.postiz_ids.strip():
        ids = [x.strip() for x in args.postiz_ids.split(",") if x.strip()]
        res = post_via_postiz(out_path, meta["instagram_caption"], ids, schedule_iso=args.schedule)
        print(f"[whop_studio] Posted/scheduled via Postiz: {res}")


if __name__ == "__main__":
    main()
