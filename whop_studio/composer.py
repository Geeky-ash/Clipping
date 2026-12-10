"""FFmpeg + NVENC 9:16 compositor for Whop Content Rewards (GTA 6, Fanvue AI Lucia & Podcast presets)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .cards import render_cta_bar, render_hook_card
from .subtitles import WordToken, write_word_pop_ass

ROOT_DIR = Path(__file__).resolve().parent.parent
PEAKCUT_DIR = ROOT_DIR / "peakcut"
DEFAULT_FANVUE_ENDCARD = ROOT_DIR / "assets" / "endcards" / "creatorinseconds_endcard.mp4"


@dataclass
class ClipSpec:
    input_path: Path
    output_path: Path
    preset: str = "split_kick"  # split_kick | blur_badge | dual_cam_overlay | podcast_split | fanvue_blackbars | fanvue_vs | foltyn_split | foltyn_dual
    start: float | None = None
    end: float | None = None
    hook: str = ""
    hook_style: str = "auto"  # auto | pill | outline | callout | clean
    subhook: str = ""
    hook_below_seam: bool = False
    hook_duration: float = 0.0  # 0 = entire clip; >0 = show hook only for first N seconds
    callout: str = ""
    cta_badge: str = "KICK"
    cta_handle: str = ""
    logo_path: Path | None = None
    logo_pos: str = "top-right"
    cam_box: str = "auto"  # auto | x,y,w,h (normalized 0..1 or pixels)
    cam2_box: str = ""
    game_box: str = ""  # optional explicit gameplay crop x,y,w,h to exclude original corner cam
    pip_video: Path | None = None
    endcard_path: Path | None = None
    endcard_y: int = 0
    endcard_scale: float = 1.0
    end_zoom: bool = False
    crop_y: float | None = None  # 0.0 (top) .. 1.0 (bottom), None = auto (0.22 for vertical, 0.5 for horizontal)
    audio_boost: bool = True  # Normalize & boost audio to -14 LUFS (TikTok/Reels/Shorts standard)
    audio_gain_db: float = 0.0  # Optional extra manual gain in dB after loudnorm
    subtitles: bool = True
    words: list[WordToken] | None = None
    encoder: str = "auto"  # auto | nvenc | libx264
    crf: int = 20
    fps: int = 30


def probe_video(path: Path) -> tuple[int, int, float]:
    """Return (width, height, duration_sec) for a video file."""
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(proc.stdout)
    stream = info["streams"][0]
    w = int(stream["width"])
    h = int(stream["height"])
    dur = float(info.get("format", {}).get("duration") or 0.0)
    return w, h, dur


def has_nvenc() -> bool:
    """Test whether h264_nvenc actually initializes on this machine."""
    try:
        proc = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=black:s=64x64:d=0.1",
                "-c:v",
                "h264_nvenc",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            timeout=10,
        )
        return proc.returncode == 0
    except Exception:
        return False


def _parse_box(box_str: str, src_w: int, src_h: int) -> tuple[int, int, int, int] | None:
    if not box_str or box_str in ("none", "off"):
        return None
    parts = [float(p.strip()) for p in box_str.split(",")]
    if len(parts) != 4:
        return None
    x, y, w, h = parts
    if all(0.0 <= v <= 1.0 for v in (x, y, w, h)) and w <= 1.0 and h <= 1.0:
        return int(x * src_w), int(y * src_h), max(32, int(w * src_w)), max(32, int(h * src_h))
    return int(x), int(y), int(w), int(h)


def detect_facecam_box(video_path: Path, src_w: int, src_h: int) -> tuple[int, int, int, int]:
    """Use PeakCut's facecam detector if available, else fall back to top-left corner box."""
    try:
        if str(PEAKCUT_DIR) not in sys.path:
            sys.path.insert(0, str(PEAKCUT_DIR))
        from studio import facecam  # type: ignore

        found = facecam.detect(str(video_path))
        if isinstance(found, dict) and found.get("conf", 0) >= 0.35:
            return int(found["x"]), int(found["y"]), int(found["w"]), int(found["h"])
    except Exception:
        pass
    return 0, 0, int(src_w * 0.28), int(src_h * 0.32)


