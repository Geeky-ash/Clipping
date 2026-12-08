"""Pillow overlay generators for viral hooks, CTA seam bars, and Whop badges."""

from __future__ import annotations

from pathlib import Path
import textwrap
from PIL import Image, ImageDraw, ImageFont

ASSETS_FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
OPENSHORTS_FONTS = Path(__file__).resolve().parent.parent / "openshorts" / "fonts"

FONT_CANDIDATES = {
    "montserrat": [
        ASSETS_FONTS / "Montserrat-ExtraBold.ttf",
        OPENSHORTS_FONTS / "Montserrat-ExtraBold.ttf",
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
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


def load_font(family: str = "montserrat", size: int = 52) -> ImageFont.FreeTypeFont:
    """Load the first available TrueType font for the requested family."""
    for candidate in FONT_CANDIDATES.get(family, FONT_CANDIDATES["montserrat"]):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _wrap_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
) -> list[str]:
    """Wrap text pixel-accurately to stay inside max_width."""
    words = text.strip().split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        trial = f"{current} {word}"
        bbox = draw.textbbox((0, 0), trial, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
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
    """Render a transparent PNG hook title card (pill, outline, or callout)."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    font = load_font(font_family, font_size)

    probe = Image.new("RGBA", (width, 100), (0, 0, 0, 0))
    probe_draw = ImageDraw.Draw(probe)
    max_text_w = int(width * 0.84)
    lines = _wrap_lines(probe_draw, text, font, max_text_w)
    if not lines:
        img = Image.new("RGBA", (width, 20), (0, 0, 0, 0))
        img.save(out_path)
        return out_path

    line_heights = []
    line_widths = []
    for line in lines:
        bbox = probe_draw.textbbox((0, 0), line, font=font, stroke_width=0 if style == "pill" else stroke_width)
        line_widths.append(bbox[2] - bbox[0])
        line_heights.append(bbox[3] - bbox[1])

    line_gap = max(10, int(font_size * 0.28))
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
            draw.text((lx, cur_y), line, font=font, fill=text_color)
            cur_y += lh + line_gap
    else:
        fill = "#FF1E1E" if style == "callout" else "#FFFFFF"
        cur_y = 8 + pad_y // 2
        for line, lw, lh in zip(lines, line_widths, line_heights):
            lx = (width - lw) // 2
            draw.text(
                (lx, cur_y),
                line,
                font=font,
                fill=fill if text_color == "#111111" else text_color,
                stroke_width=stroke_width,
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
        bw = bbox[2] - bbox[0]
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
