"""双窗离线同切 · 真双线程对撞。

两扇切轨窗在离线态同一时刻并发开窗。守窗闸要求：只接受失败闭——
两笔都必须 ok=False、灯灭、车道隐，且各落一张拒证；不许任何一笔切出绿灯。
"""

from __future__ import annotations

import os
import sys
import threading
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
    import tempfile

    数据目录 = 数据目录 or tempfile.mkdtemp(prefix="离拒双窗-")
    程号 = 准备(数据目录)
    from app import service

    service.断心跳("宿乙")

    栅 = threading.Barrier(2)
    结果: dict[str, dict] = {}

    def 切(键: str):
        栅.wait()
        结果[键] = service.开窗切轨(程号)

    甲 = threading.Thread(target=切, args=("甲",))
    乙 = threading.Thread(target=切, args=("乙",))
    甲.start()
    乙.start()
    甲.join()
    乙.join()

    assert len(结果) == 2
    全失败 = all(r["ok"] is False for r in 结果.values())
    全红 = all(r["灯"] == "灭" and r["车道"] == "隐" and r["可切"] is False for r in 结果.values())
    证号各一 = all(r.get("拒切证号") for r in 结果.values())
    窗号不同 = len({r["窗号"] for r in 结果.values()}) == 2

    查账 = service.查账()
    汇报 = {
        "ok": bool(全失败 and 全红 and 证号各一 and 窗号不同 and 查账["整笔错"] is False),
        "程号": 程号,
        "结果": 结果,
        "全失败闭": 全失败,
        "全红": 全红,
        "证号各一": 证号各一,
        "窗号不同": 窗号不同,
        "查账违例": 查账["条数"],
        "拒证": service.导出拒证()["行"],
    }
    if not 汇报["ok"]:
        raise SystemExit(f"双窗离线同切未全闭：{汇报}")
    print("双窗离线同切 · 只接受失败闭")
    for 键, r in 结果.items():
        print(f"  窗{键}: {r['窗号']} ok={r['ok']} 灯={r['灯']} 车道={r['车道']} 证={r['拒切证号']}")
    print(f"  拒证导出: {汇报['拒证']}")
    return 汇报


if __name__ == "__main__":
    主(sys.argv[1] if len(sys.argv) > 1 else None)
