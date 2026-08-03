const state = { snapshot: null };

const statusLabels = {
  draft: "草稿 · 待完善",
  needs_review: "等待专家审查",
  approved: "已批准 · 版本冻结",
  queued: "实验排队中",
  running: "实验运行中",
  partial_failed: "部分完成",
  succeeded: "实验成功",
  rejected: "已驳回",
};

const $ = (selector) => document.querySelector(selector);

function api(path, options = {}) {
  const config = {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Demo-User": "demo_admin",
      ...(options.headers || {}),
    },
  };
  return fetch(path, config).then(async (response) => {
    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json")
      ? await response.json()
      : { detail: `服务返回非JSON响应（HTTP ${response.status}）` };
    if (!response.ok) throw new Error(payload.detail || "请求失败");
    return payload;
  });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function timestamp(seconds) {
  const minutes = Math.floor(seconds / 60).toString().padStart(2, "0");
  const rest = (seconds % 60).toString().padStart(2, "0");
  return `${minutes}:${rest}`;
}

function showMessage(text, error = false) {
  const message = $("#message");
  message.textContent = text;
  message.classList.remove("hidden", "error");
  if (error) message.classList.add("error");
  window.setTimeout(() => message.classList.add("hidden"), 3500);
}

async function refresh() {
  state.snapshot = await api("/api/demo");
  render();
}

function renderTranscript() {
  const meeting = state.snapshot.meeting;
  $("#meetingTitle").textContent = meeting.title;
  $("#transcript").innerHTML = meeting.transcript_segments.map((segment) => `
    <div class="transcript-row" data-segment="${segment.id}">
      <span class="timestamp">${timestamp(segment.start_time)}</span>
      <div class="speaker">${escapeHtml(segment.speaker)}</div>
      <p>${escapeHtml(segment.text)}</p>
    </div>
  `).join("");
}

function evidenceButton(field) {
  if (!field.evidence_ids || !field.evidence_ids.length) return "";
  return `<button class="evidence-link" data-evidence="${field.evidence_ids[0]}">查看 ${field.evidence_ids.length} 条原文证据 ↗</button>`;
}

function sourcePill(field) {
  if (field.source_type === "ai_suggestion") return `<span class="pill orange">AI建议</span>`;
  if (field.source_type === "historical_case") return `<span class="pill purple">历史案例 · 已确认</span>`;
  if (field.source_type === "human_input") return `<span class="pill green">专家补充 · 已确认</span>`;
  return `<span class="pill blue">会议原文</span>`;
}

function renderField(label, field, formatter = (v) => v ?? "未明确") {
  return `
    <div class="field-group">
      <div class="field-label"><b>${label}</b>${sourcePill(field)}</div>
      <div class="field-value">${escapeHtml(formatter(field.value))}</div>
      ${evidenceButton(field)}
    </div>
  `;
}

