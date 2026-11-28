#!/usr/bin/env python3
"""Polish Platane/snk generated SVGs for smoother animation and refined Bento aesthetics."""

from __future__ import annotations

import re
import sys
from pathlib import Path


def polish_svg(svg_text: str) -> str:
    """Refine timing, rounded corners, smooth cell fade, and slim progress bar."""
    # 1. Slow down slightly from 12500ms to 16000ms for a smoother visual glide
    svg_text = svg_text.replace("12500ms", "16000ms")

    # 2. Smooth color transition when cells are eaten + softer cell corners
    svg_text = svg_text.replace(
        "animation:none 16000ms linear infinite;width:12px;height:12px",
        "animation:none 16000ms linear infinite;width:12px;height:12px;transition:fill 0.35s ease",
    )
    svg_text = svg_text.replace('rx="2" ry="2"', 'rx="3.5" ry="3.5"')

    # 3. Make snake segments circular/pill-shaped with trailing opacity gradient
    svg_text = svg_text.replace(
        ".s.s0{", ".s.s0{opacity:1;"
    ).replace(
        ".s.s1{", ".s.s1{opacity:0.84;"
    ).replace(
        ".s.s2{", ".s.s2{opacity:0.64;"
    ).replace(
        ".s.s3{", ".s.s3{opacity:0.42;"
    )
    svg_text = re.sub(r'rx="4\.5" ry="4\.5"', 'rx="7.2" ry="7.2"', svg_text)
    svg_text = re.sub(r'rx="4\.1" ry="4\.1"', 'rx="6.2" ry="6.2"', svg_text)
    svg_text = re.sub(r'rx="3\.6" ry="3\.6"', 'rx="5.4" ry="5.4"', svg_text)
    svg_text = re.sub(r'rx="3\.3" ry="3\.3"', 'rx="5.0" ry="5.0"', svg_text)

    # 4. Slim down the bottom progress bar from 12px to a sleek 4px pill
    svg_text = re.sub(
        r'(<rect class="u [^"]+" )height="12"( [^>]*y="144")',
        r'\1height="4" rx="2" ry="2"\2',
        svg_text,
    )
    svg_text = svg_text.replace('y="144"', 'y="148"')
    svg_text = svg_text.replace('viewBox="-16 -32 880 192"', 'viewBox="-16 -24 880 184"')

    return svg_text


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: polish_snake.py <svg_path> [<svg_path> ...]")
    for raw_path in sys.argv[1:]:
        p = Path(raw_path)
        if p.exists():
            p.write_text(polish_svg(p.read_text(encoding="utf-8")), encoding="utf-8")
            print(f"Polished {p}")


if __name__ == "__main__":
    main()
