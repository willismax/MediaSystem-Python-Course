"""W15：CRF／Preset 控制變因實驗（講義 15.16–15.17）。

一次只改一個變數。固定編碼器、解析度、fps、聲音；只改 CRF，或只改 preset。

    python w15_crf_experiment.py output/rough_vo.mp4 --crf 18 23 28 --preset medium
    python w15_crf_experiment.py output/rough_vo.mp4 --crf 23 --preset ultrafast medium slow
    python w15_crf_experiment.py output/rough_vo.mp4 --crf 18 23 28 --preset medium --crop 20:60:420:240 6:360:640:240

輸出 results.csv：檔案大小、編碼秒數、平均位元率、PSNR、SSIM（和輸入比，越高越像）。
--crop 秒數:x:y:邊長（可給多個）會把每個結果同一位置的細節存成 PNG，方便並排比較。

注意：輸入最好是高品質的中間檔（例如 w15_rough_cut.py 的 CRF 16 輸出），
否則你比較的是「壓縮過的東西再壓一次」。
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w15_common import duration, run  # noqa: E402


def encode(src: Path, out: Path, crf: int, preset: str) -> float:
    t0 = time.perf_counter()
    run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-an", "-c:v", "libx264", "-preset", preset,
         "-crf", str(crf), "-pix_fmt", "yuv420p", str(out)])
    return time.perf_counter() - t0


def quality(ref: Path, dist: Path) -> tuple[float, float]:
    log, _ = run(["ffmpeg", "-v", "info", "-i", str(dist), "-i", str(ref), "-lavfi",
                  "[0:v][1:v]psnr;[0:v][1:v]ssim", "-f", "null", "-"])
    psnr = float(re.search(r"PSNR .*?average:([\d.]+|inf)", log).group(1).replace("inf", "99"))
    ssim = float(re.search(r"SSIM .*?All:([\d.]+)", log).group(1))
    return psnr, ssim


def crop(video: Path, spec: str, out: Path) -> None:
    t, x, y, s = spec.split(":")
    run(["ffmpeg", "-y", "-v", "error", "-ss", t, "-i", str(video), "-frames:v", "1",
         "-vf", f"crop={s}:{s}:{x}:{y}", str(out)])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("--crf", type=int, nargs="+", default=[18, 23, 28])
    ap.add_argument("--preset", nargs="+", default=["medium"])
    ap.add_argument("--out", type=Path, default=Path("output/crf_experiment"))
    ap.add_argument("--crop", nargs="*", default=[], help="秒數:x:y:邊長，例如 20:60:420:240")
    a = ap.parse_args()
    if len(a.crf) > 1 and len(a.preset) > 1:
        print("提醒：同時改 CRF 和 preset，就看不出差別是誰造成的。這次會跑完整的組合表，比較時請固定其中一個。")

    a.out.mkdir(parents=True, exist_ok=True)
    secs = duration(a.src)
    for i, spec in enumerate(a.crop, start=1):
        crop(a.src, spec, a.out / f"crop{i}_source.png")
    rows = []
    for preset in a.preset:
        for crf in a.crf:
            out = a.out / f"crf{crf}_{preset}.mp4"
            t = encode(a.src, out, crf, preset)
            psnr, ssim = quality(a.src, out)
            size = out.stat().st_size
            rows.append({"crf": crf, "preset": preset, "size_kb": round(size / 1000), "encode_s": round(t, 1),
                         "kbps": round(size * 8 / secs / 1000), "psnr_db": round(psnr, 2), "ssim": round(ssim, 4)})
            for i, spec in enumerate(a.crop, start=1):
                crop(out, spec, a.out / f"crop{i}_crf{crf}_{preset}.png")
            print(f"CRF {crf:>2}  {preset:<9} {size / 1e6:6.2f} MB  {t:6.1f} s  PSNR {psnr:5.2f} dB  SSIM {ssim:.4f}")
    with open(a.out / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"結果寫在 {a.out / 'results.csv'}。結論請寫成一句話，並說明適用的情境。")


if __name__ == "__main__":
    main()
