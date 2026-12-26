#!/usr/bin/env python3
"""Generate the full BanZhanCha high-contrast dual-theme SVG suite for the GitHub Profile."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import tomllib
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from koi_pond import fetch_contribution_calendar, render_koi_pond_svg
from svg_theme import (
    FONT_MONO,
    FONT_SANS,
    FONT_SERIF,
    card_shell,
    corner_brackets,
    display_width,
    encode_image_data_uri,
    esc,
    render_badge_svg,
    render_divider_svg,
    truncate_display,
    wrap_cjk_lines,
)

API_BASE = "https://api.github.com"


def load_config(config_path: Path) -> dict[str, Any]:
    """Load TOML configuration using Python standard library tomllib."""
    with config_path.open("rb") as fh:
        return tomllib.load(fh)


def current_local_date(offset_hours: int) -> dt.date:
    """Return current date in configured timezone offset."""
    tz = dt.timezone(dt.timedelta(hours=offset_hours))
    return dt.datetime.now(tz).date()


def pick_daily_status(statuses: list[str], today: dt.date) -> str:
    """Deterministically rotate daily teahouse status based on local date."""
    if not statuses:
        return "温杯候茶 · Building"
    return statuses[today.toordinal() % len(statuses)]


def github_get(path: str, token: str | None) -> Any:
    """Fetch JSON from GitHub REST API."""
    url = f"{API_BASE}{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "yuansu-banzhancha-profile-builder",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_offline_data(cfg: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic fallback dataset for offline preview and unit tests."""
    username = cfg["meta"]["username"]
    featured = []
    for item in cfg["projects"]["public_repos"]:
        featured.append(
            {
                "name": item["repo"],
                "description": item.get("fallback_desc", ""),
                "language": "Python" if "net" in item["repo"] else ("PowerShell" if "pc" in item["repo"] else "HTML"),
                "stargazers_count": 0,
                "forks_count": 0,
                "html_url": f"https://github.com/{username}/{item['repo']}",
            }
        )
    return {
        "username": username,
        "public_repos": max(len(featured) + 1, 4),
        "followers": 0,
        "total_stars": 0,
        "total_forks": 0,
        "top_langs": [
            {"name": "Python", "pct": 67.9},
            {"name": "PowerShell", "pct": 24.1},
            {"name": "TypeScript", "pct": 7.5},
            {"name": "CSS", "pct": 0.5},
        ],
        "featured": featured,
    }


def fetch_profile_data(
    cfg: dict[str, Any],
    username: str,
    token: str | None,
    *,
    offline: bool = False,
) -> dict[str, Any]:
    """Collect user stats, top languages, and featured repository metadata."""
    if offline:
        return build_offline_data(cfg)

    user = github_get(f"/users/{username}", token)
    repos = github_get(f"/users/{username}/repos?per_page=100&type=owner&sort=updated", token)

    non_fork_repos = [r for r in repos if not r.get("fork")]
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in non_fork_repos)
    total_forks = sum(int(r.get("forks_count", 0)) for r in non_fork_repos)

    lang_bytes: dict[str, int] = {}
    for repo in non_fork_repos:
        if repo.get("name", "").lower() == username.lower():
            continue
        langs_url = f"/repos/{username}/{repo['name']}/languages"
        try:
            repo_langs = github_get(langs_url, token)
            for lang, size in repo_langs.items():
                lang_bytes[lang] = lang_bytes.get(lang, 0) + int(size)
        except urllib.error.URLError:
            continue

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
    top_langs = [
        {"name": name, "pct": round(size * 100 / total_bytes, 1)}
        for name, size in sorted_langs
        if round(size * 100 / total_bytes, 1) >= 0.1
    ][:6]

    repo_map = {r["name"].lower(): r for r in non_fork_repos}
    featured: list[dict[str, Any]] = []
    for entry in cfg["projects"]["public_repos"]:
        name = entry["repo"]
        item = repo_map.get(name.strip().lower())
        if item:
            featured.append(item)
        else:
            featured.append(
                {
                    "name": name,
                    "description": entry.get("fallback_desc", ""),
                    "language": "Python",
                    "stargazers_count": 0,
                    "forks_count": 0,
                    "html_url": f"https://github.com/{username}/{name}",
                }
            )

    return {
        "username": username,
        "public_repos": int(user.get("public_repos", len(non_fork_repos))),
        "followers": int(user.get("followers", 0)),
        "total_stars": total_stars,
        "total_forks": total_forks,
        "top_langs": top_langs,
        "featured": featured,
    }


