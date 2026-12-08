#!/usr/bin/env python3
"""
Build "Dr. Pavan on Wheels" into the _site/ folder.

    python build.py            # build
    python build.py --drafts   # also include stories marked `draft: true`
    python build.py --serve    # build, then preview at http://localhost:8000

What you edit (normally through the admin editor, app.pagescms.org):
    data/profile.yaml     site name, tagline, intro, links, menu
    data/journeys.yaml    places you have been: date, map position, photos
    data/rides.yaml       bikes, ride log, "from the saddle" photos
    content/stories/*.md  stories (blog posts)
    content/about.md      About page
    gallery/photos/       photo files (resized + location data removed on build)
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
PHOTOS = ROOT / "gallery" / "photos"
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
# The two journey tabs: Indian road trips and international visits.
SECTIONS = {
    "india": {"key": "india", "path": "road-trips", "nav": "Road Trips", "kicker": "Road trips · India",
              "title": "Every road, every photo",
              "lead": "Trips across India by road — from the Thar desert to the Himalaya. Tap a pin or a card to open the photos.",
              "badge": "Road trip", "unit": "road trips"},
    "abroad": {"key": "abroad", "path": "abroad", "nav": "Abroad", "kicker": "Abroad · international visits",
               "title": "Beyond the border",
               "lead": "International visits — mostly conference trips, with time to explore the cities around them.",
               "badge": "Abroad", "unit": "places abroad"},
}
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


# ------------------------------------------------------------------ helpers

def load_yaml(path: Path, default=None):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return default if data is None else data


def split_front_matter(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            return (yaml.safe_load(parts[1]) or {}), parts[2].lstrip("\n")
    return {}, text


def slugify(value: str) -> str:
    value = str(value).lower().replace("–", "-").replace("—", "-")
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")


def sort_key(text) -> tuple:
    """'January 2025', 'Oct 2024', '2026-12-08', '2025' -> sortable (year, month, day)."""
    if isinstance(text, (date, datetime)):
        return (text.year, text.month, text.day)
    s = str(text or "").lower()
    m = re.search(r"(\d{4})-(\d{1,2})(?:-(\d{1,2}))?", s)
    if m:
        return (int(m[1]), int(m[2]), int(m[3] or 0))
    years = re.findall(r"\b(19|20)(\d{2})\b", s)
    year = int("".join(years[-1])) if years else 0
    month = next((n for k, n in MONTHS.items() if re.search(rf"\b{k}", s)), 0)
    return (year, month, 0)


def nice_date(value) -> str:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        value = date.fromisoformat(value.strip())
    if isinstance(value, (date, datetime)):
        return value.strftime("%-d %B %Y")
    return str(value or "")


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ security

def csp() -> str:
    # GitHub Pages cannot send headers, so the policy is a <meta> tag on every page.
    return "; ".join([
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",          # Leaflet positions map tiles with style attributes
        "font-src 'self'",
        "img-src 'self' data: https://tile.openstreetmap.org",
        "media-src 'self'",
        "connect-src 'self'",
        "frame-src https://www.youtube-nocookie.com",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'none'",
        "upgrade-insecure-requests",
    ])


def base_path(site: dict) -> str:
    return urlparse(site.get("base_url") or "").path.rstrip("/")


ROOT_LINK = re.compile(r'(\s(?:href|src|poster|data-src)=")/(?!/)')


SRCSET = re.compile(r'(\ssrcset=")([^"]*)(")')


def prefix_paths(page_html: str, prefix: str) -> str:
    if not prefix:
        return page_html
    page_html = SRCSET.sub(lambda m: m.group(1) + re.sub(r"(^|,\s*)/(?!/)", rf"\g<1>{prefix}/", m.group(2)) + m.group(3),
                           page_html)
    return ROOT_LINK.sub(lambda m: f"{m.group(1)}{prefix}/", page_html)


# ------------------------------------------------------------------ photos

class Photos:
    """Resizes each source photo once: 1600 px 'full' + 640 px 'thumb', upright, no EXIF/GPS."""

    def __init__(self, out_dir: Path):
        self.out_dir, self.done = out_dir, {}

    @staticmethod
    def source(ref) -> Path | None:
        name = str(ref or "").replace("\\", "/").split("/")[-1]
        path = PHOTOS / name
        return path if name and path.suffix.lower() in PHOTO_TYPES and path.exists() else None

    def get(self, ref, caption="", alt=""):
        src = self.source(ref)
        if src is None:
            if ref:
                print(f"warning: photo not found: {ref}")
            return None
        if src not in self.done:
            from PIL import Image, ImageOps
            self.out_dir.mkdir(parents=True, exist_ok=True)
            stem, res = slugify(src.stem) or f"photo-{len(self.done) + 1}", {}
            with Image.open(src) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                for key, size, quality in (("full", 1600, 84), ("thumb", 640, 80)):
                    copy = im.copy()
                    copy.thumbnail((size, size))
                    path = self.out_dir / f"{stem}-{key}.jpg"
                    copy.save(path, "JPEG", quality=quality, optimize=True, progressive=True)
                    res[key] = "/" + path.relative_to(OUT).as_posix()
                    res[f"{key}_w"], res[f"{key}_h"] = copy.size
            self.done[src] = res
        return dict(self.done[src], caption=caption or "", alt=alt or caption or "")

    def items(self, items, label):
        out = []
        for i, ph in enumerate(items or [], 1):
            ref = ph.get("image") if isinstance(ph, dict) else ph
            cap = (ph.get("caption") if isinstance(ph, dict) else "") or ""
            p = self.get(ref, cap, cap or f"{label} — photo {i}")
            if p:
                out.append(p)
        return out


# ------------------------------------------------------------------ content

def load_journeys(photos: Photos) -> list[dict]:
    raw = (load_yaml(ROOT / "data" / "journeys.yaml", {}) or {}).get("journeys") or []
    out, used = [], set()
    for j in raw:
        if not isinstance(j, dict) or not j.get("title") or j.get("hidden"):
            continue
        slug = slugify(j["title"]) or "journey"
        while slug in used:
            slug += "-2"
        used.add(slug)
        ph = photos.items(j.get("photos"), j["title"])
        cover = photos.get(j.get("cover"), alt=j["title"]) if j.get("cover") else None
        region = "abroad" if str(j.get("region") or "").lower() == "abroad" else "india"
        out.append(dict(j, slug=slug, url=f"/{SECTIONS[region]['path']}/{slug}/", photo_list=ph,
                        cover_photo=cover or (ph[0] if ph else None),
                        region=region,
                        lat=num(j.get("lat")), lng=num(j.get("lng"))))
    out.sort(key=lambda j: sort_key(j.get("date")), reverse=True)
    return out


def load_rides(photos: Photos, journeys: list[dict]) -> dict:
    data = load_yaml(ROOT / "data" / "rides.yaml", {}) or {}
    by_title = {j["title"].lower(): j for j in journeys}
    rides = []
    for r in data.get("rides") or []:
        if not isinstance(r, dict) or not r.get("title") or r.get("hidden"):
            continue
        rides.append(dict(r, km=num(r.get("distance_km")), day_count=num(r.get("days")),
                          journey_link=by_title.get(str(r.get("journey") or "").lower())))
    rides.sort(key=lambda r: sort_key(r.get("date")), reverse=True)
    bikes = [dict(b, photo_obj=photos.get(b.get("photo"), alt=b.get("name", "")))
             for b in data.get("bikes") or [] if isinstance(b, dict) and b.get("name") and not b.get("hidden")]
    return {"intro": data.get("intro") or "", "rides": rides, "bikes": bikes,
            "road_photos": photos.items(data.get("road_photos"), "On the road"),
            "total_km": sum(r["km"] or 0 for r in rides)}


def load_stories(md, photos: Photos, journeys: list[dict], include_drafts: bool) -> list[dict]:
    by_title = {j["title"].lower(): j for j in journeys}
    stories = []
    for path in sorted((ROOT / "content" / "stories").glob("*.md")):
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        if not meta.get("title") or (meta.get("draft") and not include_drafts):
            continue
        md.reset()
        stories.append(dict(meta, slug=slugify(path.stem), url=f"/stories/{slugify(path.stem)}/",
                            html=Markup(md.convert(body)), date_text=nice_date(meta.get("date")),
                            cover_photo=photos.get(meta.get("cover"), alt=meta.get("cover_alt") or meta["title"]),
                            journey_link=by_title.get(str(meta.get("journey") or "").lower())))
    stories.sort(key=lambda s: sort_key(s.get("date")), reverse=True)
    return stories


def map_points(journeys) -> str:
    pts = [{"t": j["title"], "a": j.get("area", ""), "d": j.get("date", ""), "k": j.get("kind", ""),
            "r": j["region"], "u": j["url"], "lat": j["lat"], "lng": j["lng"]}
           for j in journeys if j["lat"] is not None and j["lng"] is not None]
    return json.dumps(pts, ensure_ascii=False).replace("</", "<\\/")


# ------------------------------------------------------------------ build

def build(include_drafts=False) -> Path:
    site = load_yaml(ROOT / "site.yaml", {}) or {}
    site.update(load_yaml(ROOT / "data" / "profile.yaml", {}) or {})
    md = markdown.Markdown(extensions=["tables", "attr_list", "sane_lists", "footnotes"])

    def md_block(text) -> Markup:
        md.reset()
        return Markup(md.convert(str(text or "")))

    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)
    (OUT / ".nojekyll").write_text("")

    # Cache-busting: every CSS/JS link gets ?v=<content hash>, so browsers never mix an
    # old stylesheet with a new page after an update.
    import hashlib
    versions = {}
    for f in list((OUT / "css").glob("*.css")) + list((OUT / "js").glob("*.js")):
        rel = "/" + f.relative_to(OUT).as_posix()
        versions[rel] = hashlib.sha1(f.read_bytes()).hexdigest()[:10]

    photos = Photos(OUT / "photos")
    journeys = load_journeys(photos)
    rides = load_rides(photos, journeys)
    stories = load_stories(md, photos, journeys, include_drafts)
    hero = photos.get(site.get("hero_image"), alt=site.get("hero_alt", ""))
    intro_photo = photos.get(site.get("intro_image"), alt=site.get("intro_alt", ""))
    countries = sorted({j.get("country") for j in journeys if j.get("country")})
    stats = {"places": len(journeys), "countries": len(countries),
             "road_trips": sum(j["region"] == "india" for j in journeys),
             "abroad": sum(j["region"] == "abroad" for j in journeys),
             "abroad_countries": len({j.get("country") for j in journeys if j["region"] == "abroad" and j.get("country")}),
             "states": len({j.get("area") for j in journeys if j["region"] == "india" and j.get("area")}),
             "road_photos_count": sum(len(j["photo_list"]) for j in journeys if j["region"] == "india"),
             "photos": sum(len(j["photo_list"]) for j in journeys), "km": rides["total_km"],
             "rides": len(rides["rides"])}

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]))
    env.filters["md"] = md_block
    env.filters["km"] = lambda v: f"{v:,.0f}" if v else ""
    env.globals.update(site=site, year=date.today().year, csp=csp(), stats=stats, sections=SECTIONS, prefix=base_path(site),
                       journeys=journeys, rides=rides, stories=stories, hero=hero,
                       intro_photo=intro_photo)
    prefix, written = base_path(site), []

    def write(url: str, template: str, **ctx):
        dest = OUT / "404.html" if url == "/404.html" else OUT / url.strip("/") / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        html_out = env.get_template(template).render(url=url, **ctx)
        for rel, ver in versions.items():
            html_out = html_out.replace(f'"{rel}"', f'"{rel}?v={ver}"')
        dest.write_text(prefix_paths(html_out, prefix), encoding="utf-8")
        if url != "/404.html" and not ctx.get("noindex"):
            written.append(url)

    by_sec = {k: [j for j in journeys if j["region"] == k] for k in SECTIONS}
    write("/", "home.html", page={"title": site.get("site_name"), "description": site.get("tagline")},
          map_data=map_points(by_sec["india"]), road_trips=by_sec["india"], abroad=by_sec["abroad"])
    for key, sec in SECTIONS.items():
        lst = by_sec[key]
        write(f"/{sec['path']}/", "journeys.html", map_data=map_points(lst), sec=sec, items=lst,
              page={"title": sec["nav"], "description": sec["lead"]})
        for i, j in enumerate(lst):
            write(j["url"], "journey.html", j=j, sec=sec, newer=lst[i - 1] if i else None,
                  older=lst[i + 1] if i + 1 < len(lst) else None,
                  related=[s for s in stories if s["journey_link"] is j],
                  page={"title": f"{j['title']} — {j.get('area', '')}", "description": j.get("summary", "")})
    # old /journeys/ links keep working
    old = [("/journeys/", "/road-trips/")] + [(f"/journeys/{j['slug']}/", j["url"]) for j in journeys]
    for src_url, dest in old:
        write(src_url, "redirect.html", dest=dest, page={"title": "Moved"}, noindex=True)
    write("/rides/", "rides.html", page={"title": "Rides", "description": "Motorbike ride log of Dr. Pavan Kumar Meena."})
    write("/stories/", "stories.html", page={"title": "Stories", "description": "Stories from the road."})
    for s in stories:
        write(s["url"], "story.html", s=s, page={"title": s["title"], "description": s.get("summary", "")})

    about_meta, about_body = split_front_matter((ROOT / "content" / "about.md").read_text(encoding="utf-8"))
    write("/about/", "about.html", page=about_meta, content=md_block(about_body),
          photo=photos.get(about_meta.get("photo"), alt=about_meta.get("photo_alt", "")))
    write("/admin/", "admin.html", page={"title": "Admin"}, noindex=True)
    write("/404.html", "404.html", page={"title": "Off the map"})

    base = (site.get("base_url") or "").rstrip("/")
    if base:
        (OUT / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{base}{u}</loc></url>" for u in written) + "</urlset>")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: {prefix}/admin/\n"
                                    + (f"Sitemap: {base}/sitemap.xml\n" if base else ""))
    print(f"Built {len(written)} pages, {len(photos.done)} photos into _site/")
    return OUT


def serve(port=8000):
    import functools
    import http.server
    # Serve the parent so the /pavan-on-wheels/ prefix works locally too.
    tmp = ROOT / "_preview"
    if tmp.exists():
        shutil.rmtree(tmp)
    sub = tmp / (base_path(load_yaml(ROOT / "site.yaml", {})).strip("/") or ".")
    shutil.copytree(OUT, sub, dirs_exist_ok=True)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp))
    print(f"Preview: http://localhost:{port}{base_path(load_yaml(ROOT / 'site.yaml', {}))}/")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--drafts", action="store_true")
    ap.add_argument("--serve", action="store_true")
    args = ap.parse_args()
    build(include_drafts=args.drafts)
    if args.serve:
        serve()
