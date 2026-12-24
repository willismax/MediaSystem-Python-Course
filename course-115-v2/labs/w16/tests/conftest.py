import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "w15"))


def pytest_addoption(parser):
    parser.addoption("--render", action="store_true", help="也跑真的合成影片的測試（每個約 15 秒）")


def pytest_configure(config):
    config.addinivalue_line("markers", "render: 會真的呼叫 MoviePy／FFmpeg 合成影片")


def pytest_collection_modifyitems(config, items):
    import pytest
    if config.getoption("--render"):
        return
    skip = pytest.mark.skip(reason="加上 --render 才跑合成測試")
    for it in items:
        if "render" in it.keywords:
            it.add_marker(skip)