def render_about_svg(
    cfg: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    daily_status: str,
) -> str:
    """Render the fused full-width Teahouse Profile + Desk Artifacts Bento card (880x364)."""
    about = cfg["about"]
    tb = cfg["toolbox"]
    width, height = 880, 364
    well = theme.get("surface_well", theme["surface_2"])
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    sub_lines = wrap_cjk_lines(about["subtitle"], max_width=56, max_lines=2)
    sub_svg = "".join(
        f'<text x="24" y="{80 + i * 19}" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="12.4">{esc(line)}</text>'
        for i, line in enumerate(sub_lines)
    )

    items_svg: list[str] = []
    y_cursor = 138
    for idx, item in enumerate(about["focus_items"][:3]):
        is_seal = idx == 1
        pill_bg = theme["seal_soft"] if is_seal else theme["accent_soft"]
        pill_fg = theme["seal"] if is_seal else theme["accent"]
        desc_lines = wrap_cjk_lines(item["desc"], max_width=62, max_lines=2)
        desc_rendered = "".join(
            f'<text x="60" y="{y_cursor + 20 + li * 16}" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="11.6">{esc(dl)}</text>'
            for li, dl in enumerate(desc_lines)
        )
        items_svg.append(
            f'<rect x="24" y="{y_cursor - 13}" width="26" height="19" rx="3" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.58" stroke-width="1"/>'
            f'<text x="37" y="{y_cursor + 0.5}" text-anchor="middle" fill="{pill_fg}" font-family="{FONT_MONO}" font-size="10.2" font-weight="700">{esc(item["index"])}</text>'
            f'<text x="60" y="{y_cursor + 1}" fill="{theme["text"]}" font-family="{FONT_SANS}" font-size="13.4" font-weight="700">{esc(item["title"])}</text>'
            f"{desc_rendered}"
        )
        y_cursor += 46 if len(desc_lines) == 1 else 52

    # Right column: fused Desk Artifacts (3 compact stacked wells)
    status_w = max(122, int(display_width(daily_status) * 6.4 + 22))
    status_x = width - 24 - status_w

    right_x = 544
    right_w = 312
    wells_svg: list[str] = []
    for gidx, grp in enumerate(tb["groups"][:3]):
        wy = 58 + gidx * 97
        wh = 89
        is_seal = grp.get("accent_role") == "seal"
        dot_color = theme["seal"] if is_seal else theme["accent"]
        pills: list[str] = []
        for pidx, label in enumerate(grp["items"][:6]):
            pcol = pidx % 3
            prow = pidx // 3
            pw = 94
            px = right_x + 9 + pcol * (pw + 6)
            py = wy + 30 + prow * 27
            lbl_disp = truncate_display(label, 14.5)
            lbl_fs = 8.4 if len(lbl_disp) > 12 else 9.4
            pills.append(
                f'<rect x="{px}" y="{py}" width="{pw}" height="22" rx="3.2" fill="{elev}" stroke="{theme["border_strong"]}" stroke-width="0.95"/>'
                f'<line x1="{px + 3}" y1="{py + 1.0}" x2="{px + pw - 3}" y2="{py + 1.0}" stroke="{highlight}" stroke-width="0.7"/>'
                f'<rect x="{px + 6}" y="{py + 8.5}" width="4.2" height="4.2" rx="0.9" fill="{dot_color}" transform="rotate(45 {px + 8.1} {py + 10.6})"/>'
                f'<text x="{px + 14.5}" y="{py + 14.4}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="{lbl_fs}" font-weight="600">{esc(lbl_disp)}</text>'
            )
        wells_svg.append(
            f'<rect x="{right_x}" y="{wy}" width="{right_w}" height="{wh}" rx="4" fill="{well}" stroke="{theme["border"]}" stroke-width="1.05"/>'
            f'<rect x="{right_x + 10}" y="{wy + 11.5}" width="14" height="2.8" rx="1.2" fill="{dot_color}"/>'
            f'<text x="{right_x + 30}" y="{wy + 16.5}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" letter-spacing="0.8">{esc(grp["index"])} / {esc(grp["name"])}</text>'
            f'<line x1="{right_x + 10}" y1="{wy + 23.5}" x2="{right_x + right_w - 10}" y2="{wy + 23.5}" stroke="{theme["border"]}" stroke-width="0.9"/>'
            f'{"".join(pills)}'
        )

    body = f"""
  <!-- Left Column: Teahouse Profile -->
  <text x="24" y="30" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10.4" font-weight="600" letter-spacing="1.1">{esc(about['code'])}</text>
  <text x="24" y="57" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="20.5" font-weight="700" letter-spacing="0.9">{esc(about['title'])}</text>
  {sub_svg}

  <!-- Crisp structural divider -->
  <line x1="24" y1="114" x2="508" y2="114" stroke="{theme['border']}" stroke-width="1.1"/>
  <rect x="24" y="112.5" width="42" height="3.2" rx="1.5" fill="{theme['accent']}"/>

  <!-- 3 Focus Pillars -->
  {"".join(items_svg)}

  <!-- Recessed Quote Plaque -->
  <rect x="24" y="286" width="484" height="56" rx="4" fill="{well}" stroke="{theme['border_strong']}" stroke-width="1"/>
  <line x1="28" y1="287.2" x2="504" y2="287.2" stroke="{highlight}" stroke-width="0.7" opacity="0.5"/>
  <rect x="24" y="286" width="4" height="56" rx="1.8" fill="{theme['seal']}"/>
  <text x="40" y="309" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="13.2" font-weight="700" letter-spacing="0.7">{esc(about['quote_zh'])}</text>
  <text x="40" y="329" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="10.4" font-style="italic">{esc(about['quote_en'])}</text>

  <!-- Center Vertical Hairline Divider -->
  <line x1="526" y1="22" x2="526" y2="342" stroke="{theme['border']}" stroke-width="1.1"/>
  <rect x="523.8" y="19.8" width="4.4" height="4.4" rx="0.8" fill="{theme['accent']}" transform="rotate(45 526 22)"/>
  <rect x="523.8" y="339.8" width="4.4" height="4.4" rx="0.8" fill="{theme['seal']}" transform="rotate(45 526 342)"/>

  <!-- Right Column: Desk Artifacts Matrix -->
  <rect x="{right_x}" y="23.5" width="16" height="3" rx="1.4" fill="{theme['accent']}"/>
  <text x="{right_x + 23}" y="29.5" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="14.5" font-weight="700" letter-spacing="0.8">{esc(tb['title'])}</text>
  <rect x="{status_x}" y="15" width="{status_w}" height="21" rx="3.5" fill="{elev}" stroke="{theme['seal']}" stroke-opacity="0.65" stroke-width="1.05"/>
  <rect x="{status_x + 1}" y="16" width="3.2" height="19" rx="1.2" fill="{theme['seal']}"/>
  <text x="{status_x + status_w / 2 + 2:.1f}" y="29.2" text-anchor="middle" fill="{theme['seal']}" font-family="{FONT_SANS}" font-size="10.2" font-weight="700">{esc(daily_status)}</text>
  <line x1="{right_x}" y1="46" x2="856" y2="46" stroke="{theme['border']}" stroke-width="1.05"/>

  {"".join(wells_svg)}
"""
    return card_shell(
        width,
        height,
        theme,
        f"about_{theme_name}",
        body,
        aria_label="Teahouse Profile & Desk Artifacts",
    )


