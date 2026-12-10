"""W15 第 1 段：依 timeline.csv 用 MoviePy 2.x 組出粗剪（畫面＋旁白）。

    python w15_rough_cut.py sample/timeline.csv --voice sample/audio/VO001_narration_v1.m4a -o output/rough_vo.mp4
    python w15_rough_cut.py sample/timeline.csv --voice ... -o output/preview_vo.mp4 --preview

timeline.csv 欄位：
    shot_id, start, end, asset, fit, kenburns, title, voice
    asset    圖片路徑（相對於 CSV），或 color:#rrggbb 純色底
    fit      cover（填滿、會裁切）｜contain（完整、補邊）｜blur（完整、用模糊放大圖補邊）｜none
    kenburns in（100% → 110%）｜out（110% → 100%）｜none
    title    畫面上方的大字標題
    voice    旁白文字（給字幕用，這支程式不讀）

這支程式只負責「時間軸」：素材何時出現、多久、疊在哪一層。
字幕、背景音樂、最後的編碼交給 w15_finish.py（FFmpeg）。
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from w15_common import PREVIEW, SPEC, find_tc_font


# ---------- 讀時間軸＋提早失敗（講義 15.21：在編碼前就把錯誤抓出來） ----------
def load_timeline(csv_path: Path) -> list[dict]:
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
    if not rows:
        raise SystemExit(f"{csv_path} 是空的")
    problems, prev_end = [], 0.0
    for r in rows:
        sid = r["shot_id"]
        try:
            r["start"], r["end"] = float(r["start"]), float(r["end"])
        except ValueError:
            problems.append(f"{sid}：start／end 不是數字")
            continue
        if r["end"] <= r["start"]:
            problems.append(f"{sid}：end（{r['end']}）要大於 start（{r['start']}）")
        if abs(r["start"] - prev_end) > 1e-6:
            kind = "空白" if r["start"] > prev_end else "重疊"
            problems.append(f"{sid}：和上一鏡之間有 {abs(r['start'] - prev_end):.2f} 秒{kind}（上一鏡結束在 {prev_end}）")
        prev_end = r["end"]
        asset = r["asset"].strip()
        if not asset.startswith("color:"):
            p = (csv_path.parent / asset)
            if not p.exists():
                problems.append(f"{sid}：找不到素材 {p}")
            r["path"] = p
        if r.get("fit", "none") not in {"cover", "contain", "blur", "none"}:
            problems.append(f"{sid}：fit 只能是 cover／contain／blur／none，收到「{r['fit']}」")
        if r.get("kenburns", "none") not in {"in", "out", "none"}:
            problems.append(f"{sid}：kenburns 只能是 in／out／none")
    total = rows[-1]["end"] if not problems else prev_end
    if not problems and not (SPEC["min_seconds"] <= total <= SPEC["max_seconds"]):
        problems.append(f"總長 {total:.1f} 秒，不在 {SPEC['min_seconds']}–{SPEC['max_seconds']} 秒之間")
    if problems:
        raise SystemExit("時間軸有問題，先修再合成：\n  - " + "\n  - ".join(problems))
    return rows


# ---------- 把任何比例的圖放進 9:16 畫布（講義 15.3–15.4） ----------
def fit_image(path: Path, mode: str, w: int, h: int, zoom: float = 1.0) -> np.ndarray:
    """回傳 w×h 的 RGB 陣列。zoom > 1 時多留一些邊給 Ken Burns 推近。"""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")   # 手機照片要先轉正
    W, H = int(w * zoom), int(h * zoom)
    if mode == "cover":                                    # 填滿：scale = max，多的裁掉
        return np.asarray(ImageOps.fit(img, (W, H), Image.LANCZOS, centering=(0.5, 0.5)))
    scale = min(W / img.width, H / img.height)             # 完整：scale = min，少的補邊
    fg = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    if mode == "blur":
        bg = ImageOps.fit(img, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(28))
        bg = Image.blend(bg, Image.new("RGB", bg.size, (0, 0, 0)), 0.35)   # 壓暗，讓前景跳出來
    else:
        bg = Image.new("RGB", (W, H), (18, 18, 18))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return np.asarray(bg)


def shot_clip(r: dict, w: int, h: int):
    from moviepy import ColorClip, CompositeVideoClip, ImageClip

    d = r["end"] - r["start"]
    if r["asset"].startswith("color:"):
        hexv = r["asset"].split(":", 1)[1].lstrip("#")
        return ColorClip(size=(w, h), color=tuple(int(hexv[i:i + 2], 16) for i in (0, 2, 4))).with_duration(d)
    kb = r.get("kenburns", "none")
    if kb == "none":
        return ImageClip(fit_image(r["path"], r["fit"], w, h)).with_duration(d)
    # Ken Burns：Scale = f(t)。先做一張 110% 大的圖，再隨時間縮放、置中（講義 15.18）
    big = ImageClip(fit_image(r["path"], r["fit"], w, h, zoom=1.10)).with_duration(d)
    s0, s1 = (1 / 1.10, 1.0) if kb == "in" else (1.0, 1 / 1.10)
    scale = lambda t: s0 + (s1 - s0) * (t / d)              # noqa: E731
    moving = big.resized(scale).with_position(lambda t: ((w - big.w * scale(t)) / 2, (h - big.h * scale(t)) / 2))
    return CompositeVideoClip([moving], size=(w, h)).with_duration(d)


def title_clip(text: str, d: float, w: int, h: int, font: Path):
    from moviepy import TextClip

    k = w / SPEC["width"]
    return (TextClip(font=str(font), text=text, font_size=int(64 * k), color="white",
                     stroke_color="black", stroke_width=max(1, int(3 * k)),
                     method="caption", size=(int(w - 128 * k), None), margin=(0, int(16 * k)),
                     text_align="center")
            .with_duration(d).with_position(("center", int(190 * k))))   # 上方安全區 160 px 之下


def build(rows: list[dict], voice: Path | None, w: int, h: int, limit: float | None):
    from moviepy import AudioFileClip, CompositeVideoClip, concatenate_videoclips

    font = find_tc_font("Bold")
    shots = []
    for r in rows:
        d = r["end"] - r["start"]
        layers = [shot_clip(r, w, h)]                       # Layer 0：畫面
        if r.get("title"):
            layers.append(title_clip(r["title"], d, w, h, font))   # Layer 1：標題
        shots.append(CompositeVideoClip(layers, size=(w, h)).with_duration(d))
    video = concatenate_videoclips(shots, method="compose")
    if voice is not None:
        audio = AudioFileClip(str(voice))
        if audio.duration > video.duration + 0.05:
            raise SystemExit(f"旁白 {audio.duration:.2f} 秒比畫面 {video.duration:.2f} 秒長：延長最後一鏡或剪短旁白")
        video = video.with_audio(audio)
    if limit:
        video = video.subclipped(0, min(limit, video.duration))
    return video


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("timeline", type=Path)
    ap.add_argument("--voice", type=Path, help="旁白音檔（m4a／wav）")
    ap.add_argument("-o", "--out", type=Path, default=Path("output/rough_vo.mp4"))
    ap.add_argument("--preview", action="store_true", help="預覽模式：360×640、前 8 秒、ultrafast")
    args = ap.parse_args()

    rows = load_timeline(args.timeline)
    if args.voice and not args.voice.exists():
        raise SystemExit(f"找不到旁白檔 {args.voice}")
    if args.preview:
        w, h, limit = PREVIEW["width"], PREVIEW["height"], PREVIEW["seconds"]
        enc = dict(preset=PREVIEW["preset"], ffmpeg_params=["-crf", str(PREVIEW["crf"]), "-pix_fmt", "yuv420p"])
    else:
        # 這一段輸出的是「中間檔」：品質留高一點（CRF 16），最後交給 FFmpeg 再壓一次
        w, h, limit = SPEC["width"], SPEC["height"], None
        enc = dict(preset="fast", ffmpeg_params=["-crf", "16", "-pix_fmt", "yuv420p"])

    t0 = time.perf_counter()
    video = build(rows, args.voice, w, h, limit)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    video.write_videofile(str(args.out), fps=SPEC["fps"], codec="libx264", audio_codec="aac",
                          audio_bitrate="128k", logger=None, **enc)
    video.close()
    print(f"完成 {args.out}：{w}×{h}、{video.duration:.2f} 秒，耗時 {time.perf_counter() - t0:.1f} 秒")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
