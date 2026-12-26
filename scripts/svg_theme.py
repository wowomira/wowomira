#!/usr/bin/env python3
"""Shared SVG primitives for the BanZhanCha high-contrast dual-theme GitHub Profile."""

from __future__ import annotations

import base64
import html
import unicodedata
from pathlib import Path
from typing import Any

FONT_SERIF = "'Songti SC', 'Noto Serif SC', 'Source Han Serif SC', 'STSong', 'SimSun', Georgia, serif"
FONT_SANS = "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei UI', 'Noto Sans CJK SC', sans-serif"
FONT_MONO = "'JetBrains Mono', 'Cascadia Code', 'Fira Code', Consolas, 'Courier New', monospace"

PROTECT_CSS = (
    "svg, text, tspan, image, g, rect, path { "
    "user-select: none; -webkit-user-select: none; -moz-user-select: none; "
    "-webkit-user-drag: none; pointer-events: none; }"
)
COPYRIGHT_META = (
    "<metadata>© wowomira (等我半盏茶) · Original Visual Assets · "
    "All Rights Reserved. Unauthorized copying, redistribution, or commercial use is prohibited.</metadata>"
)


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
            raw_line = "".join(buf)
            line = raw_line.rstrip()
            if ch.isascii() and ch.isalnum() and " " in raw_line:
                last_space = raw_line.rfind(" ")
                if last_space > len(raw_line) * 0.45:
                    back = len(raw_line) - (last_space + 1)
                    line = raw_line[:last_space].rstrip()
                    idx -= back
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
    mime = "image/jpeg" if suffix in ("jpg", "jpeg") else f"image/{suffix}"
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def corner_brackets(
    x: float,
    y: float,
    w: float,
    h: float,
    color: str,
    arm: float = 10.0,
    stroke_width: float = 1.35,
) -> str:
    """Draw crisp Eastern-Tech precision corner brackets inside a card."""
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
    """Wrap card body in a high-contrast, tactile BanZhanCha Eastern-Tech SVG card shell."""
    grid_def = ""
    grid_rect = ""
    if show_grid:
        grid_def = f"""
    <pattern id="grid_{uid}" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="{theme['grid']}" stroke-width="1"/>
    </pattern>"""
        grid_rect = f'  <rect x="1.5" y="1.5" width="{width - 3}" height="{height - 3}" rx="4.5" fill="url(#grid_{uid})"/>'

    brackets = (
        corner_brackets(8.5, 8.5, width - 17, height - 17, theme["frame_soft"], arm=9.5, stroke_width=1.25)
        if show_brackets
        else ""
    )
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")
    shadow = theme.get("shadow", "rgba(0,0,0,0.12)")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria_label)}">
  {COPYRIGHT_META}
  <defs>
    <style>{PROTECT_CSS}</style>
    <linearGradient id="bg_{uid}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{theme['surface']}"/>
      <stop offset="100%" stop-color="{theme['surface_end']}"/>
    </linearGradient>
    <radialGradient id="ambient_{uid}" cx="92%" cy="6%" r="58%">
      <stop offset="0%" stop-color="{theme['glow_1']}"/>
      <stop offset="100%" stop-color="{theme['surface']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="topBar_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['accent']}" stop-opacity="0.96"/>
      <stop offset="36%" stop-color="{theme['seal']}" stop-opacity="0.86"/>
      <stop offset="84%" stop-color="{theme['seal']}" stop-opacity="0"/>
    </linearGradient>{grid_def}{extra_defs}
  </defs>
  <!-- Tactile base shadow edge -->
  <rect x="1" y="2" width="{width - 2}" height="{height - 2}" rx="5" fill="{shadow}"/>
  <!-- Primary card surface -->
  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 2.25}" rx="5" fill="url(#bg_{uid})" stroke="{theme['border']}" stroke-width="1.2"/>
  <!-- Subtle ambient corner glow -->
  <rect x="1.5" y="1.5" width="{width - 3}" height="{height - 3.75}" rx="4.2" fill="url(#ambient_{uid})"/>
{grid_rect}
  <!-- Inner top specular highlight line for crisp elevation -->
  <line x1="6" y1="2.2" x2="{width - 6}" y2="2.2" stroke="{highlight}" stroke-width="1"/>
  <!-- Accent crest bar -->
  <rect x="1.5" y="1.2" width="{width - 3}" height="2.6" rx="1.3" fill="url(#topBar_{uid})"/>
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
    """Render an Eastern fish-tail rule section divider with strong contrast."""
    height = 40
    cy = 20
    uid = f"div_{index_id}_{theme_name}"
    est_text_w = display_width(zh_title) * 8.5 + display_width(en_title) * 7.5 + 92
    center_w = min(width - 120, max(336, int(est_text_w + 56)))
    left_end = max(36, (width - center_w) // 2)
    right_start = min(width - 36, width - left_end)
    plaque_x = left_end + 4
    plaque_w = right_start - left_end - 8
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(zh_title)}">
  {COPYRIGHT_META}
  <defs>
    <style>{PROTECT_CSS}</style>
    <linearGradient id="lfade_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['frame']}" stop-opacity="0"/>
      <stop offset="100%" stop-color="{theme['frame']}" stop-opacity="0.92"/>
    </linearGradient>
    <linearGradient id="rfade_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{theme['frame']}" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="{theme['frame']}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <!-- Left & Right tapered rules -->
  <line x1="8" y1="{cy}" x2="{left_end - 12}" y2="{cy}" stroke="url(#lfade_{uid})" stroke-width="1.5"/>
  <line x1="42" y1="{cy + 4.5}" x2="{left_end - 20}" y2="{cy + 4.5}" stroke="url(#lfade_{uid})" stroke-width="0.9" stroke-opacity="0.65"/>
  <line x1="{right_start + 12}" y1="{cy}" x2="{width - 8}" y2="{cy}" stroke="url(#rfade_{uid})" stroke-width="1.5"/>
  <line x1="{right_start + 20}" y1="{cy + 4.5}" x2="{width - 42}" y2="{cy + 4.5}" stroke="url(#rfade_{uid})" stroke-width="0.9" stroke-opacity="0.65"/>

  <!-- Traditional fish-tail brackets (鱼尾标尺) -->
  <polygon points="{left_end - 11},{cy} {left_end - 2.5},{cy - 5} {left_end - 5.5},{cy} {left_end - 2.5},{cy + 5}" fill="{theme['seal']}"/>
  <polygon points="{right_start + 11},{cy} {right_start + 2.5},{cy - 5} {right_start + 5.5},{cy} {right_start + 2.5},{cy + 5}" fill="{theme['seal']}"/>

  <!-- Elevated center plaque with crisp border & top specular -->
  <rect x="{plaque_x}" y="6" width="{plaque_w}" height="28" rx="4" fill="{elev}" stroke="{theme['border_strong']}" stroke-width="1.15"/>
  <line x1="{plaque_x + 4}" y1="7.2" x2="{plaque_x + plaque_w - 4}" y2="7.2" stroke="{highlight}" stroke-width="0.9"/>
  <rect x="{plaque_x + 7}" y="12" width="3" height="16" rx="1.2" fill="{theme['accent']}"/>
  <rect x="{plaque_x + plaque_w - 10}" y="12" width="3" height="16" rx="1.2" fill="{theme['seal']}" fill-opacity="0.78"/>
  <text x="{width / 2:.1f}" y="24.5" text-anchor="middle" font-size="13">
    <tspan fill="{theme['seal']}" font-family="{FONT_MONO}" font-weight="700" font-size="11.8">{esc(index_id)}</tspan>
    <tspan fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="11"> · </tspan>
    <tspan fill="{theme['text']}" font-family="{FONT_SERIF}" font-weight="700" font-size="13.8" letter-spacing="0.9">{esc(zh_title)}</tspan>
    <tspan fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10.5">  //  </tspan>
    <tspan fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="10.4" letter-spacing="0.65">{esc(en_title)}</tspan>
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
    """Render a crisp high-contrast Eastern-Tech navigation/status plaque SVG."""
    left_w = max(50, int(display_width(label) * 6.6 + 18))
    dot_space = 15 if pulse else 0
    right_w = max(74, int(display_width(value) * 6.7 + 22 + dot_space))
    total_w = left_w + right_w
    height = 29

    if kind == "seal":
        left_fill = theme["seal"]
        left_text = theme["seal_fg"]
    elif kind == "subtle":
        left_fill = theme.get("surface_well", theme["surface_2"])
        left_text = theme["text"]
    else:
        left_fill = theme["accent"]
        left_text = "#FFFDF9" if theme_name == "light" else "#0D1117"

    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    anim_style = f"""
  <style>
    {PROTECT_CSS}"""
    dot_svg = ""
    if pulse:
        anim_style += """
    @keyframes teaPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
    .tea-dot { animation: teaPulse 2.6s ease-in-out infinite; }"""
        dot_svg = (
            f'<circle class="tea-dot" cx="{left_w + 11.5}" cy="14.5" r="3.4" fill="{theme["accent"]}"/>'
            f'<circle cx="{left_w + 11.5}" cy="14.5" r="6" fill="{theme["accent"]}" fill-opacity="0.22"/>'
        )
    anim_style += "\n  </style>"

    text_x = left_w + (22 if pulse else 11)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{height}" viewBox="0 0 {total_w} {height}" role="img" aria-label="{esc(label)}: {esc(value)}">
  {COPYRIGHT_META}{anim_style}
  <rect x="0.75" y="0.75" width="{total_w - 1.5}" height="{height - 1.5}" rx="4" fill="{elev}" stroke="{theme['border_strong']}" stroke-width="1.15"/>
  <path d="M 4,0.75 L {left_w},0.75 L {left_w},{height - 0.75} L 4,{height - 0.75} Q 0.75,{height - 0.75} 0.75,{height - 4} L 0.75,4 Q 0.75,0.75 4,0.75 Z" fill="{left_fill}"/>
  <line x1="{left_w + 1}" y1="1.8" x2="{total_w - 4}" y2="1.8" stroke="{highlight}" stroke-width="0.9"/>
  <line x1="{left_w}" y1="3" x2="{left_w}" y2="{height - 3}" stroke="{theme['border']}" stroke-width="1"/>
  <text x="{left_w / 2:.1f}" y="18.3" text-anchor="middle" fill="{left_text}" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" letter-spacing="0.75">{esc(label)}</text>
  {dot_svg}
  <text x="{text_x}" y="18.5" fill="{theme['text']}" font-family="{FONT_SANS}" font-size="11.2" font-weight="600">{esc(value)}</text>
</svg>
"""