def render_standee_svg(
    cfg: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    repo_root: Path,
) -> str:
    """Render the right Bento Oriental Moon-Gate Scroll Standee card (308x356)."""
    width, height = 308, 356
    st = cfg["standee"]
    owner_mark = str(cfg.get("meta", {}).get("handle", "yuan su"))
    standee_uri = encode_image_data_uri(repo_root / st["image_path"])
    seal_uri = encode_image_data_uri(repo_root / theme["seal_image"])
    moon_bg = theme.get("moon_bg", theme["surface_elevated"])
    moon_stroke = theme.get("moon_stroke", theme["frame"])
    well = theme.get("surface_well", theme["surface_2"])

    vertical_chars = list(st["vertical_caption"])
    v_text = "".join(
        f'<text x="30" y="{66 + i * 20}" text-anchor="middle" fill="{theme["muted"]}" font-family="{FONT_SERIF}" font-size="13" font-weight="700">{esc(ch)}</text>'
        for i, ch in enumerate(vertical_chars)
    )

    extra_defs = f"""
    <radialGradient id="moon_{theme_name}" cx="50%" cy="44%" r="54%">
      <stop offset="0%" stop-color="{moon_bg}" stop-opacity="0.96"/>
      <stop offset="72%" stop-color="{theme['glow_1']}" stop-opacity="0.82"/>
      <stop offset="100%" stop-color="{theme['surface']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="floorShadow_{theme_name}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{theme['shadow']}" stop-opacity="1"/>
      <stop offset="100%" stop-color="{theme['shadow']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="artClip_{theme_name}">
      <rect x="14" y="14" width="280" height="302" rx="2.5"/>
    </clipPath>
    <pattern id="wmStandee_{theme_name}" width="156" height="88" patternUnits="userSpaceOnUse" patternTransform="rotate(-24)">
      <text x="8" y="34" fill="{theme['text']}" fill-opacity="{0.055 if theme_name == 'light' else 0.068}" font-family="{FONT_MONO}" font-size="9" font-weight="600" letter-spacing="1.1">© {esc(owner_mark)} · 等我半盏茶</text>
      <text x="64" y="78" fill="{theme['text']}" fill-opacity="{0.045 if theme_name == 'light' else 0.055}" font-family="{FONT_MONO}" font-size="8.5" letter-spacing="1.0">ORIGINAL OC</text>
    </pattern>"""

    inner_frame = corner_brackets(14, 14, 280, 328, theme["frame"], arm=13.0, stroke_width=1.5)

    body = f"""
  <!-- Recessed scroll alcove & double frame -->
  <rect x="14" y="14" width="280" height="328" rx="2.5" fill="{well}" fill-opacity="0.45" stroke="{theme['frame_soft']}" stroke-width="1.1"/>
  {inner_frame}

  <!-- Oriental Moon-Gate Backdrop (high-contrast framing for full-body character) -->
  <circle cx="160" cy="158" r="110" fill="url(#moon_{theme_name})"/>
  <circle cx="160" cy="158" r="102" fill="{moon_bg}" fill-opacity="0.58" stroke="{moon_stroke}" stroke-width="1.25"/>
  <circle cx="160" cy="158" r="93" fill="none" stroke="{theme['accent_line']}" stroke-width="1" stroke-dasharray="4 5"/>
  <ellipse cx="164" cy="301" rx="74" ry="8" fill="url(#floorShadow_{theme_name})"/>

  <!-- Vertical Eastern caption (left) -->
  <line x1="30" y1="30" x2="30" y2="48" stroke="{theme['seal']}" stroke-width="1.5"/>
  {v_text}
  <line x1="30" y1="{66 + len(vertical_chars) * 20 - 3}" x2="30" y2="{66 + len(vertical_chars) * 20 + 20}" stroke="{theme['border_strong']}" stroke-width="1"/>

  <!-- Embedded Han Seal (top-right) -->
  <image href="{seal_uri}" x="244" y="23" width="40" height="40" opacity="0.92"/>

  <!-- Clean Full-Body 32-bit RGBA OC Standee (zero white halo, complete sandals) -->
  <g clip-path="url(#artClip_{theme_name})">
    <image href="{standee_uri}" x="52" y="21" width="218" height="292" preserveAspectRatio="xMidYMid meet"/>
    <!-- Subtle diagonal anti-theft veil watermark -->
    <rect x="14" y="14" width="280" height="302" fill="url(#wmStandee_{theme_name})"/>
    <!-- Subtle integrated ownership watermark -->
    <text x="284" y="309" text-anchor="end" fill="{theme['muted']}" fill-opacity="0.34" font-family="{FONT_MONO}" font-size="8.2" letter-spacing="0.7">© {esc(owner_mark)}</text>
  </g>

  <!-- Bottom technical plaque -->
  <line x1="22" y1="316" x2="286" y2="316" stroke="{theme['border']}" stroke-width="1.1"/>
  <text x="24" y="332" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="9.9" font-weight="600" letter-spacing="0.9">{esc(st['code'])}</text>
  <text x="284" y="332" text-anchor="end" fill="{theme['seal']}" font-family="{FONT_MONO}" font-size="9.9" font-weight="700" letter-spacing="0.8">{esc(st['footer_tag'])}</text>
"""
    return card_shell(
        width,
        height,
        theme,
        f"standee_{theme_name}",
        body,
        aria_label="OC Standee Scroll",
        extra_defs=extra_defs,
        show_brackets=False,
    )


