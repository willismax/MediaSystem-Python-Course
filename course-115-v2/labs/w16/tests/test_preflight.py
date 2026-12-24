"""三類測試：正常、邊界、錯誤。只跑前置檢查，全部加起來不到 5 秒。

    cd course-115-v2/labs/w16
    python -m pytest -q
"""
import hashlib

import pytest

from w16_faults import make
from w16_preflight import check_project


@pytest.fixture
def project(tmp_path):
    """做出指定情境的專案，回傳 project.json 路徑。每個測試都有自己的資料夾，互不干擾。"""
    return lambda name: make(name, tmp_path)


# ---------- 正常 ----------
def test_normal_has_no_errors(project):
    rep = check_project(project("normal"))
    assert rep.errors == []


def test_normal_reports_low_resolution_image(project):
    # 示範素材裡那張貓只有 451×300：可以合成，但要提醒
    rep = check_project(project("normal"))
    assert "LOW_RES" in rep.codes("warning")


# ---------- 邊界：可以完成，但要有警告 ----------
@pytest.mark.parametrize("name, code", [
    ("boundary_panorama", "EXTREME_CROP"),
    ("boundary_voice_near_end", "VOICE_NEAR_END"),
    ("boundary_long_subtitle", "SUB_TOO_MANY_LINES"),
    ("boundary_missing_bgm", "MISSING_BGM"),
])
def test_boundary_warns_but_does_not_block(project, name, code):
    rep = check_project(project(name))
    assert rep.errors == [], [i.msg for i in rep.errors]
    assert code in rep.codes("warning")


# ---------- 錯誤：要擋下來，而且訊息要能用 ----------
@pytest.mark.parametrize("name, code", [
    ("error_missing_image", "MISSING_ASSET"),
    ("error_unsupported_format", "UNSUPPORTED_FORMAT"),
    ("error_renamed_file", "BROKEN_IMAGE"),
    ("error_windows_path", "BAD_PATH"),
    ("error_voice_too_long", "VOICE_TOO_LONG"),
    ("error_timeline_overlap", "TIMELINE_OVERLAP"),
    ("error_output_into_source", "OUTPUT_OVERWRITES_SOURCE"),
])
def test_error_is_caught_with_actionable_message(project, name, code):
    rep = check_project(project(name))
    hit = [i for i in rep.errors if i.code == code]
    assert hit, f"應該抓到 {code}，實際：{sorted(rep.codes())}"
    for i in hit:
        assert i.where, "要說在哪裡"
        assert i.fix, "要說怎麼修"


def test_error_message_names_the_file(project):
    rep = check_project(project("error_missing_image"))
    assert any("PHOTO002_coffee_v2.jpg" in i.msg for i in rep.errors)


def test_all_errors_listed_at_once(project, tmp_path):
    # 同時有兩個錯誤時，要一次列完，不是修一個才看到下一個
    pj = project("error_missing_image")
    from w16_faults import edit_timeline
    edit_timeline(pj, lambda rows: rows[2].update(start="9.0"))
    codes = check_project(pj).codes("error")
    assert {"MISSING_ASSET", "TIMELINE_OVERLAP"} <= codes


def test_missing_project_file(tmp_path):
    rep = check_project(tmp_path / "nope.json")
    assert rep.codes("error") == {"NO_PROJECT"}


def test_preflight_never_modifies_sources(project):
    pj = project("normal")
    src = pj.parent / "src"
    before = {p: hashlib.md5(p.read_bytes()).hexdigest() for p in src.rglob("*") if p.is_file()}
    check_project(pj)
    after = {p: hashlib.md5(p.read_bytes()).hexdigest() for p in src.rglob("*") if p.is_file()}
    assert before == after
