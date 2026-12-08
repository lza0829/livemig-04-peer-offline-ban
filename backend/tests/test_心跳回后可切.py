from __future__ import annotations

"""心跳恢复后再切为绿；邻端恢复抬不动本端未抽干净的拒证。"""


def test_断后恢复再切为绿(库, 程号):
    库.断心跳("宿乙")
    r1 = 库.开窗切轨(程号)
    assert r1["ok"] is False and r1["拒切证号"]

    库.复心跳("宿乙")
    r2 = 库.开窗切轨(程号)
    assert r2["ok"] is True
    assert r2["灯"] == "绿" and r2["车道"] == "显" and r2["答"] == "能"

    核 = 库.迁成核()
    assert 核["切轨已合"] is True
    assert 核["对端在线"] is True
    assert 核["拍错"] is False

    d = 库.对端认领起卷(程号)
    assert d["ok"] is True
    assert 库.迁成核()["通过"] is True


def test_邻端恢复抬不动本端拒证(库, 程号):
    库.断心跳("宿乙")
    r = 库.开窗切轨(程号)
    证 = r["拒切证号"]
    assert 证

    库.复心跳("宿丙")  # 邻端活了
    # 本端宿乙仍断拍：拒证未抽干净，切轨窗不能因此变绿。
    assert 库.心跳档("宿乙")["peer_off_ok"] is False
    assert 库.心跳档("宿乙")["peer_off_torn"] is True
    assert any(c["证号"] == 证 for c in 库.证列("宿乙"))
    assert all(w["灯"] != "绿" for w in 库.总览()["切轨"] if w["对端号"] == "宿乙")


def test_断拍数可单独导出(库, 程号):
    库.断心跳("宿乙")
    out = 库.断拍导出()
    assert out["ok"] is True
    行 = [r for r in out["断拍"] if r["对端号"] == "宿乙"][0]
    assert 行["断拍次数"] >= 1
    assert 行["在线"] == "离线"