def _crop_cover(label_in: str, label_out: str, target_w: int, target_h: int, crop_y: float = 0.5) -> str:
    """Scale and crop a stream to exactly target_w x target_h with vertical bias crop_y (0=top, 0.5=center)."""
    cy = max(0.0, min(1.0, float(crop_y)))
    return (
        f"[{label_in}]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h}:(iw-{target_w})/2:(ih-{target_h})*{cy:.3f},setsar=1[{label_out}]"
    )


def _effective_clip_duration(total_dur: float, start: float | None, end: float | None) -> float:
    s = max(0.0, float(start or 0.0))
    if end is not None and end > s:
        return min(total_dur - s, end - s) if total_dur > 0 else (end - s)
    return max(0.0, total_dur - s)


def render_clip(spec: ClipSpec) -> Path:
    """Render a 1080x1920 vertical clip matching the chosen Whop Content Rewards preset."""
    src_w, src_h, total_dur = probe_video(spec.input_path)
    clip_dur = _effective_clip_duration(total_dur, spec.start, spec.end)
    spec.output_path.parent.mkdir(parents=True, exist_ok=True)

    use_nvenc = spec.encoder == "nvenc" or (spec.encoder == "auto" and has_nvenc())

    with tempfile.TemporaryDirectory(prefix="whop_") as tmp:
        tmp_dir = Path(tmp)
        input_args: list[str] = []
        if spec.start is not None and spec.start > 0:
            input_args += ["-ss", f"{spec.start:.3f}"]
        if spec.end is not None and spec.end > 0:
            dur = spec.end - (spec.start or 0.0)
            if dur > 0:
                input_args += ["-t", f"{dur:.3f}"]
        input_args += ["-i", str(spec.input_path)]

        extra_inputs: list[Path] = []
        filters: list[str] = []

        if spec.preset == "split_kick":
            if spec.cam_box == "auto":
                cx, cy, cw, ch = detect_facecam_box(spec.input_path, src_w, src_h)
            else:
                parsed = _parse_box(spec.cam_box, src_w, src_h)
                cx, cy, cw, ch = parsed if parsed else (0, 0, int(src_w * 0.28), int(src_h * 0.32))

            filters.append("[0:v]split=2[vcam_src][vgame_src]")
            filters.append(f"[vcam_src]crop={cw}:{ch}:{cx}:{cy}[vcam_crop]")
            filters.append(_crop_cover("vcam_crop", "vcam", 1080, 860))
            gbox = _parse_box(spec.game_box, src_w, src_h) if spec.game_box else None
            if gbox:
                gx, gy, gw, gh = gbox
                filters.append(f"[vgame_src]crop={gw}:{gh}:{gx}:{gy}[vgame_crop]")
                filters.append(_crop_cover("vgame_crop", "vgame", 1080, 950))
            else:
                filters.append(_crop_cover("vgame_src", "vgame", 1080, 950))

            cta_png = tmp_dir / "cta.png"
            render_cta_bar(
                spec.cta_handle or "KICK.COM/CREATOR",
                cta_png,
                width=1080,
                height=110,
                badge_text=spec.cta_badge,
            )
            cta_idx = 1 + len(extra_inputs)
            extra_inputs.append(cta_png)
            filters.append(f"[{cta_idx}:v]format=rgba[vcta]")
            filters.append("[vcam][vcta][vgame]vstack=inputs=3[base]")
            cur = "base"

            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "pill" if spec.hook_style == "auto" else spec.hook_style
                fsize = 38 if hstyle == "outline" else 40
                render_hook_card(spec.hook, hook_png, style=hstyle, font_size=fsize, stroke_width=7)
                hook_h = Image.open(hook_png).height
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                en = f":enable='lte(t,{spec.hook_duration:.2f})'" if spec.hook_duration > 0 else ""
                if spec.hook_below_seam:
                    sub_offset = 0
                    if spec.subhook:
                        sh_png = tmp_dir / "subhook.png"
                        render_hook_card(spec.subhook, sh_png, style="outline", font_size=40, stroke_width=7)
                        sh_h = Image.open(sh_png).height
                        sh_idx = 1 + len(extra_inputs)
                        extra_inputs.append(sh_png)
                        filters.append(f"[{cur}][{sh_idx}:v]overlay=0:978{en}[with_subhook]")
                        cur = "with_subhook"
                        sub_offset = sh_h + 2
                    y_pos = 978 + sub_offset
                else:
                    y_pos = max(40, 860 - hook_h + 18)
                # Smooth slide-up + fade-in/out animation on hook overlay
                if spec.hook_duration > 0.8:
                    fade_out_st = max(0.3, spec.hook_duration - 0.35)
                    filters.append(
                        f"[{h_idx}:v]loop=loop=-1:size=1:start=0,fps={spec.fps},format=rgba,"
                        f"fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={fade_out_st:.2f}:d=0.35:alpha=1[vhook_anim]"
                    )
                    filters.append(
                        f"[{cur}][vhook_anim]overlay=0:'{y_pos}+if(lt(t,0.35),36*(1-t/0.35),0)':shortest=1{en}[with_hook]"
                    )
                else:
                    filters.append(f"[{cur}][{h_idx}:v]overlay=0:{y_pos}{en}[with_hook]")
                cur = "with_hook"

            sub_pos_y = 1540 if spec.hook_below_seam else 1480

        elif spec.preset in ("foltyn_split", "foltyn_dual"):
            # Clean logo-free 1080x1920 layout: top 800px facecam(s), 6px dark divider, bottom 1114px GTA 6 gameplay
            top_h = 800
            div_h = 6
            bot_h = 1920 - top_h - div_h  # 1114
            b1 = _parse_box(spec.cam_box, src_w, src_h) if spec.cam_box != "auto" else (28, 28, 404, 328)
            x1, y1, w1, h1 = b1

            if spec.preset == "foltyn_dual":
                b2 = _parse_box(spec.cam2_box, src_w, src_h) if spec.cam2_box else (1488, 28, 404, 328)
                x2, y2, w2, h2 = b2
                filters.append("[0:v]split=3[vcam1_src][vcam2_src][vgame_src]")
                filters.append(f"[vcam1_src]crop={w1}:{h1}:{x1}:{y1}[vcam1_c]")
                filters.append(f"[vcam2_src]crop={w2}:{h2}:{x2}:{y2}[vcam2_c]")
                filters.append(_crop_cover("vcam1_c", "vcam1", 540, top_h))
                filters.append(_crop_cover("vcam2_c", "vcam2", 540, top_h))
                filters.append("[vcam1][vcam2]hstack=inputs=2[vcam]")
                default_gbox = (448, 0, 1024, src_h)
            else:
                filters.append("[0:v]split=2[vcam_src][vgame_src]")
                filters.append(f"[vcam_src]crop={w1}:{h1}:{x1}:{y1}[vcam_c]")
                filters.append(_crop_cover("vcam_c", "vcam", 1080, top_h))
                default_gbox = (448, 0, 1280, src_h)

            gbox = _parse_box(spec.game_box, src_w, src_h) if spec.game_box else default_gbox
            gx, gy, gw, gh = gbox
            filters.append(f"[vgame_src]crop={gw}:{gh}:{gx}:{gy}[vgame_c]")
            filters.append(_crop_cover("vgame_c", "vgame", 1080, bot_h))
            filters.append(f"color=c=#0D0D12:s=1080x{div_h}:r={spec.fps}:d={max(1.0, clip_dur + 1.0):.3f}[vdiv]")
            filters.append("[vcam][vdiv][vgame]vstack=inputs=3:shortest=1[base]")
            cur = "base"

            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "outline" if spec.hook_style == "auto" else spec.hook_style
                render_hook_card(spec.hook, hook_png, style=hstyle, font_size=40, stroke_width=7)
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                y_pos = top_h + div_h + 18
                en = f":enable='lte(t,{spec.hook_duration:.2f})'" if spec.hook_duration > 0 else ""
                if spec.hook_duration > 0.8:
                    fade_out_st = max(0.3, spec.hook_duration - 0.35)
                    filters.append(
                        f"[{h_idx}:v]loop=loop=-1:size=1:start=0,fps={spec.fps},format=rgba,"
                        f"fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={fade_out_st:.2f}:d=0.35:alpha=1[vhook_anim]"
                    )
                    filters.append(
                        f"[{cur}][vhook_anim]overlay=0:'{y_pos}+if(lt(t,0.35),36*(1-t/0.35),0)':shortest=1{en}[with_hook]"
                    )
                else:
                    filters.append(f"[{cur}][{h_idx}:v]overlay=0:{y_pos}{en}[with_hook]")
                cur = "with_hook"

            sub_pos_y = 1490

        elif spec.preset == "podcast_split":
            b1 = _parse_box(spec.cam_box, src_w, src_h) if spec.cam_box != "auto" else None
            b2 = _parse_box(spec.cam2_box, src_w, src_h) if spec.cam2_box else None
            x1, y1, w1, h1 = b1 or (0, 0, src_w // 2, src_h)
            x2, y2, w2, h2 = b2 or (src_w // 2, 0, src_w // 2, src_h)
            filters.append("[0:v]split=2[s1_in][s2_in]")
            filters.append(f"[s1_in]crop={w1}:{h1}:{x1}:{y1}[s1_crop]")
            filters.append(f"[s2_in]crop={w2}:{h2}:{x2}:{y2}[s2_crop]")
            filters.append(_crop_cover("s1_crop", "s1", 1080, 960))
            filters.append(_crop_cover("s2_crop", "s2", 1080, 960))
            filters.append("[s1][s2]vstack=inputs=2[base]")
            cur = "base"

            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "pill" if spec.hook_style == "auto" else spec.hook_style
                render_hook_card(spec.hook, hook_png, style=hstyle, font_size=44)
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                filters.append(f"[{cur}][{h_idx}:v]overlay=0:90[with_hook]")
                cur = "with_hook"

            sub_pos_y = 960

        elif spec.preset == "dual_cam_overlay":
            filters.append(_crop_cover("0:v", "base_scene", 1080, 1920))
            cur = "base_scene"
            b1 = _parse_box(spec.cam_box, src_w, src_h) if spec.cam_box != "auto" else None
            b2 = _parse_box(spec.cam2_box, src_w, src_h) if spec.cam2_box else None
            if b1:
                x1, y1, w1, h1 = b1
                filters.append(f"[0:v]crop={w1}:{h1}:{x1}:{y1},scale=420:320:force_original_aspect_ratio=increase,crop=420:320[c1]")
                filters.append(f"[{cur}][c1]overlay=28:54[after_c1]")
                cur = "after_c1"
            if b2:
                x2, y2, w2, h2 = b2
                filters.append(f"[0:v]crop={w2}:{h2}:{x2}:{y2},scale=420:320:force_original_aspect_ratio=increase,crop=420:320[c2]")
                filters.append(f"[{cur}][c2]overlay=1080-420-28:54[after_c2]")
                cur = "after_c2"
            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "outline" if spec.hook_style == "auto" else spec.hook_style
                render_hook_card(spec.hook, hook_png, style=hstyle, font_size=48)
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                filters.append(f"[{cur}][{h_idx}:v]overlay=0:1150[with_hook]")
                cur = "with_hook"
            if spec.callout:
                call_png = tmp_dir / "callout.png"
                render_hook_card(spec.callout, call_png, style="callout", font_family="archivo", font_size=64)
                c_idx = 1 + len(extra_inputs)
                extra_inputs.append(call_png)
                filters.append(f"[{cur}][{c_idx}:v]overlay=0:1510[with_call]")
                cur = "with_call"
            sub_pos_y = 1420

        elif spec.preset == "fanvue_blackbars":
            # Black 1080x1920 background + centered 1080x810 wide strip + clean white top hook & bottom line
            strip_h = 810
            strip_y = (1920 - strip_h) // 2  # 555
            cy_bias = spec.crop_y if spec.crop_y is not None else (0.22 if src_h > src_w else 0.5)
            filters.append(f"color=c=black:s=1080x1920:r={spec.fps}:d={max(1.0, clip_dur + 1.0):.3f}[bg]")
            if spec.end_zoom and clip_dur > 4.0:
                z_start = max(0.5, clip_dur - 3.5)
                filters.append(
                    f"[0:v]scale=1360:1020:force_original_aspect_ratio=increase,"
                    f"crop=1360:1020:(iw-1360)/2:(ih-1020)*{cy_bias:.3f},"
                    f"crop='if(gte(t,{z_start:.2f}),iw/(1+0.18*min(1,(t-{z_start:.2f})/3.0)),iw)'"
                    f":'if(gte(t,{z_start:.2f}),ih/(1+0.18*min(1,(t-{z_start:.2f})/3.0)),ih)'"
                    f":(iw-ow)/2:(ih-oh)*{cy_bias:.3f},"
                    f"scale=1080:{strip_h},setsar=1[fg]"
                )
            else:
                filters.append(_crop_cover("0:v", "fg", 1080, strip_h, crop_y=cy_bias))
            filters.append(f"[bg][fg]overlay=0:{strip_y}:shortest=1[base]")
            cur = "base"

            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "clean" if spec.hook_style == "auto" else spec.hook_style
                render_hook_card(spec.hook, hook_png, style=hstyle, font_family="segoe", font_size=52, text_color="#FFFFFF")
                hook_h = Image.open(hook_png).height
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                y_pos = max(140, strip_y - hook_h - 48)
                filters.append(f"[{cur}][{h_idx}:v]overlay=0:{y_pos}[with_hook]")
                cur = "with_hook"

            if spec.callout:
                call_png = tmp_dir / "callout.png"
                render_hook_card(spec.callout, call_png, style="clean", font_family="segoe", font_size=48, text_color="#FFFFFF")
                c_idx = 1 + len(extra_inputs)
                extra_inputs.append(call_png)
                y_call = strip_y + strip_h + 44
                filters.append(f"[{cur}][{c_idx}:v]overlay=0:{y_call}[with_call]")
                cur = "with_call"

            sub_pos_y = 1650

        elif spec.preset == "fanvue_vs":
            if not spec.pip_video or not spec.pip_video.exists():
                raise ValueError("fanvue_vs requires --pip-video pointing to the second comparison clip.")
            filters.append(f"color=c=black:s=1080x1920:r={spec.fps}:d={max(1.0, clip_dur + 1.0):.3f}[bg]")
            filters.append(_crop_cover("0:v", "top_clip", 1080, 620))
            p_idx = 1 + len(extra_inputs)
            extra_inputs.append(spec.pip_video)
            filters.append(_crop_cover(f"{p_idx}:v", "bot_clip", 1080, 620))
            filters.append("[bg][top_clip]overlay=0:330:shortest=1[v_t]")
            filters.append("[v_t][bot_clip]overlay=0:970:shortest=1[base]")
            cur = "base"

            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "clean" if spec.hook_style == "auto" else spec.hook_style
                render_hook_card(spec.hook, hook_png, style=hstyle, font_family="segoe", font_size=48, text_color="#FFFFFF")
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                filters.append(f"[{cur}][{h_idx}:v]overlay=0:155[with_hook]")
                cur = "with_hook"

            if spec.callout:
                call_png = tmp_dir / "callout.png"
                render_hook_card(spec.callout, call_png, style="clean", font_family="segoe", font_size=46, text_color="#FFFFFF")
                c_idx = 1 + len(extra_inputs)
                extra_inputs.append(call_png)
                filters.append(f"[{cur}][{c_idx}:v]overlay=0:1635[with_call]")
                cur = "with_call"

            sub_pos_y = 960

        else:  # blur_badge
            filters.append("[0:v]split=2[bg_src][fg_src]")
            filters.append(
                "[bg_src]scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920:(iw-1080)/2:(ih-1920)/2,gblur=sigma=36,eq=brightness=-0.05,setsar=1[bg]"
            )
            fg_h = 840
            filters.append(
                f"[fg_src]scale=1080:{fg_h}:force_original_aspect_ratio=decrease,setsar=1[fg]"
            )
            filters.append("[bg][fg]overlay=(W-w)/2:(H-h)/2[base]")
            cur = "base"

            if spec.hook:
                hook_png = tmp_dir / "hook.png"
                hstyle = "outline" if spec.hook_style == "auto" else spec.hook_style
                render_hook_card(spec.hook, hook_png, style=hstyle, font_family="archivo", font_size=74)
                h_idx = 1 + len(extra_inputs)
                extra_inputs.append(hook_png)
                filters.append(f"[{cur}][{h_idx}:v]overlay=0:430[with_hook]")
                cur = "with_hook"

            if spec.pip_video and spec.pip_video.exists():
                p_idx = 1 + len(extra_inputs)
                extra_inputs.append(spec.pip_video)
                filters.append(f"[{p_idx}:v]scale=280:-2[vpip]")
                filters.append(f"[{cur}][vpip]overlay=36:1040[with_pip]")
                cur = "with_pip"

            sub_pos_y = 1520

        # Optional corner Whop / channel logo watermark on any preset
        if spec.logo_path and spec.logo_path.exists():
            l_idx = 1 + len(extra_inputs)
            extra_inputs.append(spec.logo_path)
            filters.append(f"[{l_idx}:v]scale=180:-1[vlogo]")
            pos_map = {
                "top-right": "W-w-34:540",
                "top-left": "34:540",
                "bottom-right": "W-w-34:H-h-80",
                "bottom-left": "34:H-h-80",
            }
            xy = pos_map.get(spec.logo_pos, pos_map["top-right"])
            filters.append(f"[{cur}][vlogo]overlay={xy}[with_logo]")
            cur = "with_logo"

        # Word-pop ASS subtitles (written into tmp_dir and loaded with bare relative filename)
        if spec.subtitles and spec.words:
            ass_file = tmp_dir / "subs.ass"
            write_word_pop_ass(
                spec.words,
                ass_file,
                pos_y=sub_pos_y,
                font_size=64 if spec.preset == "podcast_split" else 68,
            )
            filters.append(f"[{cur}]ass=subs.ass[with_subs]")
            cur = "with_subs"

        # Optional Screen-blended end card overlaid on the last N seconds (Fanvue creatorinseconds.com requirement)
        if spec.endcard_path and spec.endcard_path.exists():
            _, _, ec_dur = probe_video(spec.endcard_path)
            ec_dur = ec_dur if ec_dur > 0 else 3.0
            end_start = max(0.0, clip_dur - ec_dur)
            ec_w = int(round(1080 * spec.endcard_scale / 2.0) * 2)
            ec_h = int(round(1920 * spec.endcard_scale / 2.0) * 2)
            ec_idx = 1 + len(extra_inputs)
            extra_inputs.append(spec.endcard_path)
            filters.append(
                f"[{ec_idx}:v]scale={ec_w}:{ec_h},setsar=1,format=gbrp,"
                f"setpts=PTS-STARTPTS+{end_start:.3f}/TB[vec_scaled]"
            )
            filters.append(
                f"color=c=black:s=1080x1920:r={spec.fps}:d={max(1.0, clip_dur + 1.0):.3f},format=gbrp[ec_canvas]"
            )
            filters.append(
                f"[ec_canvas][vec_scaled]overlay=(W-w)/2:(H-h)/2+({spec.endcard_y}):eof_action=pass,format=gbrp[vec_full]"
            )
            filters.append(f"[{cur}]format=gbrp[cur_rgb]")
            filters.append(
                f"[cur_rgb][vec_full]blend=all_mode=screen:shortest=1:enable='gte(t,{end_start:.3f})',format=yuv420p[vout]"
            )
            cur = "vout"
        else:
            filters.append(f"[{cur}]null[vout]")
            cur = "vout"

        cmd: list[str] = ["ffmpeg", "-y", "-v", "warning", *input_args]
        for extra in extra_inputs:
            cmd += ["-i", str(extra)]

        cmd += [
            "-filter_complex",
            ";".join(filters),
            "-map",
            f"[{cur}]",
            "-map",
            "0:a?",
            "-r",
            str(spec.fps),
            "-pix_fmt",
            "yuv420p",
        ]
        if use_nvenc:
            cmd += ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(spec.crf), "-b:v", "0"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(spec.crf)]

        cmd += ["-c:a", "aac", "-b:a", "192k"]
        if spec.audio_boost or spec.audio_gain_db != 0.0:
            af_parts: list[str] = []
            if spec.audio_boost:
                af_parts.append("loudnorm=I=-14:TP=-1.0:LRA=9")
            if spec.audio_gain_db != 0.0:
                af_parts.append(f"volume={spec.audio_gain_db:+.1f}dB")
            af_parts.append("alimiter=limit=0.95")
            cmd += ["-af", ",".join(af_parts)]
        if clip_dur > 0:
            cmd += ["-t", f"{clip_dur:.3f}"]
        cmd += ["-movflags", "+faststart", str(spec.output_path)]
        subprocess.run(cmd, cwd=str(tmp_dir), check=True)

    return spec.output_path
