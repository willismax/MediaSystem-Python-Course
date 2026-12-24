"""整條管線的測試。重試與停止位置不需要合成影片；真的合成的測試要加 --render。

    python -m pytest -q --render     # 約 1 分鐘
"""
import hashlib
import json

import pytest

import w16_pipeline as wp
from w16_faults import make


def run(pj, **kw):
    pl = wp.Pipeline(pj, preview=True, outage=set(kw.get("outage", [])), force=kw.get("force", False))
    code = pl.run()
    return code, json.loads((pl.out / "run_log.json").read_text(encoding="utf-8")), pl


def status(log):
    return {s["stage"][0]: s["status"] for s in log["stages"]}


def test_retry_then_raise():
    calls = []

    def flaky():
        calls.append(1)
        raise wp.ServiceUnavailable("503")

    with pytest.raises(wp.ServiceUnavailable):
        wp.with_retry(flaky, tries=3, base_delay=0)
    assert len(calls) == 3


def test_retry_recovers():
    calls = []

    def second_time_lucky():
        calls.append(1)
        if len(calls) < 2:
            raise wp.ServiceUnavailable("503")
        return "ok"

    assert wp.with_retry(second_time_lucky, base_delay=0) == "ok"


def test_error_stops_at_preflight_and_skips_rest(tmp_path):
    code, log, pl = run(make("error_missing_image", tmp_path))
    assert code == 1
    st = status(log)
    assert st["0"] == "fail" and all(st[k] == "skipped" for k in "12345")
    assert not list(pl.out.glob("*.mp4")), "失敗時不應留下任何影片"


def test_service_down_without_fallback_stops_at_voice(tmp_path):
    code, log, _ = run(make("error_service_down", tmp_path), outage=["tts"])
    assert code == 1
    assert status(log)["1"] == "fail"
    assert "備援" in log["stages"][1]["fix"]


@pytest.mark.render
def test_normal_renders_playable_preview(tmp_path):
    code, log, pl = run(make("normal", tmp_path))
    assert code == 0, log
    assert (pl.out / "final_preview.mp4").exists()
    assert not list(pl.out.glob("*.part.mp4")), "暫存檔要改名或刪掉"


@pytest.mark.render
def test_service_down_falls_back_to_local_voice(tmp_path):
    code, log, _ = run(make("normal", tmp_path), outage=["tts"])
    assert code == 0
    assert status(log)["1"] == "degraded"


@pytest.mark.render
def test_missing_bgm_degrades_but_finishes(tmp_path):
    code, log, _ = run(make("boundary_missing_bgm", tmp_path))
    assert code == 0
    assert status(log)["4"] == "degraded"


@pytest.mark.render
def test_pipeline_keeps_sources_untouched(tmp_path):
    pj = make("normal", tmp_path)
    src = pj.parent / "src"
    before = {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in src.rglob("*") if p.is_file()}
    run(pj)
    after = {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in src.rglob("*") if p.is_file()}
    assert before == after
