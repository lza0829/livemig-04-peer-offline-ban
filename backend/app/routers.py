from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import service

api = APIRouter(prefix="/api")


class 开迁体(BaseModel):
    机号: str = "机甲"
    源宿: str = "宿甲"
    对端宿: str = "宿乙"


class 程号体(BaseModel):
    程号: str | None = None


@api.get("/健康")
def 健康():
    return {"ok": True, "名": "活迁"}


@api.get("/总览")
def 总览():
    return service.总览()


@api.get("/迁成核")
def 迁成核():
    return service.迁成核()


@api.post("/迁面卸净")
def 迁面卸净():
    return service.迁面卸净()


@api.post("/纳入客机")
def 纳入客机():
    return service.纳入客机()


@api.post("/开迁程")
def 开迁程(body: 开迁体):
    return service.开迁程(body.机号, body.源宿, body.对端宿)


@api.post("/追赶一轮")
def 追赶一轮(body: 程号体 = 程号体()):
    return service.追赶一轮(body.程号)


class 开窗体(BaseModel):
    程号: str | None = None
    半写: bool = False
    强切: bool = False


class 心跳体(BaseModel):
    对端号: str = "宿乙"


class 窗号体(BaseModel):
    窗号: str


class 证号体(BaseModel):
    证号: str | None = None


@api.post("/开窗切轨")
def 开窗切轨(body: 开窗体 = 开窗体()):
    return service.开窗切轨(body.程号, 半写=body.半写, 强切=body.强切)


@api.post("/对端认领起卷")
def 对端认领起卷(body: 程号体 = 程号体()):
    return service.对端认领起卷(body.程号)


@api.get("/心跳档")
def 心跳档(对端号: str = "宿乙"):
    return service.心跳档(对端号)


@api.post("/断心跳")
def 断心跳(body: 心跳体 = 心跳体()):
    return service.断心跳(body.对端号)


@api.post("/复心跳")
def 复心跳(body: 心跳体 = 心跳体()):
    return service.复心跳(body.对端号)


@api.post("/关窗")
def 关窗(body: 窗号体):
    return service.关窗(body.窗号)


@api.post("/抽拒证")
def 抽拒证(body: 证号体):
    return service.抽拒证(body.证号 or "")


@api.post("/清半写")
def 清半写(body: 证号体 = 证号体()):
    return service.清半写(body.证号)


@api.get("/导出拒证")
def 导出拒证():
    return service.导出拒证()


@api.get("/断拍导出")
def 断拍导出():
    return service.断拍导出()


@api.get("/对端对拍")
def 对端对拍(对端号: str = "宿乙"):
    return service.对端对拍(对端号)


@api.get("/查账")
def 查账():
    return service.查账()


@api.post("/零一主链")
def 零一主链():
    return service.零一主链()