function renderDecision(packageData) {
  $("#decisionEmpty").classList.add("hidden");
  $("#decisionContent").classList.remove("hidden");
  const pillClass = packageData.status === "approved" ? "green" : packageData.blocker_codes.length ? "red" : "purple";
  $("#packageStatus").className = `pill ${pillClass}`;
  $("#packageStatus").textContent = `v${packageData.version} · ${statusLabels[packageData.status] || packageData.status}`;

  const fields = packageData.fields;
  const evidenceCoverage = Object.entries(fields)
    .filter(([key]) => key !== "ai_solvent_suggestion")
    .filter(([, field]) => field.value !== null && field.evidence_ids.length).length;
  const issues = packageData.validation_issues.map((issue) => `
    <div class="issue"><b>!</b><span>${escapeHtml(issue.message)}</span></div>
  `).join("");

  let actions = "";
  if (packageData.status === "draft" && packageData.blocker_codes.length) {
    actions = `<button class="button ghost" data-action="fix">模拟专家补全并裁决</button>`;
  }
  if (packageData.status === "draft" && !packageData.blocker_codes.length) {
    actions = `<button class="button primary" data-action="review">提交专家审查 →</button>`;
  }
  if (packageData.status === "needs_review") {
    actions = `
      <button class="button danger" data-action="reject">驳回</button>
      <button class="button primary" data-action="approve" ${packageData.blocker_codes.length ? "disabled" : ""}>批准并冻结版本 →</button>
    `;
  }
  if (packageData.status === "approved") {
    actions = `<button class="button primary" data-action="submit">编译并提交实验 →</button>`;
  }
  if (packageData.status === "queued") {
    actions = `<button class="button primary" data-action="advance">模拟开始运行 →</button>`;
  }
  if (packageData.status === "running") {
    actions = `<button class="button primary" data-action="advance">接收实验结果 →</button>`;
  }

  $("#decisionContent").innerHTML = `
    <div class="quality-row">
      <div class="quality-card"><strong>${packageData.blocker_codes.length}</strong><small>阻断问题</small></div>
      <div class="quality-card"><strong>${evidenceCoverage}/8</strong><small>证据覆盖字段</small></div>
      <div class="quality-card"><strong>${packageData.is_frozen ? "是" : "否"}</strong><small>版本冻结</small></div>
    </div>
    ${renderField("研究目标", fields.objective)}
    <div class="quality-row">
      ${renderField("温度", fields.temperature_c, (value) => Array.isArray(value) ? `${value.join(" vs ")} °C` : `${value} °C`)}
      ${renderField("反应时间", fields.duration_hours, (value) => value == null ? "未明确" : `${value} h`)}
      ${renderField("成功阈值", fields.success_threshold, (value) => `≥ ${value}%`)}
    </div>
    <div class="suggestion"><b>AI建议 · 未采纳：</b>参考历史相似案例，可将 SOLVENT-02 加入候选。该建议没有本次会议证据，不会自动进入实验请求。</div>
    <div class="issue-list">${issues || `<div class="issue" style="background:var(--green-soft);color:var(--green)"><b>✓</b><span>全部阻断项已关闭，可提交专家审查。</span></div>`}</div>
    <div class="card-actions">${actions}</div>
  `;

  document.querySelectorAll("[data-evidence]").forEach((button) => {
    button.addEventListener("click", () => highlightEvidence(button.dataset.evidence));
  });
  document.querySelectorAll("[data-action]").forEach((button) => {
    button.addEventListener("click", () => handleAction(button.dataset.action, packageData));
  });
}

function highlightEvidence(evidenceId) {
  const evidence = state.snapshot.evidence.find((item) => item.id === evidenceId);
  if (!evidence) return;
  document.querySelectorAll(".transcript-row").forEach((row) => row.classList.remove("highlight"));
  const row = document.querySelector(`[data-segment="${evidence.segment_id}"]`);
  row?.classList.add("highlight");
  row?.scrollIntoView({ behavior: "smooth", block: "center" });
}

function setFlow(packageData, run, hasKnowledge) {
  const order = ["meeting", "review", "approval", "experiment", "knowledge"];
  let active = 0;
  if (packageData) active = 1;
  if (packageData?.status === "needs_review") active = 2;
  if (["approved", "queued", "running"].includes(packageData?.status)) active = 3;
  if (hasKnowledge) active = 4;
  document.querySelectorAll(".flow-step").forEach((step, index) => {
    step.classList.toggle("done", index < active);
    step.classList.toggle("current", index === active);
    const label = step.querySelector("small");
    if (index < active) label.textContent = "已完成";
    else if (index === active) label.textContent = index === 0 ? "已完成" : "进行中";
    else label.textContent = "尚未开始";
  });
}

