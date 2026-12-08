import React, { useCallback, useEffect, useMemo, useState } from "react";

const STAGES = [
  { id: "迁程眉", hint: "开程与心跳档" },
  { id: "客机档", hint: "源侧客机名册" },
  { id: "预拷流水", hint: "首轮页流入轨" },
  { id: "脏页环", hint: "迭代追赶到收敛" },
  { id: "切轨窗", hint: "离线拒切 · 拒证" },
  { id: "认领席", hint: "对端起卷认领" },
  { id: "页差帘", hint: "源对端页账" },
  { id: "迁成核", hint: "同票核对 · 拍错" },
];

const 拒证顺序 = ["拒切证号", "心跳世代", "对端号"];

async function api(path, opts) {
  const r = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  return r.json();
}

function say(path, r) {
  if (!r) return { text: "无应答", bad: true };
  if (path === "/断心跳") {
    return { text: `对端 ${r.对端号} 心跳断 · 断拍 ${r.断拍次数} · 世代 ${r.心跳世代}`, bad: true };
  }
  if (path === "/复心跳") {
    return { text: `对端 ${r.对端号} 心跳回 · 世代 ${r.心跳世代}` };
  }
  if (path === "/导出拒证") {
    return { text: `拒证 ${r.条数} 条 · 顺序 ${r.顺序?.join(" / ")}`, bad: !!r.带半写 };
  }
  if (path === "/清半写") {
    return { text: r.已无可清半写 ? "没有半写" : `清半写 ${r.清} 笔 · 窗仍拒` };
  }
  if (path === "/抽拒证") {
    return { text: r.ok ? `已抽 ${r.抽掉} · 仍红` : r.err, bad: !r.ok };
  }
  if (r.ok === false && r.err) {
    const 补 = r.拒切证号 ? ` · 拒证 ${r.拒切证号}` : "";
    return { text: `${r.err}${补}`, bad: true };
  }
  if (path === "/迁面卸净") return { text: `迁面已卸净 · 世代 ${r.迁面世代 ?? "—"}` };
  if (path === "/纳入客机") return { text: r.msg || `已纳入客机 ${r.纳入 ?? ""}`.trim() };
  if (path === "/开迁程") return { text: `迁程 ${r.程号} 已开 · 预拷 ${r.流水号}` };
  if (path === "/追赶一轮") {
    return {
      text: `第 ${r.迭代} 轮 · 脏页 ${r.脏页数} · ${r.收敛 === "是" ? "已收敛" : "未收敛"}`,
    };
  }
  if (path === "/开窗切轨") {
    return {
      text: `切轨窗 ${r.窗号} ${r.答} · 灯 ${r.灯} · 车道 ${r.车道}`,
      bad: !r.可切,
    };
  }
  if (path === "/对端认领起卷") {
    const pass = r.迁成核?.通过;
    return {
      text: `认领 ${r.席号} · 卷 ${r.对端卷号} · ${pass ? "迁成核通过" : "迁成核未齐"}`,
      bad: !pass,
    };
  }
  if (path === "/零一主链") {
    const pass = r.迁成核?.通过;
    return {
      text: pass ? `主链跑通 · 程 ${r.迁成核?.程号 || r.开迁?.程号 || ""}` : (r.err || "主链未齐"),
      bad: !pass,
    };
  }
  return { text: "已完成", bad: false };
}

