#!/usr/bin/env python3
"""Render both Obsidian layouts and check pixels. Requires Chromium and Pillow."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from PIL import Image


def main():
    browser = shutil.which("chromium") or shutil.which("google-chrome")
    if browser is None:
        raise SystemExit("Install Chromium to run the Obsidian layout regression.")
    fixture = Path(__file__).with_name("test-layout.html").resolve()
    with tempfile.TemporaryDirectory(prefix="obsidian-layout-") as temp:
        screenshot = Path(temp) / "layout.png"
        result = subprocess.run(
            [browser, "--headless", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
             f"--user-data-dir={temp}/profile", "--window-size=400,300",
             f"--screenshot={screenshot}", "--dump-dom", fixture.as_uri()],
            check=True, capture_output=True, text=True, timeout=30,
        )
        if 'data-result="pass"' not in result.stdout:
            raise AssertionError("Layout styles failed; open obsidian/test-layout.html for details.")
        with Image.open(screenshot) as image:
            image = image.convert("RGB")
            hero, standard = image.getpixel((20, 20)), image.getpixel((20, 80))
            store_edge = image.getpixel((220, 190))
        if not (20 <= hero[0] <= 40 and 40 <= hero[1] <= 60 and 60 <= hero[2] <= 80):
            raise AssertionError(f"Hero artwork painted {hero}; expected visible, darker, less saturated blue artwork.")
        if standard != (0, 0, 0):
            raise AssertionError(f"Standard backdrop painted {standard}; expected black.")
        if store_edge != (0, 0, 0):
            raise AssertionError(f"Store banner leaked into the initial viewport: {store_edge}.")
        print("PASS: Big Art retains artwork, Store banner stays below the viewport, and standard layout is preserved.")


if __name__ == "__main__":
    main()
