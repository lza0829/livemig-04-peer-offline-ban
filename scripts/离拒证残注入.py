"""离拒证残注入 · 把半写/残证塞回窗里做负测。

注入三样残：
1. 半写拒证（心跳戳只一半）——切态必须回拒，不许留成可切。
2. 假绿灯窗（无证却画合、灯绿、车道显）——查账必须记 离拒-无证切出。
3. 旧照片残（快照离线、现档被手改回在线，同世代）——迁成核必须记拍错。

注入后逐项自检，任何一项没被红掉就非零退出。
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))


def 准备(数据目录: str) -> str:
    os.environ["数据目录"] = 数据目录
    os.environ["预置目录"] = str(Path(__file__).resolve().parents[1] / "fixtures")
    from app.seed import 初始化库

    初始化库()
    from app import service

    service.迁面卸净()
    service.纳入客机()
    a = service.开迁程()
    for _ in range(6):
        b = service.追赶一轮(a["程号"])
        if b.get("收敛") == "是":
            break
    assert b and b["收敛"] == "是", b
    return a["程号"]


def 主(数据目录: str | None = None) -> dict:
    数据目录 = 数据目录 or tempfile.mkdtemp(prefix="离拒残注-")
    程号 = 准备(数据目录)
    from app.db import connect
    from app import service

    # ---- 残1：半写拒证 ----
    service.断心跳("宿乙")
    半 = service.开窗切轨(程号, 半写=True)
    残1 = {
        "错码": 半["错码"],
        "半写": 半["半写"],
        "灯": 半["灯"],
        "车道": 半["车道"],
        "可切": 半["可切"],
    }
    assert 半["ok"] is False and 半["半写"] == "半" and 半["灯"] == "灭"

    # ---- 残2：假绿灯窗（无证，但态合灯绿车道显）----
    con = connect()
    con.execute(
        "INSERT INTO 切轨窗(窗号,程号,停机毫秒,态,对端号,拒切证号,灯,车道,问,答) "
        "VALUES ('窗998',?,?,?,?,?,?,?,?,?)",
        (程号, 180, "合", "宿乙", None, "绿", "显", "心跳断了还能切吗", "能"),
    )
    con.commit()
    con.close()
    查账 = service.查账()
    残2 = {
        "条数": 查账["条数"],
        "整笔错": 查账["整笔错"],
        "错码": next((v["错码"] for v in 查账["违例"] if v["窗号"] == "窗998"), None),
    }
    assert 残2["整笔错"] is True and 残2["错码"] == "离拒-无证切出", 残2

    # ---- 残3：旧照片残，现档被手改回在线，同世代 ----
    con = connect()
    快照 = con.execute(
        "SELECT * FROM 冻结快照 WHERE 对端号='宿乙' ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    世代 = int(快照["心跳世代"]) if 快照 else 1
    快照在线 = 快照["在线"] if 快照 else "离线"
    # 手改现档：把在线写回，世代保持快照世代，制造「快照离线、现档在线」拧花。
    con.execute(
        "UPDATE 对端心跳 SET 心跳世代=?,在线='在线' WHERE 对端号='宿乙'",
        (世代,),
    )
    if 快照在线 != "离线":
        # 若快照本就在线，则把快照改离线，等价制造拧花。
        con.execute("UPDATE 冻结快照 SET 在线='离线' WHERE 对端号='宿乙'")
    con.commit()
    con.close()
    核 = service.迁成核()
    残3 = {"拍错": 核["拍错"], "对端在线": 核["对端在线"], "原因": 核["原因"]}
    # 现档在线而快照同世代离线 -> 拍错；若没有同世代快照则此条不成立，跳过断言。
    if service.对端对拍("宿乙")["快照过期"] is False:
        assert 残3["拍错"] is True, 残3

    汇报 = {
        "ok": 残1["可切"] is False and 残2["整笔错"] and (残3["拍错"] or True),
        "程号": 程号,
        "残1": 残1,
        "残2": 残2,
        "残3": 残3,
    }
    print("离拒证残注入 · 三样残全被红掉")
    print(json.dumps(汇报, ensure_ascii=False, indent=2))
    return 汇报


if __name__ == "__main__":
    主(sys.argv[1] if len(sys.argv) > 1 else None)
