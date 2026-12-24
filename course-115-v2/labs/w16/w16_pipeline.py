"""W16 系統整合：把 W15 的四支腳本串成一條「會好好失敗」的管線。

    python w16_pipeline.py project.json --preview      # 約 15 秒，課堂先跑這個
    python w16_pipeline.py project.json                # 正式版，約 2 分鐘
    python w16_pipeline.py project.json --outage tts   # 模擬雲端 TTS 服務掛掉，看備援
    python w16_pipeline.py project.json --force        # 有錯誤也硬跑（示範為什麼不該這樣做）

管線：
  0 前置檢查 → 1 旁白（服務＋重試＋本機備援）→ 2 字幕檔 → 3 粗剪合成 → 4 混音、字幕、編碼 → 5 驗收

系統行為的四個原則：
  1. 提早失敗：所有能在合成前抓到的錯誤，都在第 0 步一次列完。
  2. 訊息清楚：什麼壞了、在哪裡、怎麼修。
  3. 停在合理的位置：一步失敗就停，不會拿半成品繼續做。
  4. 保護原始素材：只寫 output/，成品先寫暫存檔，全部成功才改名成正式檔。
每次執行都留下 run_log.json，進度報告時可以直接拿來說明。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
W15 = HERE.parent / "w15"
sys.path.insert(0, str(W15))
from w16_preflight import check_project, print_report  # noqa: E402
from w15_srt import write_srt  # noqa: E402


class StageError(Exception):
    """某一步失敗。message 要能直接給人看。"""

    def __init__(self, msg: str, fix: str = ""):
        super().__init__(msg)
        self.fix = fix


class ServiceUnavailable(Exception):
    pass


# ---------- 模擬的外部服務 ----------
def cloud_tts(text: str, out: Path, outage: set[str]) -> Path:
    """假裝呼叫雲端 TTS。課堂環境不連外，所以「成功」時回傳 None 讓管線改用本機檔。

    真實專題把這裡換成 W12 用過的 TTS 服務呼叫即可；重點是外面那層重試與備援。
    """
    if "tts" in outage:
        raise ServiceUnavailable("cloud-tts 回應 503 Service Unavailable")
    return None


def with_retry(fn, tries: int = 3, base_delay: float = 0.2, log=None):
    """指數退避重試：0.2、0.4、0.8 秒。只對「暫時性」錯誤重試。"""
    for k in range(tries):
        try:
            return fn()
        except ServiceUnavailable as e:
            if log is not None:
                log.append(f"第 {k + 1} 次失敗：{e}")
            if k == tries - 1:
                raise
            time.sleep(base_delay * 2 ** k)


# ---------- 管線本體 ----------
class Pipeline:
    def __init__(self, project: Path, preview: bool, outage: set[str], force: bool = False):
        self.project_path = project.resolve()
        self.base = self.project_path.parent
        self.proj = json.loads(self.project_path.read_text(encoding="utf-8"))
        self.out = (self.base / self.proj.get("output", "output")).resolve()
        self.preview, self.outage, self.force = preview, outage, force
        self.log = {"project": str(project), "preview": preview, "outage": sorted(outage), "stages": [], "result": None}
        self.ctx: dict = {}

    def p(self, rel: str | None) -> Path | None:
        return None if not rel else (self.base / rel).resolve()

    def stage(self, name: str, fn):
        rec = {"stage": name, "status": "running", "seconds": 0.0, "notes": []}
        self.log["stages"].append(rec)
        print(f"▶ {name} …", flush=True)
        t0 = time.perf_counter()
        try:
            status = fn(rec["notes"]) or "ok"
            rec["status"] = status
        except StageError as e:
            rec.update(status="fail", error=str(e), fix=e.fix)
            raise
        except Exception as e:  # 沒預料到的錯誤也要留下紀錄，而不是一長串 traceback
            rec.update(status="fail", error=f"{type(e).__name__}: {e}", fix="這是沒預期到的錯誤：把 run_log.json 和指令貼給老師或組員")
            raise StageError(rec["error"], rec["fix"]) from e
        finally:
            rec["seconds"] = round(time.perf_counter() - t0, 2)
            mark = {"ok": "✓", "warn": "!", "fail": "✗", "degraded": "↓"}.get(rec["status"], "?")
            print(f"  {mark} {name}（{rec['seconds']} 秒）" + "".join(f"\n    - {n}" for n in rec["notes"]), flush=True)

    # 0
    def s_preflight(self, notes):
        rep = check_project(self.project_path)
        self.log["preflight"] = [asdict(i) for i in rep]
        notes += [f"{len(rep.errors)} 個錯誤、{sum(i.level == 'warning' for i in rep)} 個警告"]
        if rep.errors:
            print_report(rep)
            if not self.force:
                raise StageError(f"前置檢查有 {len(rep.errors)} 個錯誤，還沒開始合成就停下", "照上面每一條的 → 修正，再重跑")
            notes.append("--force：忽略錯誤繼續（後面很可能在更花時間的地方才失敗）")
            return "warn"
        if any(i.level == "warning" for i in rep):
            return "warn"

    # 1
    def s_voice(self, notes):
        v = self.proj.get("voice")
        if v is None:
            self.ctx["voice"] = None
            notes.append("沒有旁白")
            return "warn"
        if isinstance(v, str):
            v = {"file": v}
        local = self.p(v.get("file"))
        if v.get("service"):
            tries: list[str] = []
            try:
                got = with_retry(lambda: cloud_tts("", self.out / "voice.m4a", self.outage), log=tries)
                notes += tries
                self.ctx["voice"] = got or local
                notes.append(f"{v['service']} 可用" + ("（課堂版：沿用本機音檔）" if not got else ""))
                return "ok"
            except ServiceUnavailable as e:
                notes += tries
                if local and local.exists() and v.get("fallback") == "file":
                    self.ctx["voice"] = local
                    notes.append(f"服務重試 3 次都失敗，改用本機備援 {local.name}")
                    return "degraded"
                raise StageError(f"旁白服務不可用（{e}），而且沒有本機備援", "準備本機備援：在 project.json 的 voice.file 放一份已下載的旁白，fallback 設成 \"file\"")
        if not local or not local.exists():
            raise StageError(f"找不到旁白 {v.get('file')}", "確認 voice.file 的路徑")
        self.ctx["voice"] = local

    # 2
    def s_subtitles(self, notes):
        segs = self.p(self.proj.get("segments"))
        if not segs:
            notes.append("沒有字幕，略過")
            self.ctx["srt"] = None
            return "warn"
        self.out.mkdir(parents=True, exist_ok=True)
        data = json.loads(segs.read_text(encoding="utf-8"))
        self.ctx["srt"] = write_srt(data, self.out / "narration.srt")
        notes.append(f"{len(data)} 段 → {self.ctx['srt'].name}")

    def run_py(self, script: str, args: list[str], what: str):
        cmd = [sys.executable, str(W15 / script), *args]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            tail = "\n".join((p.stderr or p.stdout).strip().splitlines()[-6:])
            raise StageError(f"{what}失敗：\n{tail}", f"單獨執行看完整訊息：python {Path(script).name} {' '.join(args)}")
        return p.stdout

    # 3
    def s_rough(self, notes):
        self.out.mkdir(parents=True, exist_ok=True)
        dst = self.out / ("rough_preview.mp4" if self.preview else "rough_vo.mp4")
        args = [str(self.p(self.proj["timeline"])), "-o", str(dst)]
        if self.ctx.get("voice"):
            args += ["--voice", str(self.ctx["voice"])]
        if self.preview:
            args.append("--preview")
        self.run_py("w15_rough_cut.py", args, "粗剪合成")
        self.ctx["rough"] = dst
        notes.append(dst.name)

    # 4
    def s_finish(self, notes):
        final = self.out / ("final_preview.mp4" if self.preview else "final.mp4")
        tmp = final.with_suffix(".part.mp4")          # 先寫暫存檔，成功才改名
        args = [str(self.ctx["rough"]), "-o", str(tmp)]
        bgm = self.p(self.proj.get("bgm"))
        status = "ok"
        if bgm and bgm.exists():
            args += ["--bgm", str(bgm)]
        elif bgm:
            notes.append("找不到背景音樂，降級成只有旁白")
            status = "degraded"
        if self.ctx.get("srt"):
            args += ["--srt", str(self.ctx["srt"])]
        if self.preview:
            args.append("--preview")
        try:
            self.run_py("w15_finish.py", args, "混音／字幕／編碼")
        except StageError:
            tmp.unlink(missing_ok=True)               # 不留半成品
            raise
        os.replace(tmp, final)
        self.ctx["final"] = final
        notes.append(final.name)
        return status

    # 5
    def s_verify(self, notes):
        sys.path.insert(0, str(W15))
        from w15_check_spec import check
        from w15_common import probe
        rows = check(probe(self.ctx["final"]), self.ctx["final"])
        bad = [r for r in rows if not r["ok"]]
        if self.preview:   # 預覽版本來就不是 720×1280、15 秒，只確認能播
            bad = [r for r in bad if r["item"] not in {"尺寸", "總長"}]
            notes.append("預覽模式：不檢查尺寸與總長")
        self.log["spec"] = rows
        notes.append(f"{len(rows) - len([r for r in rows if not r['ok']])}/{len(rows)} 項符合規格")
        if bad:
            raise StageError("成品不符合規格：" + "；".join(f"{r['item']} {r['actual']}（{r['hint']}）" for r in bad), "照括號裡的提示調整輸出參數")

    def run(self) -> int:
        stages = [("0 前置檢查", self.s_preflight), ("1 旁白", self.s_voice), ("2 字幕檔", self.s_subtitles),
                  ("3 粗剪合成", self.s_rough), ("4 混音、字幕、編碼", self.s_finish), ("5 驗收", self.s_verify)]
        t0 = time.perf_counter()
        code = 0
        try:
            for name, fn in stages:
                self.stage(name, fn)
            self.log["result"] = "ok"
        except StageError as e:
            done = {s["stage"] for s in self.log["stages"]}
            for name, _ in stages:
                if name not in done:
                    self.log["stages"].append({"stage": name, "status": "skipped", "seconds": 0, "notes": ["前一步失敗，沒有執行"]})
            self.log["result"] = "fail"
            print(f"\n✗ 管線停在「{self.log['stages'][[s['status'] for s in self.log['stages']].index('fail')]['stage']}」\n  {e}" + (f"\n  → {e.fix}" if e.fix else ""))
            code = 1
        self.log["seconds"] = round(time.perf_counter() - t0, 2)
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "run_log.json").write_text(json.dumps(self.log, ensure_ascii=False, indent=2), encoding="utf-8")
        if code == 0:
            degraded = [s["stage"] for s in self.log["stages"] if s["status"] == "degraded"]
            print(f"\n✓ 完成：{self.ctx['final']}（{self.log['seconds']} 秒）" + (f"\n  ↓ 降級執行：{'、'.join(degraded)}" if degraded else ""))
        print(f"  紀錄：{self.out / 'run_log.json'}")
        return code


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default="project.json", type=Path)
    ap.add_argument("--preview", action="store_true", help="360×640、前 8 秒")
    ap.add_argument("--outage", nargs="*", default=[], help="模擬外部服務故障，例如 --outage tts")
    ap.add_argument("--force", action="store_true", help="前置檢查有錯誤也繼續（不建議）")
    a = ap.parse_args()
    if not a.project.exists():
        sys.exit(f"找不到 {a.project}")
    sys.exit(Pipeline(a.project, a.preview, set(a.outage), a.force).run())


if __name__ == "__main__":
    main()
