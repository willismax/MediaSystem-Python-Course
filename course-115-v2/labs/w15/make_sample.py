"""重新產生 sample/ 裡的素材（素材已附在 repo，一般不用執行）。

- 照片：scikit-image 內建的公有領域／CC0 範例圖（火箭、咖啡、貓）
- 介面截圖、背景音樂：複製自 examples/empty-classroom-radar（虛構示範專題）
- 旁白：espeak-ng 機器朗讀的「佔位旁白」，只為了讓時間軸有聲音可對齊；響度整理到 -16 LUFS。
  正式作品請換成自己錄的聲音或 W12 介紹的 TTS。
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
S = HERE / "sample"
EXAMPLE = HERE.parent.parent / "examples" / "empty-classroom-radar"
VOICE_OFFSET = 0.3   # 每句旁白比鏡頭晚 0.3 秒開始


def photos() -> None:
    from skimage import data

    for name, fn in [("PHOTO001_rocket_v1.jpg", data.rocket), ("PHOTO002_coffee_v1.jpg", data.coffee),
                     ("PHOTO003_cat_v1.jpg", data.chelsea)]:
        Image.fromarray(fn()).save(S / "image" / name, quality=92)
    shutil.copy(EXAMPLE / "image" / "IMG001_map-screen_v1.png", S / "image")
    shutil.copy(EXAMPLE / "audio" / "BGM001_calm-loop_v1.m4a", S / "audio")


def narration() -> None:
    rows = list(csv.DictReader(open(S / "timeline.csv", encoding="utf-8")))
    tmp = S / "audio" / "_lines"
    tmp.mkdir(exist_ok=True)
    total = float(rows[-1]["end"])
    segments, inputs, filters = [], [], []
    for i, r in enumerate(rows):
        wav = tmp / f"{r['shot_id']}.wav"
        subprocess.run(["espeak-ng", "-v", "cmn", "-s", "165", "-p", "45", r["voice"], "-w", str(wav)], check=True)
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                                 capture_output=True, text=True).stdout)
        start = float(r["start"]) + VOICE_OFFSET
        segments.append({"start": round(start, 3), "end": round(start + d, 3), "text": r["voice"]})
        inputs += ["-i", str(wav)]
        filters.append(f"[{i}:a]aresample=48000,adelay={int(start * 1000)}:all=1[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(rows)))
    fc = ";".join(filters) + f";{mix}amix=inputs={len(rows)}:normalize=0,apad,atrim=0:{total},loudnorm=I=-16:TP=-1.5:LRA=7[out]"
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[out]", "-ac", "1",
                    "-c:a", "aac", "-b:a", "96k", str(S / "audio" / "VO001_narration_v1.m4a")], check=True)
    (S / "narration_segments.json").write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(tmp)


if __name__ == "__main__":
    photos()
    narration()
    print("sample/ 已更新")
