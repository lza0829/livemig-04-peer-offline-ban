from __future__ import annotations

"""拒证半写：心跳戳只落一半就杀进程，切态回拒；半写不许留成可切。"""


def test_半写落库且切态回拒(库, 程号):
    库.断心跳("宿乙")
    r = 库.开窗切轨(程号, 半写=True)
    assert r["ok"] is False
    assert r["错码"] == "离拒-拒证半写"
    assert r["半写"] == "半"
    assert r["灯"] == "灭" and r["车道"] == "隐"

    证 = [c for c in 库.证列("宿乙") if c["证号"] == r["拒切证号"]][0]
    assert 证["半写"] == "半"
    assert 证["心跳戳"] in (None, "")
    assert 证["态"] == "半"

    窗 = [w for w in 库.总览()["切轨"] if w["窗号"] == r["窗号"]][0]
    assert 窗["态"] == "拒" and 窗["灯"] == "灭"
    # 半写不许留成可切。
    assert 库.迁成核()["可切"] is False


def test_半写仍可导出带走(库, 程号):
    库.断心跳("宿乙")
    库.开窗切轨(程号, 半写=True)
    exp = 库.导出拒证()
    assert exp["带半写"] is True
    assert len(exp["半写"]) >= 1
    assert list(exp["行"][0].keys()) == ["拒切证号", "心跳世代", "对端号"]


def test_清半写后仍拒不可切(库, 程号):
    库.断心跳("宿乙")
    r = 库.开窗切轨(程号, 半写=True)
    c = 库.清半写(r["拒切证号"])
    assert c["ok"] is True and c["清"] >= 1
    assert c["仍拒"] is True

    证 = [x for x in 库.证列("宿乙") if x["证号"] == r["拒切证号"]][0]
    assert 证["半写"] == "无" and 证["态"] == "整"
    # 清半写不是抽证：窗仍是拒，绿灯不亮。
    assert 库.迁成核()["可切"] is False
    窗 = [w for w in 库.总览()["切轨"] if w["窗号"] == r["窗号"]][0]
    assert 窗["态"] == "拒" and 窗["灯"] == "灭"
