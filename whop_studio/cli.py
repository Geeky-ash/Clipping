"""CLI entrypoint for Whop Content Rewards clip rendering & publishing."""

from __future__ import annotations

import argparse
from pathlib import Path

from .composer import ClipSpec, render_clip
from .publish import build_post_metadata, post_via_postiz
from .transcribe_bridge import load_words_json, transcribe_slice


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render 9:16 GTA 6 or Podcast clips styled for Whop Content Rewards."
    )
    parser.add_argument("--input", required=True, type=Path, help="Raw input video path")
    parser.add_argument("--output", type=Path, help="Output MP4 path (defaults into e:/Clipping/output/<topic>/)")
    parser.add_argument(
        "--preset",
        default="split_kick",
        choices=["split_kick", "blur_badge", "dual_cam_overlay", "podcast_split"],
        help="Visual layout preset",
    )
    parser.add_argument("--topic", default="gta6", choices=["gta6", "podcast"], help="Content category for output dir & tags")
    parser.add_argument("--start", type=float, default=None, help="Clip start time in seconds")
    parser.add_argument("--end", type=float, default=None, help="Clip end time in seconds")
    parser.add_argument("--hook", default="", help="Hook headline text overlay")
    parser.add_argument("--hook-style", default="auto", choices=["auto", "pill", "outline", "callout"])
    parser.add_argument("--callout", default="", help="Bottom callout text (for dual_cam_overlay)")
    parser.add_argument("--cta-badge", default="KICK", help="Seam badge text (e.g. KICK, TWITCH, WHOP)")
    parser.add_argument("--cta-handle", default="", help="Seam handle text (e.g. KICK.COM/N3ON)")
    parser.add_argument("--logo", type=Path, default=None, help="Optional PNG logo/watermark badge")
    parser.add_argument("--logo-pos", default="top-right", choices=["top-right", "top-left", "bottom-right", "bottom-left"])
    parser.add_argument("--cam-box", default="auto", help="Primary cam/speaker crop x,y,w,h (px or 0..1) or auto")
    parser.add_argument("--cam2-box", default="", help="Secondary cam/speaker crop x,y,w,h (px or 0..1)")
    parser.add_argument("--pip-video", type=Path, default=None, help="Optional reaction PiP video (for blur_badge)")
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

    if args.output:
        out_path = args.output.resolve()
    else:
        root = Path(__file__).resolve().parent.parent
        out_dir = root / "output" / ("podcasts" if args.topic == "podcast" else "gta6")
        out_dir.mkdir(parents=True, exist_ok=True)
        suffix = f"_{int(args.start or 0)}_{int(args.end or 0)}" if (args.start is not None or args.end is not None) else ""
        out_path = out_dir / f"{in_path.stem}_{args.preset}{suffix}.mp4"

    words = None
    if not args.no_subs:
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
        callout=args.callout,
        cta_badge=args.cta_badge,
        cta_handle=args.cta_handle,
        logo_path=args.logo,
        logo_pos=args.logo_pos,
        cam_box=args.cam_box,
        cam2_box=args.cam2_box,
        pip_video=args.pip_video,
        subtitles=not args.no_subs,
        words=words,
        encoder=args.encoder,
        crf=args.crf,
        fps=args.fps,
    )

    print(f"[whop_studio] Rendering {out_path.name} (preset={args.preset}, encoder={args.encoder})...")
    render_clip(spec)
    meta = build_post_metadata(
        out_path,
        topic=args.topic,
        hook=args.hook,
        cta_handle=args.cta_handle,
        whop_campaign=args.whop_campaign,
    )
    print(f"[whop_studio] Done: {out_path}")
    print(f"[whop_studio] Metadata: {out_path.with_suffix('.post.json')}")

    if args.postiz_ids.strip():
        ids = [x.strip() for x in args.postiz_ids.split(",") if x.strip()]
        res = post_via_postiz(out_path, meta["instagram_caption"], ids, schedule_iso=args.schedule)
        print(f"[whop_studio] Posted/scheduled via Postiz: {res}")


if __name__ == "__main__":
    main()
