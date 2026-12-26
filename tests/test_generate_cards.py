#!/usr/bin/env python3
"""Unit tests for BanZhanCha GitHub Profile SVG generation, Koi Pond, and legacy snake polish."""

from __future__ import annotations

import datetime as dt
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import generate_cards as gc  # noqa: E402
import koi_pond as kp  # noqa: E402
import polish_snake as ps  # noqa: E402
import svg_theme as st  # noqa: E402


class TestProfileGenerator(unittest.TestCase):
    def test_cjk_wrap_and_truncate_bounds(self) -> None:
        text = "偏爱极简实用与东方机能美学的独立折腾者，把日常繁琐的流程做成顺手的小工具。Python & FastAPI & Automation!"
        lines = st.wrap_cjk_lines(text, max_width=40, max_lines=2)
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertLessEqual(st.display_width(line), 42.0)

        short = st.truncate_display("网维助手 0.10.0 极长描述测试" * 5, max_width=24)
        self.assertTrue(short.endswith("..."))
        self.assertLessEqual(st.display_width(short), 25.0)

    def test_daily_status_rotation(self) -> None:
        pool = ["A", "B", "C"]
        s1 = gc.pick_daily_status(pool, dt.date(2026, 12, 13))
        s2 = gc.pick_daily_status(pool, dt.date(2026, 12, 14))
        self.assertIn(s1, pool)
        self.assertNotEqual(s1, s2)

    def test_koi_pond_offline_calendar_and_svg(self) -> None:
        cfg = gc.load_config(REPO_ROOT / "config" / "profile.toml")
        cal = kp.build_offline_contributions(dt.date(2026, 12, 26))
        self.assertGreater(cal["total"], 0)
        self.assertGreaterEqual(len(cal["weeks"]), 52)
        for mode in ("light", "dark"):
            svg = kp.render_koi_pond_svg(cfg, cal, cfg["themes"][mode], mode, repo_root=REPO_ROOT)
            root = ET.fromstring(svg)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn("animateMotion", svg)
            self.assertIn("data:image/jpeg;base64,", svg)
            self.assertIn("data:image/png;base64,", svg)
            self.assertIn("锦鲤游墨池", svg)

    def test_generate_all_offline_valid_xml_and_size(self) -> None:
        config_path = REPO_ROOT / "config" / "profile.toml"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            written = gc.generate_all(
                config_path,
                out_dir,
                offline=True,
                today_override=dt.date(2026, 12, 26),
            )
            # 20 components (including portal & koi-pond) * 2 themes = 40 SVGs
            self.assertEqual(len(written), 40)

            light_files = sorted(p.name for p in written if p.name.endswith("-light.svg"))
            dark_files = sorted(p.name for p in written if p.name.endswith("-dark.svg"))
            self.assertEqual(len(light_files), len(dark_files))
            self.assertEqual(
                [n.replace("-light.svg", "") for n in light_files],
                [n.replace("-dark.svg", "") for n in dark_files],
            )
            self.assertIn("portal-light.svg", light_files)
            self.assertIn("portal-dark.svg", dark_files)
            self.assertIn("koi-pond-light.svg", light_files)
            self.assertIn("koi-pond-dark.svg", dark_files)

            for svg_path in written:
                size = svg_path.stat().st_size
                self.assertLessEqual(
                    size,
                    300 * 1024,
                    f"{svg_path.name} exceeded 300KB ({size} bytes)",
                )
                content = svg_path.read_text(encoding="utf-8")
                root = ET.fromstring(content)
                self.assertTrue(root.tag.endswith("svg"))

    def test_polish_snake_idempotent_and_valid(self) -> None:
        sample = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-16 -32 880 192">'
            "<style>.c{animation:none 12500ms linear infinite;width:12px;height:12px}"
            ".s.s0{fill:#D13B2B}.s.s1{fill:#D13B2B}.s.s2{fill:#D13B2B}.s.s3{fill:#D13B2B}</style>"
            '<rect class="c" rx="2" ry="2" width="12" height="12"/>'
            '<rect class="s s0" rx="4.5" ry="4.5" width="12" height="12"/>'
            '<rect class="u c1" height="12" width="100" y="144"/>'
            "</svg>"
        )
        polished = ps.polish_svg(sample)
        self.assertIn("16000ms", polished)
        self.assertIn('rx="2.5" ry="2.5"', polished)
        self.assertIn('height="4"', polished)
        root = ET.fromstring(polished)
        self.assertTrue(root.tag.endswith("svg"))


if __name__ == "__main__":
    unittest.main()
