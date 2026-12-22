import {splitSpans} from "./offsets.mjs";

const byId = (id) => document.getElementById(id);
const views = new Set(["playground", "evaluation", "policy", "audit", "controls"]);
const actions = new Set(["allow", "redact", "replace", "block"]);
const presets = {
  support: "Please send the training case summary to taylor@example.invalid. The case is ready for review.",
  card: "The synthetic payment fixture used test card 4242 4242 4242 4242. Check settlement.",
  ssn: "Synthetic identity training record. SSN: 234-56-7891. Review the onboarding task.",
  clean: "Review the training checklist and summarize the next steps for the team.",
};
const entityLabels = {
  US_SSN: "US SSN", US_ITIN: "US ITIN", CREDIT_CARD: "Payment card",
  EMAIL: "Email address", US_PHONE: "US phone", ABA_ROUTING: "ABA routing",
  BANK_ACCOUNT: "Bank account", API_KEY: "API key or token",
};
const metrics = {
  precision: "Precision", recall: "Recall", f1: "Exact-span F1", noisy_recall: "Noisy-input recall",
  complete_leaks: "Complete identifier leakage", partial_leaks: "Attributable partial leakage",
  incorrect_blocks: "Incorrect blocks", unexpected_forwards: "Unexpected provider calls",
  unclassified: "Unclassified forwarded occurrences",
};
const ablations = {
  regex: "Basic regex baseline", pdp_no_card_luhn: "Card Luhn check disabled",
  pdp_no_normalization: "Normalization disabled", pdp_no_context_disposition: "Contextual disposition disabled",
  pdp_no_reconstruction: "Reconstruction disabled",
};
const stages = {detector: "Detector", gateway_asgi: "Gateway via ASGI mock"};
const providerLabels = {
  pending: "Invocation unknown", not_invoked: "Not invoked",
  succeeded: "Invoked · succeeded", failed: "Invoked · failed",
};
const fmt = new Intl.NumberFormat("en-US");
const percent = (value) => value === null ? "—" : `${(value * 100).toFixed(2)}%`;
const milliseconds = (value) => `${Number(value).toFixed(3)} ms`;
let token = "";
let policies = [];
let evaluationCache = null;
let connectController = null;
let sessionController = null;
let runController = null;
let current = "playground";

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function putNotice(id, text, error = false) {
  const node = byId(id);
  node.hidden = !text;
  node.textContent = text;
  node.classList.toggle("error", error);
}

function pill(text, tone = "idle") {
  return el("span", text, `pill ${tone}`);
}

function actionPill(action) {
  return actions.has(action) ? pill(action.toUpperCase(), action) : pill("—");
}

function reasonCodes(codes = []) {
  const list = el("div", null, "code-list");
  for (const code of codes) list.append(el("code", code, "code"));
  return list;
}

function table(headers, rows) {
  const element = el("table");
  const head = element.createTHead().insertRow();
  for (const title of headers) {
    const cell = el("th", title);
    cell.scope = "col";
    head.append(cell);
  }
  const body = element.createTBody();
  for (const data of rows) {
    const row = body.insertRow();
    for (const value of data) {
      const cell = row.insertCell();
      if (value instanceof Node) cell.append(value);
      else cell.textContent = value;
    }
  }
  return element;
}

async function request(path, {signal, body, auth = token} = {}) {
  const headers = {Authorization: `Bearer ${auth}`};
  const options = {headers, signal, cache: "no-store", credentials: "omit", redirect: "error"};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    options.method = "POST";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  return {status: response.status, ok: response.ok, data: await response.json()};
}

