from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("预置目录", str(ROOT / "fixtures"))


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    monkeypatch.setenv("数据目录", str(tmp_path / "data"))
    monkeypatch.setenv("预置目录", str(ROOT / "fixtures"))
    from app.seed import 初始化库

    初始化库()
    from app import service

    service.迁面卸净()
    service.纳入客机()
    return service


@pytest.fixture()
def 程号(库):
    a = 库.开迁程()
    b = None
    for _ in range(6):
        b = 库.追赶一轮(a["程号"])
        if b.get("收敛") == "是":
            break
    assert b and b["收敛"] == "是"
    return a["程号"]
