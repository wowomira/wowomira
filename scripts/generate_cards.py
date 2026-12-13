#!/usr/bin/env python3
"""Generate the full BanZhanCha dual-theme SVG suite for the GitHub Profile."""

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
        "User-Agent": "wowomira-banzhancha-profile-builder",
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
                "language": "Python" if "net" in item["repo"] else "HTML",
                "stargazers_count": 0,
                "forks_count": 0,
                "html_url": f"https://github.com/{username}/{item['repo']}",
            }
        )
    return {
        "username": username,
        "public_repos": max(len(featured) + 1, 3),
        "followers": 0,
        "total_stars": 0,
        "total_forks": 0,
        "top_langs": [
            {"name": "Python", "pct": 54.0},
            {"name": "HTML", "pct": 22.0},
            {"name": "CSS", "pct": 14.0},
            {"name": "JavaScript", "pct": 10.0},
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
    """Render the left Bento Teahouse Profile card (556x348)."""
    about = cfg["about"]
    width, height = 556, 348
    sub_lines = wrap_cjk_lines(about["subtitle"], max_width=64, max_lines=2)
    sub_svg = "".join(
        f'<text x="24" y="{80 + i * 19}" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="12.5">{esc(line)}</text>'
        for i, line in enumerate(sub_lines)
    )

    items_svg: list[str] = []
    y_cursor = 136
    for idx, item in enumerate(about["focus_items"][:3]):
        is_seal = idx == 1
        pill_bg = theme["seal_soft"] if is_seal else theme["accent_soft"]
        pill_fg = theme["seal"] if is_seal else theme["accent"]
        desc_lines = wrap_cjk_lines(item["desc"], max_width=64, max_lines=2)
        desc_rendered = "".join(
            f'<text x="58" y="{y_cursor + 20 + li * 16}" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="11.8">{esc(dl)}</text>'
            for li, dl in enumerate(desc_lines)
        )
        items_svg.append(
            f'<rect x="24" y="{y_cursor - 12}" width="24" height="17" rx="2.5" fill="{pill_bg}" stroke="{pill_fg}" stroke-opacity="0.35"/>'
            f'<text x="36" y="{y_cursor}" text-anchor="middle" fill="{pill_fg}" font-family="{FONT_MONO}" font-size="10" font-weight="700">{esc(item["index"])}</text>'
            f'<text x="58" y="{y_cursor + 1}" fill="{theme["text"]}" font-family="{FONT_SANS}" font-size="13.2" font-weight="700">{esc(item["title"])}</text>'
            f"{desc_rendered}"
        )
        y_cursor += 46 if len(desc_lines) == 1 else 56

    status_w = max(116, int(display_width(daily_status) * 6.5 + 22))
    status_x = width - 24 - status_w

    body = f"""
  <!-- Header -->
  <text x="24" y="30" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1.1">{esc(about['code'])}</text>
  <rect x="{status_x}" y="16" width="{status_w}" height="20" rx="2.5" fill="{theme['seal_soft']}" stroke="{theme['seal']}" stroke-opacity="0.45"/>
  <text x="{status_x + status_w / 2:.1f}" y="29.5" text-anchor="middle" fill="{theme['seal']}" font-family="{FONT_SANS}" font-size="10.2" font-weight="600">{esc(daily_status)}</text>

  <text x="24" y="57" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="20" font-weight="700" letter-spacing="0.8">{esc(about['title'])}</text>
  {sub_svg}

  <!-- Subtle rule -->
  <line x1="24" y1="112" x2="532" y2="112" stroke="{theme['border']}" stroke-width="1"/>
  <rect x="24" y="110.5" width="38" height="3" rx="1.5" fill="{theme['accent']}"/>

  <!-- 3 Focus Pillars -->
  {"".join(items_svg)}

  <!-- Quote Plaque -->
  <rect x="24" y="274" width="508" height="54" rx="3.5" fill="{theme['surface_2']}" stroke="{theme['border']}"/>
  <rect x="24" y="274" width="3.5" height="54" rx="1.5" fill="{theme['seal']}"/>
  <text x="40" y="296" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="13" font-weight="700" letter-spacing="0.6">{esc(about['quote_zh'])}</text>
  <text x="40" y="316" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="10.6" font-style="italic">{esc(about['quote_en'])}</text>
"""
    return card_shell(
        width,
        height,
        theme,
        f"about_{theme_name}",
        body,
        aria_label="Teahouse Profile",
    )


def render_standee_svg(
    cfg: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    repo_root: Path,
) -> str:
    """Render the right Bento Eastern Scroll Standee card (308x348)."""
    width, height = 308, 348
    st = cfg["standee"]
    standee_uri = encode_image_data_uri(repo_root / st["image_path"])
    seal_uri = encode_image_data_uri(repo_root / theme["seal_image"])

    vertical_chars = list(st["vertical_caption"])
    v_text = "".join(
        f'<text x="31" y="{66 + i * 20}" text-anchor="middle" fill="{theme["muted"]}" font-family="{FONT_SERIF}" font-size="13" font-weight="700">{esc(ch)}</text>'
        for i, ch in enumerate(vertical_chars)
    )

    extra_defs = f"""
    <radialGradient id="moon_{theme_name}" cx="50%" cy="46%" r="50%">
      <stop offset="0%" stop-color="{theme['glow_1']}" stop-opacity="1"/>
      <stop offset="68%" stop-color="{theme['glow_2']}" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="{theme['surface']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="fadeBottom_{theme_name}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{theme['surface']}" stop-opacity="0"/>
      <stop offset="72%" stop-color="{theme['surface_end']}" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="{theme['surface_end']}" stop-opacity="1"/>
    </linearGradient>
    <clipPath id="artClip_{theme_name}">
      <rect x="14" y="14" width="280" height="296" rx="2"/>
    </clipPath>"""

    inner_frame = corner_brackets(14, 14, 280, 320, theme["frame"], arm=12.0, stroke_width=1.4)

    body = f"""
  <!-- Inner scroll double frame -->
  <rect x="14" y="14" width="280" height="320" rx="2" fill="none" stroke="{theme['frame_soft']}" stroke-width="1"/>
  {inner_frame}

  <!-- Celestial moon halo behind standee -->
  <circle cx="158" cy="158" r="108" fill="url(#moon_{theme_name})"/>
  <circle cx="158" cy="158" r="96" fill="none" stroke="{theme['accent_line']}" stroke-width="1" stroke-dasharray="4 5"/>
  <circle cx="158" cy="158" r="82" fill="none" stroke="{theme['frame_soft']}" stroke-width="0.7"/>

  <!-- Vertical Eastern caption (left) -->
  <line x1="31" y1="32" x2="31" y2="48" stroke="{theme['seal']}" stroke-width="1.2"/>
  {v_text}
  <line x1="31" y1="{66 + len(vertical_chars) * 20 - 4}" x2="31" y2="{66 + len(vertical_chars) * 20 + 18}" stroke="{theme['border_strong']}" stroke-width="0.9"/>

  <!-- Embedded Han Seal (top-right) -->
  <image href="{seal_uri}" x="244" y="24" width="40" height="40" opacity="0.88"/>

  <!-- Embedded OC Standee -->
  <g clip-path="url(#artClip_{theme_name})">
    <image href="{standee_uri}" x="52" y="24" width="210" height="288" preserveAspectRatio="xMidYMin meet"/>
    <rect x="14" y="274" width="280" height="38" fill="url(#fadeBottom_{theme_name})"/>
  </g>

  <!-- Bottom technical plaque -->
  <line x1="22" y1="308" x2="286" y2="308" stroke="{theme['border']}" stroke-width="1"/>
  <text x="24" y="324" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="9.8" letter-spacing="0.9">{esc(st['code'])}</text>
  <text x="284" y="324" text-anchor="end" fill="{theme['seal']}" font-family="{FONT_MONO}" font-size="9.8" font-weight="700" letter-spacing="0.8">{esc(st['footer_tag'])}</text>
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
    """Render the full-width 3-column Toolbox artifact matrix (880x208)."""
    width, height = 880, 208
    tb = cfg["toolbox"]
    cols_svg: list[str] = []

    col_w = 268
    col_gap = 14
    start_x = 24
    col_y = 62
    col_h = 126

    for idx, grp in enumerate(tb["groups"][:3]):
        cx = start_x + idx * (col_w + col_gap)
        is_seal = grp.get("accent_role") == "seal"
        dot_color = theme["seal"] if is_seal else theme["accent"]

        pills: list[str] = []
        for pidx, label in enumerate(grp["items"][:6]):
            pcol = pidx % 2
            prow = pidx // 2
            px = cx + 12 + pcol * 124
            py = col_y + 36 + prow * 28
            pw = 118
            pills.append(
                f'<rect x="{px}" y="{py}" width="{pw}" height="22" rx="3" fill="{theme["surface"]}" stroke="{theme["border"]}"/>'
                f'<rect x="{px + 7}" y="{py + 8}" width="5" height="5" rx="1" fill="{dot_color}" transform="rotate(45 {px + 9.5} {py + 10.5})"/>'
                f'<text x="{px + 18}" y="{py + 14.8}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="10.5" font-weight="600">{esc(truncate_display(label, 14.5))}</text>'
            )

        cols_svg.append(
            f'<rect x="{cx}" y="{col_y}" width="{col_w}" height="{col_h}" rx="3.5" fill="{theme["surface_2"]}" stroke="{theme["border"]}"/>'
            f'<rect x="{cx + 12}" y="{col_y + 12}" width="18" height="2.5" rx="1.2" fill="{dot_color}"/>'
            f'<text x="{cx + 36}" y="{col_y + 17}" fill="{theme["muted"]}" font-family="{FONT_MONO}" font-size="10.2" font-weight="700" letter-spacing="0.9">{esc(grp["index"])} / {esc(grp["name"])}</text>'
            f'<line x1="{cx + 12}" y1="{col_y + 26}" x2="{cx + col_w - 12}" y2="{col_y + 26}" stroke="{theme["border"]}" stroke-width="0.9"/>'
            f'{"".join(pills)}'
        )

    body = f"""
  <rect x="24" y="20" width="22" height="3" rx="1.5" fill="{theme['accent']}"/>
  <text x="54" y="25.5" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16" font-weight="700" letter-spacing="0.8">{esc(tb['title'])}</text>
  <text x="130" y="25" fill="{theme['muted']}" font-family="{FONT_SANS}" font-size="12">·  {esc(tb['subtitle'])}</text>
  <text x="856" y="24.5" text-anchor="end" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10.5" letter-spacing="1">{esc(tb['code'])}</text>
  <line x1="24" y1="44" x2="856" y2="44" stroke="{theme['border']}" stroke-width="1"/>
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
    """Render a unified 432x160 Featured Works Bento card (Public or Local Lab)."""
    width, height = 432, 160
    lang_colors = theme.get("lang_colors", {})
    lang_color = lang_colors.get(lang, theme["seal"] if is_lab else theme["accent"])

    badge_bg = theme["seal_soft"] if is_lab else theme["accent_soft"]
    badge_fg = theme["seal"] if is_lab else theme["accent"]
    badge_w = max(62, int(len(badge) * 6.8 + 18))
    badge_x = width - 22 - badge_w

    desc_lines = wrap_cjk_lines(desc, max_width=48, max_lines=2)
    desc_svg = "".join(
        f'<text x="22" y="{73 + i * 20}" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="12.6">{esc(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    body = f"""
  <!-- Top Row: Index + Repo Name + Status Plaque -->
  <rect x="22" y="21" width="24" height="19" rx="2.5" fill="{badge_bg}" stroke="{badge_fg}" stroke-opacity="0.4"/>
  <text x="34" y="34" text-anchor="middle" fill="{badge_fg}" font-family="{FONT_MONO}" font-size="10.5" font-weight="700">{esc(index)}</text>
  <text x="54" y="35.5" fill="{theme['text']}" font-family="{FONT_MONO}" font-size="15.2" font-weight="700">{esc(truncate_display(name, 26))}</text>

  <rect x="{badge_x}" y="20" width="{badge_w}" height="20" rx="2.5" fill="{badge_bg}" stroke="{badge_fg}" stroke-opacity="0.42"/>
  <text x="{badge_x + badge_w / 2:.1f}" y="33.5" text-anchor="middle" fill="{badge_fg}" font-family="{FONT_MONO}" font-size="9.5" font-weight="700" letter-spacing="0.7">{esc(badge)}</text>

  <!-- Description (2-line CJK safe wrap) -->
  {desc_svg}

  <!-- Bottom Meta Footer -->
  <line x1="22" y1="116" x2="410" y2="116" stroke="{theme['border']}" stroke-width="1"/>
  <circle cx="28" cy="136" r="4.5" fill="{lang_color}"/>
  <text x="40" y="140" fill="{theme['text']}" font-family="{FONT_MONO}" font-size="11.8" font-weight="600">{esc(lang)}</text>
  <text x="410" y="140" text-anchor="end" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11.5">{esc(meta_right)}</text>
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
    """Render GitHub Overview 2x2 Bento card (432x196)."""
    width, height = 432, 196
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
        ty = 62 + row * 60
        tiles.append(
            f'<rect x="{tx}" y="{ty}" width="188" height="50" rx="3" fill="{theme["surface_2"]}" stroke="{theme["border"]}"/>'
            f'<rect x="{tx}" y="{ty + 8}" width="3" height="34" rx="1.5" fill="{bar_color}"/>'
            f'<text x="{tx + 14}" y="{ty + 21}" fill="{theme["muted"]}" font-family="{FONT_MONO}" font-size="10.2" letter-spacing="0.4">{esc(label)}</text>'
            f'<text x="{tx + 14}" y="{ty + 41}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="17" font-weight="700">{esc(val)}</text>'
        )

    body = f"""
  <rect x="22" y="21" width="22" height="3" rx="1.5" fill="{theme['accent']}"/>
  <text x="22" y="44" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16" font-weight="700">GitHub 概览</text>
  <text x="122" y="43.5" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11.2">@{esc(data['username'])}</text>
  <text x="410" y="43" text-anchor="end" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="10" letter-spacing="0.6">SYNC {esc(sync_date)}</text>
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
    """Render Most Used Languages card (432x196) using harmonious Eastern-ink hues."""
    width, height = 432, 196
    langs = data["top_langs"] or [{"name": "Python", "pct": 100.0}]
    lang_colors = theme.get("lang_colors", {})

    bar_x = 22.0
    bar_w = 388.0
    gap = 2.0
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
            f'<rect x="{cursor:.1f}" y="66" width="{seg_w:.1f}" height="9" rx="2" fill="{color}"/>'
        )
        cursor += seg_w + gap

    legend: list[str] = []
    for idx, item in enumerate(shown):
        col = idx % 2
        row = idx // 2
        lx = 22 + col * 198
        ly = 104 + row * 28
        color = lang_colors.get(item["name"], theme["accent"] if idx % 2 == 0 else theme["seal"])
        legend.append(
            f'<rect x="{lx}" y="{ly - 9}" width="8" height="8" rx="1.5" fill="{color}"/>'
            f'<text x="{lx + 15}" y="{ly - 1}" fill="{theme["text"]}" font-family="{FONT_MONO}" font-size="11.8" font-weight="600">{esc(truncate_display(item["name"], 13))}</text>'
            f'<text x="{lx + 186}" y="{ly - 1}" text-anchor="end" fill="{theme["muted"]}" font-family="{FONT_MONO}" font-size="11.5">{item["pct"]:.1f}%</text>'
            f'<line x1="{lx}" y1="{ly + 7}" x2="{lx + 186}" y2="{ly + 7}" stroke="{theme["border"]}" stroke-width="0.7"/>'
        )

    body = f"""
  <rect x="22" y="21" width="22" height="3" rx="1.5" fill="{theme['seal']}"/>
  <text x="22" y="44" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16" font-weight="700">语言分布</text>
  <text x="98" y="43.5" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11">MOST USED LANGUAGES</text>
  <rect x="22" y="66" width="388" height="9" rx="2" fill="{theme['track']}"/>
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


def render_footer_svg(
    cfg: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    repo_root: Path,
    sync_date: str,
) -> str:
    """Render the bottom colophon footer SVG with crisp pixel chibi + Han seal (880x96)."""
    width, height = 880, 96
    ft = cfg["footer"]
    chibi_uri = encode_image_data_uri(repo_root / ft["chibi_path"])
    seal_uri = encode_image_data_uri(repo_root / theme["seal_image"])

    extra_defs = """
    <style>
      .pixel-art { image-rendering: pixelated; image-rendering: crisp-edges; }
    </style>"""

    body = f"""
  <!-- Crisp pixel chibi mascot -->
  <rect x="22" y="13" width="58" height="70" rx="3" fill="{theme['surface_2']}" stroke="{theme['border']}"/>
  <image class="pixel-art" href="{chibi_uri}" x="28" y="16" width="46" height="64" preserveAspectRatio="xMidYMid meet"/>

  <!-- Colophon copy -->
  <text x="96" y="38" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="14.5" font-weight="700" letter-spacing="0.6">{esc(ft['line_zh'])}</text>
  <text x="96" y="59" fill="{theme['muted']}" font-family="{FONT_MONO}" font-size="11" font-style="italic">{esc(ft['line_en'])}</text>
  <text x="96" y="77" fill="{theme['subtle']}" font-family="{FONT_MONO}" font-size="9.8" letter-spacing="0.8">{esc(ft['code'])}  ·  SYNC {esc(sync_date)}</text>

  <!-- Right Han Seal -->
  <line x1="792" y1="20" x2="792" y2="76" stroke="{theme['border']}" stroke-width="1"/>
  <image href="{seal_uri}" x="808" y="24" width="48" height="48" opacity="0.90"/>
"""
    return card_shell(
        width,
        height,
        theme,
        f"footer_{theme_name}",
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

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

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

        # 2. Section fish-tail dividers
        for div in cfg["dividers"]["items"]:
            save(
                f"divider-{div['id']}-{theme_name}.svg",
                render_divider_svg(div["id"], div["zh"], div["en"], theme, theme_name),
            )

        # 3. Teahouse About + Standee Scroll cards
        save(f"about-{theme_name}.svg", render_about_svg(cfg, theme, theme_name, daily_status))
        save(f"standee-{theme_name}.svg", render_standee_svg(cfg, theme, theme_name, repo_root))

        # 4. Toolbox matrix card
        save(f"toolbox-{theme_name}.svg", render_toolbox_svg(cfg, theme, theme_name))

        # 5. Featured Projects: 2 Public live cards + 2 Local/Private Lab cards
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

        # 6. Stats & Languages cards
        save(f"stats-{theme_name}.svg", render_stats_svg(data, theme, theme_name, sync_date))
        save(f"langs-{theme_name}.svg", render_langs_svg(data, theme, theme_name))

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
