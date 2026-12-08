"""Checks run before every deploy. They test structure and safety, never wording you can edit."""
import re
import unittest
from pathlib import Path

import build

ROOT = Path(__file__).resolve().parents[1]


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = build.build()
        cls.pages = {p: p.read_text(encoding="utf-8") for p in cls.out.rglob("*.html")}

    def test_main_pages_exist(self):
        for rel in ["index.html", "road-trips/index.html", "abroad/index.html", "rides/index.html", "stories/index.html",
                    "about/index.html", "404.html"]:
            self.assertTrue((self.out / rel).exists(), rel)

    def test_every_journey_has_a_page(self):
        data = build.load_yaml(ROOT / "data" / "journeys.yaml", {}) or {}
        shown = [j for j in data.get("journeys") or [] if isinstance(j, dict) and j.get("title") and not j.get("hidden")]
        pages = list((self.out / "road-trips").glob("*/index.html")) + list((self.out / "abroad").glob("*/index.html"))
        self.assertEqual(len(pages), len(shown))

    def test_no_inline_scripts_and_csp_present(self):
        for path, html in self.pages.items():
            self.assertIn('http-equiv="Content-Security-Policy"', html, path)
            for tag in re.findall(r"<script\b[^>]*>", html):
                ok = "src=" in tag or 'type="application/json"' in tag
                self.assertTrue(ok, f"inline script in {path}: {tag}")

    def test_local_links_and_images_resolve(self):
        prefix = build.base_path(build.load_yaml(ROOT / "site.yaml", {}))
        missing = set()
        for path, html in self.pages.items():
            refs = re.findall(r'\s(?:href|src)="([^"]+)"', html)
            for s in re.findall(r'\ssrcset="([^"]+)"', html):
                refs += [part.strip().split(" ")[0] for part in s.split(",")]
            for ref in refs:
                if not ref.startswith(prefix + "/") or ref.startswith("//"):
                    continue
                rel = ref[len(prefix) + 1:].split("#")[0].split("?")[0]
                target = self.out / rel
                if not (target.exists() or (target / "index.html").exists()):
                    missing.add(f"{path.relative_to(self.out)} -> {ref}")
        self.assertFalse(missing, "\n".join(sorted(missing)))

    def test_photos_have_no_metadata(self):
        from PIL import Image
        for p in list((self.out / "photos").glob("*.jpg"))[:40]:
            with Image.open(p) as im:
                self.assertFalse(im.info.get("exif"), p.name)


if __name__ == "__main__":
    unittest.main()
