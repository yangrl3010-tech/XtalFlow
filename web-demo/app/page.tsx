"use client";

import { useMemo, useState } from "react";

type DemoStage =
  | "meeting"
  | "draft"
  | "needs_review"
  | "approved"
  | "queued"
  | "running"
  | "partial_failed";

const transcript = [
  {
    id: "objective",
    time: "00:40",
    speaker: "项目负责人",
    text: "本轮目标是筛选提高目标产物相对响应的反应条件，达到80%视为成功。",
  },
  {
    id: "conditions",
    time: "02:10",
    speaker: "化学专家A",
    text: "使用SAMPLE-A和SAMPLE-B，先看CAT-01与SOLVENT-01的组合。",
  },
  {
    id: "template",
    time: "04:35",
    speaker: "实验工程师",
    text: "采用2 mL合成条件筛选模板，温度上限是100摄氏度。",
  },
  {
    id: "temp-a",
    time: "06:20",
    speaker: "化学专家A",
    text: "我建议先以60摄氏度为中心展开条件。",
  },
  {
    id: "temp-b",
    time: "07:05",
    speaker: "化学专家B",
    text: "我认为主条件至少应该到80摄氏度，需要负责人裁决。",
  },
  {
    id: "risk",
    time: "09:15",
    speaker: "安全负责人",
    text: "高温条件必须受模板安全上限约束，并由实验专家确认。",
  },
];

const results = [
  { id: "C01", value: 61 },
  { id: "C02", value: 68 },
  { id: "C03", value: 72 },
  { id: "C04", value: 79 },
  { id: "C05", value: 91, best: true },
  { id: "C06", value: 74 },
  { id: "C07", value: 66 },
  { id: "C08", value: 8, failed: true },
];

const stageLabel: Record<DemoStage, string> = {
  meeting: "等待生成",
  draft: "草稿 · 待完善",
  needs_review: "等待专家审查",
  approved: "已批准 · 版本冻结",
  queued: "实验排队中",
  running: "实验运行中",
  partial_failed: "部分完成",
};

const flow = ["会议导入", "证据审查", "专家批准", "实验执行", "知识沉淀"];

function activeFlow(stage: DemoStage) {
  if (stage === "meeting") return 0;
  if (stage === "draft") return 1;
  if (stage === "needs_review") return 2;
  if (["approved", "queued", "running"].includes(stage)) return 3;
  return 4;
}

