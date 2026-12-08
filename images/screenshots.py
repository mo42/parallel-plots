#!/usr/bin/env python3
"""Regenerate the screenshots in images/ (used by README.md).

    pip install playwright && playwright install chromium
    python3 images/screenshots.py

Each shot is the legend and the bands of one example, in a saved state.
"""

import pathlib
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "test"))
from check import serve  # noqa: E402

IMAGES = pathlib.Path(__file__).resolve().parent

SHOTS = {
    "household": ("index.html", {"filters": []}),
    "nobel": ("nobel.html", {
        "active": ["category", "laureate", "awarded", "age"], "colorBy": "category",
        "filters": [{"key": "laureate", "values": ["woman"]}],
    }),
    "movielens": ("movielens.html", {
        "active": ["genres", "rating", "year", "stars"], "colorBy": "genres",
        "filters": [{"key": "genres", "values": ["Horror"]}],
    }),
    "maps": ("nobel.html", {
        "active": ["category", "born", "affiliation"], "colorBy": "category", "design": "hybrid",
        "filters": [{"key": "category", "values": ["Physics"]}],
        "projection": {"born": "equalEarth", "affiliation": "equalEarth"},
    }),
}


def main():
    server = serve()
    base = f"http://127.0.0.1:{server.server_address[1]}/examples"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1000, "height": 1200}, device_scale_factor=1.5)
        for name, (url, state) in SHOTS.items():
            page.goto(f"{base}/{url}")
            page.wait_for_selector("g.parallel-plots-row")
            page.evaluate("s => plots.setState(s)", state)
            page.wait_for_timeout(1200)  # transitions
            legend = page.locator(".parallel-plots-legend").bounding_box()
            svg = page.locator(".parallel-plots-svg").bounding_box()
            clip = {"x": svg["x"], "y": legend["y"], "width": svg["width"], "height": svg["y"] + svg["height"] - legend["y"]}
            page.screenshot(path=str(IMAGES / f"{name}.png"), clip=clip)
            print(f"images/{name}.png")
        browser.close()
    server.shutdown()


if __name__ == "__main__":
    main()
