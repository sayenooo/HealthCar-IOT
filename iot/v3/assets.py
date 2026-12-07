"""Exact static paths for the new cockpit on the existing HTTP server."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = {
    "/v3/review/": ("review.html", "text/html; charset=utf-8"),
    "/v3/review/review.js": ("review.js", "text/javascript; charset=utf-8"),
    "/v3/": ("index.html", "text/html; charset=utf-8"),
    "/v3/cockpit.css": ("cockpit.css", "text/css; charset=utf-8"),
    "/v3/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/v3/catalog.js": ("catalog.js", "text/javascript; charset=utf-8"),
    "/v3/drive/": ("driver/index.html", "text/html; charset=utf-8"),
    "/v3/drive/driver.css": ("driver/driver.css", "text/css; charset=utf-8"),
    "/v3/drive/driver.js": ("driver/driver.js", "text/javascript; charset=utf-8"),
    "/v3/electric-twin.webp": ("electric-twin.webp", "image/webp"),
}


def read_asset(url):
    name, kind = FILES[url]
    return (ROOT / name).read_bytes(), kind