def render_toolbox_svg(cfg: dict[str, Any], theme: dict[str, Any], theme_name: str) -> str:
    """Render the full-width 3-column Toolbox artifact matrix (880x214) with true depth."""
    width, height = 880, 214
    tb = cfg["toolbox"]
    well = theme.get("surface_well", theme["surface_2"])
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    cols_svg: list[str] = []
    col_w = 268
    col_gap = 14
    start_x = 24
    col_y = 62
    col_h = 132

    for idx, grp in enumerate(tb["groups"][:3]):
        cx = start_x + idx * (col_w + col_gap)
        is_seal = grp.get("accent_role") == "seal"
        dot_color = theme["seal"] if is_seal else theme["accent"]

        pills: list[str] = []
        for pidx, label in enumerate(grp["items"][:6]):
            pcol = pidx % 2
            prow = pidx // 2
            px = cx + 11 + pcol * 125
            py = col_y + 38 + prow * 29
            pw = 120
            pills.append(
                f'<rect x="{px}" y="{py}" width="{pw}" height="23" rx="3.5" fill="{elev}" stroke="{theme["border_strong"]}" stroke-width="1"/>'
                f'<line x1="{px + 3}" y1="{py + 1.1}" x2="{px + pw - 3}" y2="{py + 1.1}" stroke="{highlight}" stroke-width="0.8"/>'
                f'<rect x="{px + 8}" y="{py + 8.5}" width="5.2" height="5.2" rx="1" fill="{dot_color}" transform="rotate(45 {px + 10.6} {py + 11.1})"/>'
                f'<text x="{px + 19.5}" y="{py + 15.2}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="10.7" font-weight="600">{esc(truncate_display(label, 14.5))}</text>'
            )

        cols_svg.append(
            f'<rect x="{cx}" y="{col_y}" width="{col_w}" height="{col_h}" rx="4" fill="{well}" stroke="{theme["border"]}" stroke-width="1.1"/>'
            f'<rect x="{cx + 12}" y="{col_y + 12.5}" width="18" height="3" rx="1.4" fill="{dot_color}"/>'
            f'<text x="{cx + 36}" y="{col_y + 18}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" letter-spacing="0.9">{esc(grp["index"])} / {esc(grp["name"])}</text>'
            f'<line x1="{cx + 12}" y1="{col_y + 28}" x2="{cx + col_w - 12}" y2="{col_y + 28}" stroke="{theme["border"]}" stroke-width="1"/>'
            f'{"".join(pills)}'
        )

    body = f"""
  <rect x="24" y="20" width="22" height="3.2" rx="1.5" fill="{theme['accent']}"/>
  <text x="54" y="26.5" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16.5" font-weight="700" letter-spacing="0.9">{esc(tb['title'])}</text>
  <text x="132" y="26" fill="{theme['muted']}" font-family="{FONT_SANS}" font-size="12.2">·  {esc(tb['subtitle'])}</text>
  <text x="856" y="25.5" text-anchor="end" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10.6" font-weight="600" letter-spacing="1">{esc(tb['code'])}</text>
  <line x1="24" y1="45" x2="856" y2="45" stroke="{theme['border']}" stroke-width="1.1"/>
  {"".join(cols_svg)}
"""
    return card_shell(
        width,
        height,
        theme,
        f"toolbox_{theme_name}",
        body,
        aria_label="Toolbox & Tech Stack",
    )


