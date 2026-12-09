"""Pro beat-synced GTA 6 cinematic montage editor for the Elyse Black - Hiatus Music Campaign."""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from .cards import load_font, render_hook_card
from .composer import has_nvenc
from .subtitles import WordToken, write_word_pop_ass

ROOT_DIR = Path(__file__).resolve().parent.parent
AUDIO_PATH = ROOT_DIR / "assets" / "audio" / "elyse_black_hiatus.m4a"
ANALYSIS_PATH = ROOT_DIR / "assets" / "audio" / "elyse_black_hiatus_analysis.json"

IG_AUDIO_URL = "https://www.instagram.com/reels/audio/1596644561855976?gwpx=aXdreXpkcmN5M3Zh"
TT_AUDIO_URL = "https://vt.tiktok.com/ZS95DbsH8hJ26-IZnZE/"
YT_AUDIO_URL = "https://www.youtube.com/watch?v=rV-t84rVlDY"

# Minor lyric cleanup for ASR quirks in Elyse Black - Hiatus
_LYRIC_FIXES = {
    "freak-o": "vibe",
    "bed-glad": "bed glad",
    "rust": "rug",
}


@dataclass
class ShotSpec:
    source: Path
    start: float
    duration: float
    transition: str = "fade"  # fade | fadeblack | dissolve | smoothleft | smoothright
    zoom_in: bool = True


@dataclass
class HiatusEditSpec:
    output_path: Path
    audio_start: float
    hook: str
    caption_line: str
    shots: list[ShotSpec]
    song_label: str = "Song: Elyse Black - Hiatus"
    fps: int = 30
    xfade_dur: float = 0.18
    hook_duration: float = 4.2


def render_song_badge(text: str, out_path: Path, width: int = 1080) -> Path:
    """Render a sleek, clearly readable bottom-center translucent glass pill for the song credit."""
    font = load_font("montserrat", 34)
    probe = Image.new("RGBA", (width, 100), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(probe)
    bbox = pdraw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]

    pad_x, pad_y = 34, 16
    box_w = tw + pad_x * 2
    box_h = th + pad_y * 2
    img = Image.new("RGBA", (width, box_h + 12), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    x0 = (width - box_w) // 2
    y0 = 6
    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=22,
        fill=(10, 10, 14, 185),
        outline=(255, 255, 255, 70),
        width=2,
    )
    draw.text((x0 + pad_x, y0 + pad_y - 2), text, font=font, fill="#FFFFFF")
    img.save(out_path)
    return out_path


def load_shifted_lyrics(audio_start: float, clip_dur: float) -> list[WordToken]:
    """Slice word-level lyric timestamps from the analyzed song and shift relative to clip start."""
    if not ANALYSIS_PATH.exists():
        return []
    data = json.loads(ANALYSIS_PATH.read_text(encoding="utf-8"))
    end_t = audio_start + clip_dur - 0.3
    out: list[WordToken] = []
    for item in data.get("words", []):
        s = float(item["s"])
        e = float(item["e"])
        if s >= audio_start - 0.05 and s < end_t:
            w = str(item["w"]).strip()
            for bad, good in _LYRIC_FIXES.items():
                if bad in w.lower():
                    w = good
            if w:
                out.append(WordToken(word=w, start=max(0.0, s - audio_start), end=max(0.1, e - audio_start)))
    return out