function changeView(view) {
  if (!views.has(view)) return;
  current = view;
  for (const key of views) byId(key).hidden = key !== view;
  for (const link of document.querySelectorAll("[data-view]")) {
    if (link.dataset.view === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (view === "policy" && token) renderPolicies();
  if (view === "evaluation" && token) void loadEvaluation();
  if (view === "audit" && token) void loadAudit();
}

function markExamples(active) {
  for (const button of document.querySelectorAll("[data-example]")) {
    button.setAttribute("aria-pressed", String(button.dataset.example === active));
  }
}

function inputCount() {
  byId("character-count").textContent = `${fmt.format(Array.from(byId("prompt").value).length)} / 8,192 characters`;
}

function resetPlay() {
  runController?.abort();
  runController = null;
  byId("run").disabled = false;
  byId("prompt").readOnly = false;
  const decision = byId("decision");
  decision.className = "pill idle";
  decision.textContent = "Awaiting evaluation";
  byId("output").classList.add("is-empty");
  byId("output").textContent = "Evaluate text to see the sanitized result.";
  byId("highlights").classList.add("is-empty");
  byId("highlights").textContent = "Detected spans appear here after evaluation.";
  byId("finding-count").textContent = "Awaiting evaluation";
  byId("findings-table").hidden = true;
  byId("findings-table").replaceChildren();
  byId("latency-label").textContent = "Detection time";
  byId("latency").textContent = "—";
  byId("reason-codes").replaceChildren();
  putNotice("run-status", "");
}

function updateSession() {
  const status = byId("session-status");
  status.lastChild.textContent = token ? "Connected" : "Disconnected";
  status.classList.toggle("online", Boolean(token));
  byId("session-button").textContent = token ? "Disconnect" : "Connect gateway";
  const active = policies.find((policy) => policy.active);
  byId("active-policy").textContent = active ? `${active.policy_id} · v${active.version}` : "Connect to view";
}

function disconnect() {
  connectController?.abort();
  sessionController?.abort();
  token = "";
  policies = [];
  evaluationCache = null;
  byId("token").value = "";
  byId("prompt").value = "";
  markExamples("");
  inputCount();
  resetPlay();
  updateSession();
  byId("evaluation-content").hidden = true;
  byId("evaluation-content").replaceChildren();
  byId("policy-content").hidden = true;
  byId("policy-picker").replaceChildren();
  byId("policy-rules").replaceChildren();
  byId("audit-table").hidden = true;
  byId("audit-table").replaceChildren();
  byId("audit-count").textContent = "—";
  putNotice("evaluation-status", "Connect to view benchmark evidence.");
  putNotice("policy-status", "Connect to view policy rules.");
  putNotice("audit-status", "Connect to view audit events.");
}

function openConnect() {
  putNotice("connect-status", "");
  byId("connect-dialog").showModal();
}

function renderFindings(text, findings) {
  const preview = byId("highlights");
  preview.replaceChildren();
  preview.classList.toggle("is-empty", !findings.length);
  if (!findings.length) {
    preview.textContent = "No entities detected in this input.";
  } else {
    for (const part of splitSpans(text, findings)) {
      if (!part.entity) {
        preview.append(document.createTextNode(part.text));
        continue;
      }
      const marker = el("mark", part.text);
      marker.title = entityLabels[part.entity] || part.entity;
      marker.dataset.tone = ["US_SSN", "US_ITIN", "API_KEY"].includes(part.entity) ? "tax"
        : ["CREDIT_CARD", "ABA_ROUTING", "BANK_ACCOUNT"].includes(part.entity) ? "finance" : "contact";
      preview.append(marker);
    }
  }
  byId("finding-count").textContent = `${findings.length} detected`;
  byId("findings-table").hidden = !findings.length;
  if (findings.length) {
    const rows = findings.map((hit) => [
      entityLabels[hit.entity_type] || hit.entity_type,
      percent(hit.confidence),
      el("code", `[${hit.start}, ${hit.end})`),
      reasonCodes(hit.reason_codes),
    ]);
    byId("findings-table").replaceChildren(table(["Entity", "Confidence", "Character span", "Reason codes"], rows));
  }
}

async function runPlay(event) {
  event.preventDefault();
  if (!token) {
    openConnect();
    return;
  }
  const text = byId("prompt").value;
  if (!text.trim() || Array.from(text).length > 8192) {
    putNotice("run-status", "Enter between 1 and 8,192 characters of synthetic text.", true);
    return;
  }
  resetPlay();
  const controller = new AbortController();
  runController = controller;
  byId("run").disabled = true;
  byId("prompt").readOnly = true;
  putNotice("run-status", "Evaluating against the local gateway…");
  const start = performance.now();
  const body = {text};
  try {
    const analysis = request("/v1/analyze", {body, signal: controller.signal});
    const inspection = request("/v1/sanitize", {body, signal: controller.signal}).then((reply) => (
      {...reply, elapsed: performance.now() - start}
    ));
    const [found, result] = await Promise.all([analysis, inspection]);
    if (controller.signal.aborted) return;
    if ([found.status, result.status].includes(401)) {
      disconnect();
      openConnect();
      putNotice("connect-status", "The gateway rejected this token. Enter the current token.", true);
      return;
    }
    if (found.ok) renderFindings(text, found.data.findings);
    else byId("highlights").textContent = "Detection metadata unavailable.";
    const action = result.ok ? result.data.action : result.status === 403 ? "block" : null;
    const output = byId("output");
    if (!actions.has(action)) {
      output.textContent = "The gateway returned no sanitized text.";
      putNotice("run-status", `Evaluation stopped (HTTP ${result.status}).`, true);
    } else {
      byId("decision").className = `pill ${action}`;
      byId("decision").textContent = action.toUpperCase();
      output.textContent = action === "block" ? "Policy blocked this request." : result.data.text;
      output.classList.toggle("is-empty", action === "block");
      putNotice("run-status", found.ok ? "" : "The gateway returned a decision. Detection metadata was unavailable.");
    }
    byId("reason-codes").replaceChildren(...reasonCodes(result.data.reason_codes).childNodes);
    byId("latency-label").textContent = "Preview response";
    byId("latency").textContent = milliseconds(result.elapsed);
    // The audit record exposes the measured server-side detector time.
    const audit = await request(
      "/v1/dashboard/audit", {signal: controller.signal},
    ).catch(() => null);
    if (!controller.signal.aborted && audit?.ok) {
      const item = audit.data.find((entry) => entry.request_id === result.data.request_id);
      if (item) {
        byId("latency-label").textContent = "Detection time";
        byId("latency").textContent = milliseconds(item.detection_ms);
      }
    }
  } catch {
    if (!controller.signal.aborted) {
      putNotice("run-status", "The gateway could not finish the evaluation. Check the local connection.", true);
    }
  } finally {
    if (runController === controller) {
      byId("run").disabled = false;
      byId("prompt").readOnly = false;
      runController = null;
    }
  }
}

function card(title) {
  const wrapper = el("article", null, "panel");
  const head = el("div", null, "card-head");
  head.append(el("h2", title));
  const content = el("div", null, "fig-body");
  wrapper.append(head, content);
  return {wrapper, content};
}

function metricCard(title, runs, group) {
  const {wrapper, content} = card(title);
  for (const key of Object.keys(runs[0][group])) {
    const metric = el("div", null, "metric");
    metric.append(el("h3", metrics[key]));
    runs.forEach((run, index) => {
      const observation = run[group][key];
      const trace = el("div", null, `trace ${runs.length > 1 && index === 0 ? "first" : ""}`);
      trace.append(el("span", run.version));
      if (observation === null || observation.rate === null) {
        trace.append(el("span", "Unmeasured"));
      } else {
        const meter = el("meter");
        meter.min = 0;
        meter.max = 1;
        meter.value = observation.rate;
        meter.setAttribute("aria-label", `${run.version} ${metrics[key]}`);
        trace.append(meter);
        trace.append(el("small", `${percent(observation.rate)} · ${fmt.format(observation.count)}/${fmt.format(observation.total)}`));
      }
      metric.append(trace);
    });
    content.append(metric);
  }
  if (group === "enforcement") {
    content.append(el("p", "Leakage uses forwarded restricted occurrences. Incorrect blocks use expected-forward requests. Unexpected calls use expected blocks.", "notice"));
  }
  return wrapper;
}

function latencyCard(runs) {
  const {wrapper, content} = card("Processing latency");
  const inputSizes = runs.flatMap((run) => run.latency.map((entry) => entry.characters));
  if (!inputSizes.length) {
    content.append(el("p", "Latency unavailable for these runs.", "notice"));
    return wrapper;
  }
  const shortest = Math.min(...inputSizes);
  content.append(el("p", `P95 at ${shortest} characters. Bars share a scale within each stage.`, "notice"));
  for (const [stage, label] of Object.entries(stages)) {
    const values = runs.map((run) => ({
      version: run.version,
      row: run.latency.find((entry) => entry.stage === stage && entry.characters === shortest),
    })).filter((item) => item.row);
    if (!values.length) continue;
    const max = Math.max(...values.map(({row}) => row.p95_ms), 0.001);
    const metric = el("div", null, "metric");
    metric.append(el("h3", label));
    values.forEach(({version, row}, index) => {
      const trace = el("div", null, `trace ${values.length > 1 && index === 0 ? "first" : ""}`);
      const meter = el("meter");
      meter.min = 0;
      meter.max = max;
      meter.value = row.p95_ms;
      meter.setAttribute("aria-label", `${version} ${label} P95`);
      trace.append(el("span", version), meter, el("small", milliseconds(row.p95_ms)));
      metric.append(trace);
    });
    content.append(metric);
  }
  const rows = runs.flatMap((run) => run.latency.map((entry) => [
    run.version, fmt.format(entry.characters), stages[entry.stage],
    milliseconds(entry.p50_ms), milliseconds(entry.p95_ms),
  ]));
  const details = el("details");
  const scroll = el("div", null, "table-scroll");
  scroll.append(table(["Run", "Characters", "Stage", "P50", "P95"], rows));
  details.append(el("summary", "P50 and P95 by input size"), scroll);
  content.append(details, el("p", "Local ASGI timings exclude live provider latency.", "notice"));
  wrapper.classList.add("benchmark-extra");
  return wrapper;
}

function ablationCard(runs) {
  const {wrapper, content} = card("Ablation results");
  const rows = runs.flatMap((run) => Object.entries(run.ablations).map(([key, score]) => [
    run.version, ablations[key] || key, percent(score.precision), percent(score.recall), percent(score.f1),
  ]));
  const scroll = el("div", null, "table-scroll");
  scroll.append(table(["Run", "Configuration", "Precision", "Recall", "F1"], rows));
  content.append(scroll);
  for (const run of runs) {
    const result = run.egress_ablation;
    if (result) {
      content.append(el("p", `${run.version} with independent egress disabled recorded ${result.provider_calls_expected_block}/${result.expected_block} unexpected provider calls and ${result.leaked_entities}/${result.forwarded_restricted_entities} complete leaks among forwarded occurrences.`, "notice"));
    }
  }
  wrapper.classList.add("benchmark-extra");
  return wrapper;
}

function evaluationBlock(title, runs, detail) {
  const block = el("div", null, "benchmark-scope");
  block.append(el("h2", title), el("p", detail, "benchmark-intro"));
  const grid = el("div", null, "benchmark-grid");
  grid.append(metricCard("Extraction quality", runs, "quality"), metricCard("Gateway enforcement", runs, "enforcement"));
  block.append(grid);
  const measured = runs.filter((run) => run.presidio.status === "measured");
  if (measured.length) {
    const comparator = card("Presidio · Shared entity coverage");
    const rows = measured.map((run) => [
      run.version, run.presidio.coverage.join(", "), percent(run.presidio.micro.precision),
      percent(run.presidio.micro.recall), percent(run.presidio.micro.f1),
    ]);
    comparator.content.append(table(["Run", "Coverage", "Precision", "Recall", "F1"], rows));
    comparator.wrapper.classList.add("benchmark-extra");
    block.append(comparator.wrapper);
  } else {
    block.append(el("p", "Presidio unavailable for this benchmark.", "notice benchmark-extra"));
  }
  block.append(latencyCard(runs));
  if (runs.some((run) => Object.keys(run.ablations).length)) block.append(ablationCard(runs));
  block.append(el("p", `Source artifacts: ${runs.map((run) => run.source).join(", ")}`, "notice benchmark-extra"));
  return block;
}

async function loadEvaluation() {
  const signal = sessionController.signal;
  const status = "evaluation-status";
  const output = byId("evaluation-content");
  try {
    if (!evaluationCache) {
      putNotice(status, "Reading versioned benchmark artifacts…");
      const response = await request("/v1/dashboard/evaluation", {signal});
      if (signal.aborted) return;
      if (!response.ok) throw new Error("Evidence unavailable");
      evaluationCache = response.data;
    }
    const shared = evaluationCache.shared_v2;
    const rc2 = evaluationCache.separate_rc2;
    const v4 = evaluationCache.shared_v4;
    output.replaceChildren(
      evaluationBlock("Security holdout v4", v4,
        `Shared synthetic holdout | ${fmt.format(v4[0].text_count)} text records and ${fmt.format(v4[0].gateway_count)} gateway cases. Noisy recall uses modified inputs only. Two fault-labelled negatives reached the mock without invoking the injected policy fault in either run.`),
      evaluationBlock("PrivacyBench-US v2", shared,
        `Shared synthetic holdout | ${fmt.format(shared[0].text_count)} text records and ${fmt.format(shared[0].gateway_count)} gateway cases`),
      evaluationBlock("rc2 security holdout", [rc2],
        `Separate synthetic holdout | ${fmt.format(rc2.text_count)} text records and ${fmt.format(rc2.gateway_count)} gateway cases`),
    );
    output.hidden = false;
    putNotice(status, "");
  } catch {
    if (!signal.aborted) putNotice(status, "Benchmark artifacts are unavailable in this checkout.", true);
  }
}

function renderPolicies() {
  const picker = byId("policy-picker");
  const currentValue = picker.value;
  picker.replaceChildren(...policies.map((item) => new Option(
    `${item.policy_id} · v${item.version}${item.active ? " (active)" : ""}`, item.policy_id,
  )));
  picker.value = currentValue && policies.some((item) => item.policy_id === currentValue)
    ? currentValue : policies.find((item) => item.active)?.policy_id || "";
  renderRuleTable();
  putNotice("policy-status", "");
  byId("policy-content").hidden = false;
}

function renderRuleTable() {
  const policy = policies.find((item) => item.policy_id === byId("policy-picker").value);
  if (!policy) return;
  const meta = el("dl", null, "policy-meta");
  for (const [label, value] of [
    ["Version", policy.version], ["Destination", policy.destination],
    ["Default action", policy.default_action.toUpperCase()],
  ]) {
    const item = el("div");
    item.append(el("dt", label), el("dd", value));
    meta.append(item);
  }
  const rows = policy.rules.map((rule) => [
    entityLabels[rule.entity_type] || rule.entity_type, actionPill(rule.action),
    rule.min_confidence === null ? "Default" : percent(rule.min_confidence),
    actionPill(rule.suspicious_action),
  ]);
  const scroll = el("div", null, "table-scroll");
  scroll.append(table(["Entity", "Confirmed action", "Minimum confidence", "Suspicious action"], rows));
  byId("policy-rules").replaceChildren(meta, scroll, el("p",
    "Unmatched or below-threshold confirmed findings use the default. Suspicious findings use the listed action. A block applies to the entire request.",
    "panel-note"));
}

async function loadAudit() {
  if (!token) {
    openConnect();
    return;
  }
  const signal = sessionController.signal;
  putNotice("audit-status", "Reading local decision metadata…");
  byId("refresh-audit").disabled = true;
  try {
    const response = await request("/v1/dashboard/audit", {signal});
    if (signal.aborted) return;
    if (!response.ok) throw new Error("Audit unavailable");
    const rows = response.data.map((item) => {
      const date = new Date(item.timestamp);
      const time = el("time", date.toLocaleString());
      time.dateTime = item.timestamp;
      return [
        time, el("code", item.request_id, "mono"),
        `${item.policy_id} · v${item.policy_version}`,
        item.entity_types.map((key) => entityLabels[key] || key).join(", ") || "None",
        actionPill(item.action), providerLabels[item.provider_status] || "Unknown",
      ];
    });
    byId("audit-count").textContent = `${rows.length} events`;
    byId("audit-table").hidden = !rows.length;
    byId("audit-table").replaceChildren(table(
      ["Timestamp", "Request ID", "Policy", "Entity types", "Decision", "Provider"], rows,
    ));
    putNotice("audit-status", rows.length ? "" : "No retained events. Evaluate a synthetic sample to create audit metadata.");
  } catch {
    if (!signal.aborted) putNotice("audit-status", "Audit metadata is unavailable.", true);
  } finally {
    byId("refresh-audit").disabled = false;
  }
}

byId("session-button").addEventListener("click", () => token ? disconnect() : openConnect());
byId("connect-cancel").addEventListener("click", () => byId("connect-dialog").close());
byId("connect-dialog").addEventListener("close", () => {
  connectController?.abort();
  byId("token").value = "";
});
byId("connect-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const proposed = byId("token").value.trim();
  byId("token").value = "";
  const controller = new AbortController();
  connectController = controller;
  byId("connect-submit").disabled = true;
  putNotice("connect-status", "Connecting to the local gateway…");
  try {
    const response = await request("/v1/dashboard/policies", {auth: proposed, signal: controller.signal});
    if (controller.signal.aborted) return;
    if (!response.ok) {
      putNotice("connect-status", response.status === 401
        ? "The gateway rejected this token." : "The gateway could not load the configured policies.", true);
      return;
    }
    token = proposed;
    policies = response.data;
    sessionController = new AbortController();
    updateSession();
    byId("connect-dialog").close();
    changeView(current);
  } catch {
    if (!controller.signal.aborted) putNotice("connect-status", "The local gateway could not be reached.", true);
  } finally {
    byId("connect-submit").disabled = false;
  }
});
byId("play-form").addEventListener("submit", runPlay);
byId("policy-picker").addEventListener("change", renderRuleTable);
byId("refresh-audit").addEventListener("click", loadAudit);
byId("prompt").addEventListener("input", () => { markExamples(""); resetPlay(); inputCount(); });
for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    resetPlay();
    byId("prompt").value = presets[button.dataset.example];
    markExamples(button.dataset.example);
    inputCount();
  });
}
byId("clear").addEventListener("click", () => {
  byId("prompt").value = "";
  markExamples("");
  resetPlay();
  inputCount();
  byId("prompt").focus();
});
window.addEventListener("hashchange", () => changeView(location.hash.slice(1)));
window.addEventListener("pagehide", disconnect);
byId("prompt").value = presets.support;
inputCount();
changeView(views.has(location.hash.slice(1)) ? location.hash.slice(1) : "playground");