def render_project_card_svg(
    *,
    index: str,
    name: str,
    badge: str,
    desc: str,
    lang: str,
    meta_right: str,
    is_lab: bool,
    theme: dict[str, Any],
    theme_name: str,
    uid: str,
) -> str:
    """Render a unified 432x164 Featured Works Bento card with high contrast."""
    width, height = 432, 164
    lang_colors = theme.get("lang_colors", {})
    lang_color = lang_colors.get(lang, theme["seal"] if is_lab else theme["accent"])
    elev = theme.get("surface_elevated", theme["surface"])

    badge_bg = theme["seal_soft"] if is_lab else theme["accent_soft"]
    badge_fg = theme["seal"] if is_lab else theme["accent"]
    badge_w = max(64, int(len(badge) * 6.9 + 18))
    badge_x = width - 22 - badge_w

    desc_lines = wrap_cjk_lines(desc, max_width=47, max_lines=2)
    desc_svg = "".join(
        f'<text x="22" y="{74 + i * 20.5}" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="12.8">{esc(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    body = f"""
  <!-- Top Row: Index + Repo Name + Status Plaque -->
  <rect x="22" y="20" width="26" height="20" rx="3" fill="{badge_bg}" stroke="{badge_fg}" stroke-opacity="0.58" stroke-width="1"/>
  <text x="35" y="33.8" text-anchor="middle" fill="{badge_fg}" font-family="{FONT_MONO}" font-size="10.6" font-weight="700">{esc(index)}</text>
  <text x="56" y="35.5" fill="{theme['text']}" font-family="{FONT_MONO}" font-size="15.5" font-weight="700">{esc(truncate_display(name, 25))}</text>

  <rect x="{badge_x}" y="19.5" width="{badge_w}" height="21" rx="3" fill="{elev}" stroke="{badge_fg}" stroke-opacity="0.62" stroke-width="1"/>
  <text x="{badge_x + badge_w / 2:.1f}" y="33.5" text-anchor="middle" fill="{badge_fg}" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" letter-spacing="0.75">{esc(badge)}</text>

  <!-- Description (2-line CJK safe wrap) -->
  {desc_svg}

  <!-- Bottom Meta Footer -->
  <line x1="22" y1="118" x2="410" y2="118" stroke="{theme['border']}" stroke-width="1.1"/>
  <circle cx="29" cy="138" r="6.8" fill="{lang_color}" fill-opacity="0.18"/>
  <circle cx="29" cy="138" r="4.4" fill="{lang_color}"/>
  <text x="43" y="142" fill="{theme['text']}" font-family="{FONT_MONO}" font-size="12" font-weight="700">{esc(lang)}</text>
  <text x="410" y="142" text-anchor="end" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11.6" font-weight="600">{esc(meta_right)}</text>
"""
    return card_shell(
        width,
        height,
        theme,
        uid,
        body,
        aria_label=f"Project {name}",
    )


def render_stats_svg(
    data: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    sync_date: str,
) -> str:
    """Render GitHub Overview 2x2 Bento card (432x200) with crisp elevated tiles."""
    width, height = 432, 200
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    metrics = [
        ("Public Repos", str(data["public_repos"]), theme["accent"]),
        ("Total Stars", str(data["total_stars"]), theme["seal"]),
        ("Total Forks", str(data["total_forks"]), theme["accent"]),
        ("Followers", str(data["followers"]), theme["seal"]),
    ]

    tiles: list[str] = []
    for idx, (label, val, bar_color) in enumerate(metrics):
        col = idx % 2
        row = idx // 2
        tx = 22 + col * 198
        ty = 64 + row * 61
        tiles.append(
            f'<rect x="{tx}" y="{ty}" width="188" height="51" rx="3.8" fill="{elev}" stroke="{theme["border_strong"]}" stroke-width="1.05"/>'
            f'<line x1="{tx + 4}" y1="{ty + 1.1}" x2="{tx + 184}" y2="{ty + 1.1}" stroke="{highlight}" stroke-width="0.8"/>'
            f'<rect x="{tx + 1}" y="{ty + 8}" width="3.5" height="35" rx="1.6" fill="{bar_color}"/>'
            f'<text x="{tx + 15}" y="{ty + 21}" fill="{theme["muted"]}" font-family="{FONT_MONO}" font-size="10.4" font-weight="600" letter-spacing="0.4">{esc(label)}</text>'
            f'<text x="{tx + 15}" y="{ty + 42.5}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="18" font-weight="700">{esc(val)}</text>'
        )

    body = f"""
  <rect x="22" y="21" width="22" height="3.2" rx="1.5" fill="{theme['accent']}"/>
  <text x="22" y="45" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16.5" font-weight="700">GitHub 概览</text>
  <text x="124" y="44.5" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11.4" font-weight="600">@{esc(data['username'])}</text>
  <text x="410" y="44" text-anchor="end" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10.2" font-weight="600" letter-spacing="0.6">SYNC {esc(sync_date)}</text>
  {"".join(tiles)}
"""
    return card_shell(
        width,
        height,
        theme,
        f"stats_{theme_name}",
        body,
        aria_label="GitHub Overview",
    )


def render_langs_svg(data: dict[str, Any], theme: dict[str, Any], theme_name: str) -> str:
    """Render Most Used Languages card (432x200) using high-contrast Eastern hues."""
    width, height = 432, 200
    langs = data["top_langs"] or [{"name": "Python", "pct": 100.0}]
    lang_colors = theme.get("lang_colors", {})

    bar_x = 22.0
    bar_w = 388.0
    gap = 2.5
    shown = langs[:6]
    total_pct = sum(item["pct"] for item in shown) or 100.0
    avail_w = max(bar_w - gap * max(len(shown) - 1, 0), 40.0)

    segments: list[str] = []
    cursor = bar_x
    for idx, item in enumerate(shown):
        seg_w = max(avail_w * (item["pct"] / total_pct), 6.0)
        if cursor + seg_w > bar_x + bar_w:
            seg_w = max(bar_x + bar_w - cursor, 2.0)
        color = lang_colors.get(item["name"], theme["accent"] if idx % 2 == 0 else theme["seal"])
        segments.append(
            f'<rect x="{cursor:.1f}" y="67" width="{seg_w:.1f}" height="10" rx="2.5" fill="{color}"/>'
        )
        cursor += seg_w + gap

    legend: list[str] = []
    for idx, item in enumerate(shown):
        col = idx % 2
        row = idx // 2
        lx = 22 + col * 198
        ly = 107 + row * 29
        color = lang_colors.get(item["name"], theme["accent"] if idx % 2 == 0 else theme["seal"])
        legend.append(
            f'<rect x="{lx}" y="{ly - 9.5}" width="9" height="9" rx="2" fill="{color}"/>'
            f'<text x="{lx + 16}" y="{ly - 1}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="12" font-weight="700">{esc(truncate_display(item["name"], 13))}</text>'
            f'<text x="{lx + 186}" y="{ly - 1}" text-anchor="end" fill="{theme["muted"]}" font-family="{FONT_MONO}" font-size="11.6" font-weight="600">{item["pct"]:.1f}%</text>'
            f'<line x1="{lx}" y1="{ly + 7.5}" x2="{lx + 186}" y2="{ly + 7.5}" stroke="{theme["border"]}" stroke-width="0.9"/>'
        )

    body = f"""
  <rect x="22" y="21" width="22" height="3.2" rx="1.5" fill="{theme['seal']}"/>
  <text x="22" y="45" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16.5" font-weight="700">语言分布</text>
  <text x="98" y="44.5" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11.2" font-weight="600">MOST USED LANGUAGES</text>
  <rect x="22" y="67" width="388" height="10" rx="2.5" fill="{theme['track']}" stroke="{theme['border']}" stroke-width="0.6"/>
  {"".join(segments)}
  {"".join(legend)}
"""
    return card_shell(
        width,
        height,
        theme,
        f"langs_{theme_name}",
        body,
        aria_label="Most Used Languages",
    )


def render_portal_svg(
    cfg: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
) -> str:
    """Render the fused 880x176 Oriental Moon-Gate Personal Site Portal + Desk Artifacts plaque."""
    width, height = 880, 176
    uid = f"portal_{theme_name}"
    links = cfg.get("links", {})
    pt = cfg.get("portal", {})
    about = cfg.get("about", {})
    tb = cfg.get("toolbox", {})
    well = theme.get("surface_well", theme["surface_2"])
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    site_url = str(links.get("site_url", "")).strip()
    is_live = bool(site_url)
    domain_text = (
        str(links.get("site_value", "")).strip()
        if is_live
        else str(pt.get("domain_placeholder", "VPS · 独立站点筹备中"))
    )
    status_text = (
        str(pt.get("status_live", "推门入座 ↗"))
        if is_live
        else str(pt.get("status_pending", "修葺待启"))
    )
    code = str(pt.get("code", "GATE // PERSONAL TEAHOUSE"))
    title = str(pt.get("title", "等我半盏茶 · 独立茶室"))
    quote_zh = str(about.get("quote_zh", "「偷得浮生半盏茶，手边工具皆自造。」"))
    seal_chars = str(pt.get("seal_chars", "茶室"))

    dot_color = theme["accent"] if is_live else theme["seal"]
    pill_fill = theme["seal"] if is_live else theme["seal_soft"]
    pill_stroke = theme["seal"] if is_live else theme["frame_soft"]
    pill_text = theme["seal_fg"] if is_live else theme["seal"]

    pill_w = max(78, int(round(display_width(status_text) * 6.8 + 26)))
    plaque_x = 516
    plaque_w = 340
    pill_x = plaque_x + plaque_w - pill_w - 10
    domain_max_w = pill_x - (plaque_x + 32) - 10
    domain_disp = truncate_display(domain_text, max(14, int(domain_max_w / 6.6)))

    # Pick concise core artifacts from toolbox groups (3 per group = 9 crisp chips in 1 balanced row)
    groups = tb.get("groups", [])
    curated: list[tuple[str, bool]] = []
    for grp in groups[:3]:
        is_seal_grp = grp.get("accent_role") == "seal"
        for item in grp.get("items", [])[:3]:
            curated.append((str(item), is_seal_grp))

    chips_svg: list[str] = []
    chip_x = 112.0
    chip_y = 126.0
    chip_h = 26.0
    chip_gap = 7.0
    for label, is_seal_grp in curated:
        cw = max(56.0, round(display_width(label) * 6.4 + 24.0, 1))
        if chip_x + cw > 856.0:
            break
        c_dot = theme["seal"] if is_seal_grp else theme["accent"]
        chips_svg.append(
            f'<rect x="{chip_x:.1f}" y="{chip_y:.1f}" width="{cw:.1f}" height="{chip_h:.1f}" rx="3.8" fill="{elev}" stroke="{theme["border_strong"]}" stroke-width="0.95"/>'
            f'<line x1="{chip_x + 3:.1f}" y1="{chip_y + 1.1:.1f}" x2="{chip_x + cw - 3:.1f}" y2="{chip_y + 1.1:.1f}" stroke="{highlight}" stroke-width="0.75"/>'
            f'<rect x="{chip_x + 7.5:.1f}" y="{chip_y + 10.5:.1f}" width="4.6" height="4.6" rx="0.9" fill="{c_dot}" transform="rotate(45 {chip_x + 9.8:.1f} {chip_y + 12.8:.1f})"/>'
            f'<text x="{chip_x + 17.5:.1f}" y="{chip_y + 16.8:.1f}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="10.2" font-weight="600">{esc(label)}</text>'
        )
        chip_x += cw + chip_gap

    extra_defs = f"""
    <radialGradient id="gateGlow_{uid}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{theme['seal']}" stop-opacity="0.22"/>
      <stop offset="65%" stop-color="{theme['accent']}" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="{theme['accent']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="plaqueBg_{uid}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{elev}"/>
      <stop offset="100%" stop-color="{theme['surface']}"/>
    </linearGradient>
    <style>
      @keyframes gatePulse_{uid} {{
        0%, 100% {{ opacity: 1; transform: scale(1); }}
        50% {{ opacity: 0.42; transform: scale(0.86); }}
      }}
      @keyframes lanternBreath_{uid} {{
        0%, 100% {{ opacity: 0.88; }}
        50% {{ opacity: 0.48; }}
      }}
      .gate-dot-{uid} {{
        transform-box: fill-box;
        transform-origin: center;
        animation: gatePulse_{uid} 2.6s ease-in-out infinite;
      }}
      .gate-glow-{uid} {{
        animation: lanternBreath_{uid} 4.2s ease-in-out infinite;
      }}
    </style>
"""

    body = f"""
  <!-- Top half: Moon-Gate Personal Site Portal -->
  <g stroke="{theme['frame_soft']}" stroke-width="0.7" opacity="0.26" fill="none">
    <line x1="496" y1="16" x2="496" y2="92"/>
    <path d="M 490 22 L 496 16 L 502 22"/>
    <path d="M 490 86 L 496 92 L 502 86"/>
  </g>

  <!-- Left Moon-Gate & Teahouse Pavilion Emblem -->
  <g transform="translate(58, 54)">
    <circle cx="0" cy="0" r="34" fill="url(#gateGlow_{uid})" class="gate-glow-{uid}"/>
    <circle cx="0" cy="0" r="28" fill="{theme['moon_bg']}" stroke="{theme['moon_stroke']}" stroke-width="1.35"/>
    <circle cx="0" cy="0" r="23.5" fill="none" stroke="{theme['accent_line']}" stroke-width="0.85" stroke-dasharray="3 2.5"/>
    <path d="M -15 -3 Q 0 -13 15 -3" fill="none" stroke="{theme['text']}" stroke-width="1.7" stroke-linecap="round"/>
    <path d="M -12 0 L 12 0" stroke="{theme['seal']}" stroke-width="1.2" stroke-linecap="round"/>
    <path d="M -9 1 L -9 13 M 9 1 L 9 13" stroke="{theme['text']}" stroke-width="1.4" stroke-linecap="round"/>
    <path d="M -5 13 A 5 5 0 0 1 5 13" fill="{theme['seal_soft']}" stroke="{theme['seal']}" stroke-width="1.1"/>
    <line x1="-13" y1="13.5" x2="13" y2="13.5" stroke="{theme['accent']}" stroke-width="1.3" stroke-linecap="round"/>
    <circle cx="0" cy="-6.5" r="2" fill="{theme['seal']}" class="gate-glow-{uid}"/>
  </g>

  <!-- Center-Left Title & Signature Quote -->
  <text x="104" y="31" fill="{theme['accent']}" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" letter-spacing="1.4">{esc(code)}</text>
  <text x="104" y="57" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="18.5" font-weight="700" letter-spacing="1.2">{esc(title)}</text>

  <!-- Small Han Seal beside title -->
  <rect x="314" y="40" width="38" height="20" rx="3" fill="{theme['seal']}" opacity="0.92"/>
  <rect x="316" y="42" width="34" height="16" rx="2" fill="none" stroke="{theme['seal_fg']}" stroke-width="0.7" opacity="0.65"/>
  <text x="333" y="54" text-anchor="middle" fill="{theme['seal_fg']}" font-family="{FONT_SERIF}" font-size="10.5" font-weight="700" letter-spacing="1.2">{esc(seal_chars)}</text>

  <text x="104" y="81" fill="{theme['muted']}" font-family="{FONT_SERIF}" font-size="12.2" letter-spacing="0.6">{esc(quote_zh)}</text>

  <!-- Right-Side Elevated Domain Nameplate & Gate Pill -->
  <g>
    <rect x="{plaque_x}" y="28" width="{plaque_w}" height="52" rx="6" fill="url(#plaqueBg_{uid})" stroke="{theme['border_strong']}" stroke-width="1.15"/>
    <line x1="{plaque_x + 8}" y1="29.3" x2="{plaque_x + plaque_w - 8}" y2="29.3" stroke="{highlight}" stroke-width="1"/>
    <circle cx="{plaque_x + 20}" cy="54" r="4.2" fill="{dot_color}" class="gate-dot-{uid}"/>
    <circle cx="{plaque_x + 20}" cy="54" r="7.2" fill="{dot_color}" opacity="0.16"/>
    <text x="{plaque_x + 34}" y="58.5" fill="{theme['text']}" font-family="{FONT_MONO}" font-size="12.2" font-weight="600" letter-spacing="0.3">{esc(domain_disp)}</text>
    <rect x="{pill_x}" y="39" width="{pill_w}" height="30" rx="4.5" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="1"/>
    <text x="{pill_x + pill_w / 2:.1f}" y="58" text-anchor="middle" fill="{pill_text}" font-family="{FONT_SANS}" font-size="11.5" font-weight="700" letter-spacing="0.6">{esc(status_text)}</text>
  </g>

  <!-- Crisp Divider & Recessed Curated Artifacts Strip -->
  <line x1="24" y1="106" x2="856" y2="106" stroke="{theme['border']}" stroke-width="1.05"/>
  <rect x="24" y="104.5" width="38" height="3" rx="1.4" fill="{theme['accent']}"/>

  <rect x="24" y="118" width="832" height="42" rx="4.5" fill="{well}" stroke="{theme['border']}" stroke-width="1"/>
  <rect x="34" y="137.5" width="12" height="2.8" rx="1.2" fill="{theme['seal']}"/>
  <text x="52" y="143" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="12.2" font-weight="700" letter-spacing="0.8">{esc(tb.get('title', '案头器物'))}</text>
  {"".join(chips_svg)}
"""
    return card_shell(
        width,
        height,
        theme,
        uid,
        body,
        aria_label="Personal Site Portal & Desk Artifacts",
        extra_defs=extra_defs,
    )


def render_footer_svg(
    cfg: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    repo_root: Path,
    sync_date: str,
) -> str:
    """Render the bottom colophon footer SVG with animated half-body original pixel OC + Han seal (880x102)."""
    width, height = 880, 102
    ft = cfg["footer"]
    action_bust = repo_root / "assets/embed/oc-chibi-action-bust.png"
    threeq_bust = repo_root / "assets/embed/oc-chibi-threeq-bust.png"
    chibi_action_uri = encode_image_data_uri(action_bust if action_bust.exists() else (repo_root / ft["chibi_path"]))
    chibi_threeq_uri = encode_image_data_uri(threeq_bust) if threeq_bust.exists() else ""
    seal_uri = encode_image_data_uri(repo_root / theme["seal_image"])
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")
    uid = f"footer_{theme_name}"
    petal_col = "#F4B4BE" if theme_name == "dark" else "#DF7A89"

    extra_defs = f"""
    <clipPath id="chibiWin_{uid}">
      <rect x="23" y="14" width="68" height="74" rx="4"/>
    </clipPath>
    <style>
      @keyframes chibiBreathe_{uid} {{
        0%, 100% {{ transform: translateY(0px) rotate(0deg); }}
        50% {{ transform: translateY(-2.2px) rotate(-1.4deg); }}
      }}
      @keyframes poseAction_{uid} {{
        0%, 54% {{ opacity: 1; }}
        60%, 94% {{ opacity: 0; }}
        100% {{ opacity: 1; }}
      }}
      @keyframes poseThreeQ_{uid} {{
        0%, 54% {{ opacity: 0; }}
        60%, 94% {{ opacity: 1; }}
        100% {{ opacity: 0; }}
      }}
      @keyframes petalFallA_{uid} {{
        0% {{ transform: translate(0px, -6px) rotate(0deg); opacity: 0; }}
        18% {{ opacity: 0.85; }}
        82% {{ opacity: 0.72; }}
        100% {{ transform: translate(-18px, 68px) rotate(135deg); opacity: 0; }}
      }}
      @keyframes petalFallB_{uid} {{
        0% {{ transform: translate(0px, -4px) rotate(20deg); opacity: 0; }}
        22% {{ opacity: 0.78; }}
        80% {{ opacity: 0.65; }}
        100% {{ transform: translate(-14px, 62px) rotate(-110deg); opacity: 0; }}
      }}
      .chibi-rig-{uid} {{ transform-origin: 57px 88px; animation: chibiBreathe_{uid} 3.2s ease-in-out infinite; }}
      .pose-act-{uid} {{ animation: poseAction_{uid} 8.4s ease-in-out infinite; }}
      .pose-3q-{uid} {{ animation: poseThreeQ_{uid} 8.4s ease-in-out infinite; }}
      .petal-a-{uid} {{ animation: petalFallA_{uid} 5.4s linear infinite; }}
      .petal-b-{uid} {{ animation: petalFallB_{uid} 6.6s linear 2.4s infinite; }}
    </style>"""

    threeq_layer = (
        f'<image class="pose-3q-{uid}" href="{chibi_threeq_uri}" x="21" y="16" width="72" height="75" preserveAspectRatio="xMidYMax slice"/>'
        if chibi_threeq_uri
        else ""
    )
    action_cls = f' class="pose-act-{uid}"' if chibi_threeq_uri else ""

    body = f"""
  <!-- Animated Half-Body Original Pixel OC Window -->
  <rect x="22" y="13" width="70" height="76" rx="4.5" fill="{elev}" stroke="{theme['border_strong']}" stroke-width="1.15"/>
  <line x1="25" y1="14.2" x2="89" y2="14.2" stroke="{highlight}" stroke-width="0.9"/>
  <g clip-path="url(#chibiWin_{uid})">
    <g class="chibi-rig-{uid}">
      <image{action_cls} href="{chibi_action_uri}" x="21" y="16" width="72" height="75" preserveAspectRatio="xMidYMax slice"/>
      {threeq_layer}
    </g>
    <!-- Delicate drifting sakura petals -->
    <g class="petal-a-{uid}">
      <ellipse cx="82" cy="18" rx="2.6" ry="1.5" fill="{petal_col}"/>
    </g>
    <g class="petal-b-{uid}">
      <ellipse cx="64" cy="16" rx="2.1" ry="1.2" fill="{theme['seal']}" fill-opacity="0.72"/>
    </g>
  </g>

  <!-- Colophon copy -->
  <text x="110" y="40" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="15" font-weight="700" letter-spacing="0.7">{esc(ft['line_zh'])}</text>
  <text x="110" y="62" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11.2" font-style="italic">{esc(ft['line_en'])}</text>
  <text x="110" y="81" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10" font-weight="600" letter-spacing="0.85">{esc(ft['code'])}  ·  SYNC {esc(sync_date)}</text>

  <!-- Right Han Seal -->
  <line x1="790" y1="20" x2="790" y2="82" stroke="{theme['border']}" stroke-width="1.1"/>
  <image href="{seal_uri}" x="807" y="26" width="50" height="50" opacity="0.94"/>
"""
    return card_shell(
        width,
        height,
        theme,
        uid,
        body,
        aria_label="Teahouse Colophon Footer",
        extra_defs=extra_defs,
    )


def generate_all(
    config_path: Path,
    out_dir: Path,
    *,
    user_override: str | None = None,
    offline: bool = False,
    today_override: dt.date | None = None,
) -> list[Path]:
    """Generate the complete dual-theme SVG asset suite and return written file paths."""
    cfg = load_config(config_path)
    repo_root = config_path.resolve().parent.parent
    username = user_override or cfg["meta"]["username"]
    today = today_override or current_local_date(int(cfg["meta"].get("timezone_offset_hours", 8)))
    sync_date = today.isoformat()
    daily_status = pick_daily_status(cfg["links"].get("daily_statuses", []), today)

    token = os.getenv("GITHUB_TOKEN") or None
    data = fetch_profile_data(cfg, username, token, offline=offline)
    calendar = fetch_contribution_calendar(username, token, today, offline=offline)

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    # Export live contribution calendar JSON for interactive web koi pond (zero hardcoding)
    pond_json_payload = {
        "username": username,
        "owner": str(cfg.get("meta", {}).get("handle", "yuan su")),
        "sync_date": sync_date,
        "title": cfg.get("koi_pond", {}).get("title", "锦鲤游墨池"),
        "subtitle": cfg.get("koi_pond", {}).get("subtitle", "近一年笔耕热度 · 三鲤戏墨"),
        "poetic_note": cfg.get("koi_pond", {}).get("poetic_note", "鱼戏青冥 · 笔耕不辍"),
        "seal_chars": cfg.get("koi_pond", {}).get("seal_chars", "鱼乐"),
        "calendar": calendar,
    }
    pond_json_text = json.dumps(pond_json_payload, ensure_ascii=False)
    (out_dir / "koi-pond-data.json").write_text(pond_json_text, encoding="utf-8")
    (out_dir / "koi-pond-data.js").write_text(
        f"window.__KOI_POND_DATA__ = {pond_json_text};\n",
        encoding="utf-8",
    )

    def save(filename: str, content: str) -> None:
        target = out_dir / filename
        target.write_text(content, encoding="utf-8")
        written.append(target)

    links = cfg["links"]
    public_meta = {item["repo"].lower(): item for item in cfg["projects"]["public_repos"]}

    for theme_name in ("light", "dark"):
        theme = cfg["themes"][theme_name]

        # 1. Custom navigation & status badges
        save(
            f"badge-site-{theme_name}.svg",
            render_badge_svg(links["site_label"], links["site_value"], theme, theme_name, kind="seal", uid=f"site_{theme_name}"),
        )
        save(
            f"badge-email-{theme_name}.svg",
            render_badge_svg(links["email_label"], links["email_value"], theme, theme_name, kind="accent", uid=f"mail_{theme_name}"),
        )
        save(
            f"badge-focus-{theme_name}.svg",
            render_badge_svg(links["focus_label"], links["focus_value"], theme, theme_name, kind="subtle", uid=f"focus_{theme_name}"),
        )
        save(
            f"badge-status-{theme_name}.svg",
            render_badge_svg(links["status_label"], daily_status, theme, theme_name, kind="subtle", pulse=True, uid=f"status_{theme_name}"),
        )

        # 1.5 Personal Site Portal plaque
        save(f"portal-{theme_name}.svg", render_portal_svg(cfg, theme, theme_name))

        # 2. Section fish-tail dividers
        for div in cfg["dividers"]["items"]:
            save(
                f"divider-{div['id']}-{theme_name}.svg",
                render_divider_svg(div["id"], div["zh"], div["en"], theme, theme_name),
            )

        # 3. Teahouse About + Moon-Gate Standee Scroll cards
        save(f"about-{theme_name}.svg", render_about_svg(cfg, theme, theme_name, daily_status))
        save(f"standee-{theme_name}.svg", render_standee_svg(cfg, theme, theme_name, repo_root))

        # 4. Toolbox matrix card
        save(f"toolbox-{theme_name}.svg", render_toolbox_svg(cfg, theme, theme_name))

        # 5. Featured Projects: 3 Public live cards + 1 Local Lab card
        for idx, repo in enumerate(data["featured"], start=1):
            rname = repo["name"]
            meta = public_meta.get(rname.lower(), {})
            desc = (meta.get("custom_desc") or repo.get("description") or meta.get("fallback_desc") or "").strip()
            stars = int(repo.get("stargazers_count", 0))
            forks = int(repo.get("forks_count", 0))
            safe_name = rname.replace("/", "-")
            save(
                f"project-{safe_name}-{theme_name}.svg",
                render_project_card_svg(
                    index=meta.get("index", f"{idx:02d}"),
                    name=rname,
                    badge=meta.get("badge", "PUBLIC"),
                    desc=desc,
                    lang=repo.get("language") or "Code",
                    meta_right=f"★ {stars}   ⑂ {forks}   ↗",
                    is_lab=False,
                    theme=theme,
                    theme_name=theme_name,
                    uid=f"proj_{safe_name}_{theme_name}",
                ),
            )

        for lab in cfg["projects"]["lab_cards"]:
            slug = lab["slug"]
            save(
                f"project-{slug}-{theme_name}.svg",
                render_project_card_svg(
                    index=lab["index"],
                    name=lab["name"],
                    badge=lab["badge"],
                    desc=lab["desc"],
                    lang=lab["lang"],
                    meta_right=lab["meta_right"],
                    is_lab=True,
                    theme=theme,
                    theme_name=theme_name,
                    uid=f"lab_{slug}_{theme_name}",
                ),
            )

        # 6. Stats & Languages cards + Creative Chinese Koi Contribution Pond
        save(f"stats-{theme_name}.svg", render_stats_svg(data, theme, theme_name, sync_date))
        save(f"langs-{theme_name}.svg", render_langs_svg(data, theme, theme_name))
        save(f"koi-pond-{theme_name}.svg", render_koi_pond_svg(cfg, calendar, theme, theme_name, repo_root=repo_root))

        # 7. Colophon Footer card
        save(f"footer-{theme_name}.svg", render_footer_svg(cfg, theme, theme_name, repo_root, sync_date))

    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate BanZhanCha dual-theme GitHub profile SVG suite.")
    parser.add_argument("--config", default="config/profile.toml", help="Path to profile.toml config file.")
    parser.add_argument("--user", default=os.getenv("GITHUB_REPOSITORY_OWNER") or None)
    parser.add_argument("--out", default="assets/generated", help="Output directory for generated SVGs.")
    parser.add_argument("--offline", action="store_true", help="Use offline fallback stats without calling GitHub API.")
    args = parser.parse_args()

    files = generate_all(
        Path(args.config),
        Path(args.out),
        user_override=args.user,
        offline=args.offline,
    )
    print(f"Generated {len(files)} dual-theme SVG assets in {args.out}")


if __name__ == "__main__":
    main()
