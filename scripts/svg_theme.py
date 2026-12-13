#!/usr/bin/env python3
"""Shared SVG primitives for the BanZhanCha dual-theme GitHub Profile."""

from __future__ import annotations

import base64
import html
import unicodedata
from pathlib import Path
from typing import Any

FONT_SERIF = "'Songti SC', 'Noto Serif SC', 'Source Han Serif SC', 'STSong', 'SimSun', Georgia, serif"
FONT_SANS = "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei UI', 'Noto Sans CJK SC', sans-serif"
FONT_MONO = "'JetBrains Mono', 'Cascadia Code', 'Fira Code', Consolas, 'Courier New', monospace"


def esc(value: Any) -> str:
    """XML-escape any string value safely."""
    return html.escape(str(value), quote=True)


def char_width(ch: str) -> float:
    """Approximate visual display width (2.0 for wide CJK chars, 1.0 for ASCII)."""
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2.0
    if ch in "ilI.,;:'|! ":
        return 0.55
    if ch in "mwMW@#%&":
        return 1.25
    return 1.0


def display_width(text: str) -> float:
    """Calculate approximate visual display width of a string."""
    return sum(char_width(ch) for ch in text)


def truncate_display(text: str, max_width: float) -> str:
    """Truncate text cleanly by visual display width so CJK never overflows."""
    if display_width(text) <= max_width:
        return text
    width = 0.0
    out: list[str] = []
    limit = max(max_width - 2.4, 2.0)
    for ch in text:
        w = char_width(ch)
        if width + w > limit:
            return "".join(out).rstrip(" 、，。;:,.") + "..."
        out.append(ch)
        width += w
    return text


def wrap_cjk_lines(text: str, max_width: float, max_lines: int = 2) -> list[str]:
    """Wrap CJK/Latin mixed text into at most max_lines without overflowing."""
    clean = " ".join(text.strip().split())
    if not clean:
        return []
    lines: list[str] = []
    buf: list[str] = []
    cur_w = 0.0
    idx = 0
    n = len(clean)

    while idx < n:
        ch = clean[idx]
        w = char_width(ch)
        if cur_w + w <= max_width or not buf:
            buf.append(ch)
            cur_w += w
            idx += 1
        else:
            line = "".join(buf).rstrip()
            # Avoid breaking inside an ASCII word when a space exists nearby
            if ch.isascii() and ch.isalnum() and " " in line:
                last_space = line.rfind(" ")
                if last_space > len(line) * 0.45:
                    overflow = line[last_space + 1 :]
                    line = line[:last_space].rstrip()
                    idx -= len(overflow)
            lines.append(line)
            buf = []
            cur_w = 0.0
            while idx < n and clean[idx] == " ":
                idx += 1
            if len(lines) == max_lines - 1:
                remainder = clean[idx:].strip()
                if remainder:
                    lines.append(truncate_display(remainder, max_width))
                return lines

    if buf:
        lines.append("".join(buf).rstrip())
    return lines[:max_lines]


def encode_image_data_uri(path: Path) -> str:
    """Read a local PNG/GIF file and return a base64 data URI for GitHub SVG embedding."""
    raw = path.read_bytes()
    suffix = path.suffix.lower().lstrip(".")
    mime = "image/png" if suffix == "png" else f"image/{suffix}"
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def corner_brackets(
    x: float,
    y: float,
    w: float,
    h: float,
    color: str,
    arm: float = 10.0,
    stroke_width: float = 1.25,
) -> str:
    """Draw understated Eastern-Tech precision corner brackets inside a card."""
    x2 = x + w
    y2 = y + h
    return (
        f'<g fill="none" stroke="{color}" stroke-width="{stroke_width}" stroke-linecap="square">'
        f'<path d="M {x},{y + arm} L {x},{y} L {x + arm},{y}"/>'
        f'<path d="M {x2 - arm},{y} L {x2},{y} L {x2},{y + arm}"/>'
        f'<path d="M {x},{y2 - arm} L {x},{y2} L {x + arm},{y2}"/>'
        f'<path d="M {x2 - arm},{y2} L {x2},{y2} L {x2},{y2 - arm}"/>'
        "</g>"
    )