export default function Home() {
  const [stage, setStage] = useState<DemoStage>("meeting");
  const [resolved, setResolved] = useState(false);
  const [highlighted, setHighlighted] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const active = activeFlow(stage);
  const blockers = resolved ? [] : [
    "缺少反应时间及单位",
    "两位专家对温度范围意见冲突，必须人工裁决",
    "高风险项尚未由实验专家确认",
  ];

  const primaryAction = useMemo(() => {
    if (stage === "meeting") return ["生成实验决策包", () => move("draft", "AI已生成证据化实验决策包，发现3个阻断项。") ] as const;
    if (stage === "draft" && !resolved) return ["模拟专家补全并裁决", resolve] as const;
    if (stage === "draft") return ["提交专家审查", () => move("needs_review", "决策卡已发送给指定审批人。") ] as const;
    if (stage === "needs_review") return ["批准并冻结版本", () => move("approved", "v1已批准并冻结，后续修改将生成新版本。") ] as const;
    if (stage === "approved") return ["编译并提交实验", () => move("queued", "ExperimentRequest已提交，幂等校验通过。") ] as const;
    if (stage === "queued") return ["模拟开始运行", () => move("running", "晶泰Mock已开始执行8组条件。") ] as const;
    if (stage === "running") return ["接收实验结果", () => move("partial_failed", "结果已回流，复盘与知识卡已生成。") ] as const;
    return ["演示闭环已完成", () => undefined] as const;
  }, [stage, resolved]);

  function move(next: DemoStage, message: string) {
    setStage(next);
    setNotice(message);
  }

  function resolve() {
    setResolved(true);
    setNotice("专家已补充4小时、裁决70 °C并确认高风险约束。");
  }

  function reset() {
    setStage("meeting");
    setResolved(false);
    setHighlighted(null);
    setNotice("演示数据已重置。");
  }

  function showEvidence(id: string) {
    setHighlighted(id);
    const target = document.getElementById(`segment-${id}`);
    target?.scrollIntoView({ behavior: "smooth", block: "center" });
    target?.focus({ preventScroll: true });
  }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brandMark"><i /><i /><i /><i /></span>
          <span><strong>XtalFlow</strong><small>研发决策中枢</small></span>
        </div>
        <nav aria-label="主导航">
          <span className="navItem active"><b>◫</b> 决策工作台</span>
          <span className="navItem"><b>⌁</b> 实验运行</span>
          <span className="navItem"><b>◇</b> 知识资产</span>
          <span className="navItem"><b>◎</b> 审计记录</span>
        </nav>
        <div className="sidebarFoot">
          <div><span /> 公开演示模式</div>
          <p>所有数据均为虚构演示数据</p>
        </div>
      </aside>

      <main className="main">
        <div className="mobileDisclaimer" role="note">公开演示模式 · 所有数据均为虚构 Mock，不连接真实实验设备</div>
        <header className="topbar">
          <div><p className="eyebrow">XTALPI × FEISHU · AUTONOMOUS LAB</p><h1>把讨论变成可执行的实验决策</h1></div>
          <div className="topActions"><button className="button ghost" onClick={reset}>重置演示</button><span className="avatar">研</span></div>
        </header>

        <section className="hero">
          <div><span className="pill blue">预置会议</span><h2>候选化合物合成条件筛选讨论会</h2>
            <p>从会议原文提取目标、参数、争议与风险，经专家审批后提交实验，并将结果沉淀为可复用知识。</p>
            <div className="meta"><span>◷ 12分10秒</span><span>♙ 5位参与者</span><span>▦ 合成条件筛选</span></div>
          </div>
          <button className="button primary heroAction" onClick={primaryAction[1]} disabled={stage === "partial_failed"}>{primaryAction[0]} <b>→</b></button>
        </section>

        <section className="flow" aria-label="研发闭环进度">
          {flow.map((item, index) => <div className="flowWrap" key={item}>
            <div className={`flowStep ${index < active ? "done" : index === active ? "current" : ""}`} aria-label={`${item}：${index < active ? "已完成" : index === active ? "进行中" : "尚未开始"}`} aria-current={index === active ? "step" : undefined}><span aria-hidden="true">{index < active ? "✓" : index + 1}</span><div><b>{item}</b><small>{index < active ? "已完成" : index === active ? "进行中" : "尚未开始"}</small></div></div>
            {index < flow.length - 1 && <i />}
          </div>)}
        </section>

        {notice && <div className="notice" role="status"><b>✓</b>{notice}</div>}

        <section className="workspace">
          <article className="panel">
            <div className="panelHead"><div><span>01</span><h3>会议原文</h3></div><em>飞书妙记 · Mock</em></div>
            <div className="transcript">
              {transcript.map((segment) => <div id={`segment-${segment.id}`} className={`segment ${highlighted === segment.id ? "highlight" : ""}`} key={segment.id} tabIndex={-1}>
                <time>{segment.time}</time><div><strong>{segment.speaker}</strong><p>{segment.text}</p></div>
              </div>)}
            </div>
          </article>

          <article className="panel decision">
            <div className="panelHead"><div><span>02</span><h3>实验决策卡</h3></div><em className={stage === "partial_failed" || stage === "approved" ? "success" : ""}>{stage === "meeting" ? stageLabel.meeting : `v1 · ${stageLabel[stage]}`}</em></div>
            {stage === "meeting" ? <div className="empty"><span>✦</span><h4>等待AI编译会议决策</h4><p>关键字段将附带原文证据、置信度和来源类型。</p></div> : <div className="decisionBody">
              <div className="quality"><div><strong>{blockers.length}</strong><small>阻断问题</small></div><div><strong>{resolved ? "8/8" : "7/8"}</strong><small>证据/确认覆盖</small></div><div><strong>{["approved", "queued", "running", "partial_failed"].includes(stage) ? "是" : "否"}</strong><small>版本冻结</small></div></div>
              <Field label="研究目标" value="筛选提高目标产物相对响应的反应条件" evidence="objective" onEvidence={showEvidence} />
              <div className="fieldGrid">
                <Field label="温度" value={resolved ? "70 °C" : "60 vs 80 °C"} evidence={["temp-a", "temp-b"]} human={resolved} onEvidence={showEvidence} />
                <Field label="反应时间" value={resolved ? "4 h" : "未明确"} human={resolved} onEvidence={showEvidence} />
                <Field label="成功阈值" value="≥ 80%" evidence="objective" onEvidence={showEvidence} />
              </div>
              <div className="suggestion"><b>AI建议 · 未采纳：</b>参考历史相似案例，可将 SOLVENT-02 加入候选。该建议没有本次会议证据，不会自动进入实验请求。</div>
              <div className="issues">{blockers.length ? blockers.map((item) => <div key={item}><b>!</b>{item}</div>) : <div className="clear"><b>✓</b>全部阻断项已关闭，可继续当前流程。</div>}</div>
              <div className="cardActions"><button className="button primary" onClick={primaryAction[1]} disabled={stage === "partial_failed"}>{primaryAction[0]} →</button></div>
            </div>}
          </article>
        </section>

        {stage === "partial_failed" && <section className="panel results">
          <div className="panelHead"><div><span>03</span><h3>实验回流与知识卡</h3></div><em className="purple">完整谱系</em></div>
          <div className="resultBody"><div><h4>8组条件结果</h4><div className="bars">{results.map((result) => <div className="bar" key={result.id}><b>{result.id}</b><span><i className={result.best ? "best" : result.failed ? "failed" : ""} style={{ width: `${result.value}%` }} /></span><em>{result.failed ? "失败" : `${result.value}%`}</em></div>)}</div></div>
            <aside className="knowledge"><span>知识卡 · 自动生成</span><h4>合成条件筛选：C05为本轮最佳条件</h4><p>C05的相对产物响应为91%；C08因分析信号不足失败。</p><p><b>下一轮建议：</b>围绕C05缩小温度步长，并优先复核C08的分析信号异常。</p><code>会议 → dp_demo_v1 → run_mock_001 → kc_001</code></aside>
          </div>
        </section>}
      </main>
    </div>
  );
}

function Field({ label, value, evidence, human = false, onEvidence }: { label: string; value: string; evidence?: string | string[]; human?: boolean; onEvidence: (id: string) => void }) {
  const evidenceIds = evidence ? (Array.isArray(evidence) ? evidence : [evidence]) : [];
  return <div className="field"><div><b>{label}</b><span className={human ? "human" : "meeting"}>{human ? "专家补充 · 已确认" : "会议原文"}</span></div><p>{value}</p>{evidenceIds.map((id, index) => <button key={id} onClick={() => onEvidence(id)}>查看原文证据{evidenceIds.length > 1 ? ` ${index + 1}` : ""} ↗</button>)}</div>;
}
