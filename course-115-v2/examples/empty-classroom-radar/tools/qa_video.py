#!/usr/bin/env python3
"""成品驗收：ffprobe 規格檢查＋抽 12 格畫面疊上安全區框，存成一張對照表。

    python3 tools/qa_video.py [影片路徑]
預設檢查 output/OUT001_empty-classroom-radar-short_v1.mp4。
輸出 output/qa/frames-sheet.jpg（抽格對照表，紅色區域＝安全區外：上 160、下 320、左右 64 px）。
需要：ffmpeg / ffprobe、pip install pillow
"""
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
video = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "output", "OUT001_empty-classroom-radar-short_v1.mp4")
W, H, FPS, DUR, MAX_MB = 720, 1280, 30, 30.0, 6
SAFE = dict(top=160, bottom=320, side=64)
TIMES = [0.1, 1.5, 4.5, 7.0, 9.5, 12.5, 15.5, 18.5, 21.0, 24.5, 27.5, 29.9]

info = json.loads(subprocess.run(
    ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video],
    capture_output=True, text=True, check=True).stdout)
v = next(s for s in info["streams"] if s["codec_type"] == "video")
a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
num, den = map(int, v["r_frame_rate"].split("/"))
dur = float(info["format"]["duration"])
size_mb = int(info["format"]["size"]) / 1e6
with open(video, "rb") as f:
    head = f.read(1_000_000)
checks = [
    ("解析度 720×1280", (v["width"], v["height"]) == (W, H), f'{v["width"]}×{v["height"]}'),
    ("影格率 30 fps", num / den == FPS, v["r_frame_rate"]),
    ("影像編碼 H.264 yuv420p", v["codec_name"] == "h264" and v.get("pix_fmt") == "yuv420p", f'{v["codec_name"]} {v.get("pix_fmt")}'),
    ("聲音編碼 AAC", a is not None and a["codec_name"] == "aac", a["codec_name"] if a else "沒有音軌"),
    ("長度 30 s ± 0.1", abs(dur - DUR) <= 0.1, f"{dur:.3f} s"),
    (f"檔案 ≤ {MAX_MB} MB", size_mb <= MAX_MB, f"{size_mb:.2f} MB"),
    ("faststart（moov 在 mdat 前）", 0 <= head.find(b"moov") < head.find(b"mdat"), f'moov@{head.find(b"moov")} mdat@{head.find(b"mdat")}'),
]
ok = True
for name, passed, got in checks:
    ok &= passed
    print(f'{"PASS " if passed else "ERROR"}  {name:<28} {got}')

out_dir = os.path.join(ROOT, "output", "qa")
os.makedirs(out_dir, exist_ok=True)
thumbs = []
with tempfile.TemporaryDirectory() as tmp:
    for t in TIMES:
        png = os.path.join(tmp, f"{t}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", video, "-frames:v", "1", png], check=True)
        im = Image.open(png).convert("RGB")
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        red = (229, 72, 77, 70)
        d.rectangle([0, 0, W, SAFE["top"]], fill=red)
        d.rectangle([0, H - SAFE["bottom"], W, H], fill=red)
        d.rectangle([0, SAFE["top"], SAFE["side"], H - SAFE["bottom"]], fill=red)
        d.rectangle([W - SAFE["side"], SAFE["top"], W, H - SAFE["bottom"]], fill=red)
        d.rectangle([SAFE["side"], SAFE["top"], W - SAFE["side"], H - SAFE["bottom"]], outline=(229, 72, 77, 255), width=3)
        im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
        ImageDraw.Draw(im).text((12, 1240), f"t={t}s", fill=(23, 32, 51))
        thumbs.append(im.resize((360, 640)))
cols = 6
sheet = Image.new("RGB", (360 * cols, 640 * ((len(thumbs) + cols - 1) // cols)), "white")
for i, im in enumerate(thumbs):
    sheet.paste(im, ((i % cols) * 360, (i // cols) * 640))
path = os.path.join(out_dir, "frames-sheet.jpg")
sheet.save(path, quality=80)
print(f"抽格 {len(TIMES)} 張 → {os.path.relpath(path, ROOT)}（請用眼睛檢查：安全區、溢出、缺字方塊、可讀性）")
sys.exit(0 if ok else 1)
