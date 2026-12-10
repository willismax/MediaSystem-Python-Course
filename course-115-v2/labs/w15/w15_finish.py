"""W15 第 2 段：用 FFmpeg 加背景音樂（自動避讓旁白）、字幕，編出最終 MP4。

    python w15_finish.py output/rough_vo.mp4 --bgm sample/audio/BGM001_calm-loop_v1.m4a \
        --srt output/narration.srt -o output/final.mp4
    加 --soft   ：字幕做成可開關的字幕軌（不燒進畫面）
    加 --preview：預覽模式（360×640、前 8 秒、ultrafast、CRF 28）
    加 --print  ：只印出 FFmpeg 指令，不執行

一行 FFmpeg 指令的讀法（講義 15.13）：
    輸入 -i → 解碼 → 濾鏡 -vf／-af／-filter_complex → 編碼 -c:v／-c:a → 封裝 -movflags → 輸出檔
"""

from __future__ import annotations

import argparse
import shlex
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w15_common import PREVIEW, SPEC, duration, need, run  # noqa: E402

BGM_GAIN_DB = -18      # 背景音樂先壓低 18 dB
DUCK = "threshold=0.05:ratio=4:attack=20:release=300"   # 旁白一出現，音樂再自動壓低


def subtitle_filter(srt: Path) -> str:
    # SRT 交給 libass 時，座標系統是 384×288，再依影片高度等比放大（1280 ÷ 288 ≈ 4.44 倍）。
    # 所以 FontSize=11 ≈ 畫面上 48 px；MarginV=76 ≈ 距底部 338 px（安全區下緣 320 px 之上）。
    # BorderStyle=3 是半透明底框：背景再花，字也看得清楚（OutlineColour 的前兩碼 5A 是透明度）。
    style = ",".join([
        "FontName=Noto Sans CJK TC", "FontSize=11", "Bold=1",
        "PrimaryColour=&H00FFFFFF", "OutlineColour=&H5A000000", "BorderStyle=3", "Outline=1.6", "Shadow=0",
        "MarginV=76", "Alignment=2",
    ])
    path = str(srt).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
    return f"subtitles='{path}':force_style='{style}'"


def build_cmd(src: Path, out: Path, bgm: Path | None, srt: Path | None, soft: bool, preview: bool,
              crf: int = 23, preset: str = "medium") -> list[str]:
    total = duration(src)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-i", str(src)]
    if bgm:
        cmd += ["-stream_loop", "-1", "-i", str(bgm)]            # 音樂太短就循環
    if soft and srt:
        cmd += ["-i", str(srt)]

    w, h = (PREVIEW["width"], PREVIEW["height"]) if preview else (SPEC["width"], SPEC["height"])
    vf = []
    if srt and not soft:
        vf.append(subtitle_filter(srt))                      # 燒錄字幕：一定要重新編碼
    if preview:
        vf.append(f"scale={w}:{h}")
    vf += [f"fps={SPEC['fps']}", "format=yuv420p"]

    fc = [f"[0:v]{','.join(vf)}[v]"]
    if bgm:
        fade = max(0.0, total - 1.5)
        fc += [
            "[0:a]asplit=2[vo][key]",
            f"[1:a]atrim=0:{total:.3f},volume={BGM_GAIN_DB}dB,afade=t=out:st={fade:.3f}:d=1.5[bgm]",
            f"[bgm][key]sidechaincompress={DUCK}[duck]",               # ducking
            "[vo][duck]amix=inputs=2:normalize=0,alimiter=limit=0.84:level=false[a]",  # 峰值壓在 -1.5 dBFS；level=false 才不會自動拉到 0 dB
        ]
        amap = "[a]"
    else:
        amap = "0:a"
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", amap]
    if soft and srt:
        cmd += ["-map", "2:s", "-c:s", "mov_text", "-metadata:s:s:0", "language=chi"]

    if preview:
        cmd += ["-t", str(PREVIEW["seconds"]), "-c:v", "libx264", "-preset", PREVIEW["preset"], "-crf", str(PREVIEW["crf"])]
    else:
        cmd += ["-t", f"{total:.3f}", "-c:v", "libx264", "-preset", preset, "-crf", str(crf)]
    cmd += ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", str(out)]
    return cmd


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, help="w15_rough_cut.py 的輸出（畫面＋旁白）")
    ap.add_argument("--bgm", type=Path)
    ap.add_argument("--srt", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("output/final.mp4"))
    ap.add_argument("--soft", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--crf", type=int, default=23)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--print", action="store_true", dest="print_only")
    a = ap.parse_args()

    need("ffmpeg")
    for p in [a.src, a.bgm, a.srt]:
        if p is not None and not p.exists():
            raise SystemExit(f"找不到 {p}")
    cmd = build_cmd(a.src, a.out, a.bgm, a.srt, a.soft, a.preview, a.crf, a.preset)
    print(shlex.join(cmd))
    if a.print_only:
        return
    a.out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    run(cmd)
    print(f"完成 {a.out}：{a.out.stat().st_size / 1e6:.2f} MB，耗時 {time.perf_counter() - t0:.1f} 秒")


if __name__ == "__main__":
    main()
