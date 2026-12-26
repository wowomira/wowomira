#!/usr/bin/env python3
"""Creative Chinese-style animated SVG contribution scroll: 锦鲤游墨池 2.0 (Song-Dynasty Gongbi Koi Pond).

Combines live GitHub 52-week contribution data with painted Song-Dynasty Gongbi lotus-pond
canvases and hand-painted top-down koi sprites animated smoothly along natural swim paths.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from svg_theme import FONT_MONO, FONT_SANS, FONT_SERIF, card_shell, display_width, encode_image_data_uri, esc

GRAPHQL_URL = "https://api.github.com/graphql"
LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}
ZH_MONTHS = ["正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "腊月"]


def _build_calendar_metrics(days: list[dict[str, Any]], total_override: int | None = None) -> dict[str, Any]:
    """Group sorted daily entries into Sunday-aligned weeks and compute summary stats."""
    if not days:
        return build_offline_contributions(dt.date.today())

    days_sorted = sorted(days, key=lambda d: d["date"])
    if len(days_sorted) > 371:
        days_sorted = days_sorted[-371:]

    weeks: list[list[dict[str, Any] | None]] = []
    cur_week: list[dict[str, Any] | None] = [None] * 7
    has_any = False

    for item in days_sorted:
        d_obj = dt.date.fromisoformat(item["date"])
        dow = (d_obj.weekday() + 1) % 7
        if dow == 0 and has_any:
            weeks.append(cur_week)
            cur_week = [None] * 7
        cur_week[dow] = item
        has_any = True
    if has_any:
        weeks.append(cur_week)

    if len(weeks) > 53:
        weeks = weeks[-53:]

    active_days = sum(1 for d in days_sorted if int(d.get("level", 0)) > 0 or int(d.get("count", 0)) > 0)
    longest_streak = 0
    cur_streak = 0
    for d in days_sorted:
        if int(d.get("level", 0)) > 0 or int(d.get("count", 0)) > 0:
            cur_streak += 1
            longest_streak = max(longest_streak, cur_streak)
        else:
            cur_streak = 0

    count_sum = sum(int(d.get("count", 0)) for d in days_sorted)
    total = total_override if total_override is not None else max(count_sum, active_days)

    return {
        "total": total,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "weeks": weeks,
    }


def build_offline_contributions(today: dt.date) -> dict[str, Any]:
    """Build deterministic poetic wave pattern for offline preview and tests."""
    end_date = today
    start_date = end_date - dt.timedelta(days=364)
    days: list[dict[str, Any]] = []
    for i in range(365):
        d = start_date + dt.timedelta(days=i)
        w = i // 7
        dow = i % 7
        wave = math.sin(w * 0.28 + dow * 0.45) + 0.6 * math.cos(w * 0.13 - dow * 0.3)
        if wave > 0.95:
            lvl, cnt = 4, 6
        elif wave > 0.55:
            lvl, cnt = 3, 4
        elif wave > 0.18:
            lvl, cnt = 2, 2
        elif wave > -0.15 and (i % 3 == 0):
            lvl, cnt = 1, 1
        else:
            lvl, cnt = 0, 0
        days.append({"date": d.isoformat(), "level": lvl, "count": cnt})
    return _build_calendar_metrics(days)


def fetch_contributions_graphql(username: str, token: str) -> dict[str, Any]:
    """Fetch exact GitHub contribution calendar via official GraphQL API."""
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "yuansu-banzhancha-profile-builder",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    cal = raw["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days: list[dict[str, Any]] = []
    for wk in cal.get("weeks", []):
        for day in wk.get("contributionDays", []):
            lvl = LEVEL_MAP.get(day.get("contributionLevel", "NONE"), 0)
            days.append(
                {
                    "date": day["date"],
                    "level": lvl,
                    "count": int(day.get("contributionCount", 0)),
                }
            )
    return _build_calendar_metrics(days, total_override=int(cal.get("totalContributions", 0)))


def fetch_contributions_html(username: str) -> dict[str, Any]:
    """Fallback parser for public GitHub contributions fragment (works without token)."""
    url = f"https://github.com/users/{username}/contributions"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "yuansu-banzhancha-profile-builder"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read().decode("utf-8", errors="ignore")

    matches = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', body)
    if not matches:
        rev = re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', body)
        matches = [(d, l) for l, d in rev]

    if not matches:
        raise ValueError("No contribution cells found in public HTML")

    total_m = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", body)
    total_val = int(total_m.group(1).replace(",", "")) if total_m else None

    days = [{"date": d, "level": int(l), "count": int(l)} for d, l in matches]
    return _build_calendar_metrics(days, total_override=total_val)


def fetch_contribution_calendar(
    username: str,
    token: str | None,
    today: dt.date,
    *,
    offline: bool = False,
) -> dict[str, Any]:
    """Retrieve contribution calendar with graceful GraphQL -> HTML -> offline fallback."""
    if offline:
        return build_offline_contributions(today)

    if token:
        try:
            return fetch_contributions_graphql(username, token)
        except Exception:
            pass

    try:
        return fetch_contributions_html(username)
    except Exception:
        return build_offline_contributions(today)


def _encode_optional_asset(repo_root: Path | None, rel_path: str | None) -> str | None:
    if not repo_root or not rel_path:
        return None
    full = repo_root / rel_path
    if not full.exists():
        return None
    return encode_image_data_uri(full)


def render_koi_pond_svg(
    cfg: dict[str, Any],
    calendar: dict[str, Any],
    theme: dict[str, Any],
    theme_name: str,
    repo_root: Path | None = None,
) -> str:
    """Render the full-width 880x250 painted Song-Dynasty Ink Koi Contribution Pond SVG."""
    width, height = 880, 250
    uid = f"koi_{theme_name}"
    kp = cfg.get("koi_pond", {})
    owner_mark = str(cfg.get("meta", {}).get("handle", "yuan su"))
    title = kp.get("title", "锦鲤游墨池")
    subtitle = kp.get("subtitle", "近一年笔耕热度 · 双鲤巡游")
    poetic_note = kp.get("poetic_note", "鱼戏青冥 · 笔耕不辍")
    seal_chars = kp.get("seal_chars", "鱼乐")

    weeks: list[list[dict[str, Any] | None]] = calendar.get("weeks", [])
    n_weeks = max(len(weeks), 1)
    total = int(calendar.get("total", 0))
    active_days = int(calendar.get("active_days", 0))
    longest_streak = int(calendar.get("longest_streak", 0))

    # Expanded panoramic pond basin (836x156) matching our painted 1045x195 Song/Night canvases
    pond_x, pond_y, pond_w, pond_h = 22, 54, 836, 156
    cell_step = 14.5
    cell_size = 11.2
    grid_w = n_weeks * cell_step
    grid_x = pond_x + (pond_w - grid_w) / 2.0 + 3.0
    grid_y = pond_y + 34.0

    levels = theme.get("pond_levels", ["#DCE6E1", "#A8CFC3", "#64A896", "#237362", "#124B3F"])
    elev = theme.get("surface_elevated", theme["surface"])
    highlight = theme.get("highlight", "rgba(255,255,255,0.22)")

    pond_bg_uri = _encode_optional_asset(repo_root, theme.get("pond_bg_image"))
    koi_main_uri = _encode_optional_asset(repo_root, theme.get("koi_main_image"))
    koi_sub_uri = _encode_optional_asset(repo_root, theme.get("koi_sub_image"))

    # Build month labels (skip cramped partial first month < 3 weeks wide)
    month_labels: list[str] = []
    last_month = -1
    last_label_x = -999.0
    for wi, wk in enumerate(weeks):
        first_valid = next((d for d in wk if d is not None), None)
        if not first_valid:
            continue
        m = int(first_valid["date"][5:7])
        cx = grid_x + wi * cell_step
        if m != last_month:
            if wi == 0 and n_weeks > 3:
                nxt_valid = next((d for d in weeks[2] if d is not None), None)
                if nxt_valid and int(nxt_valid["date"][5:7]) != m:
                    last_month = m
                    continue
            if (cx - last_label_x) >= 44.0:
                month_labels.append(
                    f'<text x="{cx:.1f}" y="{pond_y + 21.5:.1f}" fill="{theme["text"] if theme_name == "light" else theme["muted"]}" fill-opacity="0.82" font-family="{FONT_SERIF}" font-size="10.4" font-weight="700">{ZH_MONTHS[(m - 1) % 12]}</text>'
                )
                last_label_x = cx
            last_month = m

    # Build jade-drop contribution cells + collect hotspots for ripples
    cells_svg: list[str] = []
    hotspots: list[tuple[int, float, float]] = []
    for wi, wk in enumerate(weeks):
        for di, day in enumerate(wk):
            if day is None:
                continue
            lvl = max(0, min(4, int(day.get("level", 0))))
            cx = grid_x + wi * cell_step
            cy = grid_y + di * 15.6
            fill = levels[lvl]
            if lvl == 0:
                zero_op = "0.32" if theme_name == "light" else "0.38"
                stroke_col = "rgba(22,93,79,0.14)" if theme_name == "light" else "rgba(138,178,218,0.12)"
                cells_svg.append(
                    f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_size}" height="{cell_size}" rx="3.0" fill="{fill}" fill-opacity="{zero_op}" stroke="{stroke_col}" stroke-width="0.6"/>'
                )
            else:
                halo = ""
                if lvl >= 3:
                    halo_col = theme["seal"] if (lvl == 4 and theme_name == "dark") else theme["accent"]
                    halo = f'<rect x="{cx - 1.2:.1f}" y="{cy - 1.2:.1f}" width="{cell_size + 2.4:.1f}" height="{cell_size + 2.4:.1f}" rx="4.0" fill="{halo_col}" fill-opacity="0.24"/>'
                cells_svg.append(
                    f'{halo}<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell_size}" height="{cell_size}" rx="3.2" fill="{fill}" stroke="{highlight}" stroke-opacity="0.45" stroke-width="0.7"/>'
                )
                hotspots.append((lvl * 10 + int(day.get("count", 0)), cx + cell_size / 2.0, cy + cell_size / 2.0))

    # Pick 4 well-spaced ripple anchors
    hotspots.sort(key=lambda t: t[0], reverse=True)
    ripple_pts: list[tuple[float, float]] = []
    for _, hx, hy in hotspots:
        if all(math.hypot(hx - px, hy - py) > 135 for px, py in ripple_pts):
            ripple_pts.append((hx, hy))
        if len(ripple_pts) >= 4:
            break
    defaults = [
        (pond_x + 210.0, pond_y + 80.0),
        (pond_x + 425.0, pond_y + 114.0),
        (pond_x + 625.0, pond_y + 72.0),
        (pond_x + 740.0, pond_y + 106.0),
    ]
    for pt in defaults:
        if len(ripple_pts) >= 4:
            break
        if all(math.hypot(pt[0] - px, pt[1] - py) > 100 for px, py in ripple_pts):
            ripple_pts.append(pt)

    ripples_svg: list[str] = []
    for idx, (rx, ry) in enumerate(ripple_pts):
        delay = idx * 1.45
        ripples_svg.append(
            f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="6" fill="none" stroke="{theme["ripple"]}" stroke-width="1.25" class="ripple-ring" style="animation-delay:{delay:.1f}s"/>'
            f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="3" fill="none" stroke="{theme["accent"]}" stroke-width="0.9" class="ripple-ring-2" style="animation-delay:{delay + 0.75:.1f}s"/>'
        )

    # Lively organic figure-8 and darting swim paths kept strictly inside open water
    path_main = (
        f"M {pond_x + 112},{pond_y + 84} "
        f"C {pond_x + 210},{pond_y + 30} {pond_x + 340},{pond_y + 138} {pond_x + 462},{pond_y + 78} "
        f"C {pond_x + 585},{pond_y + 22} {pond_x + 698},{pond_y + 132} {pond_x + 744},{pond_y + 76} "
        f"C {pond_x + 776},{pond_y + 38} {pond_x + 686},{pond_y + 134} {pond_x + 562},{pond_y + 118} "
        f"C {pond_x + 430},{pond_y + 100} {pond_x + 315},{pond_y + 40} {pond_x + 202},{pond_y + 114} "
        f"C {pond_x + 136},{pond_y + 142} {pond_x + 76},{pond_y + 106} {pond_x + 112},{pond_y + 84} Z"
    )
    path_sub = (
        f"M {pond_x + 708},{pond_y + 106} "
        f"C {pond_x + 600},{pond_y + 144} {pond_x + 488},{pond_y + 36} {pond_x + 370},{pond_y + 92} "
        f"C {pond_x + 256},{pond_y + 144} {pond_x + 162},{pond_y + 44} {pond_x + 124},{pond_y + 82} "
        f"C {pond_x + 94},{pond_y + 112} {pond_x + 214},{pond_y + 138} {pond_x + 348},{pond_y + 112} "
        f"C {pond_x + 480},{pond_y + 82} {pond_x + 586},{pond_y + 42} {pond_x + 708},{pond_y + 106} Z"
    )
    path_dart = (
        f"M {pond_x + 245},{pond_y + 62} "
        f"C {pond_x + 355},{pond_y + 28} {pond_x + 472},{pond_y + 134} {pond_x + 592},{pond_y + 68} "
        f"C {pond_x + 675},{pond_y + 26} {pond_x + 690},{pond_y + 124} {pond_x + 575},{pond_y + 128} "
        f"C {pond_x + 455},{pond_y + 132} {pond_x + 352},{pond_y + 44} {pond_x + 238},{pond_y + 104} "
        f"C {pond_x + 178},{pond_y + 132} {pond_x + 185},{pond_y + 82} {pond_x + 245},{pond_y + 62} Z"
    )

    def _build_articulated_koi(
        sprite_ref: str,
        w: float,
        h: float,
        sway_dur: float,
        phase_offset: float,
        bubble_color: str,
    ) -> str:
        """Build a 4-segment forward-kinematics feathered koi rig from one shared sprite."""
        sx = w / 168.0
        sy = h / 69.0
        x0 = -w / 2.0
        y0 = -h / 2.0
        # Anatomical hinge points along x (head faces +x at u=1.0, veil tail at u=0.0)
        hx1 = x0 + w * 0.60  # head -> mid-body hinge
        hx2 = x0 + w * 0.40  # mid-body -> peduncle hinge
        hx3 = x0 + w * 0.24  # peduncle -> flowing veil tail hinge
        hx0 = x0 + w * 0.72  # head pectoral pivot
        d1 = -(phase_offset + sway_dur * 0.14)
        d2 = -(phase_offset + sway_dur * 0.28)
        d3 = -(phase_offset + sway_dur * 0.43)
        d0 = -phase_offset
        img_xf = f"translate({x0:.2f},{y0:.2f}) scale({sx:.4f},{sy:.4f})"
        return f"""
      <g>
        <!-- Soft dynamic underwater shadow -->
        <ellipse cx="-2" cy="{h * 0.17:.1f}" rx="{w * 0.30:.1f}" ry="{h * 0.22:.1f}" fill="rgba(0,0,0,0.20)">
          <animateTransform attributeName="transform" type="rotate" values="-4 0 0; 4 0 0; -4 0 0" dur="{sway_dur:.2f}s" begin="{d0:.2f}s" repeatCount="indefinite"/>
        </ellipse>
        <!-- Trailing water bubbles -->
        <circle cx="{x0 - 4:.1f}" cy="0" r="1.6" fill="none" stroke="{bubble_color}" stroke-width="0.8" opacity="0.55">
          <animate attributeName="cx" values="{x0 + 2:.1f}; {x0 - 18:.1f}" dur="{sway_dur * 1.4:.2f}s" repeatCount="indefinite"/>
          <animate attributeName="opacity" values="0.65; 0" dur="{sway_dur * 1.4:.2f}s" repeatCount="indefinite"/>
        </circle>
        <circle cx="{x0 - 8:.1f}" cy="-3" r="1.1" fill="none" stroke="{bubble_color}" stroke-width="0.7" opacity="0.45">
          <animate attributeName="cx" values="{x0 + 4:.1f}; {x0 - 24:.1f}" dur="{sway_dur * 1.8:.2f}s" begin="-0.45s" repeatCount="indefinite"/>
          <animate attributeName="opacity" values="0.55; 0" dur="{sway_dur * 1.8:.2f}s" begin="-0.45s" repeatCount="indefinite"/>
        </circle>
        <!-- Forward-kinematics 4-segment articulated spine -->
        <g>
          <animateTransform attributeName="transform" type="rotate" values="-4.2 {hx0:.1f} 0; 4.2 {hx0:.1f} 0; -4.2 {hx0:.1f} 0" dur="{sway_dur:.2f}s" begin="{d0:.2f}s" calcMode="spline" keyTimes="0; 0.5; 1" keySplines="0.42 0 0.58 1; 0.42 0 0.58 1" repeatCount="indefinite"/>
          <!-- Segment 1: Head & pectoral fins -->
          <g transform="{img_xf}"><g mask="url(#koiM1_{uid})"><use href="#{sprite_ref}"/></g></g>
          <!-- Segment 2: Mid-body -->
          <g>
            <animateTransform attributeName="transform" type="rotate" values="-9.5 {hx1:.1f} 0; 9.5 {hx1:.1f} 0; -9.5 {hx1:.1f} 0" dur="{sway_dur:.2f}s" begin="{d1:.2f}s" calcMode="spline" keyTimes="0; 0.5; 1" keySplines="0.42 0 0.58 1; 0.42 0 0.58 1" repeatCount="indefinite"/>
            <g transform="{img_xf}"><g mask="url(#koiM2_{uid})"><use href="#{sprite_ref}"/></g></g>
            <!-- Segment 3: Tail peduncle -->
            <g>
              <animateTransform attributeName="transform" type="rotate" values="-15.5 {hx2:.1f} 0; 15.5 {hx2:.1f} 0; -15.5 {hx2:.1f} 0" dur="{sway_dur:.2f}s" begin="{d2:.2f}s" calcMode="spline" keyTimes="0; 0.5; 1" keySplines="0.42 0 0.58 1; 0.42 0 0.58 1" repeatCount="indefinite"/>
              <g transform="{img_xf}"><g mask="url(#koiM3_{uid})"><use href="#{sprite_ref}"/></g></g>
              <!-- Segment 4: Flowing veil tail -->
              <g>
                <animateTransform attributeName="transform" type="rotate" values="-24.0 {hx3:.1f} 0; 24.0 {hx3:.1f} 0; -24.0 {hx3:.1f} 0" dur="{sway_dur:.2f}s" begin="{d3:.2f}s" calcMode="spline" keyTimes="0; 0.5; 1" keySplines="0.42 0 0.58 1; 0.42 0 0.58 1" repeatCount="indefinite"/>
                <g transform="{img_xf}"><g mask="url(#koiM4_{uid})"><use href="#{sprite_ref}"/></g></g>
              </g>
            </g>
          </g>
        </g>
      </g>"""

    sprite_defs: list[str] = []
    if koi_main_uri:
        sprite_defs.append(f'<image id="koiSprMain_{uid}" href="{koi_main_uri}" width="168" height="69" preserveAspectRatio="none"/>')
        koi_main_node = _build_articulated_koi(f"koiSprMain_{uid}", 86.0, 35.3, 0.92, 0.0, theme["ripple"])
        koi_dart_node = _build_articulated_koi(f"koiSprMain_{uid}", 50.0, 20.5, 0.62, 0.25, theme["accent"])
    else:
        koi_main_node = f'<ellipse cx="0" cy="0" rx="18" ry="6" fill="{theme["seal"]}"/>'
        koi_dart_node = f'<ellipse cx="0" cy="0" rx="11" ry="3.8" fill="{theme["seal"]}"/>'

    if koi_sub_uri:
        sprite_defs.append(f'<image id="koiSprSub_{uid}" href="{koi_sub_uri}" width="168" height="69" preserveAspectRatio="none"/>')
        koi_sub_node = _build_articulated_koi(f"koiSprSub_{uid}", 68.0, 27.9, 0.80, 0.35, theme["accent"])
    else:
        koi_sub_node = f'<ellipse cx="0" cy="0" rx="13" ry="4.5" fill="{theme["accent"]}"/>'

    # Top-right stat pills
    pills_data = [
        ("年度提交", f"{total}", theme["seal"]),
        ("活跃日", f"{active_days}d", theme["accent"]),
        ("最长连胜", f"{longest_streak}d", theme["accent"]),
    ]
    pills_svg: list[str] = []
    px_cursor = 858.0
    for plabel, pval, pfg in reversed(pills_data):
        pw = max(92.0, display_width(plabel) * 5.8 + display_width(pval) * 6.5 + 26.0)
        px_cursor -= pw
        pills_svg.append(
            f'<rect x="{px_cursor:.1f}" y="17" width="{pw:.1f}" height="24" rx="3.5" fill="{elev}" stroke="{theme["border_strong"]}" stroke-width="1"/>'
            f'<rect x="{px_cursor + 1:.1f}" y="18" width="3" height="22" rx="1.2" fill="{pfg}"/>'
            f'<text x="{px_cursor + 11:.1f}" y="32.5" fill="{theme["muted"]}" font-family="{FONT_SANS}" font-size="10.2">{esc(plabel)}</text>'
            f'<text x="{px_cursor + pw - 9:.1f}" y="32.8" text-anchor="end" fill="{pfg}" font-family="{FONT_MONO}" font-size="11.2" font-weight="700">{esc(pval)}</text>'
        )
        px_cursor -= 8.0

    legend_sq = "".join(
        f'<rect x="{96 + i * 16}" y="222" width="11" height="11" rx="2.5" fill="{levels[i]}" stroke="{theme["border"]}" stroke-width="0.6"/>'
        for i in range(5)
    )

    pond_bg_el = (
        f'<image href="{pond_bg_uri}" x="{pond_x}" y="{pond_y}" width="{pond_w}" height="{pond_h}" preserveAspectRatio="xMidYMid slice"/>'
        if pond_bg_uri
        else f'<rect x="{pond_x}" y="{pond_y}" width="{pond_w}" height="{pond_h}" fill="url(#pondBg_{uid})"/>'
    )

    extra_defs = f"""
    <linearGradient id="pondBg_{uid}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{theme.get('pond_bg_start', '#E6F0EC')}"/>
      <stop offset="100%" stop-color="{theme.get('pond_bg_end', '#D8E7E1')}"/>
    </linearGradient>
    <clipPath id="pondClip_{uid}">
      <rect x="{pond_x}" y="{pond_y}" width="{pond_w}" height="{pond_h}" rx="4.5"/>
    </clipPath>
    <path id="track1_{uid}" d="{path_main}"/>
    <path id="track2_{uid}" d="{path_sub}"/>
    <path id="track3_{uid}" d="{path_dart}"/>
    {"".join(sprite_defs)}
    <!-- Feathered 4-segment anatomical masks in 168x69 sprite space (seamless overlapping joints) -->
    <linearGradient id="gM1_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="56%" stop-color="#000"/><stop offset="64%" stop-color="#fff"/><stop offset="100%" stop-color="#fff"/>
    </linearGradient>
    <linearGradient id="gM2_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="36%" stop-color="#000"/><stop offset="44%" stop-color="#fff"/><stop offset="56%" stop-color="#fff"/><stop offset="64%" stop-color="#000"/>
    </linearGradient>
    <linearGradient id="gM3_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="20%" stop-color="#000"/><stop offset="28%" stop-color="#fff"/><stop offset="36%" stop-color="#fff"/><stop offset="44%" stop-color="#000"/>
    </linearGradient>
    <linearGradient id="gM4_{uid}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fff"/><stop offset="20%" stop-color="#fff"/><stop offset="28%" stop-color="#000"/>
    </linearGradient>
    <mask id="koiM1_{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="168" height="69"><rect x="0" y="0" width="168" height="69" fill="url(#gM1_{uid})"/></mask>
    <mask id="koiM2_{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="168" height="69"><rect x="0" y="0" width="168" height="69" fill="url(#gM2_{uid})"/></mask>
    <mask id="koiM3_{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="168" height="69"><rect x="0" y="0" width="168" height="69" fill="url(#gM3_{uid})"/></mask>
    <mask id="koiM4_{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="168" height="69"><rect x="0" y="0" width="168" height="69" fill="url(#gM4_{uid})"/></mask>
    <pattern id="wmPond_{uid}" width="216" height="84" patternUnits="userSpaceOnUse" patternTransform="rotate(-20)">
      <text x="12" y="32" fill="{theme['text']}" fill-opacity="{0.052 if theme_name == 'light' else 0.065}" font-family="{FONT_MONO}" font-size="9.2" font-weight="600" letter-spacing="1.2">© {esc(owner_mark)} · 等我半盏茶</text>
    </pattern>
    <style>
      @keyframes inkRipple {{
        0% {{ r: 4px; opacity: 0.78; stroke-width: 1.4; }}
        75% {{ r: 24px; opacity: 0.16; stroke-width: 0.7; }}
        100% {{ r: 28px; opacity: 0; stroke-width: 0.4; }}
      }}
      .ripple-ring {{ animation: inkRipple 4.6s ease-out infinite; }}
      .ripple-ring-2 {{ animation: inkRipple 4.6s ease-out infinite; }}
    </style>"""

    body = f"""
  <!-- Header -->
  <rect x="22" y="20" width="22" height="3.2" rx="1.5" fill="{theme['seal']}"/>
  <text x="52" y="34" fill="{theme['text']}" font-family="{FONT_SERIF}" font-size="16.5" font-weight="700" letter-spacing="1.0">{esc(title)}</text>
  <text x="148" y="33.5" fill="{theme['muted']}" font-family="{FONT_SANS}" font-size="11.8">·  {esc(subtitle)}</text>
  {"".join(pills_svg)}

  <!-- Painted Song-Dynasty / Night Moon Ink Pond Basin -->
  <g clip-path="url(#pondClip_{uid})">
    {pond_bg_el}

    <!-- Subtle top veil for crisp month typography -->
    <rect x="{pond_x}" y="{pond_y}" width="{pond_w}" height="28" fill="{theme['surface']}" fill-opacity="{0.30 if theme_name == 'light' else 0.34}"/>
    {"".join(month_labels)}

    <!-- Live 52x7 Contribution Calendar Matrix -->
    {"".join(cells_svg)}

    <!-- Animated Ink Water Ripples -->
    {"".join(ripples_svg)}

    <!-- Main Articulated Vermilion Koi (Dart & Glide Pacing) -->
    <g>
      <animateMotion dur="15.5s" repeatCount="indefinite" rotate="auto" calcMode="spline" keyPoints="0; 0.28; 0.52; 0.80; 1" keyTimes="0; 0.22; 0.52; 0.74; 1" keySplines="0.22 0.78 0.36 1; 0.45 0.05 0.55 0.95; 0.20 0.82 0.38 1; 0.42 0 0.58 1">
        <mpath href="#track1_{uid}"/>
      </animateMotion>
      {koi_main_node}
    </g>

    <!-- Companion Articulated Gilded Koi -->
    <g opacity="0.96">
      <animateMotion dur="18.5s" begin="-6.2s" repeatCount="indefinite" rotate="auto" calcMode="spline" keyPoints="0; 0.25; 0.56; 0.78; 1" keyTimes="0; 0.26; 0.50; 0.78; 1" keySplines="0.42 0 0.58 1; 0.20 0.80 0.35 1; 0.45 0.05 0.55 0.95; 0.22 0.78 0.38 1">
        <mpath href="#track2_{uid}"/>
      </animateMotion>
      {koi_sub_node}
    </g>

    <!-- Lively Young Vermilion Koi Darting Through the Pond -->
    <g opacity="0.92">
      <animateMotion dur="11.5s" begin="-3.4s" repeatCount="indefinite" rotate="auto" calcMode="spline" keyPoints="0; 0.34; 0.62; 0.88; 1" keyTimes="0; 0.24; 0.54; 0.78; 1" keySplines="0.18 0.84 0.32 1; 0.42 0.08 0.58 0.92; 0.18 0.85 0.34 1; 0.40 0 0.60 1">
        <mpath href="#track3_{uid}"/>
      </animateMotion>
      {koi_dart_node}
    </g>
    <!-- Subtle diagonal anti-theft veil watermark inside pond -->
    <rect x="{pond_x}" y="{pond_y}" width="{pond_w}" height="{pond_h}" fill="url(#wmPond_{uid})"/>
    <!-- Subtle integrated ownership watermark inside pond -->
    <text x="{pond_x + pond_w - 10}" y="{pond_y + pond_h - 7}" text-anchor="end" fill="{theme['muted']}" fill-opacity="0.38" font-family="{FONT_MONO}" font-size="8.2" letter-spacing="0.7">© {esc(owner_mark)} · 等我半盏茶</text>
  </g>
  <!-- Crisp pond frame border & inner specular -->
  <rect x="{pond_x}" y="{pond_y}" width="{pond_w}" height="{pond_h}" rx="4.5" fill="none" stroke="{theme.get('pond_border', theme['border_strong'])}" stroke-width="1.25"/>
  <line x1="{pond_x + 4}" y1="{pond_y + 1.2}" x2="{pond_x + pond_w - 4}" y2="{pond_y + 1.2}" stroke="{highlight}" stroke-width="0.9"/>

  <!-- Footer Legend & Oriental Seal Stamp -->
  <text x="24" y="231.5" fill="{theme['muted']}" font-family="{FONT_SERIF}" font-size="11" font-weight="700">墨韵热度</text>
  <text x="80" y="231.2" fill="{theme['subtle']}" font-family="{FONT_SANS}" font-size="10">淡</text>
  {legend_sq}
  <text x="182" y="231.2" fill="{theme['subtle']}" font-family="{FONT_SANS}" font-size="10">浓</text>

  <text x="810" y="231.5" text-anchor="end" fill="{theme['muted']}" font-family="{FONT_SERIF}" font-size="11.2" letter-spacing="0.8">{esc(poetic_note)}</text>
  <rect x="820" y="217.5" width="36" height="19" rx="2.5" fill="{theme['seal']}"/>
  <rect x="822" y="219.5" width="32" height="15" rx="1.5" fill="none" stroke="{theme['seal_fg']}" stroke-opacity="0.65" stroke-width="0.8"/>
  <text x="838" y="230.8" text-anchor="middle" fill="{theme['seal_fg']}" font-family="{FONT_SERIF}" font-size="10.5" font-weight="700" letter-spacing="2">{esc(seal_chars)}</text>
"""
    return card_shell(
        width,
        height,
        theme,
        uid,
        body,
        aria_label="Koi Contribution Pond",
        extra_defs=extra_defs,
        show_grid=False,
    )
