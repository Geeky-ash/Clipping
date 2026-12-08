"""Word-by-word ASS subtitle generator for Reels and Shorts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class WordToken:
    word: str
    start: float
    end: float


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").strip()


def group_words(
    words: Iterable[WordToken],
    max_words_per_line: int = 4,
    max_gap: float = 0.65,
) -> list[list[WordToken]]:
    """Group word timestamps into punchy short-form caption phrases."""
    groups: list[list[WordToken]] = []
    current: list[WordToken] = []
    for w in words:
        token = WordToken(word=w.word.strip(), start=float(w.start), end=float(w.end))
        if not token.word:
            continue
        if current and (
            len(current) >= max_words_per_line
            or (token.start - current[-1].end) > max_gap
            or current[-1].word.endswith((".", "!", "?"))
        ):
            groups.append(current)
            current = []
        current.append(token)
    if current:
        groups.append(current)
    return groups


def write_word_pop_ass(
    words: Iterable[WordToken],
    out_path: str | Path,
    *,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
    font_name: str = "Montserrat ExtraBold",
    font_size: int = 68,
    alignment: int = 2,
    margin_v: int = 340,
    pos_y: int | None = None,
    primary_bgr: str = "&H00FFFFFF",
    highlight_bgr: str = "&H0000E6FF",
    outline_bgr: str = "&H00000000",
    uppercase: bool = True,
    max_words_per_line: int = 3,
) -> Path:
    """Write an ASS file that highlights the currently spoken word in each phrase."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    groups = group_words(words, max_words_per_line=max_words_per_line)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary_bgr},{highlight_bgr},{outline_bgr},&H80000000,-1,0,0,0,100,100,0,0,1,7,3,{alignment},50,50,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for grp in groups:
        for idx, active in enumerate(grp):
            t0 = active.start
            t1 = grp[idx + 1].start if idx + 1 < len(grp) else max(active.end, active.start + 0.15)
            if t1 <= t0:
                t1 = t0 + 0.12
            parts: list[str] = []
            for j, tok in enumerate(grp):
                wtxt = _escape_ass(tok.word.upper() if uppercase else tok.word)
                if j == idx:
                    parts.append(
                        f"{{\\c{highlight_bgr}\\fscx120\\fscy120\\t(0,110,\\fscx104\\fscy104)}}"
                        f"{wtxt}{{\\c{primary_bgr}\\fscx100\\fscy100}}"
                    )
                else:
                    parts.append(wtxt)
            line_text = " ".join(parts)
            if pos_y is not None:
                line_text = f"{{\\an5\\pos({play_res_x // 2},{pos_y})}}{line_text}"
            events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},Default,,0,0,0,,{line_text}")

    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_path
