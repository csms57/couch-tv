#!/usr/bin/env python3
"""Fetch classic, public-domain paintings from Wikimedia and make them couch-tv scenes, 4K included.

    .venv/bin/python tv-home/tools/fetch-paintings.py
    .venv/bin/python tv-home/tools/fetch-paintings.py --only hay-wain starry-night
    .venv/bin/python tv-home/tools/fetch-paintings.py --list

For each painting it asks Wikipedia for the picture of that painting's article (every one here is
public domain), downloads it at up to 3840 pixels wide into build/paintings/ (git ignores build/),
and runs tv-home/tools/make-scene.py on it with --4k. That writes, in tv-home/web/backgrounds/mine/:

    scene-ID.jpg       1920x1080
    scene-ID@2x.jpg    3840x2160, used by a 4K screen
    scene-ID-glass.jpg the frosted copy the glass clock is filled with

It also writes build/paintings/paintings.json (title, artist, year for each, for a caption) and
prints the entries to paste into config.json under home.my_scenes.

Needs numpy and Pillow in the repo's .venv, and a network connection. Nothing from the web is run:
the script only downloads JPEG files and hands them to make-scene.py.

Each painting is cut to a 16:9 band. `top` says where, as a share of the painting's height
(0 is the very top). Change it below if a crop cuts off something you like.
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(ROOT, "build", "paintings")
MAKE_SCENE = os.path.join(HERE, "make-scene.py")
UA = "couch-tv-paintings/1.0 (personal home screen script; https://github.com/Seagey/couch-tv)"
WIDTH = 3840

# id (lowercase letters and digits only for the scene id, so no dashes in `scene`),
# the Wikipedia article, the caption, and where the 16:9 band starts.
PAINTINGS = [
    {"key": "hay-wain", "scene": "haywain", "article": "The Hay Wain",
     "title": "The Hay Wain", "artist": "John Constable", "year": "1821", "top": 0.35},
    {"key": "oxbow", "scene": "oxbow", "article": "The Oxbow (painting)",
     "title": "The Oxbow", "artist": "Thomas Cole", "year": "1836", "top": 0.30},
    {"key": "impression-sunrise", "scene": "impressionsunrise", "article": "Impression, Sunrise",
     "title": "Impression, Sunrise", "artist": "Claude Monet", "year": "1872", "top": 0.45},
    {"key": "fighting-temeraire", "scene": "temeraire", "article": "The Fighting Temeraire",
     "title": "The Fighting Temeraire", "artist": "J. M. W. Turner", "year": "1839", "top": 0.40},
    {"key": "great-wave", "scene": "greatwave", "article": "The Great Wave off Kanagawa",
     "title": "The Great Wave off Kanagawa", "artist": "Hokusai", "year": "c. 1831", "top": 0.45},
    {"key": "starry-night", "scene": "starrynight", "article": "The Starry Night",
     "title": "The Starry Night", "artist": "Vincent van Gogh", "year": "1889", "top": 0.25},
]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def image_url(article):
    """The article's picture at up to WIDTH pixels wide, from the Wikipedia API."""
    q = urllib.parse.urlencode({
        "action": "query", "format": "json", "redirects": 1, "titles": article,
        "prop": "pageimages", "piprop": "original|thumbnail", "pithumbsize": WIDTH,
    })
    data = json.loads(get("https://en.wikipedia.org/w/api.php?" + q))
    for page in data.get("query", {}).get("pages", {}).values():
        thumb = page.get("thumbnail") or {}
        orig = page.get("original") or {}
        # The thumbnail is WIDTH wide when the original is bigger; otherwise it is the original size.
        if thumb.get("source"):
            return thumb["source"], thumb.get("width", 0)
        if orig.get("source"):
            return orig["source"], orig.get("width", 0)
    return None, 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="+", metavar="KEY", help="only these paintings (see --list)")
    ap.add_argument("--list", action="store_true", help="list the paintings and stop")
    args = ap.parse_args()

    if args.list:
        for p in PAINTINGS:
            print(f"{p['key']:20} {p['title']}, {p['artist']}, {p['year']}")
        return 0

    chosen = [p for p in PAINTINGS if not args.only or p["key"] in args.only]
    if not chosen:
        print("No painting matches. Run with --list to see the keys.", file=sys.stderr)
        return 2

    os.makedirs(OUT_DIR, exist_ok=True)
    made, entries, failed = [], [], []
    for p in chosen:
        path = os.path.join(OUT_DIR, p["key"] + ".jpg")
        try:
            if not os.path.exists(path):
                url, width = image_url(p["article"])
                if not url:
                    raise RuntimeError("Wikipedia gave no picture for that article")
                print(f"Downloading {p['title']} ({width}px wide) ...")
                with open(path, "wb") as f:
                    f.write(get(url))
            else:
                print(f"Using {path}")
            subprocess.run([sys.executable, MAKE_SCENE, path, p["scene"], "--top", str(p["top"]), "--4k"],
                           check=True)
        except Exception as e:  # one failure should not stop the others
            print(f"  skipped {p['title']}: {e}", file=sys.stderr)
            failed.append(p["key"])
            continue
        made.append(p)
        entries.append({
            "id": p["scene"],
            "name": f"{p['title']}, {p['artist']}",
            "clock": {"x": "centre", "y": 0.14, "size": 0.37, "font": "antonio"},
            "date": "above",
            "text": "light",
        })

    with open(os.path.join(OUT_DIR, "paintings.json"), "w") as f:
        json.dump([{k: p[k] for k in ("scene", "title", "artist", "year")} for p in made], f, indent=2)

    print()
    print(f"Made {len(made)} scene(s). Add these to home.my_scenes in config.json:")
    print(json.dumps(entries, indent=2))
    if failed:
        print(f"\nNot made: {', '.join(failed)}. Run again later, or drop your own copy of the image "
              f"at build/paintings/<key>.jpg and run again.", file=sys.stderr)
    return 0 if made else 1


if __name__ == "__main__":
    sys.exit(main())