def card_shell(
    width: int,
    height: int,
    theme: dict[str, Any],
    uid: str,
    body: str,
    *,
    aria_label: str = "Card",
    extra_defs: str = "",
    show_grid: bool = True,
    show_brackets: bool = True,
) -> str:
    """Wrap card body in a unified BanZhanCha Eastern-Tech SVG card shell."""
    grid_def = ""
    grid_rect = ""
    if show_grid:
        grid_def = f"""
    <pattern id="grid_{uid}" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{theme['grid']}" stroke-width="1"/>
    </pattern>"""
        grid_rect = f'  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="3.5" fill="url(#grid_{uid})"/>'

    brackets = (
        corner_brackets(8, 8, width - 16, height - 16, theme["frame_soft"], arm=9.0, stroke_width=1.15)
        if show_brackets
        else ""
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria_label)}">
  <defs>
    <linearGradient id="bg_{uid}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{theme['surface']}"/>
      <stop offset="100%" stop-color="{theme['surface_end']}"/>
    </linearGradient>
    <linearGradient id="topBar_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['accent']}" stop-opacity="0.92"/>
      <stop offset="32%" stop-color="{theme['seal']}" stop-opacity="0.80"/>
      <stop offset="78%" stop-color="{theme['seal']}" stop-opacity="0"/>
    </linearGradient>{grid_def}{extra_defs}
  </defs>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="4" fill="url(#bg_{uid})" stroke="{theme['border']}"/>
{grid_rect}
  <rect x="1" y="1" width="{width - 2}" height="2.4" rx="1.2" fill="url(#topBar_{uid})"/>
  {brackets}
{body}
</svg>
"""


def render_divider_svg(
    index_id: str,
    zh_title: str,
    en_title: str,
    theme: dict[str, Any],
    theme_name: str,
    width: int = 880,
) -> str:
    """Render an Eastern fish-tail rule section divider inspired by Component 01."""
    height = 38
    cy = 20
    uid = f"div_{index_id}_{theme_name}"
    est_text_w = display_width(zh_title) * 8.4 + display_width(en_title) * 7.5 + 88
    center_w = min(width - 120, max(320, int(est_text_w + 54)))
    left_end = max(36, (width - center_w) // 2)
    right_start = min(width - 36, width - left_end)
    plaque_x = left_end + 4
    plaque_w = right_start - left_end - 8

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(zh_title)}">
  <defs>
    <linearGradient id="lfade_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['frame']}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{theme['frame']}" stop-opacity="0.82"/>
    </linearGradient>
    <linearGradient id="rfade_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['frame']}" stop-opacity="0.82"/>
      <stop offset="100%" stop-color="{theme['frame']}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <!-- Left & Right tapered rules -->
  <line x1="12" y1="{cy}" x2="{left_end - 12}" y2="{cy}" stroke="url(#lfade_{uid})" stroke-width="1.2"/>
  <line x1="48" y1="{cy + 4}" x2="{left_end - 22}" y2="{cy + 4}" stroke="url(#lfade_{uid})" stroke-width="0.7" stroke-opacity="0.55"/>
  <line x1="{right_start + 12}" y1="{cy}" x2="{width - 12}" y2="{cy}" stroke="url(#rfade_{uid})" stroke-width="1.2"/>
  <line x1="{right_start + 22}" y1="{cy + 4}" x2="{width - 48}" y2="{cy + 4}" stroke="url(#rfade_{uid})" stroke-width="0.7" stroke-opacity="0.55"/>

  <!-- Traditional fish-tail brackets (鱼尾标尺) -->
  <polygon points="{left_end - 10},{cy} {left_end - 3},{cy - 4.5} {left_end - 5.5},{cy} {left_end - 3},{cy + 4.5}" fill="{theme['seal']}"/>
  <polygon points="{right_start + 10},{cy} {right_start + 3},{cy - 4.5} {right_start + 5.5},{cy} {right_start + 3},{cy + 4.5}" fill="{theme['seal']}"/>

  <!-- Center plaque with symmetrical accent ticks -->
  <rect x="{plaque_x}" y="6" width="{plaque_w}" height="28" rx="3" fill="{theme['surface']}" stroke="{theme['border']}"/>
  <rect x="{plaque_x + 6}" y="12" width="2.5" height="16" rx="1" fill="{theme['accent']}"/>
  <rect x="{plaque_x + plaque_w - 8.5}" y="12" width="2.5" height="16" rx="1" fill="{theme['accent']}" fill-opacity="0.55"/>
  <text x="{width / 2:.1f}" y="24.5" text-anchor="middle" font-size="13">
    <tspan fill="{theme['seal']}" font-family="{FONT_MONO}" font-weight="700" font-size="11.5">{esc(index_id)}</tspan>
    <tspan fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="11"> · </tspan>
    <tspan fill="{theme['text']}" font-family="{FONT_SERIF}" font-weight="700" font-size="13.5" letter-spacing="0.8">{esc(zh_title)}</tspan>
    <tspan fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10.5">  //  </tspan>
    <tspan fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="10.2" letter-spacing="0.6">{esc(en_title)}</tspan>
  </text>
</svg>
"""


