"use strict";

const $ = (id) => document.getElementById(id);
const pageNames = { evidence: "Evidence Search", answers: "Verified Answers", compare: "Version Comparison", lab: "RAG Engineering Lab" };
const initialized = new Set();
const pending = new WeakMap();
const forms = { evidence: $("evidence-form"), answers: $("answers-form"), compare: $("compare-form") };
const statusText = {
  evidence_found: "Evidence found", answered: "Verified answer", insufficient_evidence: "Insufficient evidence",
  needs_version: "Choose an exact release", unknown_version: "Release is outside the index",
  partial_comparison: "Partial comparison", invalid_request: "Invalid request", index_unavailable: "Index unavailable",
  embeddings_unavailable: "Embeddings unavailable", embeddings_busy: "Embeddings busy", internal_error: "Local application error", lab_unavailable: "Archive unavailable",
  no_supported_relation: "No supported relation", setting_value: "Setting value", changed_value: "Default changed",
  unchanged_value: "Default unchanged", different_values: "Different values", equal_values: "Equal values",
  removed: "Removed", introduced: "Introduced", present_in_both: "Documented in both",
};
const reasons = {
  outside_structured_contract: "G3 can verify exact setting defaults, generated template values, and dated introduction or removal notices.",
  unsupported_fact: "The selected release does not contain a verified fact for this request.",
  outside_supported_claims: "This question is outside the supported retrieval scope. Try a Django setting, file storage topic, or release change.",
  exact_selector_required: "Choose a snapshot such as 4.2.0, 5.0.0, or 5.2.0.",
  conflicting_selector: "The question mentions a different release from the selected version.",
  release_not_indexed: "Only the pinned releases listed in the workspace are available.",
  no_eligible_matches: "No eligible passage matches this question in the selected release.",
  no_conclusive_evidence: "The indexed source does not establish this side.",
  conflicting_evidence: "Eligible source records disagree. DRIFT withheld a verdict.",
  evidence_budget_exceeded: "More matching records exist than the bounded verifier can assess safely.",
  partition_unavailable: "Run the documented corpus and index preparation commands, then try again.",
  embedding_slot_busy: "An embedding request is in progress. Try again when it completes.",
  embeddings_missing: "The selected release is missing a vector index. BM25 remains available.",
  embedding_model_missing: "The local embedding artifacts are missing. BM25 remains available.",
  embedding_runtime_unavailable: "The optional local embedding runtime is unavailable. BM25 remains available.",
  invalid_comparison_scope: "Choose one release for a framework/template comparison, or two releases for a version comparison.",
  invalid_body: "Check the question, release selector, and comparison fields.",
  archive_unavailable: "One or more public archive receipts are missing or failed integrity checks.",
};
const helpful = (code) => statusText[code] || code?.replaceAll("_", " ") || "Unavailable";
let lab;
let labView = "generation";
let labDataset = "existing";

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined && text !== null) item.textContent = String(text);
  return item;
}
function add(parent, ...children) { parent.append(...children); return parent; }
function badge(text, tone = "") { return element("span", ("badge " + tone).trim(), text); }
function state(status, reason) {
  const box = element("div", "empty");
  const message = reasons[reason] || (status === "embeddings_unavailable"
    ? "The selected semantic index could not be loaded. Switch to BM25 or check the local artifacts."
    : reason ? helpful(reason) + "." : "Check the local service and try again.");
  return add(box, element("h3", "", helpful(status)), element("p", "", message));
}
function pairList(pairs) {
  const list = element("dl");
  for (const [key, value] of pairs) {
    if (value !== undefined && value !== null) add(list, add(element("div"), element("dt", "", key), element("dd", "", value)));
  }
  return list;
}
function tracePanel(trace, title = "Stage timings") {
  const outline = element("section", "panel inspector");
  add(outline, element("h3", "", title));
  const list = element("ul", "trace-list");
  for (const stage of trace || []) add(list, add(element("li"), element("span", "", helpful(stage.stage)), element("span", "", ms(stage.us) + " ms")));
  return add(outline, list.children.length ? list : element("p", "tiny", "No stage samples"));
}
function ms(us) { return Number.isFinite(us) ? (us / 1000).toFixed(us < 100 ? 3 : 2) : "—"; }
function reportInspector(el, result, method) {
  const scope = element("section", "panel inspector");
  add(scope, element("h3", "", "Request details"), pairList([
    ["Requested", result.requested_version || "Unspecified"], ["Resolved", result.resolved_version || "—"],
    ["Method", method], ["Elapsed", ms(result.elapsed_us) + " ms"],
    ["Commit", result.commit?.slice(0, 10)], ["Request", result.request_id?.slice(0, 10)],
  ]));
  el.replaceChildren(scope, tracePanel(result.trace));
}

