#!/usr/bin/env python3
"""Generate dark & light Bento SVG cards from live GitHub API data."""

from __future__ import annotations

import argparse
import html
import json
import os
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_BASE = "https://api.github.com"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "bg_start": "#14151A",
        "bg_mid": "#19171D",
        "bg_end": "#21181D",
        "border": "#FFFFFF",
        "border_opacity": "0.12",
        "accent": "#F43F5E",
        "accent_soft": "#FB7185",
        "title": "#F4F4F5",
        "text": "#E4E4E7",
        "muted": "#A1A1AA",
        "subtle": "#71717A",
        "track": "#27272A",
        "divider_opacity": "0.12",
    },
    "light": {
        "bg_start": "#FAF7F5",
        "bg_mid": "#F5EEEC",
        "bg_end": "#EFE4DF",
        "border": "#1C1917",
        "border_opacity": "0.09",
        "accent": "#E11D48",
        "accent_soft": "#BE123C",
        "title": "#18181B",
        "text": "#27272A",
        "muted": "#52525B",
        "subtle": "#71717A",
        "track": "#E4E4E7",
        "divider_opacity": "0.10",
    },
}

LANG_COLORS: dict[str, str] = {
    "Python": "#E11D48",
    "HTML": "#FB7185",
    "CSS": "#F43F5E",
    "JavaScript": "#F59E0B",
    "TypeScript": "#3B82F6",
    "PowerShell": "#0EA5E9",
    "Shell": "#10B981",
    "Dockerfile": "#06B6D4",
    "Go": "#0284C7",
    "Rust": "#F97316",
    "C": "#64748B",
    "C++": "#8B5CF6",
}


def char_width(ch: str) -> int:
    """Return approximate display width (2 for wide CJK chars, 1 otherwise)."""
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def truncate_display(text: str, max_width: int) -> str:
    """Truncate text cleanly by visual display width so CJK never overflows."""
    width = 0
    out: list[str] = []
    for ch in text:
        w = char_width(ch)
        if width + w > max_width - 3:
            return "".join(out).rstrip() + "..."
        out.append(ch)
        width += w
    return text


def github_get(path: str, token: str | None) -> Any:
    """Fetch JSON from GitHub REST API."""
    url = f"{API_BASE}{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "wowomira-profile-card-generator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_profile_data(username: str, featured_names: list[str], token: str | None) -> dict[str, Any]:
    """Collect user stats, top languages, and featured repository metadata."""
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
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)[:5]
    top_langs = [
        {"name": name, "pct": round(size * 100 / total_bytes, 1)}
        for name, size in sorted_langs
    ]

    repo_map = {r["name"].lower(): r for r in non_fork_repos}
    featured: list[dict[str, Any]] = []
    for name in featured_names:
        item = repo_map.get(name.strip().lower())
        if item:
            featured.append(item)
    if not featured:
        candidates = [r for r in non_fork_repos if r["name"].lower() != username.lower()]
        candidates.sort(key=lambda r: int(r.get("stargazers_count", 0)), reverse=True)
        featured = candidates[:2]

    return {
        "username": username,
        "public_repos": int(user.get("public_repos", len(non_fork_repos))),
        "followers": int(user.get("followers", 0)),
        "total_stars": total_stars,
        "total_forks": total_forks,
        "top_langs": top_langs,
        "featured": featured,
    }


def card_shell(width: int, height: int, theme_name: str, grad_id: str, body: str) -> str:
    """Wrap card body in a Bento-styled SVG matching the profile banner."""
    t = THEMES[theme_name]
    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img">
  <defs>
    <linearGradient id="{grad_id}" x1="0" y1="0" x2="{width}" y2="{height}" gradientUnits="userSpaceOnUse">
      <stop stop-color="{t['bg_start']}"/>
      <stop offset="0.6" stop-color="{t['bg_mid']}"/>
      <stop offset="1" stop-color="{t['bg_end']}"/>
    </linearGradient>
  </defs>
  <rect width="{width}" height="{height}" rx="16" fill="url(#{grad_id})"/>
  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="15.25" stroke="{t['border']}" stroke-opacity="{t['border_opacity']}" stroke-width="1.5"/>
  {body}
</svg>
"""


def render_stats_svg(data: dict[str, Any], theme_name: str) -> str:
    """Render GitHub overview stats SVG."""
    t = THEMES[theme_name]
    rows = [
        ("Total Stars Earned", str(data["total_stars"])),
        ("Public Repositories", str(data["public_repos"])),
        ("Total Forks", str(data["total_forks"])),
        ("Followers", str(data["followers"])),
    ]
    row_svg = []
    for idx, (label, val) in enumerate(rows):
        y = 78 + idx * 28
        row_svg.append(
            f'<circle cx="28" cy="{y - 4.5}" r="3" fill="{t["accent"]}"/>'
            f'<text x="42" y="{y}" fill="{t["text"]}" font-family="Segoe UI, system-ui, sans-serif" font-size="14" font-weight="500">{html.escape(label)}</text>'
            f'<text x="434" y="{y}" fill="{t["title"]}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="14.5" font-weight="700" text-anchor="end">{html.escape(val)}</text>'
        )

    body = f"""
  <rect x="24" y="22" width="28" height="3" rx="1.5" fill="{t['accent']}"/>
  <text x="24" y="45" fill="{t['title']}" font-family="Segoe UI, system-ui, sans-serif" font-size="16.5" font-weight="700">GitHub Overview</text>
  <text x="434" y="44" fill="{t['subtle']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" text-anchor="end">@{html.escape(data['username'])}</text>
  {"".join(row_svg)}