def render_badge_svg(
    label: str,
    value: str,
    theme: dict[str, Any],
    theme_name: str,
    *,
    kind: str = "accent",
    pulse: bool = False,
    uid: str = "badge",
) -> str:
    """Render a crisp custom Eastern-Tech navigation/status plaque SVG (replaces shields.io)."""
    left_w = max(48, int(display_width(label) * 6.5 + 18))
    dot_space = 15 if pulse else 0
    right_w = max(72, int(display_width(value) * 6.6 + 20 + dot_space))
    total_w = left_w + right_w
    height = 28

    if kind == "seal":
        left_fill = theme["seal"]
        left_text = theme["seal_fg"]
    elif kind == "subtle":
        left_fill = theme["surface_2"]
        left_text = theme["text"]
    else:
        left_fill = theme["accent"]
        left_text = "#FCFBF7" if theme_name == "light" else "#0D1017"

    anim_style = ""
    dot_svg = ""
    if pulse:
        anim_style = """
  <style>
    @keyframes teaPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
    .tea-dot { animation: teaPulse 2.6s ease-in-out infinite; }
  </style>"""
        dot_svg = (
            f'<circle class="tea-dot" cx="{left_w + 11}" cy="14" r="3.2" fill="{theme["accent"]}"/>'
            f'<circle cx="{left_w + 11}" cy="14" r="5.5" fill="{theme["accent"]}" fill-opacity="0.16"/>'
        )

    text_x = left_w + (21 if pulse else 10)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{height}" viewBox="0 0 {total_w} {height}" role="img" aria-label="{esc(label)}: {esc(value)}">{anim_style}
  <rect x="0.5" y="0.5" width="{total_w - 1}" height="{height - 1}" rx="3.5" fill="{theme['surface']}" stroke="{theme['border_strong']}"/>
  <path d="M 3.5,0.5 L {left_w},0.5 L {left_w},{height - 0.5} L 3.5,{height - 0.5} Q 0.5,{height - 0.5} 0.5,{height - 3.5} L 0.5,3.5 Q 0.5,0.5 3.5,0.5 Z" fill="{left_fill}"/>
  <line x1="{left_w}" y1="4" x2="{left_w}" y2="{height - 4}" stroke="{theme['border']}" stroke-width="1"/>
  <text x="{left_w / 2:.1f}" y="17.8" text-anchor="middle" fill="{left_text}" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.7">{esc(label)}</text>
  {dot_svg}
  <text x="{text_x}" y="18" fill="{theme['text']}" font-family="{FONT_SANS}" font-size="11" font-weight="600">{esc(value)}</text>
</svg>
"""