function citation(item, rank) {
  const card = element("article", "panel result-card");
  const source = item.source || {};
  const info = element("div", "evidence-title");
  const line = source.line === source.end_line ? source.line : source.line + "–" + source.end_line;
  add(info, element("h3", "", source.heading || item.subject), element("p", "source-path", source.path + " · L" + line));
  const scores = [["BM25", item.bm25], ["cosine", item.cosine], ["RRF", item.rrf]]
    .filter(([, value]) => Number.isFinite(value)).map(([label, value]) => label + " " + value.toFixed(4));
  const head = add(element("div", "evidence-top"), element("span", "rank", String(rank).padStart(2, "0")), info);
  if (scores.length) add(head, element("span", "score", scores.join("  ·  ")));
  const foot = add(element("div", "result-footer"), badge(helpful(item.surface || "reference"), "good"),
    badge("Django " + item.applies_to), badge(source.commit?.slice(0, 8) || "Source"));
  if (item.event_release) add(foot, badge("Event " + item.event_release, "warn"));
  const snippet = element("pre", "", item.snippet);
  const target = source.url;
  if (typeof target === "string" && /^https:\/\/github\.com\/django\/django\/blob\/[a-f0-9]{40}\/[A-Za-z0-9_./-]+#L[0-9]+(?:-L[0-9]+)?$/.test(target)) {
    const link = element("a", "", "Pinned source ↗");
    link.href = target;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    add(foot, link);
  }
  const details = add(element("details", "citation-details"), element("summary", "", "Citation details"),
    pairList([["Snapshot commit", source.commit], ["Lines", line], ["Byte span", source.byte_span?.join("–")],
      ["Applicability", item.applies_to]]));
  return add(card, head, snippet, foot, details);
}

function evidenceResult(result, params) {
  const items = result.evidence || [];
  $("evidence-count").textContent = items.length ? items.length + " matches" : "";
  $("evidence-list").replaceChildren(...(items.length ? items.map((item, i) => citation(item, i + 1))
    : [state(result.status, result.reason)]));
  reportInspector($("evidence-inspector"), result, { lexical: "BM25", dense: "Dense cosine", hybrid: "Hybrid RRF" }[params.retrieval]);
}
function answerResult(result) {
  const ele = $("answers-list");
  if (result.status === "answered") {
    const box = element("article", "panel answer-card");
    const finding = result.claim?.sides?.value;
    add(box, add(element("div", "badges"), badge("Verified · G3", "good"), badge("Django " + result.resolved_version),
      badge(finding?.condition || "Structured fact")), element("h2", "", result.answer),
      element("p", "", "Supported by the pinned scope and source shown below."));
    const citations = (result.citations || []).map((item, i) => citation(item, i + 1));
    ele.replaceChildren(box, element("h2", "", "Supporting evidence"), ...citations);
  } else {
    const notice = state(result.status, result.reason);
    if (result.status === "insufficient_evidence") {
      const find = element("button", "chip", "Search evidence for this question");
      find.type = "button";
      find.addEventListener("click", () => {
        forms.evidence.elements.question.value = forms.answers.elements.question.value;
        forms.evidence.elements.version.value = forms.answers.elements.version.value;
        initialized.add("evidence");
        location.hash = "evidence";
        forms.evidence.requestSubmit();
      });
      add(notice, element("p", "", " "), find);
    }
    ele.replaceChildren(notice);
  }
  reportInspector($("answers-inspector"), result, "G3 deterministic");
}