"""
    return card_shell(460, 188, theme_name, f"statsBg_{theme_name}", body)


def render_langs_svg(data: dict[str, Any], theme_name: str) -> str:
    """Render top languages distribution SVG."""
    t = THEMES[theme_name]
    langs = data["top_langs"] or [{"name": "Python", "pct": 100.0}]

    bar_width = 412.0
    bar_x = 24.0
    segments = []
    cursor = bar_x
    for item in langs:
        seg_w = max(bar_width * (item["pct"] / 100.0), 4.0)
        color = LANG_COLORS.get(item["name"], t["accent_soft"])
        segments.append(
            f'<rect x="{cursor:.1f}" y="66" width="{seg_w:.1f}" height="8" rx="2" fill="{color}"/>'
        )
        cursor += seg_w

    legend = []
    for idx, item in enumerate(langs[:4]):
        col = idx % 2
        row = idx // 2
        lx = 24 + col * 212
        ly = 108 + row * 32
        color = LANG_COLORS.get(item["name"], t["accent_soft"])
        legend.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4.5}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 18}" y="{ly}" fill="{t["text"]}" font-family="Segoe UI, system-ui, sans-serif" font-size="13.5" font-weight="600">{html.escape(item["name"])}</text>'
            f'<text x="{lx + 194}" y="{ly}" fill="{t["muted"]}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="13" text-anchor="end">{item["pct"]:.1f}%</text>'
        )

    body = f"""
  <rect x="24" y="22" width="28" height="3" rx="1.5" fill="{t['accent']}"/>
  <text x="24" y="45" fill="{t['title']}" font-family="Segoe UI, system-ui, sans-serif" font-size="16.5" font-weight="700">Most Used Languages</text>
  <rect x="24" y="66" width="412" height="8" rx="4" fill="{t['track']}"/>
  {"".join(segments)}
  {"".join(legend)}
"""
    return card_shell(460, 188, theme_name, f"langsBg_{theme_name}", body)


def render_project_svg(repo: dict[str, Any], theme_name: str) -> str:
    """Render a featured repository Bento card."""
    t = THEMES[theme_name]
    name = repo.get("name", "repository")
    raw_desc = (repo.get("description") or "No description provided.").strip()
    desc = truncate_display(raw_desc, max_width=52)
    lang = repo.get("language") or "Code"
    lang_color = LANG_COLORS.get(lang, t["accent_soft"])
    stars = int(repo.get("stargazers_count", 0))
    forks = int(repo.get("forks_count", 0))

    body = f"""
  <rect x="24" y="22" width="24" height="3" rx="1.5" fill="{t['accent']}"/>
  <text x="24" y="45" fill="{t['title']}" font-family="Segoe UI, system-ui, sans-serif" font-size="16" font-weight="700">{html.escape(name)}</text>
  <text x="24" y="74" fill="{t['muted']}" font-family="Segoe UI, system-ui, sans-serif" font-size="13">{html.escape(desc)}</text>
  <line x1="24" y1="98" x2="436" y2="98" stroke="{t['border']}" stroke-opacity="{t['divider_opacity']}"/>
  <circle cx="29" cy="121" r="4.5" fill="{lang_color}"/>
  <text x="41" y="125" fill="{t['text']}" font-family="Segoe UI, system-ui, sans-serif" font-size="12.5" font-weight="600">{html.escape(lang)}</text>
  <text x="436" y="125" fill="{t['muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12.5" text-anchor="end">★ {stars}   ⑂ {forks}</text>
"""
    return card_shell(460, 146, theme_name, f"projBg_{theme_name}", body)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate dual-theme GitHub profile SVG cards.")
    parser.add_argument("--user", default=os.getenv("GITHUB_REPOSITORY_OWNER", "wowomira"))
    parser.add_argument("--repos", default="net-assistant,wowomira.github.io")
    parser.add_argument("--out", default="assets")
    args = parser.parse_args()

    token = os.getenv("GITHUB_TOKEN") or None
    featured_names = [r.strip() for r in args.repos.split(",") if r.strip()]
    data = fetch_profile_data(args.user, featured_names, token)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    for theme_name in ("dark", "light"):
        (out_dir / f"stats-{theme_name}.svg").write_text(
            render_stats_svg(data, theme_name), encoding="utf-8"
        )
        (out_dir / f"langs-{theme_name}.svg").write_text(
            render_langs_svg(data, theme_name), encoding="utf-8"
        )
        for repo in data["featured"]:
            safe_name = repo["name"].replace("/", "-")
            (out_dir / f"project-{safe_name}-{theme_name}.svg").write_text(
                render_project_svg(repo, theme_name), encoding="utf-8"
            )

    print(f"Generated dark & light SVG cards for @{args.user} in {out_dir}")


if __name__ == "__main__":
    main()
