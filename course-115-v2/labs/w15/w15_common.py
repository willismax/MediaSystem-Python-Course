"""W15 共用設定：輸出規格、字型、執行指令的小工具。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

# ---- 輸出規格：先定規格，再開始合成（講義 15.2） ----
SPEC = {
    "width": 720,
    "height": 1280,
    "fps": 30,
    "vcodec": "h264",
    "pix_fmt": "yuv420p",
    "acodec": "aac",
    "min_seconds": 15,
    "max_seconds": 30,
}
PREVIEW = {"width": 360, "height": 640, "seconds": 8, "preset": "ultrafast", "crf": 28}

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("W15_CACHE", Path.home() / ".cache" / "w15"))


def run(cmd: list[str], quiet: bool = True) -> tuple[str, float]:
    """執行指令並回傳（輸出文字, 秒數）。失敗時把 FFmpeg 的最後幾行錯誤一起丟出來。"""
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True)
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        tail = "\n".join((p.stderr or p.stdout).strip().splitlines()[-12:])
        raise RuntimeError(f"指令失敗：{' '.join(cmd[:4])} …\n{tail}")
    if not quiet:
        print(p.stdout or p.stderr)
    return (p.stdout or "") + (p.stderr or ""), dt


def probe(path: str | Path) -> dict:
    out, _ = run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    return json.loads(out)


def duration(path: str | Path) -> float:
    return float(probe(path)["format"]["duration"])


def find_tc_font(weight: str = "Bold") -> Path:
    """回傳一個 Pillow／MoviePy 讀得到的繁體中文字型檔。

    系統的 NotoSansCJK-*.ttc 是字型集合，Pillow 預設讀第 0 個（日文字形），
    所以把第 3 個（TC，繁體中文）抽出來存成單一 .otf。
    沒有系統字型時：Ubuntu／Colab 執行 `apt-get install -y fonts-noto-cjk`。
    """
    out = CACHE / f"NotoSansCJKtc-{weight}.otf"
    if out.exists():
        return out
    candidates = [
        Path(f"/usr/share/fonts/opentype/noto/NotoSansCJK-{weight}.ttc"),
        Path(f"/usr/share/fonts/noto-cjk/NotoSansCJK-{weight}.ttc"),
    ]
    ttc = next((c for c in candidates if c.exists()), None)
    if ttc is None:
        raise FileNotFoundError(
            "找不到 Noto Sans CJK 字型。Ubuntu／Colab：apt-get install -y fonts-noto-cjk"
        )
    from fontTools.ttLib import TTCollection

    fonts = TTCollection(str(ttc)).fonts
    tc = next(f for f in fonts if f["name"].getDebugName(1).endswith("CJK TC"))
    CACHE.mkdir(parents=True, exist_ok=True)
    tc.save(str(out))
    return out


def need(tool: str) -> None:
    if shutil.which(tool) is None:
        raise SystemExit(f"找不到 {tool}，請先安裝（Ubuntu／Colab：apt-get install -y {tool}）。")