function literal(value) {
  if (!value) return "—";
  const child = value.value;
  if (value.type === "bool") return child ? "True" : "False";
  if (value.type === "none") return "None";
  if (value.type === "str") return JSON.stringify(child);
  if (value.type === "dict") {
    return "{\n" + Object.entries(child).map(([key, item]) => "  " + JSON.stringify(key) + ": " + literal(item).replaceAll("\n", "\n  ")).join(",\n") + "\n}";
  }
  if (value.type === "list" || value.type === "tuple") {
    const list = child.map(literal).join(", ");
    return value.type === "list" ? "[" + list + "]" : "(" + list + (child.length === 1 ? "," : "") + ")";
  }
  return String(child);
}
function comparisonResult(result) {
  const ele = $("compare-results");
  if (!result.sides?.length) {
    ele.replaceChildren(state(result.status, result.reason));
    return;
  }
  const decision = result.verdict || {};
  const outcome = decision.kind && decision.kind !== "insufficient_evidence" ? helpful(decision.kind) : "Insufficient evidence";
  const headline = add(element("article", "panel answer-card"), add(element("div", "badges"),
    badge(helpful(result.status), result.status === "partial_comparison" ? "warn" : "good"),
    badge("Deterministic comparison")), element("h2", "", result.subject + " · " + outcome),
    element("p", "", decision.event_release ? "Documented event in Django " + decision.event_release
      : reasons[decision.reason] || (decision.kind === "insufficient_evidence"
        ? "The available evidence cannot establish a comparison." : "Both sides were independently resolved against pinned sources.")));
  const sides = element("div", "comparison-sides");
  for (const side of result.sides) {
    const stateValue = side.observation || {};
    const labels = { from: "From", to: "To", framework: "Framework", template: "Template" };
    const header = add(element("article", "panel side-header"),
      element("h2", "", labels[side.side] + " · " + (side.resolved_version || side.requested_version || "Unspecified")),
      element("p", "kicker", "Requested " + (side.requested_version || "—") + " · Resolved " + (side.resolved_version || "—")),
      add(element("div", "badges"), badge(helpful(side.status), side.status === "evidence_found" ? "good" : "warn"),
        badge(helpful(stateValue.state))));
    if (stateValue.value) add(header, element("pre", "", literal(stateValue.value)));
    if (stateValue.event_release) add(header, badge("Event " + stateValue.event_release, "warn"));
    const content = add(element("div", "compare-side"), header);
    if (side.evidence?.length) {
      add(content, ...side.evidence.map((item, i) => citation(item, i + 1)));
    } else add(content, state(side.status, side.reason));
    if (side.trace?.length) add(content, tracePanel(side.trace, "Side timings"));
    add(sides, content);
  }
  ele.replaceChildren(headline, sides);
}

async function request(path, body, signal) {
  const options = { signal };
  if (body) Object.assign(options, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body) });
  const response = await fetch(path, options);
  return await response.json();
}
function bodyFor(page, form) {
  if (page === "compare") {
    const { subject, kind, from, to } = form.elements;
    return kind.value === "same" ? { subject: subject.value.trim(), version: from.value.trim() }
      : { subject: subject.value.trim(), from_version: from.value.trim(), to_version: to.value.trim(), kind: kind.value };
  }
  const body = { question: form.elements.question.value.trim(), version: form.elements.version.value.trim() || null };
  return page === "evidence" ? { ...body, retrieval: form.elements.retrieval.value } : body;
}
function submit(page, form) {
  pending.get(form)?.abort();
  const control = new AbortController();
  pending.set(form, control);
  const button = form.querySelector("button[type=submit]");
  const resultArea = $(page + "-results");
  const paths = { evidence: "/v1/query", answers: "/v1/answers", compare: "/v1/compare" };
  const views = { evidence: evidenceResult, answers: answerResult, compare: comparisonResult };
  const fields = bodyFor(page, form);
  button.disabled = true;
  resultArea.setAttribute("aria-busy", "true");
  request(paths[page], fields, control.signal).then((result) => {
    if (!control.signal.aborted) views[page](result, fields);
  }).catch((error) => {
    if (error.name !== "AbortError") views[page]({ status: "internal_error" }, fields);
  }).finally(() => {
    if (pending.get(form) === control) {
      button.disabled = false;
      resultArea.removeAttribute("aria-busy");
    }
  });
}

