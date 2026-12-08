"""对端离线拒切 · 守窗闸。

心跳断了不能切轨。切轨前拍冻结快照，跟现档心跳列对拍；
离线即拒，拒证记 对端号/心跳世代/拒切证号；半写不许留成可切；
抽证强切仍红。三只读同一份在线真值：
- peer_offline_gate  守窗闸
- freeze_snap_probe  冻结快照
- live_beat_col      现档心跳列
"""

from app.modules.对端离线拒切 import freeze_snap_probe, live_beat_col, peer_offline_gate  # noqa: F401
