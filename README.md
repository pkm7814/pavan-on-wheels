# Dr. Pavan on Wheels

Travel & biking journal of Dr. Pavan Kumar Meena — **https://pkm7814.github.io/pavan-on-wheels/**

Professional website: https://pkm7814.github.io/my-professional-website/

## Editing (no code needed)
Sign in at **https://app.pagescms.org** with GitHub → choose `pavan-on-wheels`.
Every save publishes automatically in about a minute.

| To change… | Open in the editor |
|---|---|
| Name, tagline, home photo, intro, links, menu | Site settings & home page |
| Places, photos, map pins | Journeys |
| Bikes, ride log, "from the saddle" photos | Rides & bikes |
| Blog posts | Stories |
| About page | About page |

Photos: JPG/PNG/WebP (not HEIC). They are resized and their location data removed automatically.

## Technical
Python static site (`build.py`, Jinja2 templates in `templates/`) → tests (`tests/`) → `gh-pages` branch → GitHub Pages
via GitHub Actions on every push to `main`. Fonts (Fraunces, Inter) and the map library (Leaflet) are
self-hosted; map tiles © OpenStreetMap contributors. No trackers, no cookies.

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python build.py --serve     # preview at http://localhost:8000/pavan-on-wheels/
```