def _fmt_mmss(sec: float) -> str:
    m = int(sec // 60)
    s = int(round(sec % 60))
    return f"{m}:{s:02d}"


def render_hiatus_edit(spec: HiatusEditSpec) -> Path:
    """Render a beat-synced, color-graded 1080x1920 GTA 6 music edit."""
    spec.output_path.parent.mkdir(parents=True, exist_ok=True)
    use_nvenc = has_nvenc()
    xf = spec.xfade_dur

    # Effective duration after xfade overlaps
    total_dur = sum(sh.duration for sh in spec.shots) - xf * max(0, len(spec.shots) - 1)

    with tempfile.TemporaryDirectory(prefix="hiatus_") as tmp:
        tmp_dir = Path(tmp)
        cmd: list[str] = ["ffmpeg", "-y", "-v", "warning"]

        # Add video shot inputs
        for sh in spec.shots:
            cmd += ["-ss", f"{sh.start:.3f}", "-t", f"{sh.duration:.3f}", "-i", str(sh.source)]

        # Add audio input (exact slice of Elyse Black - Hiatus)
        audio_idx = len(spec.shots)
        cmd += ["-ss", f"{spec.audio_start:.3f}", "-t", f"{total_dur:.3f}", "-i", str(AUDIO_PATH)]

        # Render overlays: animated opening hook + persistent bottom-center song badge
        hook_png = tmp_dir / "hook.png"
        render_hook_card(spec.hook, hook_png, style="outline", font_family="montserrat", font_size=46, stroke_width=8)
        hook_idx = audio_idx + 1
        cmd += ["-i", str(hook_png)]

        badge_png = tmp_dir / "song_badge.png"
        render_song_badge(spec.song_label, badge_png)
        badge_idx = hook_idx + 1
        cmd += ["-i", str(badge_png)]

        # Build filtergraph: scale/crop + smooth Ken Burns zoompan + Vice City grade per shot
        filters: list[str] = []
        for i, sh in enumerate(spec.shots):
            n_frames = max(1, int(round(sh.duration * spec.fps)))
            if sh.zoom_in:
                z_expr = f"1+0.08*min(1,on/{n_frames})"
            else:
                z_expr = f"1.08-0.08*min(1,on/{n_frames})"
            filters.append(
                f"[{i}:v]fps={spec.fps},scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920:(iw-1080)/2:(ih-1920)/2,"
                f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={spec.fps},"
                f"setsar=1,eq=contrast=1.07:saturation=1.18:brightness=0.01,"
                f"unsharp=5:5:0.45:5:5:0.0,vignette=PI/5,format=yuv420p[s{i}]"
            )

        # Chain shots with crisp xfade transitions
        cur = "s0"
        offset = spec.shots[0].duration - xf
        for i in range(1, len(spec.shots)):
            tr = spec.shots[i].transition
            nxt = f"xf{i}"
            filters.append(f"[{cur}][s{i}]xfade=transition={tr}:duration={xf:.2f}:offset={offset:.3f}[{nxt}]")
            cur = nxt
            offset += spec.shots[i].duration - xf

        # Animated opening hook (slide-up + smooth fade-in & fade-out)
        fade_out_st = max(0.5, spec.hook_duration - 0.4)
        filters.append(
            f"[{hook_idx}:v]loop=loop=-1:size=1:start=0,fps={spec.fps},format=rgba,"
            f"fade=t=in:st=0:d=0.30:alpha=1,fade=t=out:st={fade_out_st:.2f}:d=0.40:alpha=1[vhook]"
        )
        filters.append(
            f"[{cur}][vhook]overlay=0:'290+if(lt(t,0.35),42*(1-t/0.35),0)':shortest=1:enable='lte(t,{spec.hook_duration:.2f})'[v_h]"
        )
        cur = "v_h"

        # Persistent bottom-center song credit (safely above IG/TikTok UI)
        filters.append(f"[{cur}][{badge_idx}:v]overlay=0:1565[v_b]")
        cur = "v_b"

        # Sleek lyric captions synced to Elyse Black's vocals
        lyrics = load_shifted_lyrics(spec.audio_start, total_dur)
        if lyrics:
            ass_file = tmp_dir / "lyrics.ass"
            write_word_pop_ass(
                lyrics,
                ass_file,
                font_name="Montserrat ExtraBold",
                font_size=54,
                pos_y=1390,
                primary_bgr="&H00FFFFFF",
                highlight_bgr="&H0055D6FF",  # warm Vice City gold
                uppercase=False,
                max_words_per_line=4,
            )
            filters.append(f"[{cur}]ass=lyrics.ass[vout]")
            cur = "vout"
        else:
            filters.append(f"[{cur}]null[vout]")
            cur = "vout"

        # Clean loud music track with subtle end fade-out
        fade_a_st = max(1.0, total_dur - 0.5)
        filters.append(
            f"[{audio_idx}:a]loudnorm=I=-14:TP=-1.0:LRA=9,afade=t=out:st={fade_a_st:.2f}:d=0.50,alimiter=limit=0.95[aout]"
        )

        cmd += [
            "-filter_complex",
            ";".join(filters),
            "-map",
            f"[{cur}]",
            "-map",
            "[aout]",
            "-t",
            f"{total_dur:.3f}",
            "-r",
            str(spec.fps),
            "-pix_fmt",
            "yuv420p",
        ]
        if use_nvenc:
            cmd += ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "19", "-b:v", "0"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "19"]
        cmd += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(spec.output_path)]

        subprocess.run(cmd, cwd=str(tmp_dir), check=True)

    # Write campaign-compliant caption + official sound tagging guide
    tags = "#GTA6 #GTAVI #GrandTheftAuto6 #ViceCity #GTA6Edit #GTAEdits #Gaming #GamingReels #Reels"
    ig_caption = f"{spec.caption_line}\n\nSong: Elyse Black - Hiatus (@elyseblackmusic)\n\n{tags}"
    yt_caption = f"{spec.caption_line}\n\nSong: Elyse Black - Hiatus (@elyseblackmusic1034)\n\n{tags} #Shorts"

    meta = {
        "video_path": str(spec.output_path),
        "campaign": "GTA VI Hiatus Music Campaign",
        "duration_sec": round(total_dur, 2),
        "song_start_timestamp": _fmt_mmss(spec.audio_start),
        "instagram_tiktok_caption": ig_caption,
        "youtube_shorts_caption": yt_caption,
        "sound_links": {"instagram": IG_AUDIO_URL, "tiktok": TT_AUDIO_URL, "youtube": YT_AUDIO_URL},
    }
    spec.output_path.with_suffix(".post.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    spec.output_path.with_suffix(".caption.txt").write_text(
        f"=== INSTAGRAM / TIKTOK CAPTION ===\n{ig_caption}\n\n"
        f"=== YOUTUBE SHORTS CAPTION ===\n{yt_caption}\n\n"
        f"=== OFFICIAL AUDIO TAGGING (REQUIRED TO GET PAID) ===\n"
        f"Song section used in this edit: starts at {_fmt_mmss(spec.audio_start)} (duration {total_dur:.1f}s)\n"
        f"- Instagram Audio: {IG_AUDIO_URL}\n"
        f"- TikTok Audio:    {TT_AUDIO_URL}\n"
        f"- YouTube Audio:   {YT_AUDIO_URL} (use Remix / Add Sound)\n"
        f"Tip: Tap the official audio link -> Use Audio -> upload this video -> align to {_fmt_mmss(spec.audio_start)} -> mute original clip audio in the app mixer so the official sound is tagged with zero echo.\n"
        f"IMPORTANT: Keep post live for at least 8 WEEKS. No other promos/ads/collabs.\n",
        encoding="utf-8",
    )
    return spec.output_path
