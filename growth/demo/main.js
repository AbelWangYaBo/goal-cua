(() => {
  "use strict";

  const PRESET_GOAL = "整理本月发票，生成可校验汇总表";
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => [...document.querySelectorAll(selector)];
  const phases = $$(".phase");
  const modeButtons = $$("[data-mode]");
  const goalInput = $("#goal-input");
  const replayButton = $("#replay-button");
  const resetButton = $("#reset-button");
  const recoverButton = $("#recover-button");
  const traceList = $("#trace-list");
  const liveAnnouncer = $("#live-announcer");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const records = [
    { vendor: "云际服务", invoice: "INV-1201", amount: 1280 },
    { vendor: "青禾办公", invoice: "INV-1202", amount: 860 },
    { vendor: "北辰物流", invoice: "INV-1203", amount: 2340 },
  ];
  const money = (value) => `¥${value.toLocaleString("zh-CN", { minimumFractionDigits: 2 })}`;
  const state = { mode: "goal", running: false, paused: false, awaitingRecovery: false, events: [], effects: [], startedAt: 0, timer: null, resolveWait: null, rejectWait: null, pauseResolve: null, runId: 0 };

  function announce(message) {
    liveAnnouncer.textContent = message;
  }

  function setVerdict(tone, title, copy, confidence = "—") {
    const panel = $("#verdict-panel");
    panel.dataset.tone = tone;
    const symbols = { idle: "—", running: "·", success: "✓", error: "×", recovery: "!" };
    $("#verdict-symbol").textContent = symbols[tone] || "—";
    $("#verdict-title").textContent = title;
    $("#verdict-copy").textContent = copy;
    $("#verdict-confidence").textContent = `confidence ${confidence}`;
  }

  function setRunStatus(tone, label) {
    const badge = $("#run-status");
    badge.className = `status-badge is-${tone}`;
    badge.textContent = label;
  }

  function setPhase(name, status) {
    const phase = phases.find((item) => item.dataset.phase === name);
    if (!phase) return;
    phase.classList.remove("is-active", "is-done", "is-error", "is-replanned");
    if (status) phase.classList.add(`is-${status}`);
    phase.querySelector(".phase-state").textContent = { active: "running", done: "done", error: "failed", replanned: "replanned" }[status] || "waiting";
  }

  function resetPhases() {
    phases.forEach((phase) => {
      phase.classList.remove("is-active", "is-done", "is-error", "is-replanned");
      phase.querySelector(".phase-state").textContent = "waiting";
    });
  }

  function addTrace(type, title, detail, tone = "info") {
    const elapsed = ((performance.now() - state.startedAt) / 1000).toFixed(2);
    state.events.push({ type, title, detail, tone, elapsed });
    const empty = traceList.querySelector(".trace-empty");
    if (empty) empty.remove();
    const item = document.createElement("li");
    item.className = "trace-item";
    item.dataset.tone = tone;
    const time = document.createElement("span");
    time.className = "trace-time";
    time.textContent = `+${elapsed}s`;
    const node = document.createElement("span");
    node.className = "trace-node";
    node.setAttribute("aria-hidden", "true");
    const content = document.createElement("div");
    content.className = "trace-content";
    const heading = document.createElement("strong");
    heading.textContent = title;
    const description = document.createElement("small");
    description.textContent = detail;
    content.append(heading, description);
    const badge = document.createElement("span");
    badge.className = "trace-type";
    badge.textContent = type;
    item.append(time, node, content, badge);
    traceList.append(item);
    $("#trace-count").textContent = `${state.events.length} events`;
    traceList.scrollTop = traceList.scrollHeight;
  }

  function setCheck(name, status, detail) {
    const row = $(`[data-check="${name}"]`);
    row.classList.remove("is-pass", "is-fail", "is-running");
    if (status) row.classList.add(`is-${status}`);
    const marks = { pass: "✓", fail: "×", running: "·" };
    row.querySelector(".check-mark").textContent = marks[status] || "·";
    row.querySelector("small").textContent = detail;
  }

  function resetChecks() {
    $$("#evidence-list li").forEach((row) => {
      row.classList.remove("is-pass", "is-fail", "is-running");
      row.querySelector(".check-mark").textContent = "·";
      row.querySelector("small").textContent = "等待检查";
    });
    $("#evidence-score").textContent = "0 / 4";
  }

  function setPreview(values, wrong = false) {
    const body = $("#preview-body");
    body.replaceChildren();
    values.forEach((record) => {
      const row = document.createElement("tr");
      [record.vendor, record.invoice, money(record.amount)].forEach((value, index) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        if (index === 2) cell.className = "align-right";
        row.append(cell);
      });
      body.append(row);
    });
    if (wrong) {
      const row = document.createElement("tr");
      const label = document.createElement("td");
      label.colSpan = 2;
      label.textContent = "汇总合计（模拟错误）";
      const amount = document.createElement("td");
      amount.className = "align-right";
      amount.textContent = money(5480);
      row.append(label, amount);
      body.append(row);
    }
  }

  function addEffect(path, kind = "WRITE") {
    state.effects.push({ path, kind });
    const list = $("#effects-list");
    const empty = list.querySelector(".effects-empty");
    if (empty) empty.remove();
    const item = document.createElement("li");
    const badge = document.createElement("span");
    badge.className = "effect-kind";
    badge.textContent = kind;
    const name = document.createElement("span");
    name.className = "effect-path";
    name.textContent = path;
    const elapsed = ((performance.now() - state.startedAt) / 1000).toFixed(2);
    const time = document.createElement("span");
    time.className = "effect-time";
    time.textContent = `+${elapsed}s`;
    item.append(badge, name, time);
    list.append(item);
    $("#effect-count").textContent = `${state.effects.length} effects`;
  }

  function clearArtifact() {
    $("#artifact-state").className = "mini-badge";
    $("#artifact-state").textContent = "not created";
    $("#artifact-summary").textContent = "等待生成 · 0 条记录";
    $("#artifact-hash").textContent = "sha256 —";
    $("#preview-body").innerHTML = '<tr><td colspan="3" class="empty-cell">暂无数据</td></tr>';
  }

  function wait(ms) {
    return new Promise((resolve, reject) => {
      if (reducedMotion.matches) { resolve(); return; }
      const done = () => { state.resolveWait = null; state.rejectWait = null; state.timer = null; resolve(); };
      if (state.paused) { state.pauseResolve = done; state.rejectWait = reject; return; }
      state.resolveWait = done;
      state.rejectWait = reject;
      state.timer = window.setTimeout(done, ms);
    });
  }

  function cancelWait(cancelled = false) {
    if (state.timer !== null) window.clearTimeout(state.timer);
    state.timer = null;
    const reject = state.rejectWait;
    const resolve = state.resolveWait;
    const pauseResolve = state.pauseResolve;
    state.resolveWait = null;
    state.rejectWait = null;
    state.pauseResolve = null;
    if (cancelled && reject) reject(new Error("__demo_reset__"));
    else if (resolve) resolve();
    else if (pauseResolve) pauseResolve();
  }

  function pauseWait() {
    if (!state.paused) return;
    if (state.timer !== null) window.clearTimeout(state.timer);
    state.timer = null;
    state.pauseResolve = state.resolveWait;
    state.resolveWait = null;
  }

  function resumeWait() {
    const resume = state.pauseResolve;
    state.pauseResolve = null;
    if (resume) resume();
  }

  function setControls(running, paused = false) {
    replayButton.disabled = false;
    recoverButton.disabled = running;
    modeButtons.forEach((button) => { button.disabled = running; });
    goalInput.disabled = running;
    replayButton.querySelector("span").textContent = running ? (paused ? "继续播放" : "暂停播放") : "Replay 播放";
  }

  function selectMode(mode) {
    if (state.running) return;
    state.mode = mode;
    modeButtons.forEach((button) => {
      const selected = button.dataset.mode === mode;
      button.classList.toggle("is-selected", selected);
      button.setAttribute("aria-pressed", String(selected));
    });
    $("#mode-description").textContent = mode === "goal" ? "目标驱动 · 契约约束 · 验证后交付" : "动作驱动 · 点击即成功 · 产出未验证";
    $("#verdict-mode").textContent = mode === "goal" ? "GOALCUA" : "ACTION-CENTRIC";
    phases.forEach((phase) => { phase.hidden = mode === "action" && !["intent", "execute"].includes(phase.dataset.phase); });
    resetDemo();
    announce(mode === "goal" ? "已切换 GoalCUA 模式" : "已切换 Action-centric 模式");
  }

  function resetDemo() {
    state.runId += 1;
    cancelWait(true);
    state.running = false;
    state.paused = false;
    state.awaitingRecovery = false;
    state.events = [];
    state.effects = [];
    state.timer = null;
    traceList.innerHTML = '<li class="trace-empty">运行任务后，这里会记录每一次决策、动作和验证。</li>';
    $("#trace-count").textContent = "0 events";
    $("#effects-list").innerHTML = '<li class="effects-empty">尚未发生写入操作。</li>';
    $("#effect-count").textContent = "0 effects";
    $("#recovery-slot").hidden = true;
    goalInput.disabled = false;
    resetPhases();
    resetChecks();
    clearArtifact();
    setRunStatus("idle", "待运行");
    setVerdict("idle", "等待任务开始", "完成条件将在执行前确定。");
    setControls(false);
    announce("演示已重置");
  }

  async function runActionCentric(goal, runId) {
    setPhase("intent", "active");
    addTrace("action", "接收点击序列", "直接执行固定步骤，不建立产出契约");
    await wait(600);
    setPhase("intent", "done");
    setPhase("execute", "active");
    addTrace("click", "点击「导入发票」", "UI 返回成功，未检查导入范围");
    await wait(650);
    addTrace("click", "点击「生成汇总」", "界面弹出“已生成”，动作判定成功", "success");
    await wait(500);
    setPhase("execute", "done");
    setPreview([{ vendor: "青禾办公", invoice: "INV-1202", amount: 860 }, { vendor: "北辰物流", invoice: "INV-1203", amount: 2340 }]);
    $("#artifact-state").textContent = "unverified";
    $("#artifact-state").className = "mini-badge is-bad";
    $("#artifact-summary").textContent = "3 条目标记录 · 仅写入 2 条";
    addEffect("sandbox/invoice-summary.xlsx");
    addTrace("done", "声明任务完成", "仅依据“文件已生成”，缺少验证证据", "success");
    setRunStatus("error", "动作成功 / 任务失败");
    setVerdict("error", "动作成功，任务未完成", "遗漏 INV-1201，且合计 ¥5,480 与明细 ¥4,480 不符；无独立验证。", "0.31");
    setCheck("files", "fail", "缺失 INV-1201，未触发恢复");
    setCheck("schema", null, "未执行 Schema 校验");
    setCheck("totals", "fail", "汇总与明细不一致，未复算");
    setCheck("hash", null, "未生成产物指纹");
    $("#evidence-score").textContent = "0 / 4";
    announce("Action-centric 演示结束：动作成功，但任务失败");
  }

  async function runGoalCUA(goal, runId) {
    setPhase("intent", "active");
    setVerdict("running", "正在理解目标", "把自然语言目标转换为可检查的完成条件。", "0.42");
    addTrace("intent", "解析目标与边界", goal);
    await wait(700);
    addTrace("intent", "确定验收口径", "记录齐全、字段合规、合计一致、产物可校验", "success");
    setPhase("intent", "done");

    setPhase("strategy", "active");
    setVerdict("running", "正在选择策略", "优先使用结构化读取与计算，CUA 仅作为补充。", "0.58");
    addTrace("strategy", "选择执行策略", "本地文件 API → 确定性计算 → 独立验证");
    await wait(600);
    setPhase("strategy", "done");

    setPhase("plan", "active");
    addTrace("plan", "绑定 Artifact Contract", "invoice-summary.xlsx · 必需字段 · 一致性约束 · 证据要求");
    await wait(600);
    addTrace("plan", "生成执行计划", "发现 3 份源发票 → 提取字段 → 生成汇总 → 独立复算", "success");
    setPhase("plan", "done");

    setPhase("execute", "active");
    setVerdict("running", "正在执行计划", "读取源文件，并在沙箱中生成汇总产物。", "0.66");
    addTrace("read", "读取源文件", "发现 invoice-1201.pdf、invoice-1202.pdf、invoice-1203.pdf");
    await wait(650);
    addTrace("extract", "提取发票字段", "3 条记录 · 供应商 / 发票号 / 金额", "success");
    await wait(500);
    addTrace("write", "生成汇总产物", "写入隔离沙箱，不修改源文件", "success");
    addEffect("sandbox/invoice-summary.xlsx");
    setPreview(records);
    $("#artifact-state").textContent = "pending verification";
    $("#artifact-state").className = "mini-badge";
    $("#artifact-summary").textContent = "3 条记录 · 明细合计 ¥4,480.00";
    setPhase("execute", "done");

    setPhase("verify", "active");
    setVerdict("recovery", "验证发现异常", "明细完整，但汇总结果与独立复算不一致。", "0.55");
    setCheck("files", "pass", "3 / 3 源文件完整");
    setCheck("schema", "pass", "3 个必需字段全部合规");
    setCheck("totals", "running", "独立复算中");
    addTrace("verify", "发现合计不符", "写入值 ¥5,480.00 ≠ 复算值 ¥4,480.00", "error");
    await wait(900);
    setCheck("totals", "fail", "差异 ¥1,000.00，阻止交付");
    setPhase("verify", "error");
    setRunStatus("error", "等待重新规划");
    $("#recovery-title").textContent = "合计校验失败 · 可恢复";
    $("#recovery-copy").textContent = "定位到汇总公式引用偏移。保留源数据与审计轨迹，重新规划受影响步骤。";
    $("#recovery-slot").hidden = false;
    state.awaitingRecovery = true;
    recoverButton.focus({ preventScroll: true });
    announce("验证失败：合计不符。等待点击重新规划。");
  }

  async function recoverAndFinish(goal, runId) {
    if (goalInput.value.trim() !== PRESET_GOAL) {
      state.awaitingRecovery = false;
      $("#recovery-slot").hidden = true;
      setRunStatus("error", "需要新的 Contract");
      setVerdict("error", "拒绝恢复", "目标已偏离预设场景，不能复用原发票任务的恢复计划。", "—");
      addTrace("contract", "拒绝跨目标恢复", "恢复计划必须绑定原 Artifact Contract 与目标。", "error");
      setControls(false);
      announce("目标已改变，拒绝跨任务恢复");
      return;
    }
    state.running = true;
    setControls(true);
    $("#recovery-slot").hidden = true;
    setRunStatus("running", "恢复执行中");
    setPhase("verify", "replanned");
    setPhase("plan", "replanned");
    setVerdict("recovery", "正在重新规划", "仅重做汇总计算与产物写入，重新执行全部验证。", "0.72");
    addTrace("replan", "重新规划", "修正汇总范围：INV-1201–1203；无需重新读取源文件", "replan");
    await wait(750);
    setPhase("plan", "done");
    setPhase("execute", "active");
    addTrace("write", "重写汇总产物", "原子替换 sandbox/invoice-summary.xlsx", "success");
    addEffect("sandbox/invoice-summary.xlsx");
    await wait(600);
    setPhase("execute", "done");
    setPhase("verify", "active");
    setCheck("totals", "running", "重新复算中");
    addTrace("verify", "复算汇总合计", "1,280 + 860 + 2,340 = ¥4,480.00", "success");
    await wait(700);
    setCheck("totals", "pass", "明细 = 汇总 = ¥4,480.00");
    setCheck("hash", "running", "计算文件指纹");
    await wait(500);
    setCheck("hash", "pass", "sha256: 7d41…c9e2（模拟）");
    $("#evidence-score").textContent = "4 / 4";
    $("#artifact-state").textContent = "verified";
    $("#artifact-state").className = "mini-badge is-ready";
    $("#artifact-hash").textContent = "sha256: 7d41b2…c9e2";
    setPhase("verify", "done");
    setVerdict("running", "验证通过，正在审计", "四项证据齐全，正在封存可回放轨迹。", "0.98");
    addTrace("verify", "全部验证通过", "files ✓ · schema ✓ · totals ✓ · hash ✓", "success");
    await wait(600);
    setPhase("audit", "active");
    addTrace("audit", "记录副作用", "2 次沙箱写入 · 0 次源文件修改 · 0 次外发");
    await wait(500);
    addTrace("audit", "封存任务轨迹", "目标、决策、失败、重规划与验证证据可回放", "success");
    setPhase("audit", "done");
    setRunStatus("success", "目标达成 / 已验证");
    setVerdict("success", "目标达成，已验证", "3 条发票完整入表，合计一致；产物与全部证据已封存。", "0.99");
    state.running = false;
    setControls(false);
    announce("GoalCUA 演示结束：重新规划后验证通过，目标达成");
  }

  async function runDemo() {
    if (state.running) {
      state.paused = !state.paused;
      if (state.paused) { pauseWait(); setRunStatus("idle", "已暂停"); setControls(true, true); }
      else { state.paused = false; resumeWait(); setRunStatus("running", "执行中"); setControls(true, false); }
      return;
    }
    const goal = goalInput.value.trim();
    if (!goal) {
      goalInput.setAttribute("aria-invalid", "true");
      goalInput.focus();
      announce("请输入任务目标");
      return;
    }
    goalInput.removeAttribute("aria-invalid");
    if (goal !== PRESET_GOAL) {
      resetDemo();
      setRunStatus("error", "需要新的 Contract");
      setVerdict("error", "超出当前 Demo 范围", "这个目标没有预设的 Artifact Contract 与验证器。系统不能复用发票剧本并宣称成功。", "—");
      addTrace("contract", "拒绝未定义目标", "当前 Demo 只承诺预设发票场景；新目标需要先定义产出、验收与副作用边界。", "error");
      announce("该目标超出当前概念 Demo 范围，未执行任何操作");
      return;
    }
    resetDemo();
    const runId = state.runId;
    state.running = true;
    state.startedAt = performance.now();
    setControls(true);
    setRunStatus("running", "执行中");
    addTrace("start", "任务开始", goal);
    try {
      if (state.mode === "action") await runActionCentric(goal, runId);
      else await runGoalCUA(goal, runId);
      if (runId === state.runId && state.mode === "goal") {
        state.running = false;
        setControls(false);
        if (state.awaitingRecovery) goalInput.disabled = true;
      } else if (runId === state.runId) {
        state.running = false;
        setControls(false);
      }
    } catch (error) {
      if (runId === state.runId) {
        if (error instanceof Error && error.message === "__demo_reset__") return;
        setRunStatus("error", "演示异常");
        setVerdict("error", "演示中断", error instanceof Error ? error.message : "未知错误");
        state.running = false;
        setControls(false);
      }
    }
  }

  modeButtons.forEach((button) => button.addEventListener("click", () => selectMode(button.dataset.mode)));
  replayButton.addEventListener("click", runDemo);
  resetButton.addEventListener("click", resetDemo);
  recoverButton.addEventListener("click", async () => {
    if (!state.running && state.mode === "goal" && state.awaitingRecovery) await recoverAndFinish(goalInput.value.trim(), state.runId);
  });
  $("#preset-button").addEventListener("click", () => {
    if (state.running) return;
    goalInput.value = PRESET_GOAL;
    goalInput.removeAttribute("aria-invalid");
    resetDemo();
    announce("已恢复预设任务");
  });
  goalInput.addEventListener("input", () => goalInput.removeAttribute("aria-invalid"));
  goalInput.addEventListener("keydown", (event) => { if (event.key === "Enter") runDemo(); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && state.running) { state.paused = true; pauseWait(); setRunStatus("idle", "已暂停"); setControls(true, true); }
  });
  resetDemo();
})();
