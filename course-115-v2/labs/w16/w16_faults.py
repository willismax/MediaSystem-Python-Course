"""W16 故障注入：從正常的示範專題複製出「故意弄壞」的版本，拿來測試管線。

    python w16_faults.py --list                 # 列出所有情境
    python w16_faults.py error_missing_image    # 做出 output/faults/error_missing_image/
    python w16_faults.py --all                  # 全部做出來，並各跑一次前置檢查

情境分三類（講義「三類測試」）：
  normal_*    正常：所有素材都在，應該完成
  boundary_*  邊界：還能完成，但要出現警告或自動處理
  error_*     錯誤：要在合理的位置停下，訊息清楚，而且原始素材不被改動
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent / "w15" / "sample"
FAULTS = HERE / "output" / "faults"


def base_copy(dst: Path) -> Path:
    """把示範專題複製成一個獨立的專案資料夾，回傳 project.json 路徑。"""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(SAMPLE, dst / "src", ignore=shutil.ignore_patterns("_broken.csv"))
    proj = {
        "name": dst.name,
        "timeline": "src/timeline.csv",
        "voice": {"file": "src/audio/VO001_narration_v1.m4a", "service": "cloud-tts", "fallback": "file"},
        "bgm": "src/audio/BGM001_calm-loop_v1.m4a",
        "segments": "src/narration_segments.json",
        "output": "out",
    }
    (dst / "project.json").write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")
    return dst / "project.json"


def edit_timeline(pj: Path, fn) -> None:
    p = pj.parent / "src" / "timeline.csv"
    rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    fn(rows)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def edit_project(pj: Path, fn) -> None:
    d = json.loads(pj.read_text(encoding="utf-8"))
    fn(d)
    pj.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def edit_segments(pj: Path, fn) -> None:
    p = pj.parent / "src" / "narration_segments.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    fn(d)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


# ---------- 情境 ----------
def normal(pj):
    """原封不動：所有素材存在、格式正確。"""


def boundary_panorama(pj):
    """一張 4:1 的超寬全景圖，fit=cover 會裁掉大半。"""
    from PIL import Image
    src = pj.parent / "src" / "image"
    im = Image.open(src / "PHOTO001_rocket_v1.jpg").convert("RGB")
    wide = Image.new("RGB", (1600, 400))
    for k in range(3):
        wide.paste(im.resize((600, 400)), (k * 500, 0))
    wide.save(src / "PANO001_launch-site_v1.jpg", quality=88)
    edit_timeline(pj, lambda rows: rows[0].update(asset="image/PANO001_launch-site_v1.jpg", fit="cover"))


def boundary_voice_near_end(pj):
    """最後一句旁白一路講到片尾前 0.1 秒。"""
    edit_segments(pj, lambda segs: segs[-1].update(end=26.9))


def boundary_long_subtitle(pj):
    """一段字幕 40 個字：會被斷成三行，擠出安全區。"""
    edit_segments(pj, lambda segs: segs[2].update(text="第二步，打開空教室雷達，找一間有插座、有冷氣、而且晚上十點以前都不會被借走的教室。"))


def boundary_missing_bgm(pj):
    """背景音樂檔不見了：還能交，但要降級並提醒。"""
    (pj.parent / "src" / "audio" / "BGM001_calm-loop_v1.m4a").unlink()


def error_missing_image(pj):
    """時間軸寫 v2，但資料夾裡只有 v1（W15 弄壞實驗的經典錯誤）。"""
    edit_timeline(pj, lambda rows: rows[1].update(asset="image/PHOTO002_coffee_v2.jpg"))


def error_unsupported_format(pj):
    """手機直接傳過來的 HEIC。"""
    src = pj.parent / "src" / "image"
    (src / "PHOTO004_classroom_v1.heic").write_bytes(b"\x00\x00\x00\x18ftypheic" + b"\x00" * 64)
    edit_timeline(pj, lambda rows: rows[3].update(asset="image/PHOTO004_classroom_v1.heic"))


def error_renamed_file(pj):
    """把文字檔改名成 .jpg：副檔名對，內容錯。"""
    (pj.parent / "src" / "image" / "PHOTO003_cat_v1.jpg").write_text("這不是圖片", encoding="utf-8")


def error_windows_path(pj):
    """在 Windows 上手打的路徑：反斜線。"""
    edit_timeline(pj, lambda rows: rows[2].update(asset="image\\IMG001_map-screen_v1.png"))


def error_voice_too_long(pj):
    """重錄的旁白比畫面長 3 秒。"""
    a = pj.parent / "src" / "audio" / "VO001_narration_v1.m4a"
    tmp = a.with_name("tmp.m4a")
    ffmpeg("-i", str(a), "-af", "apad=pad_dur=3", "-c:a", "aac", str(tmp))
    tmp.replace(a)


def error_timeline_overlap(pj):
    """S3 提早開始，和 S2 重疊 0.5 秒。"""
    edit_timeline(pj, lambda rows: rows[2].update(start="9.0"))


def error_service_down(pj):
    """旁白只靠雲端服務，沒有本機備援；搭配 --outage tts。"""
    edit_project(pj, lambda d: d.update(voice={"service": "cloud-tts"}))


def error_output_into_source(pj):
    """輸出資料夾設成素材資料夾。"""
    edit_project(pj, lambda d: d.update(output="src"))


SCENARIOS = {f.__name__: f for f in [normal, boundary_panorama, boundary_voice_near_end, boundary_long_subtitle, boundary_missing_bgm,
                                      error_missing_image, error_unsupported_format, error_renamed_file, error_windows_path,
                                      error_voice_too_long, error_timeline_overlap, error_service_down, error_output_into_source]}


def make(name: str, root: Path = FAULTS) -> Path:
    pj = base_copy(root / name)
    SCENARIOS[name](pj)
    return pj


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.list or not (a.names or a.all):
        for k, f in SCENARIOS.items():
            print(f"{k:28s} {f.__doc__.strip()}")
        return
    from w16_preflight import check_project
    for n in (SCENARIOS if a.all else a.names):
        if n not in SCENARIOS:
            sys.exit(f"沒有「{n}」這個情境，用 --list 看全部")
        pj = make(n)
        rep = check_project(pj)
        errs = sorted(rep.codes("error")) or ["—"]
        warns = sorted(rep.codes("warning") - {"LOW_RES"}) or ["—"]
        print(f"{n:28s} 錯誤：{', '.join(errs):32s} 警告：{', '.join(warns)}")


if __name__ == "__main__":
    main()
