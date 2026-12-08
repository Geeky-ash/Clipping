"""Pillow overlay generators for viral hooks, CTA seam bars, and Whop badges."""

from __future__ import annotations

import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
OPENSHORTS_FONTS = Path(__file__).resolve().parent.parent / "openshorts" / "fonts"
EMOJI_FONT_PATH = Path("C:/Windows/Fonts/seguiemj.ttf")

FONT_CANDIDATES = {
    "montserrat": [
        ASSETS_FONTS / "Montserrat-ExtraBold.ttf",
        OPENSHORTS_FONTS / "Montserrat-ExtraBold.ttf",
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ],
    "segoe": [
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
        ASSETS_FONTS / "Montserrat-ExtraBold.ttf",
    ],
    "archivo": [
        ASSETS_FONTS / "ArchivoBlack-Regular.ttf",
        OPENSHORTS_FONTS / "ArchivoBlack-Regular.ttf",
        Path("C:/Windows/Fonts/impact.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
    ],
    "anton": [
        ASSETS_FONTS / "Anton-Regular.ttf",
        OPENSHORTS_FONTS / "Anton-Regular.ttf",
        Path("C:/Windows/Fonts/impact.ttf"),
    ],
}

_EMOJI_RE = re.compile(
    "(["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0001F1E0-\U0001F1FF"
    "\u200d\ufe0f"
    "]+)"
)


def load_font(family: str = "montserrat", size: int = 52) -> ImageFont.FreeTypeFont:
    """Load the first available TrueType font for the requested family."""
    for candidate in FONT_CANDIDATES.get(family, FONT_CANDIDATES["montserrat"]):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _load_emoji_font(size: int) -> ImageFont.FreeTypeFont | None:
    if EMOJI_FONT_PATH.exists():
        try:
            return ImageFont.truetype(str(EMOJI_FONT_PATH), size=size)
        except Exception:
            return None
    return None


def _split_runs(text: str) -> list[tuple[str, bool]]:
    """Split text into [(segment, is_emoji)] runs."""
    runs: list[tuple[str, bool]] = []
    for part in _EMOJI_RE.split(text):
        if not part:
            continue
        runs.append((part, bool(_EMOJI_RE.fullmatch(part))))
    return runs


def _measure_mixed(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    emoji_font: ImageFont.FreeTypeFont | None,
    stroke_width: int = 0,
) -> tuple[int, int]:
    total_w = 0
    max_h = 0
    for seg, is_em in _split_runs(text):
        f = emoji_font if (is_em and emoji_font is not None) else font
        sw = 0 if (is_em and emoji_font is not None) else stroke_width
        bbox = draw.textbbox((0, 0), seg, font=f, stroke_width=sw)
        total_w += max(0, bbox[2] - bbox[0])
        max_h = max(max_h, bbox[3] - bbox[1])
    if max_h == 0:
        bbox = draw.textbbox((0, 0), "Ag", font=font)
        max_h = bbox[3] - bbox[1]
    return total_w, max_h


def _draw_mixed(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    emoji_font: ImageFont.FreeTypeFont | None,
    *,
    fill: str,
    stroke_width: int = 0,
    stroke_fill: str = "#000000",
) -> None:
    x, y = xy
    for seg, is_em in _split_runs(text):
        if is_em and emoji_font is not None:
            bbox = draw.textbbox((0, 0), seg, font=emoji_font)
            draw.text((x, y + 2), seg, font=emoji_font, embedded_color=True)
            x += max(0, bbox[2] - bbox[0]) + 2
        else:
            bbox = draw.textbbox((0, 0), seg, font=font, stroke_width=stroke_width)
            draw.text(
                (x, y),
                seg,
                font=font,
                fill=fill,
                stroke_width=stroke_width,
                stroke_fill=stroke_fill,
            )
            x += max(0, bbox[2] - bbox[0])


def _wrap_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    emoji_font: ImageFont.FreeTypeFont | None,
    max_width: int,
    stroke_width: int = 0,
) -> list[str]:
    """Wrap text pixel-accurately to stay inside max_width (respecting explicit newlines)."""
    lines: list[str] = []
    for raw_para in text.strip().splitlines():
        words = raw_para.strip().split()
        if not words:
            continue
        current = words[0]
        for word in words[1:]:
            trial = f"{current} {word}"
            w, _ = _measure_mixed(draw, trial, font, emoji_font, stroke_width)
            if w <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def render_hook_card(
    text: str,
    out_path: str | Path,
    *,
    width: int = 1080,
    style: str = "pill",
    font_family: str = "montserrat",
    font_size: int = 44,
    text_color: str = "#111111",
    bg_color: str = "#FFFFFF",
    stroke_color: str = "#000000",
    stroke_width: int = 8,
    radius: int = 26,
    pad_x: int = 38,
    pad_y: int = 24,
) -> Path:
    """Render a transparent PNG hook title card (pill, outline, callout, or clean)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    font = load_font(font_family, font_size)
    emoji_font = _load_emoji_font(font_size)
    eff_stroke = 0 if style in ("pill", "clean") else stroke_width

    probe = Image.new("RGBA", (width, 100), (0, 0, 0, 0))
    probe_draw = ImageDraw.Draw(probe)
    max_text_w = int(width * 0.86)
    lines = _wrap_lines(probe_draw, text, font, emoji_font, max_text_w, eff_stroke)
    if not lines:
        img = Image.new("RGBA", (width, 20), (0, 0, 0, 0))
        img.save(out_path)
        return out_path

    line_heights = []
    line_widths = []
    for line in lines:
        lw, lh = _measure_mixed(probe_draw, line, font, emoji_font, eff_stroke)
        line_widths.append(lw)
        line_heights.append(lh)

    line_gap = max(12, int(font_size * 0.30))
    block_w = max(line_widths)
    block_h = sum(line_heights) + line_gap * (len(lines) - 1)

    card_w = min(width - 48, block_w + pad_x * 2)
    card_h = block_h + pad_y * 2
    img = Image.new("RGBA", (width, card_h + 16), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if style == "pill":
        x0 = (width - card_w) // 2
        y0 = 8
        draw.rounded_rectangle(
            [x0, y0, x0 + card_w, y0 + card_h],
            radius=radius,
            fill=bg_color,
        )
        cur_y = y0 + pad_y
        for line, lw, lh in zip(lines, line_widths, line_heights):
            lx = (width - lw) // 2
            _draw_mixed(draw, (lx, cur_y), line, font, emoji_font, fill=text_color)
            cur_y += lh + line_gap
    else:
        fill = "#FF1E1E" if style == "callout" else ("#FFFFFF" if text_color == "#111111" else text_color)
        cur_y = 8 + pad_y // 2
        for line, lw, lh in zip(lines, line_widths, line_heights):
            lx = (width - lw) // 2
            _draw_mixed(
                draw,
                (lx, cur_y),
                line,
                font,
                emoji_font,
                fill=fill,
                stroke_width=eff_stroke,
                stroke_fill=stroke_color,
            )
            cur_y += lh + line_gap

    img.save(out_path)
    return out_path


def render_cta_bar(
    handle_text: str,
    out_path: str | Path,
    *,
    width: int = 1080,
    height: int = 110,
    badge_text: str = "KICK",
    badge_color: str = "#53FC18",
    bg_color: str = "#000000",
    logo_path: str | Path | None = None,
) -> Path:
    """Render the creator/Whop campaign seam banner (e.g. KICK + KICK.COM/HANDLE)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    left_margin = 36
    if logo_path and Path(logo_path).exists():
        logo = Image.open(logo_path).convert("RGBA")
        target_h = int(height * 0.72)
        scale = target_h / max(1, logo.height)
        logo = logo.resize((int(logo.width * scale), target_h), Image.Resampling.LANCZOS)
        img.alpha_composite(logo, (left_margin, (height - target_h) // 2))
    elif badge_text:
        badge_font = load_font("archivo", int(height * 0.48))
        bbox = draw.textbbox((0, 0), badge_text, font=badge_font)
        bh = bbox[3] - bbox[1]
        draw.text(
            (left_margin, (height - bh) // 2 - 4),
            badge_text,
            font=badge_font,
            fill=badge_color,
            stroke_width=3,
            stroke_fill="#0B2E00",
        )

    if handle_text:
        h_font = load_font("montserrat", int(height * 0.34))
        bbox = draw.textbbox((0, 0), handle_text, font=h_font)
        hw = bbox[2] - bbox[0]
        hh = bbox[3] - bbox[1]
        hx = max(left_margin + 240, (width - hw) // 2 + 60)
        if hx + hw > width - 32:
            hx = width - hw - 32
        draw.text((hx, (height - hh) // 2 - 3), handle_text, font=h_font, fill="#FFFFFF")

    img.save(out_path)
    return out_path
