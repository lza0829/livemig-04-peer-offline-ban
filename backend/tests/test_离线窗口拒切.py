from __future__ import annotations

"""对端离线窗口拒切：断心跳后切轨窗必须红，拒证带 对端号/心跳世代/拒切证号。"""


def test_断心跳后切轨窗拒(库, 程号):
    assert 库.断心跳("宿乙")["ok"] is True
    r = 库.开窗切轨(程号)
    assert r["ok"] is False
    assert r["错码"] == "离拒-离线仍切"
    assert r["灯"] == "灭"
    assert r["车道"] == "隐"
    assert r["问"] == "心跳断了还能切吗"
    assert r["答"] == "不能"
    # 没有拒证不许留成可切：窗态必须是拒，绿灯禁亮。
    assert r["拒切证号"]
    assert r["对端号"] == "宿乙"
    assert isinstance(r["心跳世代"], int)


def test_拒证导出顺序固定(库, 程号):
    库.断心跳("宿乙")
    r = 库.开窗切轨(程号)
    exp = 库.导出拒证()
    assert exp["顺序"] == ["拒切证号", "心跳世代", "对端号"]
    assert exp["条数"] >= 1
    行 = exp["行"][0]
    assert list(行.keys()) == ["拒切证号", "心跳世代", "对端号"]
    assert 行["拒切证号"] == r["拒切证号"]
    assert 行["对端号"] == "宿乙"


def test_离线时认领席空等(库, 程号):
    库.断心跳("宿乙")
    库.开窗切轨(程号)
    d = 库.对端认领起卷(程号)
    assert d["ok"] is False
    assert "认领席空等" in d["err"] or "未合" in d["err"]


def test_切轨窗绿而现档离线算拍错(库, 程号):
    """强写一扇绿灯窗、对端仍断拍：迁成核必须写拍错，不能把对端写成在线。"""
    from app.db import connect

    con = connect()
    con.execute(
        "INSERT INTO 切轨窗(窗号,程号,停机毫秒,态,对端号,拒切证号,灯,车道,问,答) "
        "VALUES ('窗999',?,?,?,?,?,?,?,?,?)",
        (程号, 180, "合", "宿乙", None, "绿", "显", "心跳断了还能切吗", "能"),
    )
    con.commit()
    con.close()
    库.断心跳("宿乙")
    核 = 库.迁成核()
    assert 核["拍错"] is True
    assert 核["通过"] is False
    assert 核["对端在线"] is False
    assert "拍错" in 核["原因"]
    # 查账必须逐笔记下这扇假可切窗。
    z = 库.查账()
    assert z["整笔错"] is True
    assert any(v["窗号"] == "窗999" for v in z["违例"])
