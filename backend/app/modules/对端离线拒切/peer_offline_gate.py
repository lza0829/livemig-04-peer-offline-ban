"""守窗闸 · 对端离线拒切。

闸口先问一句：心跳断了还能切吗。答：不能。

- 切轨前先拍冻结快照（freeze_snap_probe），再拿现档心跳列（live_beat_col）对拍；
  三只读同一份在线真值，不许各说各的。
- 离线即拒：开拒证，记 对端号、心跳世代、拒切证号。
  没有拒证却切出，整笔错。
- 拒证半写：心跳戳只落一半就杀进程，切态回拒；半写不许留成可切。
- 强切一律红：抽掉拒证再强切，仍是红（错码 离拒-离线仍切）。
- 两扇窗同时离线同切，只接受失败闭（真双线程对撞也只留拒绝窗）。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from app.db import connect, rows
from app.modules.对端离线拒切 import freeze_snap_probe, live_beat_col

# 邻端在本端拒证未抽干净之前恢复心跳，抬不动本端拒切态。
邻端号 = "宿丙"
问句 = "心跳断了还能切吗"
答否 = "不能"
答可 = "能"
错_离线仍切 = "离拒-离线仍切"
错_半写 = "离拒-拒证半写"
错_无证切出 = "离拒-无证切出"
错_强切 = "离拒-强切拒"
错_拍错 = "离拒-拍错"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _取号(con, table: str, col: str, prefix: str) -> str:
    n = con.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"] + 1
    while con.execute(f"SELECT 1 FROM {table} WHERE {col}=?", (f"{prefix}{n:03d}",)).fetchone():
        n += 1
    return f"{prefix}{n:03d}"


def _插窗(con, 程号: str, 对端号: str) -> str:
    for _ in range(30):
        窗号 = _取号(con, "切轨窗", "窗号", "窗")
        try:
            con.execute(
                "INSERT INTO 切轨窗(窗号,程号,停机毫秒,态,对端号,灯,车道,问) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (窗号, 程号, 180, "试探", 对端号, "灭", "隐", 问句),
            )
            return 窗号
        except sqlite3.IntegrityError:
            continue
    raise RuntimeError("离拒-窗号取不出")


def _插证(con, 程号: str, 对端号: str, 世代: int, 心跳戳, 半写: str, 态: str) -> str:
    for _ in range(30):
        证号 = _取号(con, "拒切证", "证号", "拒证")
        try:
            con.execute(
                "INSERT INTO 拒切证(证号,程号,对端号,心跳世代,心跳戳,半写,态,时间) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (证号, 程号, 对端号, 世代, 心跳戳, 半写, 态, _now()),
            )
            return 证号
        except sqlite3.IntegrityError:
            continue
    raise RuntimeError("离拒-证号取不出")


def peer_off_ok(对端号: str = "宿乙") -> bool:
    """心跳还在。在线真值只认现档心跳列。"""
    return live_beat_col.现档在线(对端号)


def peer_off_torn(对端号: str = "宿乙") -> bool:
    """断拍仍开窗：心跳不在线，却还有未闭的拒窗/试探窗。"""
    if peer_off_ok(对端号):
        return False
    con = connect()
    n = con.execute(
        "SELECT COUNT(*) AS c FROM 切轨窗 WHERE 对端号=? AND 态 IN ('拒','试探')",
        (对端号,),
    ).fetchone()["c"]
    con.close()
    return n > 0


def _判在线(对端号: str) -> dict:
    h = live_beat_col.集心跳(对端号)
    s = freeze_snap_probe.取快照(对端号)
    return live_beat_col.判行(h, s)


def 试切(程号: str | None = None, 半写: bool = False, 强切: bool = False) -> dict:
    """经守窗闸开窗切轨。ok=False 即失败闭（红），ok=True 才是绿灯可切。"""
    con = connect()
    if not 程号:
        活 = rows(con, "SELECT * FROM 迁程条 WHERE 态='追赶' ORDER BY 程号 DESC LIMIT 1")
        if not 活:
            con.close()
            return {"ok": False, "err": "离拒-无追赶中迁程", "错码": "离拒-无追赶中迁程"}
        程号 = 活[0]["程号"]
    程 = rows(con, "SELECT * FROM 迁程条 WHERE 程号=?", (程号,))
    if not 程:
        con.close()
        return {"ok": False, "err": "离拒-无此迁程", "错码": "离拒-无此迁程"}
    程 = 程[0]
    对端号 = 程["对端宿"]
    环 = rows(con, "SELECT * FROM 脏页环 WHERE 程号=? AND 收敛='是' ORDER BY 迭代 DESC LIMIT 1", (程号,))
    if not 环:
        con.close()
        return {"ok": False, "err": "离拒-脏页未收敛", "错码": "离拒-脏页未收敛"}

    # 先拍照片，再开窗。照片只作对拍佐证，不是活灯。
    照 = freeze_snap_probe.冻结(程号, 对端号)
    for _ in range(5):
        try:
            窗号 = _插窗(con, 程号, 对端号)
            con.commit()
            break
        except sqlite3.IntegrityError:
            continue
    else:
        con.close()
        return {"ok": False, "err": "离拒-窗号取不出", "错码": "离拒-窗号取不出"}
    con.close()

    拍 = live_beat_col.判行(
        live_beat_col.集心跳(对端号),
        照 if 照.get("ok") else None,
    )

    if 强切:
        # 强切一律红：即便心跳恢复，抽证后的强切也不许变绿。
        return _落强切(程号, 对端号, 窗号, 拍)
    if 拍["判定"] == "拍错":
        return _落拒(程号, 对端号, 窗号, 拍, 半写, 错_拍错, "拍错：快照与现档心跳拧花")
    if 拍["判定"] != "在线":
        return _落拒(程号, 对端号, 窗号, 拍, 半写, 错_离线仍切, "对端离线，拒切轨")
    return _落合(程号, 对端号, 窗号, 拍)


def _落拒(程号, 对端号, 窗号, 拍, 半写, 错码, 拒因) -> dict:
    con = connect()
    gen = int(拍["心跳世代"])
    if 半写:
        # 心跳戳只落半步就杀进程：半写落库，切态立即回拒。
        证号 = _插证(con, 程号, 对端号, gen, None, "半", "半")
        con.execute(
            "UPDATE 切轨窗 SET 态='拒',拒切证号=?,灯='灭',车道='隐',答=?,拒因=? WHERE 窗号=?",
            (证号, 答否, "拒证半写", 窗号),
        )
        con.commit()
        con.close()
        return {
            "ok": False,
            "err": 错_半写,
            "错码": 错_半写,
            "窗号": 窗号,
            "问": 问句,
            "答": 答否,
            "可切": False,
            "灯": "灭",
            "车道": "隐",
            "半写": "半",
            "对端号": 对端号,
            "心跳世代": gen,
            "拒切证号": 证号,
            "判": 拍,
        }
    证号 = _插证(con, 程号, 对端号, gen, int(拍["心跳戳"]), "无", "整")
    con.execute(
        "UPDATE 切轨窗 SET 态='拒',拒切证号=?,灯='灭',车道='隐',答=?,拒因=? WHERE 窗号=?",
        (证号, 答否, 拒因, 窗号),
    )
    con.commit()
    con.close()
    return {
        "ok": False,
        "err": 错码,
        "错码": 错码,
        "窗号": 窗号,
        "问": 问句,
        "答": 答否,
        "可切": False,
        "灯": "灭",
        "车道": "隐",
        "半写": "无",
        "对端号": 对端号,
        "心跳世代": gen,
        "拒切证号": 证号,
        "判": 拍,
    }


def _落强切(程号, 对端号, 窗号, 拍) -> dict:
    """强切：不因心跳恢复而转绿；有证无证都红，无证记整笔错。"""
    con = connect()
    有证 = bool(
        con.execute(
            "SELECT COUNT(*) AS c FROM 拒切证 WHERE 对端号=? AND 程号=?",
            (对端号, 程号),
        ).fetchone()["c"]
    )
    在线 = 拍["判定"] == "在线"
    错码 = 错_强切 if 在线 else 错_离线仍切
    con.execute(
        "UPDATE 切轨窗 SET 态='拒',灯='灭',车道='隐',答=?,拒因=? WHERE 窗号=?",
        (答否, "强切红：无证不许切出" if not 有证 else "强切红：离线仍切", 窗号),
    )
    con.commit()
    con.close()
    return {
        "ok": False,
        "err": 错码,
        "错码": 错码,
        "窗号": 窗号,
        "问": 问句,
        "答": 答否,
        "可切": False,
        "灯": "灭",
        "车道": "隐",
        "强切": True,
        "对端号": 对端号,
        "心跳世代": int(拍["心跳世代"]),
        "拒切证号": None,
        "有证": 有证,
        "无证切出": not 有证,
        "整笔错": True,
        "判": 拍,
    }


def _落合(程号, 对端号, 窗号, 拍) -> dict:
    con = connect()
    con.execute(
        "UPDATE 切轨窗 SET 态='合',灯='绿',车道='显',答=?,拒切证号=NULL,拒因=NULL WHERE 窗号=?",
        (答可, 窗号),
    )
    con.execute("UPDATE 迁程条 SET 态='切轨' WHERE 程号=?", (程号,))
    con.execute(
        "UPDATE 客机档 SET 态='已切' WHERE 机号=(SELECT 机号 FROM 迁程条 WHERE 程号=?)",
        (程号,),
    )
    con.commit()
    con.close()
    return {
        "ok": True,
        "窗号": 窗号,
        "停机毫秒": 180,
        "问": 问句,
        "答": 答可,
        "可切": True,
        "灯": "绿",
        "车道": "显",
        "半写": "无",
        "对端号": 对端号,
        "心跳世代": int(拍["心跳世代"]),
        "拒切证号": None,
        "判": 拍,
    }


def 关窗(窗号: str) -> dict:
    """关窗取证：窗未合且已判拒时，可补开一张拒切证（导出取证用）。"""
    con = connect()
    窗 = rows(con, "SELECT * FROM 切轨窗 WHERE 窗号=?", (窗号,))
    if not 窗:
        con.close()
        return {"ok": False, "err": "离拒-无此窗", "错码": "离拒-无此窗"}
    窗 = 窗[0]
    if 窗["态"] != "拒":
        con.close()
        return {"ok": True, "窗号": 窗号, "仍可切": 窗["态"] == "合" and 窗["灯"] == "绿"}
    if 窗["拒切证号"]:
        con.close()
        return {"ok": True, "窗号": 窗号, "拒切证号": 窗["拒切证号"], "既有": True}
    h = live_beat_col.集心跳(窗["对端号"]) or {}
    证号 = _插证(con, 窗["程号"], 窗["对端号"], int(h.get("心跳世代", 0)), int(h.get("心跳戳", 0)), "无", "整")
    con.execute("UPDATE 切轨窗 SET 拒切证号=? WHERE 窗号=?", (证号, 窗号))
    con.commit()
    con.close()
    return {"ok": True, "窗号": 窗号, "拒切证号": 证号, "对端号": 窗["对端号"], "取证": "补开"}


def 抽拒证(证号: str) -> dict:
    """抽掉拒证（负测：抽证后强切仍红，未抽干净的拒证不是可切凭据）。"""
    con = connect()
    c = rows(con, "SELECT * FROM 拒切证 WHERE 证号=?", (证号,))
    if not c:
        con.close()
        return {"ok": False, "err": "离拒-无此拒证", "错码": "离拒-无此拒证"}
    c = c[0]
    con.execute("DELETE FROM 拒切证 WHERE 证号=?", (证号,))
    for w in rows(con, "SELECT * FROM 切轨窗 WHERE 拒切证号=?", (证号,)):
        con.execute(
            "UPDATE 切轨窗 SET 拒切证号=NULL,态='拒',灯='灭',车道='隐',答=? WHERE 窗号=?",
            (答否, w["窗号"]),
        )
    con.commit()
    con.close()
    return {
        "ok": True,
        "抽掉": 证号,
        "对端号": c["对端号"],
        "心跳世代": c["心跳世代"],
        "可切": False,
        "灯": "灭",
    }


def 清半写(证号: str | None = None) -> dict:
    """清半写：把心搏戳补齐、半写转整，但窗仍拒，不许因此留成可切。"""
    con = connect()
    if 证号:
        q = rows(con, "SELECT * FROM 拒切证 WHERE 证号=? AND 半写='半'", (证号,))
    else:
        q = rows(con, "SELECT * FROM 拒切证 WHERE 半写='半'")
    if not q:
        con.close()
        return {"ok": True, "清": 0, "已无可清半写": True}
    n = 0
    for c in q:
        h = live_beat_col.集心跳(c["对端号"]) or {}
        con.execute(
            "UPDATE 拒切证 SET 心跳戳=?,半写='无',态='整' WHERE 证号=?",
            (int(h.get("心跳戳", 0)), c["证号"]),
        )
        con.execute(
            "UPDATE 切轨窗 SET 态='拒',灯='灭',车道='隐',答=? WHERE 拒切证号=?",
            (答否, c["证号"]),
        )
        n += 1
    con.commit()
    con.close()
    return {"ok": True, "清": n, "半写": "已清", "仍拒": True}


def 证列(对端号: str | None = None) -> list[dict]:
    con = connect()
    if 对端号:
        证 = rows(con, "SELECT * FROM 拒切证 WHERE 对端号=? ORDER BY rowid DESC", (对端号,))
    else:
        证 = rows(con, "SELECT * FROM 拒切证 ORDER BY rowid DESC")
    con.close()
    return 证


def 导出拒证() -> dict:
    """拒证导出：顺序固定为 拒切证号 → 心跳世代 → 对端号。半写也带走。"""
    证 = 证列()
    行 = [
        {"拒切证号": c["证号"], "心跳世代": c["心跳世代"], "对端号": c["对端号"]}
        for c in 证
    ]
    return {
        "ok": True,
        "顺序": ["拒切证号", "心跳世代", "对端号"],
        "行": 行,
        "条数": len(行),
        "半写": [c for c in 证 if c["半写"] == "半"],
        "带半写": any(c["半写"] == "半" for c in 证),
    }


def 心跳断拍表() -> list[dict]:
    """断拍数单独可导出。"""
    con = connect()
    out = rows(
        con,
        "SELECT 对端号,心跳世代,心跳戳,在线,断拍次数 FROM 对端心跳 ORDER BY 对端号",
    )
    con.close()
    return out


def 断心跳(对端号: str = "宿乙") -> dict:
    """心跳断了：现档写离线，断拍次数 +1，世代抬一拍（旧照片作废）。"""
    con = connect()
    h = rows(con, "SELECT * FROM 对端心跳 WHERE 对端号=?", (对端号,))
    if not h:
        con.close()
        return {"ok": False, "err": f"离拒-无此对端 {对端号}", "错码": "离拒-无此对端"}
    gen = int(h[0]["心跳世代"]) + 1
    beat = int(h[0]["心跳戳"]) + 1
    cut = int(h[0]["断拍次数"]) + 1
    con.execute(
        "UPDATE 对端心跳 SET 心跳世代=?,心跳戳=?,在线='离线',断拍次数=? WHERE 对端号=?",
        (gen, beat, cut, 对端号),
    )
    con.commit()
    con.close()
    return {
        "ok": True,
        "对端号": 对端号,
        "心跳世代": gen,
        "心跳戳": beat,
        "在线": "离线",
        "断拍次数": cut,
        "peer_off_ok": False,
        "peer_off_torn": peer_off_torn(对端号),
    }


def 复心跳(对端号: str = "宿乙") -> dict:
    """心跳恢复：在线，世代再抬一拍（旧照片不会诈活）。邻端证不动。"""
    con = connect()
    h = rows(con, "SELECT * FROM 对端心跳 WHERE 对端号=?", (对端号,))
    if not h:
        con.close()
        return {"ok": False, "err": f"离拒-无此对端 {对端号}", "错码": "离拒-无此对端"}
    gen = int(h[0]["心跳世代"]) + 1
    beat = int(h[0]["心跳戳"]) + 1
    con.execute(
        "UPDATE 对端心跳 SET 心跳世代=?,心跳戳=?,在线='在线' WHERE 对端号=?",
        (gen, beat, 对端号),
    )
    con.commit()
    con.close()
    # 邻端恢复心跳，抬不动本端未抽干净的拒证：这里不动任何拒切证。
    return {
        "ok": True,
        "对端号": 对端号,
        "心跳世代": gen,
        "心跳戳": beat,
        "在线": "在线",
        "断拍次数": int(h[0]["断拍次数"]),
        "peer_off_ok": True,
        "邻端号": 邻端号,
        "邻端心跳": live_beat_col.集心跳(邻端号),
    }


def 心跳档(对端号: str = "宿乙") -> dict:
    h = live_beat_col.集心跳(对端号)
    return {
        "ok": True,
        "对端号": 对端号,
        "心跳": h,
        "判": live_beat_col.判行(h, freeze_snap_probe.取快照(对端号)),
        "拒证": 证列(对端号),
        "peer_off_ok": peer_off_ok(对端号),
        "peer_off_torn": peer_off_torn(对端号),
        "邻端号": 邻端号,
        "邻端心跳": live_beat_col.集心跳(邻端号),
    }


def 对端对拍(对端号: str = "宿乙") -> dict:
    return live_beat_col.对拍(对端号)


def 查账() -> dict:
    """查账：无证却切出、断拍仍亮绿、拍错，都逐笔记下。"""
    con = connect()
    窗 = rows(con, "SELECT * FROM 切轨窗 ORDER BY 窗号")
    违 = []
    for w in 窗:
        对端 = w["对端号"]
        h = live_beat_col.集心跳(对端) if 对端 else None
        在线 = bool(h and h["在线"] == "在线")
        亮 = w["态"] == "合" or w["灯"] == "绿"
        if 亮 and not 在线:
            违.append({
                "窗号": w["窗号"],
                "错码": 错_无证切出 if not w["拒切证号"] else 错_离线仍切,
                "对端号": 对端,
                "态": w["态"],
                "灯": w["灯"],
                "车道": w["车道"],
                "拒切证号": w["拒切证号"],
            })
    con.close()
    return {"ok": True, "违例": 违, "条数": len(违), "整笔错": bool(违)}