function renderResults(run, cards) {
  if (!cards.length) {
    $("#resultSection").classList.add("hidden");
    return;
  }
  $("#resultSection").classList.remove("hidden");
  const card = cards[0];
  const bars = run.results.map((item) => {
    if (item.status === "failed") {
      return `<div class="bar-row"><b>${item.condition_id}</b><div class="bar-track"><div class="bar-fill failed" style="width:8%"></div></div><span>失败</span></div>`;
    }
    const bestClass = item.condition_id === card.best_condition_id ? "best" : "";
    return `<div class="bar-row"><b>${item.condition_id}</b><div class="bar-track"><div class="bar-fill ${bestClass}" style="width:${item.relative_product_response}%"></div></div><span>${item.relative_product_response}%</span></div>`;
  }).join("");
  $("#resultContent").innerHTML = `
    <div class="result-grid">
      <div>
        <h4>8组条件结果</h4>
        <div class="bar-list">${bars}</div>
      </div>
      <div class="knowledge-card">
        <span class="pill purple">知识卡 · 自动生成</span>
        <h4>${escapeHtml(card.title)}</h4>
        <p>${escapeHtml(card.summary)}</p>
        <p><b>下一轮建议：</b>围绕C05缩小温度步长，并优先复核C08的分析信号异常。</p>
        <div class="lineage">会议 → ${escapeHtml(card.decision_package_id)} → ${escapeHtml(card.run_id)} → ${escapeHtml(card.id)}</div>
      </div>
    </div>
  `;
}

async function handleAction(action, packageData) {
  try {
    if (action === "fix") {
      await api(`/api/decision-packages/${packageData.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          duration_hours: 4,
          temperature_c: 70,
          resolve_temperature_conflict: true,
          confirm_risk: true,
        }),
      });
      showMessage("专家已补充4小时、裁决70 °C并确认高风险约束。");
    } else if (action === "review") {
      await api(`/api/decision-packages/${packageData.id}/submit-review`, { method: "POST" });
      showMessage("实验决策卡已发送给指定审批人。");
    } else if (action === "approve") {
      await api(`/api/decision-packages/${packageData.id}/approve`, { method: "POST" });
      showMessage("v1已批准并冻结，后续修改将创建新版本。");
    } else if (action === "reject") {
      await api(`/api/decision-packages/${packageData.id}/reject`, { method: "POST", body: JSON.stringify({ reason: "需要重新讨论" }) });
      showMessage("方案已驳回。");
    } else if (action === "submit") {
      await api(`/api/decision-packages/${packageData.id}/experiments`, { method: "POST" });
      showMessage("标准ExperimentRequest已提交，幂等校验通过。");
    } else if (action === "advance") {
      const run = state.snapshot.runs.find((item) => item.package_id === packageData.id);
      if (!run) throw new Error("当前决策版本没有关联的实验批次");
      await api(`/api/experiments/${run.id}/advance`, { method: "POST" });
      showMessage(run.status === "queued" ? "晶泰Mock已开始执行8组条件。" : "结果已回流，知识卡已生成。");
    }
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
}

function render() {
  renderTranscript();
  const packages = state.snapshot.packages;
  const packageData = packages.at(-1);
  const run = packageData
    ? state.snapshot.runs.find((item) => item.package_id === packageData.id)
    : undefined;
  const cards = run
    ? state.snapshot.knowledge_cards.filter((card) => card.run_id === run.id)
    : [];
  if (packageData) renderDecision(packageData);
  else {
    $("#decisionEmpty").classList.remove("hidden");
    $("#decisionContent").classList.add("hidden");
    $("#packageStatus").textContent = "等待生成";
  }
  renderResults(run, cards);
  setFlow(packageData, run, cards.length > 0);
  $("#primaryAction").disabled = Boolean(packageData);
  $("#primaryAction").textContent = packageData ? "决策包已生成 ✓" : "生成实验决策包 →";
}

$("#primaryAction").addEventListener("click", async () => {
  try {
    await api("/api/meetings/meeting_demo_001/compile", { method: "POST" });
    showMessage("AI已生成证据化实验决策包，发现3个阻断项。");
    await refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
});

$("#resetButton").addEventListener("click", async () => {
  await api("/api/demo/reset", { method: "POST" });
  showMessage("演示数据已重置。");
  await refresh();
});

refresh().catch((error) => showMessage(error.message, true));
