#!/usr/bin/env python3
"""把短影音用到的中文字，從系統的 Noto Sans CJK TC 裁成小型 woff2（500 / 900 兩個字重）。

改過任何畫面文字（index.html、compositions/*.html、assets/*.js）後重跑：
    python3 tools/build-fonts.py        # 或 npm run fonts
需要：pip install fonttools brotli，以及系統字型 fonts-noto-cjk（Ubuntu: sudo apt install fonts-noto-cjk）。
輸出：radar-short/assets/fonts/FONT001_NotoSansTC-500-subset_v1.woff2、FONT002_NotoSansTC-900-subset_v1.woff2
注意：Noto Sans CJK 沒有「✗」；全形空白（U+3000）也不收，請用 CSS 間距。
"""
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(os.path.dirname(HERE), "radar-short")
SOURCES = {
    "FONT001_NotoSansTC-500-subset_v1.woff2": "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc",
    "FONT002_NotoSansTC-900-subset_v1.woff2": "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc",
}
TC_INDEX = 3  # .ttc 內的順序：0 JP, 1 KR, 2 SC, 3 TC, 4 HK

files = (glob.glob(os.path.join(PROJ, "*.html")) + glob.glob(os.path.join(PROJ, "compositions", "*.html"))
         + glob.glob(os.path.join(PROJ, "assets", "*.js")))
chars = set()
for path in files:
    with open(path, encoding="utf-8") as f:
        chars.update(f.read())
chars.update(chr(c) for c in range(0x20, 0x7F))           # 基本 ASCII
chars.update("，。、：；！？（）「」『』／＋－＝×→←≈…・·％～✓①②③④")  # 常用全形標點
text = "".join(sorted(c for c in chars if c.isprintable() and c != "　"))

out_dir = os.path.join(PROJ, "assets", "fonts")
os.makedirs(out_dir, exist_ok=True)
for name, src in SOURCES.items():
    if not os.path.exists(src):
        sys.exit(f"找不到 {src}，請先安裝 fonts-noto-cjk")
    out = os.path.join(out_dir, name)
    subprocess.run(["pyftsubset", src, f"--font-number={TC_INDEX}", f"--text={text}",
                    "--flavor=woff2", "--layout-features=*", f"--output-file={out}"], check=True)
    print(f"{name}  {os.path.getsize(out) // 1024} KB")
print(f"{len(text)} 個字元，來自 {len(files)} 個檔案")
