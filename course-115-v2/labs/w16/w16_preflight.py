"""W16 前置檢查：在花時間合成之前，一次列出專題裡所有會出事的地方。

    python w16_preflight.py project.json            # 人看的報告
    python w16_preflight.py project.json --json     # 給程式／測試用

每個問題都回答三件事：什麼壞了（msg）、在哪裡（where）、怎麼修（fix）。
等級：error＝不修就不能合成；warning＝可以合成，但成品可能有瑕疵；info＝系統會自動處理。
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "w15"))
from w15_common import SPEC  # noqa: E402
from w15_srt import MAX_CHARS_PER_LINE, check_segments, wrap_cjk  # noqa: E402

IMAGE_OK = {".jpg", ".jpeg", ".png"}
AUDIO_OK = {".m4a", ".wav", ".mp3", ".aac", ".flac"}
FITS = {"cover", "contain", "blur", "none"}
END_MARGIN = 0.3          # 最後一句旁白離片尾太近（秒）
SMALL_SIDE = 360          # 短邊小於這個值，放大到 720 寬會糊


@dataclass
class Issue:
    level: str            # error／warning／info
    code: str             # 給測試比對用的代號，例如 MISSING_ASSET
    where: str            # 哪個檔案、哪一鏡、哪一段
    msg: str              # 什麼壞了
    fix: str = ""         # 怎麼修


class Report(list):
    def add(self, level, code, where, msg, fix=""):
        self.append(Issue(level, code, where, msg, fix))

    @property
    def errors(self):
        return [i for i in self if i.level == "error"]

    def codes(self, level: str | None = None) -> set[str]:
        return {i.code for i in self if level is None or i.level == level}


def resolve(base: Path, rel: str) -> Path:
    return (base / rel).resolve()


def path_style(rep: Report, where: str, raw: str) -> None:
    """路徑寫法：反斜線、絕對路徑、空白都會讓作品換一台電腦就壞掉。"""
    if "\\" in raw:
        rep.add("error", "BAD_PATH", where, f"路徑「{raw}」用了反斜線 \\，在 macOS／Linux／Colab 讀不到",
                "改成正斜線 /，例如 image/PHOTO001_rocket_v1.jpg")
    elif Path(raw).is_absolute() or (len(raw) > 1 and raw[1] == ":"):
        rep.add("error", "ABSOLUTE_PATH", where, f"路徑「{raw}」是絕對路徑，換一台電腦就找不到",
                "改成相對於專案資料夾的路徑")
    elif " " in raw:
        rep.add("warning", "SPACE_IN_PATH", where, f"路徑「{raw}」有空白，寫進 FFmpeg 指令時容易斷掉",
                "檔名用 W14 的 ID＋版本號，例如 PHOTO002_coffee_v1.jpg")


def probe_seconds(path: Path) -> float | None:
    """回傳音檔長度；不是可解碼的音訊就回傳 None。"""
    try:
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                            "-of", "json", str(path)], capture_output=True, text=True, timeout=20)
        info = json.loads(p.stdout or "{}")
        if p.returncode != 0 or not any(s.get("codec_type") == "audio" for s in info.get("streams", [])):
            return None
        return float(info["format"]["duration"])
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return None


def check_image(rep: Report, where: str, p: Path, fit: str) -> None:
    if p.suffix.lower() not in IMAGE_OK:
        rep.add("error", "UNSUPPORTED_FORMAT", where, f"{p.name} 是 {p.suffix or '沒有副檔名'}，管線只吃 JPG／PNG",
                "用相片軟體或 `ffmpeg -i in.heic out.jpg` 轉成 JPG")
        return
    try:
        from PIL import Image
        with Image.open(p) as im:
            im.verify()
        with Image.open(p) as im:
            w, h = im.size
    except Exception as e:  # Pillow 對壞檔丟的例外種類很多
        rep.add("error", "BROKEN_IMAGE", where, f"{p.name} 打不開（{type(e).__name__}），可能是下載不完整或副檔名被改過",
                "重新匯出這張圖，或換成素材庫裡的上一個版本")
        return
    if min(w, h) < SMALL_SIDE:
        rep.add("warning", "LOW_RES", where, f"{p.name} 只有 {w}×{h}，放大到 {SPEC['width']} 寬會糊",
                "換更大的原圖，或改用 fit=contain／blur 讓它不必放大那麼多")
    ratio = w / h
    if abs(ratio - SPEC["width"] / SPEC["height"]) > 0.05:
        if fit == "none":
            rep.add("warning", "ASPECT_STRETCH", where, f"{p.name} 是 {w}×{h}（{ratio:.2f}:1），fit=none 會被拉伸變形",
                    "改成 cover（裁切）、contain（留邊）或 blur（模糊補邊）")
        elif ratio > 2.2 and fit == "cover":
            rep.add("warning", "EXTREME_CROP", where, f"{p.name} 是超寬圖（{ratio:.2f}:1），cover 會裁掉 {100 * (1 - (9 / 16) / ratio):.0f}% 的寬度",
                    "改用 contain 或 blur，或先手動裁出主體")
        else:
            rep.add("info", "ASPECT_FIT", where, f"{p.name} 是 {w}×{h}，會用 fit={fit} 放進 9:16 畫布")


def check_timeline(rep: Report, base: Path, rel: str) -> tuple[list[dict], float | None]:
    where = rel
    path_style(rep, "project.timeline", rel)
    p = resolve(base, rel)
    if not p.exists():
        rep.add("error", "MISSING_TIMELINE", where, f"找不到時間軸 {p}", "確認 project.json 的 timeline 路徑")
        return [], None
    try:
        rows = list(csv.DictReader(open(p, encoding="utf-8-sig")))
    except (UnicodeDecodeError, csv.Error) as e:
        rep.add("error", "BAD_CSV", where, f"時間軸讀不了：{e}", "用 UTF-8 存檔，欄位用逗號分隔")
        return [], None
    need = {"shot_id", "start", "end", "asset", "fit"}
    if not rows or not need <= set(rows[0]):
        rep.add("error", "BAD_CSV", where, f"時間軸缺少欄位：{', '.join(sorted(need - set(rows[0] if rows else [])))}",
                "第一列要有 shot_id,start,end,asset,fit,kenburns,title,voice")
        return [], None
    prev_end, ok_rows = 0.0, []
    for r in rows:
        sid = f"{rel}:{r['shot_id']}"
        try:
            s, e = float(r["start"]), float(r["end"])
        except ValueError:
            rep.add("error", "NOT_A_NUMBER", sid, "start／end 不是數字", "只填秒數，例如 4.5")
            continue
        if e <= s:
            rep.add("error", "NEGATIVE_DURATION", sid, f"end（{e}）不大於 start（{s}）", "end 要大於 start")
        if abs(s - prev_end) > 1e-6:
            kind = "空白（黑畫面）" if s > prev_end else "重疊"
            rep.add("error", "TIMELINE_GAP" if s > prev_end else "TIMELINE_OVERLAP", sid,
                    f"和上一鏡之間有 {abs(s - prev_end):.2f} 秒{kind}", f"把 start 改成上一鏡的 end（{prev_end}）")
        prev_end = max(prev_end, e)
        fit = r.get("fit", "none").strip()
        if fit not in FITS:
            rep.add("error", "BAD_FIT", sid, f"fit 是「{fit}」", "只能是 cover／contain／blur／none")
        asset = r["asset"].strip()
        if not asset.startswith("color:"):
            path_style(rep, sid, asset)
            ap = (p.parent / asset.replace("\\", "/")) if "\\" not in asset else None
            if ap is not None and not ap.exists():
                rep.add("error", "MISSING_ASSET", sid, f"找不到素材 {asset}",
                        "檔名大小寫、版本號（_v1／_v2）是否一致？素材是否已放進專案資料夾？")
            elif ap is not None:
                check_image(rep, sid, ap, fit)
        ok_rows.append(r)
    total = prev_end
    if not (SPEC["min_seconds"] <= total <= SPEC["max_seconds"]):
        rep.add("error", "BAD_LENGTH", where, f"總長 {total:.1f} 秒，不在 {SPEC['min_seconds']}–{SPEC['max_seconds']} 秒之間",
                "調整最後一鏡的 end，或刪減鏡頭")
    return ok_rows, total


def check_voice(rep: Report, base: Path, voice: dict | str | None, total: float | None) -> None:
    if voice is None:
        rep.add("warning", "NO_VOICE", "project.voice", "沒有旁白，成品會只有背景音樂", "如果是刻意的，可以忽略")
        return
    if isinstance(voice, str):
        voice = {"file": voice}
    f = voice.get("file")
    if not f:
        if voice.get("service"):
            rep.add("warning", "NO_FALLBACK", "project.voice", f"旁白只靠 {voice['service']} 服務產生，服務掛掉就整個停擺",
                    "先下載一份音檔放進專案，填在 voice.file 當備援")
        return
    path_style(rep, "project.voice.file", f)
    p = resolve(base, f)
    if not p.exists():
        level = "warning" if voice.get("service") else "error"
        rep.add(level, "MISSING_VOICE", "project.voice.file", f"找不到旁白檔 {f}",
                "確認路徑；如果要靠服務產生，記得留一份本機備援")
        return
    if p.suffix.lower() not in AUDIO_OK:
        rep.add("error", "UNSUPPORTED_FORMAT", "project.voice.file", f"旁白 {p.name} 的格式 {p.suffix} 不支援",
                "轉成 m4a 或 wav：ffmpeg -i in.xxx -c:a aac out.m4a")
        return
    sec = probe_seconds(p)
    if sec is None:
        rep.add("error", "BROKEN_AUDIO", "project.voice.file", f"旁白 {p.name} 解不開，不是正常的音檔",
                "重新匯出，或用 ffprobe 看看裡面到底是什麼")
        return
    if total is not None and sec > total + 0.05:
        rep.add("error", "VOICE_TOO_LONG", "project.voice.file", f"旁白 {sec:.2f} 秒比畫面 {total:.2f} 秒長 {sec - total:.2f} 秒，結尾會被切掉",
                f"延長最後一鏡到 {sec:.1f} 秒，或剪短旁白")


def check_segments_file(rep: Report, base: Path, rel: str | None, total: float | None) -> None:
    if not rel:
        rep.add("warning", "NO_SUBTITLE", "project.segments", "沒有字幕；手機上很多人靜音觀看", "用 w15_srt.py --transcribe 產生")
        return
    path_style(rep, "project.segments", rel)
    p = resolve(base, rel)
    if not p.exists():
        rep.add("error", "MISSING_SUBTITLE", rel, f"找不到字幕段落檔 {rel}", "確認路徑，或先跑 w15_srt.py")
        return
    try:
        segs = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        rep.add("error", "BAD_JSON", rel, f"字幕檔不是合法 JSON：{e}", "檢查逗號與引號")
        return
    for prob in check_segments(segs, total):
        code = "SUB_OVERLAP" if "重疊" in prob else "SUB_TOO_FAST" if "太快" in prob else \
            "SUB_LINE_TOO_LONG" if "超過" in prob and "字" in prob and "影片" not in prob else \
            "SUB_AFTER_END" if "影片長度" in prob else "SUB_PROBLEM"
        level = "warning" if code in {"SUB_LINE_TOO_LONG", "SUB_TOO_FAST"} else "error"
        rep.add(level, code, rel, prob, "逐句校對，太長就拆成兩段" if level == "warning" else "修正時間碼")
    for i, s in enumerate(segs, 1):
        if len(wrap_cjk(str(s.get("text", ""))).splitlines()) > 2:
            rep.add("warning", "SUB_TOO_MANY_LINES", f"{rel}:第 {i} 段", "字幕超過兩行，會擠出下方安全區",
                    f"每段控制在兩行（每行 {MAX_CHARS_PER_LINE} 字）以內")
    if segs and total is not None:
        last = max(float(s["end"]) for s in segs)
        if total - END_MARGIN < last <= total + 0.05:
            rep.add("warning", "VOICE_NEAR_END", rel, f"最後一句在 {last:.2f} 秒結束，離片尾只剩 {total - last:.2f} 秒",
                    f"最後一鏡多留 0.5 秒，避免播放器提早結束或淡出切到字")


def check_tools(rep: Report) -> None:
    for t in ("ffmpeg", "ffprobe"):
        if shutil.which(t) is None:
            rep.add("error", "NO_TOOL", t, f"找不到 {t}", "Ubuntu／Colab：apt-get install -y ffmpeg")
    if shutil.which("ffmpeg"):
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        if " subtitles " not in out:
            rep.add("warning", "NO_LIBASS", "ffmpeg", "這個 FFmpeg 沒有 libass，不能燒錄字幕", "改用 --soft 字幕軌，或換一個完整版 FFmpeg")


def check_project(project_path: str | Path) -> Report:
    project_path = Path(project_path)
    rep = Report()
    try:
        proj = json.loads(project_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        rep.add("error", "NO_PROJECT", str(project_path), "找不到 project.json", "在專案資料夾裡執行，或給正確路徑")
        return rep
    except json.JSONDecodeError as e:
        rep.add("error", "BAD_JSON", str(project_path), f"project.json 格式錯誤：第 {e.lineno} 行 {e.msg}", "檢查逗號與引號")
        return rep
    base = project_path.parent
    check_tools(rep)
    _, total = check_timeline(rep, base, proj.get("timeline", "timeline.csv"))
    check_voice(rep, base, proj.get("voice"), total)
    bgm = proj.get("bgm")
    if bgm:
        path_style(rep, "project.bgm", bgm)
        if not resolve(base, bgm).exists():
            rep.add("warning", "MISSING_BGM", "project.bgm", f"找不到背景音樂 {bgm}，會改成沒有背景音樂繼續合成",
                    "這是「降級」：作品還能交，但記得補上")
    check_segments_file(rep, base, proj.get("segments"), total)
    out = resolve(base, proj.get("output", "output"))
    for key in ("timeline", "segments"):
        src = proj.get(key)
        if src and out == resolve(base, src).parent:
            rep.add("error", "OUTPUT_OVERWRITES_SOURCE", "project.output", "輸出資料夾和原始素材是同一個，重跑可能覆蓋原檔",
                    "輸出到 output/，原始素材資料夾只讀不寫")
    return rep


def print_report(rep: Report) -> None:
    mark = {"error": "✗ 錯誤", "warning": "! 警告", "info": "· 提示"}
    if not rep:
        print("✓ 前置檢查全部通過")
        return
    for i in sorted(rep, key=lambda x: ["error", "warning", "info"].index(x.level)):
        print(f"{mark[i.level]}  [{i.code}] {i.where}\n      {i.msg}" + (f"\n      → {i.fix}" if i.fix else ""))
    n = {k: sum(1 for i in rep if i.level == k) for k in ("error", "warning", "info")}
    print(f"\n共 {n['error']} 個錯誤、{n['warning']} 個警告、{n['info']} 個提示。" +
          ("有錯誤，先修再合成。" if n["error"] else "沒有錯誤，可以開始合成。"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default="project.json")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = check_project(a.project)
    if a.json:
        print(json.dumps([asdict(i) for i in rep], ensure_ascii=False, indent=2))
    else:
        print_report(rep)
    sys.exit(1 if rep.errors else 0)


if __name__ == "__main__":
    main()