function renderTable(headers, values) {
  const table = element("table");
  const head = add(element("thead"), add(element("tr"), ...headers.map((label) => element("th", "", label))));
  const body = element("tbody");
  for (const row of values) {
    add(body, add(element("tr"), ...row.map((value) => typeof value === "string" ? element("td", "", value) : add(element("td"), value))));
  }
  return add(element("div", "table-scroll"), add(table, head, body));
}
const ratio = (part, total) => part + "/" + total;
function chart(rows, getCount, getTotal) {
  const viz = element("div", "lab-chart");
  for (const row of rows) {
    const bar = element("progress");
    bar.max = getTotal(row) || 1;
    bar.value = getCount(row);
    bar.setAttribute("aria-label", row.name + " " + ratio(bar.value, bar.max));
    add(viz, add(element("div", "chart-row"), element("span", "", row.name), bar,
      element("span", "", ratio(getCount(row), getTotal(row)))));
  }
  return viz;
}
function labGeneration(root) {
  const rows = lab.answering;
  const panel = add(element("article", "panel lab-panel"), element("h2", "", "Correct and supported answers"),
    element("p", "", "Matched public eligible pairs. G0 covers the matched seed only. Qwen and GPT-OSS rows use archived model results."),
    chart(rows, (r) => r.fully_correct_and_supported, (r) => r.answerable),
    add(element("aside", "latency-scope"), element("strong", "", "Different latency measurement scopes"),
      element("p", "", "G3 times the deterministic renderer only. Qwen times local inference, and GPT-OSS times the hosted HTTP call. These p50 values are unsuitable for a direct speed comparison.")));
  const data = rows.map((r) => [
    add(element("div"), element("strong", "", r.name), element("small", "", r.description)),
    ratio(r.fully_correct_and_supported, r.answerable), ratio(r.covered, r.opportunities),
    ratio(r.valid_exact_proposed_citations, r.proposed_citations),
    ratio(r.raw_semantically_supported_claims, r.raw_material_claims),
    ratio(r.candidates_wrong_version, r.version_sensitive),
    add(element("div"), element("span", "", r.p50_ms.toFixed(r.p50_ms < 1 ? 3 : 1) + " ms"), element("small", "", r.latency_scope)),
  ]);
  add(panel, renderTable(["Method", "Correct", "Coverage", "Exact citations", "Semantic support", "Wrong version", "Recorded p50 and scope"], data));
  root.replaceChildren(panel);
}
function labRetrieval(root) {
  const select = element("select");
  select.id = "lab-dataset";
  for (const [value, title] of [["existing", "Established development cases"], ["challenge", "Provisional semantic challenge"]]) {
    const option = element("option", "", title);
    option.value = value;
    add(select, option);
  }
  select.value = labDataset;
  const label = element("label", "", "Development dataset");
  label.htmlFor = select.id;
  select.addEventListener("change", () => { labDataset = select.value; renderLab(); $("lab-dataset").focus(); });
  const rows = lab.retrieval[labDataset];
  const panel = add(element("article", "panel lab-panel"), element("h2", "", "Retrieval ablations"),
    element("p", "", "A hit means at least one gold passage ranked in the top five. R1 is a mixed-version offline control."),
    add(element("div", "field lab-filter"), label, select), chart(rows, (r) => r.hits_at_5, (r) => r.answerable),
    add(element("aside", "latency-scope"), element("strong", "", "End-to-end retrieval p50"),
      element("p", "", "The retrieval experiment measures the complete retrieval request for each method.")));
  add(panel, renderTable(["Method", "Hit@5", "Gold passages recalled", "MRR@5", "Eligible", "Wrong version", "Retrieval p50"],
    rows.map((r) => [r.id + " · " + r.name, ratio(r.hits_at_5, r.answerable), ratio(r.recalled_at_5, r.gold_passages),
      r.mrr_at_5 === null ? "—" : r.mrr_at_5.toFixed(3), ratio(r.eligible, r.returned), String(r.wrong_version), r.p50_ms.toFixed(2) + " ms"])));
  root.replaceChildren(panel);
}
function labExamples(root) {
  const cards = element("div", "lab-grid");
  for (const example of lab.examples) {
    const card = add(element("article", "panel lab-card"), badge(example.outcome,
      /failed|contradictory/i.test(example.outcome) ? "warn" : "good"),
      element("h3", "", example.title), element("p", "kicker", "Archived · " + helpful(example.condition)));
    for (const claim of example.output) {
      add(card, element("blockquote", "", claim.text));
      if (claim.quote) add(card, element("pre", "", claim.citation + " · " + claim.quote));
    }
    if (example.typed_fields) add(card, element("pre", "", JSON.stringify(example.typed_fields, null, 2)));
    add(cards, add(card, element("p", "", example.takeaway)));
  }
  const resources = element("div", "lab-grid");
  for (const r of lab.resources) add(resources, add(element("article", "panel lab-card resource"), element("h3", "", r.name),
    element("p", "", r.runtime), pairList([
      ["Context tokens", r.context_tokens], ["Output cap", r.output_tokens], ["CPU threads", r.threads],
      ["Embedding dimensions", r.dimensions], ["Cold ready", r.cold_seconds?.toFixed(2) && r.cold_seconds.toFixed(2) + " s"],
      ["Peak working set", r.peak_working_set_bytes ? (r.peak_working_set_bytes / (2 ** 30)).toFixed(2) + " GiB" : null],
      ["Attempts", r.attempts], ["Reported tokens", r.reported_tokens?.toLocaleString()],
    ])));
  root.replaceChildren(cards, element("h2", "", "Configuration and resources"), resources);
}
async function renderLab() {
  const root = $("lab-content");
  if (!lab) {
    root.replaceChildren(element("p", "tiny", "Loading archived results…"));
    try {
      const result = await request("/v1/lab");
      if (result.status !== "archived") {
        root.replaceChildren(state(result.status, result.reason));
        return;
      }
      lab = result;
    } catch {
      root.replaceChildren(state("lab_unavailable", "archive_unavailable"));
      return;
    }
  }
  ({ generation: labGeneration, retrieval: labRetrieval, examples: labExamples })[labView](root);
}
function showScreen() {
  const selected = location.hash.slice(1);
  const page = Object.hasOwn(pageNames, selected) ? selected : "evidence";
  for (const screen of document.querySelectorAll("[data-screen]")) screen.hidden = screen.id !== page;
  for (const link of document.querySelectorAll("[data-page]")) {
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  $("crumb-current").textContent = pageNames[page];
  document.title = "DRIFT | " + pageNames[page];
  if (page === "lab") renderLab();
  else if (!initialized.has(page)) {
    initialized.add(page);
    forms[page].requestSubmit();
  }
}
function comparisonFields() {
  const same = forms.compare.elements.kind.value === "same";
  $("compare-to-field").hidden = same;
  $("from-label").textContent = same ? "Django release" : "From release";
}
for (const [page, form] of Object.entries(forms)) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submit(page, form);
  });
}
forms.compare.elements.kind.addEventListener("change", comparisonFields);
for (const button of document.querySelectorAll("[data-example]")) button.addEventListener("click", () => {
  const form = forms[button.dataset.example];
  form.elements.question.value = button.dataset.question;
  form.elements.version.value = button.dataset.version;
  form.requestSubmit();
});
for (const button of document.querySelectorAll("[data-comparison]")) button.addEventListener("click", () => {
  const form = forms.compare;
  Object.assign(form.elements.subject, { value: button.dataset.comparison });
  form.elements.kind.value = button.dataset.kind;
  form.elements.from.value = button.dataset.from;
  form.elements.to.value = button.dataset.to;
  comparisonFields();
  form.requestSubmit();
});
for (const button of document.querySelectorAll("[data-lab]")) button.addEventListener("click", () => {
  labView = button.dataset.lab;
  for (const item of document.querySelectorAll("[data-lab]")) item.setAttribute("aria-pressed", String(item === button));
  renderLab();
});
async function loadStatus() {
  const status = $("system-status");
  try {
    const [ready, releases] = await Promise.all([request("/readyz"), request("/v1/releases")]);
    const values = releases.releases || [];
    $("snapshot-tags").replaceChildren(...values.map((item) => element("span", "", item.version)));
    const choices = [...values.map((r) => r.version), "latest"].map((version) => {
      const option = element("option");
      option.value = version;
      return option;
    });
    if (values.length) $("release-options").replaceChildren(...choices);
    status.classList.toggle("warning", ready.status !== "ready");
    status.replaceChildren(element("span", "dot"), document.createTextNode(
      ready.status === "ready" ? "Local index ready" : "Index needs setup"));
  } catch {
    status.classList.add("warning");
    status.replaceChildren(element("span", "dot"), document.createTextNode("Local service unavailable"));
  }
}
window.addEventListener("hashchange", showScreen);
loadStatus();
showScreen();
