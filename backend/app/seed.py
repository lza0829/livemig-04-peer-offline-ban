from __future__ import annotations

import os
from pathlib import Path

from app.db import connect, data_dir


DDL = """
CREATE TABLE IF NOT EXISTS 元(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS 客机档(
  机号 TEXT PRIMARY KEY, 名文 TEXT, 内存页估 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 迁程条(
  程号 TEXT PRIMARY KEY, 机号 TEXT, 源宿 TEXT, 对端宿 TEXT, 世代 INTEGER, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 预拷流水(
  流水号 TEXT PRIMARY KEY, 程号 TEXT, 轮次 INTEGER, 页数 INTEGER, 字节估 INTEGER
);
CREATE TABLE IF NOT EXISTS 脏页环(
  环号 TEXT PRIMARY KEY, 程号 TEXT, 迭代 INTEGER, 脏页数 INTEGER, 收敛 TEXT
);
CREATE TABLE IF NOT EXISTS 切轨窗(
  窗号 TEXT PRIMARY KEY, 程号 TEXT, 停机毫秒 INTEGER, 态 TEXT,
  对端号 TEXT, 拒切证号 TEXT, 灯 TEXT, 车道 TEXT, 问 TEXT, 答 TEXT, 拒因 TEXT
);
CREATE TABLE IF NOT EXISTS 认领席(
  席号 TEXT PRIMARY KEY, 程号 TEXT, 对端卷号 TEXT, 态 TEXT
);
CREATE TABLE IF NOT EXISTS 页差帘(
  帘号 TEXT PRIMARY KEY, 程号 TEXT, 源页账 INTEGER, 对端页账 INTEGER, 差数 INTEGER
);
CREATE TABLE IF NOT EXISTS 空桩名录(名 TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS 对端心跳(
  对端号 TEXT PRIMARY KEY, 心跳世代 INTEGER, 心跳戳 INTEGER,
  在线 TEXT, 断拍次数 INTEGER
);
CREATE TABLE IF NOT EXISTS 冻结快照(
  快照号 TEXT PRIMARY KEY, 程号 TEXT, 对端号 TEXT,
  心跳世代 INTEGER, 心跳戳 INTEGER, 在线 TEXT, 时间 TEXT
);
CREATE TABLE IF NOT EXISTS 拒切证(
  证号 TEXT PRIMARY KEY, 程号 TEXT, 对端号 TEXT,
  心跳世代 INTEGER, 心跳戳 INTEGER, 半写 TEXT, 态 TEXT, 时间 TEXT
);
"""


# 旧库补列：切轨窗在早期版本只有窗号/程号/停机毫秒/态。
_切轨窗补列 = {
    "对端号": "TEXT",
    "拒切证号": "TEXT",
    "灯": "TEXT",
    "车道": "TEXT",
    "问": "TEXT",
    "答": "TEXT",
    "拒因": "TEXT",
}


def _补列(con) -> None:
    cols = {r["name"] for r in con.execute("PRAGMA table_info(切轨窗)").fetchall()}
    for name, decl in _切轨窗补列.items():
        if name not in cols:
            con.execute(f"ALTER TABLE 切轨窗 ADD COLUMN {name} {decl}")


def 预置目录() -> Path:
    return Path(os.environ.get("预置目录", str(Path(__file__).resolve().parents[2] / "fixtures")))


def 初始化库() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(DDL)
    _补列(con)
    for name in [
        "预拷半截回滚", "同机幂等开迁", "双程争机互斥", "跨宿架构禁迁",
        "迁程世代钉", "脏页顶格拒追", "追赶超时作废", "页账哈希核", "只读迁程禁改",
        "序轮空洞搁置", "忙点停机拒切", "邻机禁借页", "预拷半截收口", "维护冻迁写",
        "内存页容量钉", "封印拒开迁", "机迁卷位", "悬空对端收口", "预拷切轨热切",
        "入口宿钉闸", "同票迁核",
    ]:
        con.execute("INSERT OR IGNORE INTO 空桩名录(名) VALUES (?)", (name,))
    con.execute("INSERT OR IGNORE INTO 元(键,值) VALUES ('迁面世代','0')")
    # seed 写对端号和断拍次数：本端可切的第一个对端宿乙，邻端宿丙。
    for 对端号 in ("宿乙", "宿丙"):
        con.execute(
            "INSERT OR IGNORE INTO 对端心跳(对端号,心跳世代,心跳戳,在线,断拍次数) VALUES (?,?,?,?,?)",
            (对端号, 1, 1, "在线", 0),
        )
    con.commit()
    con.close()
