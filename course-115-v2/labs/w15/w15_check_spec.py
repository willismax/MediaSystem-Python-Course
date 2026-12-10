"""W15：用 ffprobe 檢查成品是否符合規格（講義 15.19）。

    python w15_check_spec.py output/final.mp4
    python w15_check_spec.py output/final.mp4 --json      # 輸出機器可讀結果

ffprobe 通過只代表「規格對」；還要從頭看到尾、戴耳機聽一次（講義 15.20）。
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w15_common import SPEC, probe  # noqa: E402


def moov_first(path: Path) -> bool:
    """MP4 的 moov（索引）在 mdat（資料）之前，網頁才能邊下載邊播（+faststart）。"""
    with open(path, "rb") as f:
        while True:
            head = f.read(8)
            if len(head) < 8:
                return False
            size, kind = int.from_bytes(head[:4], "big"), head[4:8]
            if kind == b"moov":
                return True
            if kind == b"mdat":
                return False
            if size == 1:
                size = int.from_bytes(f.read(8), "big") - 8
            f.seek(size - 8, 1)


def check(info: dict, path: Path | None = None) -> list[dict]:
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    fmt = info["format"]
    dur = float(fmt.get("duration", 0))
    rows = []

    def add(item, actual, ok, hint=""):
        rows.append({"item": item, "actual": actual, "ok": bool(ok), "hint": "" if ok else hint})

    add("容器", fmt.get("format_name", "?"), "mp4" in fmt.get("format_name", ""), "輸出成 .mp4")
    if v is None:
        add("影像串流", "沒有", False, "檔案裡沒有影像")
    else:
        add("影像編碼", v["codec_name"], v["codec_name"] == SPEC["vcodec"], "-c:v libx264")
        add("尺寸", f"{v['width']}×{v['height']}", (v["width"], v["height"]) == (SPEC["width"], SPEC["height"]),
            f"scale／pad 到 {SPEC['width']}×{SPEC['height']}")
        fps = float(Fraction(v.get("avg_frame_rate", "0/1"))) if v.get("avg_frame_rate", "0/0") != "0/0" else 0
        add("影格率", f"{fps:.2f} fps", abs(fps - SPEC["fps"]) < 0.05, f"-r {SPEC['fps']} 或 fps={SPEC['fps']}")
        add("像素格式", v.get("pix_fmt", "?"), v.get("pix_fmt") == SPEC["pix_fmt"], "-pix_fmt yuv420p（手機、瀏覽器才播得動）")
    if a is None:
        add("聲音串流", "沒有", False, "忘了 -map 聲音，或素材本身沒聲音")
    else:
        add("聲音編碼", a["codec_name"], a["codec_name"] == SPEC["acodec"], "-c:a aac")
        add("取樣率", f"{a.get('sample_rate')} Hz", a.get("sample_rate") in ("44100", "48000"), "-ar 48000")
        add("聲道", str(a.get("channels")), a.get("channels") in (1, 2), "-ac 2")
        if "duration" in a and v is not None and "duration" in v:
            gap = abs(float(a["duration"]) - float(v["duration"]))
            add("聲畫長度差", f"{gap:.3f} 秒", gap <= 0.1, "聲音比畫面長或短：檢查 -t、-shortest、旁白長度")
    add("總長", f"{dur:.2f} 秒", SPEC["min_seconds"] <= dur <= SPEC["max_seconds"],
        f"控制在 {SPEC['min_seconds']}–{SPEC['max_seconds']} 秒")
    if path is not None:
        add("moov 在檔頭", "是" if moov_first(path) else "否", moov_first(path), "-movflags +faststart")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = check(probe(a.video), a.video)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            mark = "✓" if r["ok"] else "✗"
            print(f"{mark} {r['item']:<6} {r['actual']:<16} {r['hint']}")
        bad = sum(not r["ok"] for r in rows)
        print("規格全部符合。接著從頭看到尾、戴耳機聽一次。" if not bad else f"{bad} 項不符合規格。")
    sys.exit(1 if any(not r["ok"] for r in rows) else 0)


if __name__ == "__main__":
    main()
