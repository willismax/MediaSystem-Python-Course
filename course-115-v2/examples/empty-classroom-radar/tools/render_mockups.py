#!/usr/bin/env python3
"""把 source/mock-ui/*.html（自己寫的示意畫面）截圖成 image/ 的 PNG。

    python3 tools/render_mockups.py

需要：pip install playwright（瀏覽器可用 PLAYWRIGHT_CHROMIUM_PATH 指定），系統字型 Noto Sans CJK。
每張 360×640 CSS px、deviceScaleFactor 2 → 720×1280 PNG。檔名沿用 HTML 的素材 ID，版本號 v1。
"""
import glob
import os

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "source", "mock-ui")
OUT = os.path.join(ROOT, "image")
VERSION = "v1"

exe = os.environ.get("PLAYWRIGHT_CHROMIUM_PATH")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
    page = browser.new_page(viewport={"width": 360, "height": 640}, device_scale_factor=2)
    for html in sorted(glob.glob(os.path.join(SRC, "IMG*.html"))):
        name = os.path.splitext(os.path.basename(html))[0]
        out = os.path.join(OUT, f"{name}_{VERSION}.png")
        page.goto("file://" + html)
        page.wait_for_timeout(300)
        page.screenshot(path=out)
        print(f"{os.path.relpath(html, ROOT)} -> {os.path.relpath(out, ROOT)}")
    browser.close()
