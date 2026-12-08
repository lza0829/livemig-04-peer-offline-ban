"""冻结快照探针 · 留对端在线真值（只是照片，不是活灯）。

切轨前把对端心跳拍成一张冻结快照；切轨时拿快照跟现档心跳列对拍。
照片灯不眨眼的那几拍里，不许拿它当心跳还在。
"""

from __future__ import annotations

from datetime import datetime

from app.db import connect, rows


def 冻结(程号: str, 对端号: str) -> dict:
    """把当前对端心跳冻结成快照。双线程同拍时靠重试保证快照号不撞。"""
    con = connect()
    心 = rows(con, "SELECT * FROM 对端心跳 WHERE 对端号=?", (对端号,))
    if not 心:
        con.close()
        return {"ok": False, "err": f"离拒-无此对端 {对端号}"}
    h = 心[0]
    for _ in range(60):
        n = con.execute("SELECT COUNT(*) AS c FROM 冻结快照").fetchone()["c"] + 1
        快照号 = f"照{n:03d}"
        try:
            con.execute(
                "INSERT INTO 冻结快照(快照号,程号,对端号,心跳世代,心跳戳,在线,时间) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    快照号,
                    程号,
                    对端号,
                    int(h["心跳世代"]),
                    int(h["心跳戳"]),
                    h["在线"],
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            con.commit()
            break
        except Exception:
            con.rollback()
            continue
    else:
        con.close()
        return {"ok": False, "err": "离拒-快照号取不出"}
    out = {
        "ok": True,
        "快照号": 快照号,
        "程号": 程号,
        "对端号": 对端号,
        "心跳世代": int(h["心跳世代"]),
        "心跳戳": int(h["心跳戳"]),
        "在线": h["在线"],
    }
    con.close()
    return out


def 取快照(对端号: str) -> dict | None:
    con = connect()
    r = rows(
        con,
        "SELECT * FROM 冻结快照 WHERE 对端号=? ORDER BY rowid DESC LIMIT 1",
        (对端号,),
    )
    con.close()
    return r[0] if r else None


def 探快照在线(对端号: str) -> str | None:
    照 = 取快照(对端号)
    return 照["在线"] if 照 else None
