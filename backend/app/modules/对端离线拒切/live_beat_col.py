"""现档心跳列 · 读对端心跳，同冻结快照对拍。

三只不许各说各的：冻结快照探针、现档心跳列、守窗闸读的是同一份在线真值。
- 现档心跳列是活灯，是主真值。
- 冻结快照只是照片；照片世代过期就不算数。
- 同世代里照片判离线、现档仍写在线，是拧花（拍错），拒。
- 同世代里照片还亮、现档已经断拍，是照片灯不眨；按现档离线算。
"""

from __future__ import annotations

from app.db import connect, rows


def 集心跳(对端号: str) -> dict | None:
    con = connect()
    r = rows(con, "SELECT * FROM 对端心跳 WHERE 对端号=?", (对端号,))
    con.close()
    return r[0] if r else None


def 取照(对端号: str) -> dict | None:
    con = connect()
    r = rows(
        con,
        "SELECT * FROM 冻结快照 WHERE 对端号=? ORDER BY rowid DESC LIMIT 1",
        (对端号,),
    )
    con.close()
    return r[0] if r else None


def 现档在线(对端号: str) -> bool:
    h = 集心跳(对端号)
    return bool(h and h["在线"] == "在线")


def 判行(h: dict | None, s: dict | None) -> dict:
    """唯一判定入口：现档心跳列为主，同世代冻结快照对拍。"""
    if not h:
        return {
            "判定": "未知",
            "现档在线": False,
            "现档态": "未知",
            "快照在线": s["在线"] if s else None,
            "快照号": s["快照号"] if s else None,
            "快照过期": bool(s),
            "拍错": False,
            "照片滞留": False,
            "一致": True,
            "世代一致": False,
            "心跳世代": 0,
            "心跳戳": 0,
            "断拍次数": 0,
        }
    现 = h["在线"]
    gen = int(h["心跳世代"])
    照 = s["在线"] if s else None
    过期 = bool(s) and int(s["心跳世代"]) != gen
    拍错 = bool(s) and not 过期 and 照 == "离线" and 现 == "在线"
    滞留 = bool(s) and not 过期 and 照 == "在线" and 现 == "离线"
    if 拍错:
        判定 = "拍错"
    elif 现 == "在线":
        判定 = "在线"
    else:
        判定 = "离线"
    return {
        "判定": 判定,
        "现档在线": 现 == "在线",
        "现档态": 现,
        "快照在线": 照,
        "快照号": s["快照号"] if s else None,
        "快照过期": 过期,
        "拍错": 拍错,
        "照片滞留": 滞留,
        "一致": not (拍错 or 滞留),
        "世代一致": not 过期,
        "心跳世代": gen,
        "心跳戳": int(h["心跳戳"]),
        "断拍次数": int(h["断拍次数"]),
    }


def 对拍(对端号: str) -> dict:
    out = 判行(集心跳(对端号), 取照(对端号))
    out.update({"ok": True, "对端号": 对端号})
    return out
