"""W15：Whisper 段落 → SRT，並檢查常見錯誤（講義 15.9–15.12）。

用法：
    python w15_srt.py segments.json out.srt          # 由段落 JSON 產生 SRT
    python w15_srt.py --transcribe narration.wav out.srt [--model small]
                                                     # 需先 pip install openai-whisper

段落 JSON 的格式和 Whisper 的 result["segments"] 相同：
    [{"start": 0.3, "end": 3.9, "text": "期末衝刺，倒數開始。"}, ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

MAX_CHARS_PER_LINE = 16   # 直式短影音一行約 14–16 個中文字
MAX_CPS = 9.0             # 每秒最多幾個字（中文），超過就念不完／看不完


def to_srt_time(seconds: float) -> str:
    """3.5 → '00:00:03,500'。毫秒一定補滿 3 位，超過 1 小時也會正確進位。"""
    if seconds < 0:
        raise ValueError(f"時間不能是負數：{seconds}")
    ms_total = int(round(seconds * 1000))
    h, rest = divmod(ms_total, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def to_vtt_time(seconds: float) -> str:
    return to_srt_time(seconds).replace(",", ".")


def check_segments(segments: list[dict], video_seconds: float | None = None) -> list[str]:
    """回傳問題清單；空清單代表通過。"""
    problems: list[str] = []
    prev_end = 0.0
    for i, seg in enumerate(segments, start=1):
        start, end, text = float(seg["start"]), float(seg["end"]), str(seg.get("text", "")).strip()
        if not text:
            problems.append(f"第 {i} 段：文字是空的")
        if end <= start:
            problems.append(f"第 {i} 段：結束 {end:.3f} 不晚於開始 {start:.3f}")
        if start < prev_end - 1e-6:
            problems.append(f"第 {i} 段：開始 {start:.3f} 早於上一段結束 {prev_end:.3f}（重疊）")
        longest = max((len(line) for line in wrap_cjk(text).splitlines()), default=0)   # 自動斷行之後還是太長
        if longest > MAX_CHARS_PER_LINE:
            problems.append(f"第 {i} 段：一行 {longest} 字，超過 {MAX_CHARS_PER_LINE} 字，請斷行")
        chars = len(text.replace("\n", "").replace(" ", ""))
        if end > start and chars / (end - start) > MAX_CPS:
            problems.append(f"第 {i} 段：每秒 {chars / (end - start):.1f} 字，太快（上限 {MAX_CPS}）")
        if video_seconds is not None and end > video_seconds + 0.05:
            problems.append(f"第 {i} 段：結束 {end:.2f} 秒超過影片長度 {video_seconds:.2f} 秒")
        prev_end = max(prev_end, end)
    return problems


def wrap_cjk(text: str, width: int = MAX_CHARS_PER_LINE) -> str:
    """在標點後斷行；最後一行太短（≤2 字）就併回上一行。"""
    text = text.strip()
    if len(text) <= width:
        return text
    lines, buf = [], ""
    for ch in text:
        buf += ch
        if len(buf) >= width or (ch in "，。、；！？" and len(buf) >= width * 0.5):
            lines.append(buf)
            buf = ""
    if buf:
        if len(buf) <= 2 and lines:
            lines[-1] += buf
        else:
            lines.append(buf)
    return "\n".join(lines)


def write_srt(segments: list[dict], path: str | Path) -> Path:
    blocks = []
    for i, seg in enumerate(segments, start=1):
        text = wrap_cjk(str(seg["text"]))
        blocks.append(f"{i}\n{to_srt_time(seg['start'])} --> {to_srt_time(seg['end'])}\n{text}\n")
    path = Path(path)
    path.write_text("\n".join(blocks), encoding="utf-8")
    return path


def write_vtt(segments: list[dict], path: str | Path) -> Path:
    lines = ["WEBVTT", ""]
    for seg in segments:
        lines += [f"{to_vtt_time(seg['start'])} --> {to_vtt_time(seg['end'])}", wrap_cjk(str(seg["text"])), ""]
    path = Path(path)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def transcribe(audio: str | Path, model: str = "small") -> list[dict]:
    """用 openai-whisper 轉錄。第一次會下載模型（small 約 460 MB）。"""
    import whisper  # noqa: PLC0415  (只有需要時才載入)

    result = whisper.load_model(model).transcribe(str(audio), language="zh", initial_prompt="以下是繁體中文的句子。")
    return [{"start": round(s["start"], 3), "end": round(s["end"], 3), "text": s["text"].strip()} for s in result["segments"]]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="段落 JSON，或搭配 --transcribe 時的音檔")
    ap.add_argument("out", help="輸出的 .srt（同名 .vtt 也會一起產生）")
    ap.add_argument("--transcribe", action="store_true")
    ap.add_argument("--model", default="small")
    args = ap.parse_args()

    if args.transcribe:
        segments = transcribe(args.source, args.model)
        Path(args.out).with_suffix(".json").write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        segments = json.loads(Path(args.source).read_text(encoding="utf-8"))
    problems = check_segments(segments)
    write_srt(segments, args.out)
    write_vtt(segments, Path(args.out).with_suffix(".vtt"))
    print(f"寫出 {args.out}（{len(segments)} 段）")
    print("檢查：通過" if not problems else "檢查發現：\n  - " + "\n  - ".join(problems))


if __name__ == "__main__":
    main()
