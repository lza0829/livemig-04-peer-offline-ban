from __future__ import annotations

"""抽掉拒证再强切为红；无证切出整笔错。"""


def test_抽证后强切仍红(库, 程号):
    库.断心跳("宿乙")
    r1 = 库.开窗切轨(程号)
    证 = r1["拒切证号"]
    assert 证

    a = 库.抽拒证(证)
    assert a["ok"] is True and a["灯"] == "灭" and a["可切"] is False

    # 即便心跳恢复，强切也不许变绿。
    库.复心跳("宿乙")
    r2 = 库.开窗切轨(程号, 强切=True)
    assert r2["ok"] is False
    assert r2["灯"] == "灭" and r2["车道"] == "隐"
    assert r2["整笔错"] is True
    assert r2["无证切出"] is True


def test_强切离线仍红(库, 程号):
    库.断心跳("宿乙")
    r = 库.开窗切轨(程号, 强切=True)
    assert r["ok"] is False
    assert r["错码"] == "离拒-离线仍切"
    assert r["灯"] == "灭"
    assert r["整笔错"] is True
