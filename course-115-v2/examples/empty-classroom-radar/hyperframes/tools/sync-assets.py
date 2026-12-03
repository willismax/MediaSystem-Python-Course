#!/usr/bin/env python3
"""把素材包（../image、../audio）裡的正式素材複製進 HyperFrames 專案的 assets/。

素材包是「唯一的正本」；HyperFrames 規定素材要在專案的 assets/ 底下，所以這裡放的是副本。
換了圖或音樂（例如 v2）之後：改 ASSET_LOG.csv → 跑這支 → 改 compositions 裡的檔名 → lint。
    python3 tools/sync-assets.py        # 或 npm run assets
"""
import glob
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(os.path.dirname(HERE))          # examples/empty-classroom-radar
ASSETS = os.path.join(os.path.dirname(HERE), "radar-short", "assets")
for pattern, sub in (("image/IMG*.png", "img"), ("audio/BGM*.m4a", "audio")):
    os.makedirs(os.path.join(ASSETS, sub), exist_ok=True)
    for src in sorted(glob.glob(os.path.join(PKG, pattern))):
        dst = os.path.join(ASSETS, sub, os.path.basename(src))
        shutil.copy2(src, dst)
        print(f"{os.path.relpath(src, PKG)} -> hyperframes/radar-short/assets/{sub}/{os.path.basename(src)}")