function Sheet({ rows, cols, empty }) {
  if (!rows?.length) return <p className="empty">{empty || "这一站还没有行"}</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(row[c] ?? "—")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function 灯({ 在线, 可切 }) {
  return (
    <span className={`lamp ${可切 ? "on" : 在线 ? "wait" : "off"}`}>
      {可切 ? "绿 · 可切" : 在线 ? "在线 · 待证" : "灭 · 离线"}
    </span>
  );
}

export default function App() {
  const [stage, setStage] = useState("迁程眉");
  const [data, setData] = useState(null);
  const [flash, setFlash] = useState({ text: "", bad: false });

  const load = useCallback(async () => {
    const d = await api("/总览");
    setData(d);
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (path, body) => {
    let r;
    let 文;
    if (path === "/导出拒证" || path === "/断拍导出" || path === "/查账") {
      r = await api(path);
      文 = say(path, r);
    } else if (path === "/抽证强切") {
      // 先抽最近一张整证，再强切：两段都要红。
      const 证 = (data?.拒切证 || []).find((c) => c.半写 === "无");
      if (!证) {
        文 = { text: "没有可抽的整证，先离线切一笔", bad: true };
      } else {
        const a = await api("/抽拒证", { method: "POST", body: JSON.stringify({ 证号: 证.证号 }) });
        const b = await api("/开窗切轨", {
          method: "POST",
          body: JSON.stringify({ 强切: true }),
        });
        文 = {
          text: `抽 ${证.证号} → 强切：${b.ok ? "意外变绿" : b.err} · 灯 ${b.灯}`,
          bad: b.ok,
        };
      }
    } else {
      r = await api(path, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      文 = say(path, r);
    }
    setFlash(文);
    await load();
  };

  const 核 = data?.迁成核;
  const 心跳 = (data?.对端心跳 || []).find((h) => h.对端号 === "宿乙") || {};
  const 照 = (data?.冻结快照 || []).filter((s) => s.对端号 === "宿乙").slice(-1)[0];
  const 在线 = 心跳.在线 === "在线";
  const 可切 = !!核?.可切;

  const panel = useMemo(() => {
    if (!data) return <p className="empty">加载中…</p>;
    if (stage === "迁程眉") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/迁面卸净")}>迁面卸净</button>
            <button onClick={() => act("/纳入客机")}>纳入客机</button>
            <button onClick={() => act("/开迁程", { 机号: "机甲", 源宿: "宿甲", 对端宿: "宿乙" })}>开迁程</button>
            <button onClick={() => act("/零一主链")}>一键主链</button>
          </div>
          <div className="strip">
            <span>对端 宿乙</span>
            <灯 在线={在线} 可切={可切} />
            <span className="muted">心跳世代 {心跳.心跳世代 ?? "—"} · 断拍 {心跳.断拍次数 ?? 0}</span>
            <button className="ghost" onClick={() => act("/断心跳", { 对端号: "宿乙" })}>断心跳</button>
            <button className="ghost" onClick={() => act("/复心跳", { 对端号: "宿乙" })}>复心跳</button>
          </div>
          <Sheet rows={data.迁程} cols={["程号", "机号", "源宿", "对端宿", "世代", "态"]} />
        </>
      );
    }
    if (stage === "客机档") {
      return <Sheet rows={data.客机} cols={["机号", "名文", "内存页估", "态"]} />;
    }
    if (stage === "预拷流水") {
      return <Sheet rows={data.预拷} cols={["流水号", "程号", "轮次", "页数", "字节估"]} />;
    }
    if (stage === "脏页环") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/追赶一轮", {})}>追赶一轮</button>
          </div>
          <Sheet rows={data.脏页} cols={["环号", "程号", "迭代", "脏页数", "收敛"]} />
        </>
      );
    }
    if (stage === "切轨窗") {
      return (
        <>
          <div className="ask">
            <strong>问</strong> 心跳断了还能切吗
            <strong className="fail"> 答：不能</strong>
          </div>
          <div className="ops">
            <button onClick={() => act("/断心跳", { 对端号: "宿乙" })}>断心跳</button>
            <button className="primary" onClick={() => act("/开窗切轨", {})}>开窗切轨</button>
            <button onClick={() => act("/开窗切轨", { 半写: true })}>半写切</button>
            <button onClick={() => act("/复心跳", { 对端号: "宿乙" })}>复心跳</button>
            <button onClick={() => act("/导出拒证")}>读拒证</button>
            <button onClick={() => act("/清半写", {})}>清半写</button>
            <button className="ghost" onClick={() => act("/抽证强切")}>抽证强切</button>
          </div>
          <div className="strip">
            <span>对端 宿乙</span>
            <灯 在线={在线} 可切={可切} />
            <span className="muted">心跳世代 {心跳.心跳世代 ?? "—"} · 断拍 {心跳.断拍次数 ?? 0}</span>
            {照 ? <span className="muted">照片 {照.快照号} · 世代 {照.心跳世代} · {照.在线}</span> : null}
          </div>
          <Sheet
            rows={data.切轨}
            cols={["窗号", "程号", "对端号", "态", "灯", "车道", "答", "拒切证号", "拒因"]}
          />
          <h3 className="sub">拒切证 · 导出顺序 {拒证顺序.join(" → ")}</h3>
          <Sheet
            rows={data.拒切证}
            cols={["证号", "程号", "对端号", "心跳世代", "心跳戳", "半写", "态"]}
            empty="还没有拒证"
          />
        </>
      );
    }
    if (stage === "认领席") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/对端认领起卷", {})}>对端认领起卷</button>
          </div>
          <Sheet rows={data.认领} cols={["席号", "程号", "对端卷号", "态"]} />
        </>
      );
    }
    if (stage === "页差帘") {
      return <Sheet rows={data.页差} cols={["帘号", "程号", "源页账", "对端页账", "差数"]} />;
    }
    if (stage === "迁成核") {
      const cells = [
        ["预拷已入", 核?.预拷已入],
        ["追赶收敛", 核?.追赶收敛],
        ["切轨已合", 核?.切轨已合],
        ["对端已起", 核?.对端已起],
        ["对端在线", 核?.对端在线],
        ["可切", 核?.可切],
      ];
      return (
        <>
          <p className={`verdict ${核?.通过 ? "pass" : "fail"}`}>
            {核?.通过 ? "核对通过" : `未通过 · ${核?.原因 || "迁程未齐"}`}
          </p>
          {核?.拍错 ? <p className="flash bad">拍错：切轨窗若仍画车道，迁成核的在线字样就是假可切。</p> : null}
          <div className="meter">
            {cells.map(([k, v]) => (
              <div className="cell" key={k}>
                <strong>{k}</strong>
                <span className={v ? "pass" : "fail"}>{v ? "是" : "否"}</span>
              </div>
            ))}
          </div>
          <div className="ops" style={{ marginTop: 18 }}>
            <button onClick={() => act("/断心跳", { 对端号: "宿乙" })}>断心跳</button>
            <button onClick={() => act("/导出拒证")}>读拒证</button>
            <button onClick={() => act("/查账")}>查账</button>
          </div>
        </>
      );
    }
    return null;
  }, [stage, data, 核, 在线, 可切, 心跳, 照]);

  return (
    <div className="app">
      <aside className="hero">
        <h1 className="brand">活迁</h1>
        <p className="lead">预拷入轨，脏页追赶，短窗切轨，对端起卷。照片不是活灯，心跳断则拒切。</p>
        <nav className="spine" aria-label="迁程站点">
          {STAGES.map((s) => (
            <button
              key={s.id}
              type="button"
              className={s.id === stage ? "active" : ""}
              onClick={() => setStage(s.id)}
            >
              {s.id}
              <span className="hint">{s.hint}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="work">
        <div className="work-head">
          <h2>{stage}</h2>
        </div>
        {flash.text ? (
          <p className={`flash${flash.bad ? " bad" : ""}`}>{flash.text}</p>
        ) : (
          <p className="flash" />
        )}
        {panel}
      </main>
    </div>
  );
}
