"use strict";

const $ = (id) => document.getElementById(id);
const SVG_NS = "http://www.w3.org/2000/svg";
const RELEASES = ["5.2.0", "5.0.0", "4.2.0"];
const prefersReduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

const pageNames = {
  evidence: "Evidence Search",
  answers: "Verified Answers",
  compare: "Version Comparison",
  lab: "RAG Engineering Lab",
};
const initialized = new Set();
const pending = new WeakMap();
const stages = {};
const forms = {
  evidence: $("evidence-form"),
  answers: $("answers-form"),
  compare: $("compare-form"),
};

const statusText = {
  evidence_found: "Evidence found",
  answered: "Verified answer",
  insufficient_evidence: "Insufficient evidence",
  needs_version: "Choose an exact release",
  unknown_version: "Release is outside the index",
  partial_comparison: "Partial comparison",
  invalid_request: "Invalid request",
  index_unavailable: "Index unavailable",
  embeddings_unavailable: "Embeddings unavailable",
  embeddings_busy: "Embeddings busy",
  internal_error: "Local application error",
  lab_unavailable: "Archive unavailable",
  no_supported_relation: "No supported relation",
  setting_value: "Setting value",
  changed_value: "Default changed",
  unchanged_value: "Default unchanged",
  different_values: "Different values",
  equal_values: "Equal values",
  removed: "Removed",
  introduced: "Introduced",
  present_in_both: "Documented in both",
};
const reasons = {
  outside_structured_contract: "G3 verifies exact setting defaults, generated template values, and dated introduction or removal notices.",
  unsupported_fact: "The selected release does not contain a verified fact for this request.",
  outside_supported_claims: "This question falls outside the indexed Django settings, storage, and release-note scope.",
  exact_selector_required: "Choose a pinned release such as 4.2.0, 5.0.0, or 5.2.0.",
  conflicting_selector: "The question mentions a different release from the selected version.",
  release_not_indexed: "Only the pinned releases listed in the top bar are available.",
  no_eligible_matches: "No eligible passage matches this question in the selected release.",
  no_conclusive_evidence: "The indexed source does not establish this side.",
  conflicting_evidence: "Eligible source records disagree. DRIFT withheld a verdict.",
  evidence_budget_exceeded: "More matching records exist than the bounded verifier can assess safely.",
  partition_unavailable: "Run the documented corpus and index preparation commands, then try again.",
  embedding_slot_busy: "An embedding request is already running. Retry when it completes.",
  embeddings_missing: "The selected release lacks a vector sidecar. Switch to BM25 or run index embed.",
  embedding_model_missing: "The local BGE model files are missing. BM25 remains available.",
  embedding_runtime_unavailable: "The optional embedding runtime is unavailable. BM25 remains available.",
  invalid_comparison_scope: "Choose one release for framework vs template, or two releases for a version comparison.",
  invalid_body: "Check the question, release selector, and comparison fields.",
  archive_unavailable: "One or more public archive receipts are missing or failed integrity checks.",
};
const helpful = (code) => statusText[code] || code?.replaceAll("_", " ") || "Unavailable";
let lab;
let labView = "generation";
let labDataset = "existing";
let feedbackTimer;
let svgIdSeq = 0;

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined && text !== null) item.textContent = String(text);
  return item;
}

function svgEl(tag, attrs = {}, text) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function add(parent, ...children) {
  parent.append(...children);
  return parent;
}

function tag(text, tone = "") {
  return element("span", ("tag " + tone).trim(), text);
}

function flashFeedback(text) {
  const el = $("control-feedback");
  if (!el) return;
  el.textContent = text;
  el.classList.add("is-active");
  clearTimeout(feedbackTimer);
  feedbackTimer = setTimeout(() => {
    el.classList.remove("is-active");
    el.textContent = "Partition ready";
  }, 2000);
}

/* Hallmark Furrow Generated Topographic Survey Contours */
function initSurveyMap() {
  const mounts = document.querySelectorAll(".stage-bg-mount");
  if (!mounts.length) return;
  const scenes = [];
  for (const mount of mounts) {
    const canvas = element("canvas", "survey-field");
    mount.replaceChildren(canvas);
    scenes.push({ mount, canvas, screen: mount.closest("[data-screen]") });
  }

  function elevation(x, y) {
    return (
      Math.sin(x * 0.011 + y * 0.006) * 1.4
      + Math.cos(x * 0.008 - y * 0.014) * 1.1
      + Math.sin((x + y) * 0.004) * 0.8
    );
  }

  function renderSurvey() {
    const cs = getComputedStyle(document.documentElement);
    const colContour = cs.getPropertyValue("--color-contour").trim() || "#9E7856";
    const colHedge = cs.getPropertyValue("--color-hedge").trim() || "#4F8760";
    const colWater = cs.getPropertyValue("--color-water").trim() || "#5E86A3";

    for (const sc of scenes) {
      if (sc.screen && sc.screen.hidden) continue;
      const rect = sc.mount.getBoundingClientRect();
      const w = Math.max(220, Math.round(rect.width));
      const h = Math.max(120, Math.round(rect.height));
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (sc.canvas.width !== Math.round(w * dpr) || sc.canvas.height !== Math.round(h * dpr)) {
        sc.canvas.width = Math.round(w * dpr);
        sc.canvas.height = Math.round(h * dpr);
      }
      const ctx = sc.canvas.getContext("2d");
      if (!ctx) continue;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);

      // Subtle marching-contour isolines in sienna
      const step = 12;
      const levels = [-2.0, -1.6, -1.2, -0.8, -0.4, 0, 0.4, 0.8, 1.2, 1.6, 2.0];
      levels.forEach((lv, li) => {
        ctx.strokeStyle = colContour;
        ctx.globalAlpha = li % 5 === 0 ? 0.34 : 0.16;
        ctx.lineWidth = li % 5 === 0 ? 1.2 : 0.75;
        ctx.beginPath();
        for (let y = 0; y < h; y += step) {
          for (let x = 0; x < w; x += step) {
            const v0 = elevation(x, y) - lv;
            const v1 = elevation(x + step, y) - lv;
            const v2 = elevation(x + step, y + step) - lv;
            const v3 = elevation(x, y + step) - lv;
            const pts = [];
            if ((v0 > 0) !== (v1 > 0)) pts.push([x + step * (Math.abs(v0) / (Math.abs(v0 - v1) || 1)), y]);
            if ((v1 > 0) !== (v2 > 0)) pts.push([x + step, y + step * (Math.abs(v1) / (Math.abs(v1 - v2) || 1))]);
            if ((v2 > 0) !== (v3 > 0)) pts.push([x + step * (Math.abs(v3) / (Math.abs(v2 - v3) || 1)), y + step]);
            if ((v3 > 0) !== (v0 > 0)) pts.push([x, y + step * (Math.abs(v0) / (Math.abs(v0 - v3) || 1))]);
            if (pts.length >= 2) {
              ctx.moveTo(pts[0][0], pts[0][1]);
              ctx.lineTo(pts[1][0], pts[1][1]);
            }
          }
        }
        ctx.stroke();
      });

      // Survey partition stream & green dotted hedge boundary
      ctx.globalAlpha = 0.28;
      ctx.strokeStyle = colWater;
      ctx.lineWidth = 2.0;
      ctx.beginPath();
      ctx.moveTo(w * 0.22, h);
      ctx.quadraticCurveTo(w * 0.54, h * 0.56, w * 0.92, 0);
      ctx.stroke();

      ctx.globalAlpha = 0.42;
      ctx.strokeStyle = colHedge;
      ctx.setLineDash([2, 6]);
      ctx.lineCap = "round";
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(w * 0.14, h * 0.85);
      ctx.lineTo(w * 0.48, h * 0.28);
      ctx.lineTo(w * 0.88, h * 0.44);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.globalAlpha = 0.48;
      ctx.fillStyle = colContour;
      ctx.font = "500 10px 'Cascadia Mono', monospace";
      ctx.fillText("4.2.0", w * 0.34, h * 0.72);
      ctx.fillText("5.0.0", w * 0.56, h * 0.45);
      ctx.fillText("5.2.0", w * 0.78, h * 0.24);
      ctx.globalAlpha = 1;
    }
  }

  renderSurvey();
  window.addEventListener("resize", renderSurvey);
  return renderSurvey;
}

/* Furrow Lifted 3D Hardware Chamber: Extruded Acrylic Partitions & Tangerine/Green Beacons */
function createPartitionStage(host, opts = {}) {
  if (!host) return null;
  const state = {
    activeVersion: opts.activeVersion || "5.0.0",
    secondaryVersion: opts.secondaryVersion || null,
    tone: opts.tone || "accent",
    leakMode: Boolean(opts.defaultLeak),
    yaw: -0.62,
    pitch: 0.44,
    vyaw: 0,
    vpitch: 0,
    dragging: false,
    moved: false,
    lastX: 0,
    lastY: 0,
    pulse: 0.35,
    hitBoxes: [],
  };

  const title = opts.title || "Partition topology";
  const initialStatus = opts.defaultLeak
    ? "R1 control · 117/181 wrong"
    : state.secondaryVersion && state.secondaryVersion !== state.activeVersion
      ? state.activeVersion + " \u2192 " + state.secondaryVersion
      : "Django " + state.activeVersion;
  const statusSpan = element("span", "stage-3d-status", initialStatus);
  const titleGroup = add(element("div", "stage-3d-title-wrap"),
    element("span", "stage-3d-title", title),
    statusSpan);
  const controls = element("div", "stage-3d-controls");

  let btnIsolate;
  let btnLeak;
  if (opts.modeToggle) {
    btnIsolate = element("button", "stage-mode-btn", "R0 lock");
    btnIsolate.type = "button";
    btnLeak = element("button", "stage-mode-btn", "R1 leak");
    btnLeak.type = "button";
    const syncButtons = () => {
      btnIsolate.setAttribute("aria-pressed", String(!state.leakMode));
      btnLeak.setAttribute("aria-pressed", String(state.leakMode));
      statusSpan.textContent = state.leakMode ? "R1 control · 117/181 wrong" : "R0 isolated · 0% leak";
    };
    btnIsolate.addEventListener("click", () => { state.leakMode = false; syncButtons(); });
    btnLeak.addEventListener("click", () => { state.leakMode = true; syncButtons(); });
    add(controls, btnIsolate, btnLeak);
  }

  const resetBtn = element("button", "stage-mode-btn", "Reset");
  resetBtn.type = "button";
  resetBtn.addEventListener("click", () => {
    state.yaw = -0.62;
    state.pitch = 0.44;
    state.vyaw = 0;
    state.vpitch = 0;
    draw();
  });
  add(controls, resetBtn);

  const head = add(element("div", "stage-3d-head"), titleGroup, controls);
  const vpCls = opts.tall ? "stage-3d-viewport is-tall" : opts.wide ? "stage-3d-viewport is-wide" : "stage-3d-viewport";
  const viewport = element("div", vpCls);
  const canvas = element("canvas", "stage-3d-canvas");
  canvas.setAttribute("aria-label", "Interactive 3D monolith stack of isolated Django release partitions 5.2.0, 5.0.0, and 4.2.0");
  add(viewport, canvas);

  if (btnIsolate && btnLeak) {
    btnIsolate.setAttribute("aria-pressed", String(!state.leakMode));
    btnLeak.setAttribute("aria-pressed", String(state.leakMode));
  }

  host.replaceChildren(add(element("section", "stage-3d-card"), head, viewport));

  function buildSlabLoop(hw, hd, rad, steps = 4) {
    const pts = [];
    const corners = [
      { cx: hw - rad, cz: -hd + rad, a0: -Math.PI / 2, a1: 0 },
      { cx: hw - rad, cz: hd - rad, a0: 0, a1: Math.PI / 2 },
      { cx: -hw + rad, cz: hd - rad, a0: Math.PI / 2, a1: Math.PI },
      { cx: -hw + rad, cz: -hd + rad, a0: Math.PI, a1: Math.PI * 1.5 },
    ];
    for (const c of corners) {
      for (let i = 0; i <= steps; i++) {
        const a = c.a0 + ((c.a1 - c.a0) * i) / steps;
        pts.push({ x: c.cx + Math.cos(a) * rad, z: c.cz + Math.sin(a) * rad });
      }
    }
    return pts;
  }

  const slabProfile = buildSlabLoop(1.28, 0.94, 0.24, 4);
  const strata = RELEASES.map((ver, idx) => {
    const y = (idx - 1) * 0.88;
    const pillars = [];
    for (let i = 0; i < 16; i++) {
      const a = i * 2.39996 + idx * 0.9;
      const rad = 0.22 + ((i * 5 + idx * 3) % 8) * 0.088;
      pillars.push({
        x: Math.cos(a) * rad * 1.12,
        z: Math.sin(a) * rad * 0.8,
        h: 0.08 + ((i * 3 + idx) % 5) * 0.028,
      });
    }
    return { ver, idx, y, pillars };
  });

  function project(x, y, z, w, h) {
    const cy = Math.cos(state.yaw);
    const sy = Math.sin(state.yaw);
    const cp = Math.cos(state.pitch);
    const sp = Math.sin(state.pitch);
    const x1 = x * cy - z * sy;
    const z1 = x * sy + z * cy;
    const y2 = y * cp - z1 * sp;
    const z2 = y * sp + z1 * cp;
    const dist = 4.35;
    const scale = Math.min(w, h) * 0.88 / (dist + z2);
    return { x: w * 0.48 + x1 * scale, y: h * 0.48 + y2 * scale, z: z2, s: scale };
  }

  function traceLoop(ctx, pts) {
    ctx.beginPath();
    pts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
    ctx.closePath();
  }

  function quadPoint(p0, pc, p1, t) {
    const u = 1 - t;
    return {
      x: u * u * p0.x + 2 * u * t * pc.x + t * t * p1.x,
      y: u * u * p0.y + 2 * u * t * pc.y + t * t * p1.y,
    };
  }

  function draw() {
    const rect = viewport.getBoundingClientRect();
    const w = Math.max(240, rect.width || 300);
    const h = Math.max(180, rect.height || 256);
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // 1. Perspective Spatial Horizon Grid Floor
    const floorY = 1.44;
    ctx.lineWidth = 0.75;
    for (let i = -3; i <= 3; i++) {
      const c = i * 0.6;
      const a1 = project(c, floorY, -1.8, w, h);
      const a2 = project(c, floorY, 1.8, w, h);
      const b1 = project(-1.8, floorY, c, w, h);
      const b2 = project(1.8, floorY, c, w, h);
      const alpha = 0.08 - Math.abs(i) * 0.014;
      ctx.strokeStyle = `rgba(255, 255, 255, ${alpha.toFixed(3)})`;
      ctx.beginPath();
      ctx.moveTo(a1.x, a1.y);
      ctx.lineTo(a2.x, a2.y);
      ctx.moveTo(b1.x, b1.y);
      ctx.lineTo(b2.x, b2.y);
      ctx.stroke();
    }

    // 2. Depth-sorted Extruded Glass Release Monoliths
    const sorted = strata.map((st) => ({ st, center: project(0, st.y, 0, w, h) }))
      .sort((a, b) => b.center.z - a.center.z);

    const thick = 0.13;
    state.hitBoxes = [];

    for (const { st, center } of sorted) {
      const isPrimary = st.ver === state.activeVersion;
      const isSecondary = st.ver === state.secondaryVersion;
      const active = isPrimary || isSecondary;

      const topPts = slabProfile.map((p) => project(p.x, st.y - thick * 0.5, p.z, w, h));
      const botPts = slabProfile.map((p) => project(p.x, st.y + thick * 0.5, p.z, w, h));
      state.hitBoxes.push({ ver: st.ver, pts: topPts });

      // Extruded Bevel Side Walls
      const n = slabProfile.length;
      const wallQuads = [];
      for (let i = 0; i < n; i++) {
        const j = (i + 1) % n;
        const pMid = {
          z: (topPts[i].z + topPts[j].z) * 0.5,
          nx: (slabProfile[i].x + slabProfile[j].x) * 0.5,
          nz: (slabProfile[i].z + slabProfile[j].z) * 0.5,
        };
        if (pMid.z >= center.z - 0.12) wallQuads.push({ i, j, z: pMid.z, nx: pMid.nx, nz: pMid.nz });
      }
      wallQuads.sort((a, b) => b.z - a.z);

      for (const q of wallQuads) {
        const light = Math.max(0, Math.min(1, (-q.nx * 0.45 + -q.nz * 0.25 + 0.6)));
        let fill;
        if (isPrimary) {
          fill = state.tone === "good"
            ? `rgba(${Math.round(34 + light * 28)}, ${Math.round(145 + light * 52)}, ${Math.round(86 + light * 32)}, 0.88)`
            : `rgba(${Math.round(212 + light * 40)}, ${Math.round(92 + light * 36)}, ${Math.round(34 + light * 18)}, 0.90)`;
        } else if (isSecondary) {
          fill = `rgba(${Math.round(78 + light * 34)}, ${Math.round(132 + light * 34)}, ${Math.round(168 + light * 32)}, 0.84)`;
        } else {
          const v = Math.round(52 + light * 26);
          fill = `rgba(${v + 6}, ${v + 2}, ${v - 4}, 0.72)`;
        }
        ctx.beginPath();
        ctx.moveTo(topPts[q.i].x, topPts[q.i].y);
        ctx.lineTo(topPts[q.j].x, topPts[q.j].y);
        ctx.lineTo(botPts[q.j].x, botPts[q.j].y);
        ctx.lineTo(botPts[q.i].x, botPts[q.i].y);
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
      }

      // Frosted Acrylic Top Surface with Specular Rim Catch
      const g = ctx.createLinearGradient(topPts[0].x, topPts[0].y, topPts[Math.floor(n / 2)].x, topPts[Math.floor(n / 2)].y);
      if (isPrimary) {
        if (state.tone === "good") {
          g.addColorStop(0, "rgba(74, 222, 128, 0.24)");
          g.addColorStop(1, "rgba(22, 163, 74, 0.12)");
        } else {
          g.addColorStop(0, "rgba(251, 146, 60, 0.28)");
          g.addColorStop(1, "rgba(234, 88, 12, 0.12)");
        }
      } else if (isSecondary) {
        g.addColorStop(0, "rgba(125, 185, 220, 0.22)");
        g.addColorStop(1, "rgba(78, 132, 168, 0.10)");
      } else {
        g.addColorStop(0, "rgba(245, 240, 232, 0.08)");
        g.addColorStop(1, "rgba(245, 240, 232, 0.02)");
      }
      traceLoop(ctx, topPts);
      ctx.fillStyle = g;
      ctx.fill();
      ctx.lineWidth = active ? 1.5 : 0.9;
      ctx.strokeStyle = isPrimary
        ? (state.tone === "good" ? "rgba(74, 222, 128, 0.90)" : "rgba(251, 146, 60, 0.94)")
        : isSecondary ? "rgba(147, 197, 225, 0.85)" : "rgba(245, 240, 232, 0.20)";
      ctx.stroke();

      // Volumetric Light Columns on Stratum
      const sortedPillars = st.pillars.map((pl, i) => ({
        i,
        base: project(pl.x, st.y - thick * 0.5, pl.z, w, h),
        top: project(pl.x, st.y - thick * 0.5 - pl.h, pl.z, w, h),
      })).sort((a, b) => b.base.z - a.base.z);

      for (const p of sortedPillars) {
        const pw = Math.max(2.2, (active ? 3.8 : 2.4) * (p.base.s / 135));
        const lit = (isPrimary && p.i < 5) || (state.leakMode && !isPrimary && p.i < 3);
        const colColor = lit
          ? (state.leakMode && !isPrimary ? "#F87171" : (state.tone === "good" ? "#4ADE80" : "#FB923C"))
          : active ? "rgba(250, 246, 240, 0.55)" : "rgba(210, 200, 188, 0.28)";

        ctx.strokeStyle = colColor;
        ctx.lineWidth = pw;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(p.base.x, p.base.y);
        ctx.lineTo(p.top.x, p.top.y);
        ctx.stroke();

        if (lit) {
          ctx.beginPath();
          ctx.arc(p.top.x, p.top.y, pw * 0.72, 0, Math.PI * 2);
          ctx.fillStyle = "#FFFDF9";
          ctx.fill();
        }
      }

      // Clean Luminous Stratum Tag
      const lbl = project(1.46, st.y, 0.45, w, h);
      ctx.font = (active ? "700 " : "500 ") + "12.5px 'Cascadia Mono', monospace";
      ctx.fillStyle = isPrimary
        ? (state.tone === "good" ? "#86EFAC" : "#FDBA74")
        : isSecondary ? "#BAE6FD" : "#C4BCAE";
      ctx.fillText(st.ver, lbl.x - 4, lbl.y + 4);
    }

    // 3. Traveling Photon Signal & Cross-Stratum Trajectories
    const activeStratum = strata.find((s) => s.ver === state.activeVersion) || strata[1];
    const tp = activeStratum.pillars[1];
    const targetP = project(tp.x, activeStratum.y - thick * 0.5 - tp.h, tp.z, w, h);

    if (state.secondaryVersion && state.secondaryVersion !== state.activeVersion) {
      const secStratum = strata.find((s) => s.ver === state.secondaryVersion);
      if (secStratum) {
        const sp = secStratum.pillars[1];
        const p2 = project(sp.x, secStratum.y - thick * 0.5 - sp.h, sp.z, w, h);
        const midCtrl = project(0.85, (activeStratum.y + secStratum.y) * 0.5 - 0.15, 0.65, w, h);
        ctx.strokeStyle = "rgba(251, 146, 60, 0.94)";
        ctx.lineWidth = 2.2;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(targetP.x, targetP.y);
        ctx.quadraticCurveTo(midCtrl.x, midCtrl.y, p2.x, p2.y);
        ctx.stroke();

        const pulsePt = quadPoint(targetP, midCtrl, p2, state.pulse % 1);
        ctx.beginPath();
        ctx.arc(pulsePt.x, pulsePt.y, 4.2, 0, Math.PI * 2);
        ctx.fillStyle = "#FFFDF9";
        ctx.fill();
      }
    } else if (state.leakMode) {
      const queryOrigin = project(-1.26, -0.08, -0.72, w, h);
      for (const st of strata) {
        for (let k = 0; k < 2; k++) {
          const pl = st.pillars[k];
          const dst = project(pl.x, st.y - thick * 0.5 - pl.h, pl.z, w, h);
          const wrong = st.ver !== state.activeVersion;
          const ctrl = { x: (queryOrigin.x + dst.x) * 0.5, y: Math.min(queryOrigin.y, dst.y) - 18 };
          ctx.strokeStyle = wrong ? "rgba(248, 113, 113, 0.85)" : "rgba(74, 222, 128, 0.92)";
          ctx.lineWidth = wrong ? 1.6 : 1.7;
          ctx.beginPath();
          ctx.moveTo(queryOrigin.x, queryOrigin.y);
          ctx.quadraticCurveTo(ctrl.x, ctrl.y, dst.x, dst.y);
          ctx.stroke();

          const t = (state.pulse + k * 0.35 + st.idx * 0.2) % 1;
          const pt = quadPoint(queryOrigin, ctrl, dst, t);
          ctx.beginPath();
          ctx.arc(pt.x, pt.y, 2.8, 0, Math.PI * 2);
          ctx.fillStyle = "#FFFDF9";
          ctx.fill();

          if (wrong) {
            ctx.beginPath();
            ctx.arc(dst.x, dst.y, 4.5 + Math.sin(state.pulse * 3 + k) * 1.2, 0, Math.PI * 2);
            ctx.strokeStyle = "rgba(248, 113, 113, 0.88)";
            ctx.stroke();
          }
        }
      }
      ctx.beginPath();
      ctx.arc(queryOrigin.x, queryOrigin.y, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = "#FFFDF9";
      ctx.fill();
    } else {
      const ringR = 6 + (state.pulse % 1) * 11;
      const ringAlpha = Math.max(0.15, 0.85 - (state.pulse % 1) * 0.7);
      ctx.beginPath();
      ctx.arc(targetP.x, targetP.y, ringR, 0, Math.PI * 2);
      ctx.strokeStyle = state.tone === "good"
        ? `rgba(74, 222, 128, ${ringAlpha.toFixed(2)})`
        : `rgba(251, 146, 60, ${ringAlpha.toFixed(2)})`;
      ctx.lineWidth = 1.6;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(targetP.x, targetP.y, 4.4, 0, Math.PI * 2);
      ctx.fillStyle = "#FFFDF9";
      ctx.fill();
    }

    // 4. Dimensional Z-Axis Ordinate Rail & Surgical Leader Callout
    const railX = -1.52;
    const railZ = 0.18;
    const rTop = project(railX, strata[0].y, railZ, w, h);
    const rMid = project(railX, strata[1].y, railZ, w, h);
    const rBot = project(railX, strata[2].y, railZ, w, h);
    ctx.strokeStyle = "rgba(245, 240, 232, 0.24)";
    ctx.lineWidth = 0.75;
    ctx.beginPath();
    ctx.moveTo(rTop.x, rTop.y);
    ctx.lineTo(rBot.x, rBot.y);
    for (const pt of [rTop, rMid, rBot]) {
      ctx.moveTo(pt.x - 4, pt.y);
      ctx.lineTo(pt.x + 8, pt.y);
    }
    ctx.stroke();

    for (const [pt, st] of [[rTop, strata[0]], [rMid, strata[1]], [rBot, strata[2]]]) {
      const active = st.ver === state.activeVersion || st.ver === state.secondaryVersion;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, active ? 2.4 : 1.6, 0, Math.PI * 2);
      ctx.fillStyle = active ? (state.tone === "good" ? "#86EFAC" : "#FDBA74") : "rgba(245, 240, 232, 0.42)";
      ctx.fill();
    }

    ctx.font = "500 10px 'Cascadia Mono', monospace";
    ctx.fillStyle = "rgba(210, 200, 188, 0.75)";
    ctx.fillText("\u0394z", Math.max(8, rBot.x - 18), (rMid.y + rBot.y) * 0.5 + 3);

    const calloutText = state.secondaryVersion && state.secondaryVersion !== state.activeVersion
      ? state.activeVersion + " to " + state.secondaryVersion
      : opts.modeToggle
        ? (state.leakMode ? "R1 CROSS-LEAK" : "R0 LOCK " + state.activeVersion)
        : (state.tone === "good" ? "VERIFIED " : "LOCK ") + state.activeVersion;
    ctx.font = "600 10px 'Cascadia Mono', monospace";
    const labelX = 12;
    const labelY = 20;
    const shoulderStart = labelX + ctx.measureText(calloutText).width + 6;
    const shoulderEnd = shoulderStart + 12;
    const dx = targetP.x - shoulderEnd;
    const dy = targetP.y - (labelY - 3);
    const dist = Math.hypot(dx, dy) || 1;
    const stopDist = Math.max(0, dist - 7);
    const endX = shoulderEnd + (dx / dist) * stopDist;
    const endY = (labelY - 3) + (dy / dist) * stopDist;

    ctx.strokeStyle = state.leakMode
      ? "rgba(248, 113, 113, 0.75)"
      : state.tone === "good" ? "rgba(74, 222, 128, 0.75)" : "rgba(251, 146, 60, 0.75)";
    ctx.lineWidth = 0.85;
    ctx.beginPath();
    ctx.moveTo(shoulderStart, labelY - 3);
    ctx.lineTo(shoulderEnd, labelY - 3);
    ctx.lineTo(endX, endY);
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(endX, endY, 1.8, 0, Math.PI * 2);
    ctx.fillStyle = ctx.strokeStyle;
    ctx.fill();

    ctx.fillStyle = state.leakMode
      ? "#FCA5A5"
      : state.tone === "good" ? "#86EFAC" : "#FDBA74";
    ctx.fillText(calloutText, labelX, labelY);
  }

  function pointInPoly(px, py, pts) {
    let inside = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const xi = pts[i].x, yi = pts[i].y;
      const xj = pts[j].x, yj = pts[j].y;
      const intersect = ((yi > py) !== (yj > py)) && (px < ((xj - xi) * (py - yi)) / ((yj - yi) || 1e-6) + xi);
      if (intersect) inside = !inside;
    }
    return inside;
  }

  viewport.addEventListener("pointerdown", (e) => {
    state.dragging = true;
    state.moved = false;
    state.lastX = e.clientX;
    state.lastY = e.clientY;
    viewport.setPointerCapture?.(e.pointerId);
  });

  viewport.addEventListener("pointermove", (e) => {
    if (!state.dragging) return;
    const dx = e.clientX - state.lastX;
    const dy = e.clientY - state.lastY;
    if (Math.abs(dx) + Math.abs(dy) > 3) state.moved = true;
    state.yaw += dx * 0.0085;
    state.pitch = Math.max(0.14, Math.min(1.08, state.pitch + dy * 0.0075));
    state.vyaw = dx * 0.0022;
    state.lastX = e.clientX;
    state.lastY = e.clientY;
    draw();
  });

  viewport.addEventListener("pointerup", (e) => {
    if (!state.dragging) return;
    state.dragging = false;
    if (!state.moved && opts.onSelect) {
      const rect = canvas.getBoundingClientRect();
      const px = e.clientX - rect.left;
      const py = e.clientY - rect.top;
      for (let i = state.hitBoxes.length - 1; i >= 0; i--) {
        if (pointInPoly(px, py, state.hitBoxes[i].pts)) {
          opts.onSelect(state.hitBoxes[i].ver);
          break;
        }
      }
    }
  });

  viewport.addEventListener("pointercancel", () => { state.dragging = false; });

  let rafId = 0;
  function tick() {
    if (!host.isConnected) return;
    const screen = host.closest("[data-screen]");
    const visible = !screen || !screen.hidden;
    if (visible) {
      if (!state.dragging && !prefersReduced()) {
        state.yaw += state.vyaw + 0.0022;
        state.vyaw *= 0.92;
        state.pulse += 0.012;
      }
      draw();
    }
    rafId = requestAnimationFrame(tick);
  }

  draw();
  if (!prefersReduced()) rafId = requestAnimationFrame(tick);

  return {
    update(next = {}) {
      if (next.activeVersion !== undefined) state.activeVersion = next.activeVersion;
      if (next.secondaryVersion !== undefined) state.secondaryVersion = next.secondaryVersion;
      if (next.tone !== undefined) state.tone = next.tone;
      if (next.leakMode !== undefined) state.leakMode = next.leakMode;
      if (!opts.modeToggle) {
        statusSpan.textContent = state.secondaryVersion && state.secondaryVersion !== state.activeVersion
          ? state.activeVersion + " \u2192 " + state.secondaryVersion
          : "Django " + (state.activeVersion || "unpinned");
      }
      draw();
    },
    destroy() { cancelAnimationFrame(rafId); },
  };
}

function noticePlate(status, reason, tone = "") {
  const box = element("div", ("notice-plate " + tone).trim());
  const message = reasons[reason] || (status === "embeddings_unavailable"
    ? "The selected semantic index could not be loaded. Switch to BM25 or check local artifacts."
    : reason ? helpful(reason) + "." : "Check the local service and try again.");
  return add(box, element("h3", "", helpful(status)), element("p", "", message));
}

function pairList(pairs) {
  const list = element("dl", "kv-list");
  for (const [key, value] of pairs) {
    if (value !== undefined && value !== null) {
      add(list, add(element("div"), element("dt", "", key), element("dd", "", value)));
    }
  }
  return list;
}

function ms(us) {
  return Number.isFinite(us) ? (us / 1000).toFixed(us < 100 ? 3 : 2) : "--";
}

function traceBox(trace, title = "Stage timings") {
  const box = element("section", "aside-box");
  add(box, element("h3", "", title));
  const samples = trace || [];
  if (!samples.length) {
    return add(box, element("p", "meta-line", "No stage samples"));
  }
  const maxUs = Math.max(...samples.map((s) => Number(s.us) || 0), 1);
  const list = element("ul", "trace-list");
  for (const stage of samples) {
    const val = Number(stage.us) || 0;
    const pct = Math.max(2, Math.round((val / maxUs) * 100));
    const item = element("li", val >= maxUs ? "trace-item is-max" : "trace-item");
    const meta = add(element("div", "trace-meta"),
      element("span", "", helpful(stage.stage)),
      element("span", "", ms(val) + " ms"));
    const track = element("div", "trace-track");
    const fill = element("div", "trace-fill");
    fill.style.width = pct + "%";
    add(list, add(item, meta, add(track, fill)));
  }
  return add(box, list);
}

function reportInspector(el, result, method) {
  const scope = element("section", "aside-box");
  add(scope, element("h3", "", "Request details"), pairList([
    ["Requested", result.requested_version || "Unspecified"],
    ["Resolved", result.resolved_version || "--"],
    ["Method", method],
    ["Elapsed", ms(result.elapsed_us) + " ms"],
    ["Commit", result.commit?.slice(0, 10) || "--"],
    ["Request ID", result.request_id?.slice(0, 10) || "--"],
  ]));
  el.replaceChildren(scope, traceBox(result.trace));
}

function passageRow(item, rank) {
  const row = element("article", "passage-row");
  const source = item.source || {};
  const info = element("div", "passage-title");
  const line = source.line === source.end_line ? source.line : source.line + "-" + source.end_line;
  add(info, element("h3", "", source.heading || item.subject),
    element("p", "source-path", source.path + " · L" + line));

  const scores = [["BM25", item.bm25], ["cosine", item.cosine], ["RRF", item.rrf]]
    .filter(([, value]) => Number.isFinite(value))
    .map(([label, value]) => label + " " + value.toFixed(4));

  const head = add(element("div", "passage-head"),
    element("span", "rank-num", String(rank).padStart(2, "0")),
    info);
  if (scores.length) add(head, element("span", "score-line", scores.join(" · ")));

  const snippet = element("pre", "", item.snippet);

  const metaParts = [
    helpful(item.surface || "reference"),
    "Django " + item.applies_to,
    source.commit ? source.commit.slice(0, 8) : "Source",
  ];
  const tags = add(element("div", "passage-tags"), element("span", "meta-line", metaParts.join(" · ")));
  if (item.event_release) add(tags, tag("Event " + item.event_release, "warn"));

  const linkSvgArrow = svgEl("svg", { width: 16, height: 12, viewBox: "0 0 16 12", fill: "none", "aria-hidden": "true" },
    svgEl("path", { d: "M1 6h13M10 2l4 4-4 4", stroke: "currentColor", "stroke-width": "1.6", "stroke-linecap": "round", "stroke-linejoin": "round" }));

  const foot = add(element("div", "passage-foot"), tags);
  const target = source.url;
  if (typeof target === "string" && /^https:\/\/github\.com\/django\/django\/blob\/[a-f0-9]{40}\/[A-Za-z0-9_./-]+#L[0-9]+(?:-L[0-9]+)?$/.test(target)) {
    const link = element("a", "source-link", "Inspect source");
    link.href = target;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    add(foot, link);
  }
  void linkSvgArrow;

  const details = add(element("details", "citation-details"),
    element("summary", "", "Provenance & byte span"),
    pairList([
      ["Snapshot commit", source.commit],
      ["Line range", line],
      ["Byte span", source.byte_span?.join("-")],
      ["Applicability", item.applies_to],
    ]));

  return add(row, head, snippet, foot, details);
}

function showLoading(page) {
  const labels = {
    evidence: "Searching pinned partitions…",
    answers: "Verifying claim against pinned sources…",
    compare: "Resolving both comparison sides…",
  };
  const skeleton = add(element("div", "skeleton-box"),
    element("p", "skeleton-status", labels[page] || "Loading…"),
    element("div", "skeleton-line mid"),
    element("div", "skeleton-line short"));
  if (page === "evidence") {
    $("evidence-count").textContent = "";
    $("evidence-list").replaceChildren(skeleton);
    $("evidence-inspector").replaceChildren();
  } else if (page === "answers") {
    $("answers-verdict").replaceChildren(skeleton);
    $("answers-list").replaceChildren();
    $("answers-inspector").replaceChildren();
  } else if (page === "compare") {
    $("compare-results").replaceChildren(skeleton);
  }
}

function evidenceResult(result, params) {
  const items = result.evidence || [];
  $("evidence-count").textContent = items.length
    ? items.length + " eligible match" + (items.length === 1 ? "" : "es")
    : "0 matches";
  const tone = result.status === "internal_error" ? "is-error" : "is-warn";
  $("evidence-list").replaceChildren(...(items.length
    ? items.map((item, i) => passageRow(item, i + 1))
    : [noticePlate(result.status, result.reason, tone)]));
  const methodLabel = { lexical: "BM25", dense: "Dense cosine", hybrid: "Hybrid RRF" }[params.retrieval] || "BM25";
  reportInspector($("evidence-inspector"), result, methodLabel);
  stages.evidence?.update({
    activeVersion: result.resolved_version || params.version || "5.0.0",
    tone: items.length ? "accent" : "warn",
  });
}

function answerResult(result, params) {
  const verdict = $("answers-verdict");
  const list = $("answers-list");
  if (result.status === "answered") {
    const finding = result.claim?.sides?.value;
    const scopeText = finding?.condition ? "Condition: " + finding.condition : "Structured fact";
    const plate = add(element("article", "verdict-band"),
      add(element("div", "verdict-meta"),
        tag("Verified · G3", "good"),
        element("span", "", "Django " + result.resolved_version),
        element("span", "", scopeText)),
      element("h2", "verdict-claim", result.answer),
      element("p", "verdict-note", "Verified directly from the pinned source span below. Free-form LLM prose is disabled."));
    verdict.replaceChildren(plate);
    const citations = (result.citations || []).map((item, i) => passageRow(item, i + 1));
    list.replaceChildren(
      add(element("div", "ledger-head"), element("h2", "", "Supporting evidence"),
        element("span", "ledger-meta", citations.length + " pinned citation" + (citations.length === 1 ? "" : "s"))),
      add(element("div", "passage-ledger"), ...citations));
    stages.answers?.update({ activeVersion: result.resolved_version || params.version, tone: "good" });
  } else {
    const isErr = result.status === "internal_error" || result.status === "index_unavailable";
    const notice = noticePlate(result.status, result.reason, isErr ? "is-error" : "is-warn");
    if (result.status === "insufficient_evidence") {
      const find = element("button", "preset-btn", "Search evidence for this question");
      find.type = "button";
      find.addEventListener("click", () => {
        forms.evidence.elements.question.value = forms.answers.elements.question.value;
        forms.evidence.elements.version.value = forms.answers.elements.version.value;
        initialized.add("evidence");
        location.hash = "evidence";
        forms.evidence.requestSubmit();
      });
      add(notice, add(element("div", "notice-actions"), find));
    }
    verdict.replaceChildren(notice);
    list.replaceChildren(add(element("div", "ledger-head"), element("h2", "", "Supporting evidence"),
      element("span", "ledger-meta", "0 citations emitted")));
    stages.answers?.update({ activeVersion: result.resolved_version || params.version, tone: "warn" });
  }
  reportInspector($("answers-inspector"), result, "G3 deterministic");
}

function literal(value) {
  if (!value) return "--";
  const child = value.value;
  if (value.type === "bool") return child ? "True" : "False";
  if (value.type === "none") return "None";
  if (value.type === "str") return JSON.stringify(child);
  if (value.type === "dict") {
    return "{\n" + Object.entries(child)
      .map(([key, item]) => "  " + JSON.stringify(key) + ": " + literal(item).replaceAll("\n", "\n  "))
      .join(",\n") + "\n}";
  }
  if (value.type === "list" || value.type === "tuple") {
    const list = child.map(literal).join(", ");
    return value.type === "list" ? "[" + list + "]" : "(" + list + (child.length === 1 ? "," : "") + ")";
  }
  return String(child);
}

function compactSideValue(side) {
  const obs = side.observation || {};
  if (obs.value) {
    const raw = literal(obs.value).replace(/\s+/g, " ");
    return raw.length > 44 ? raw.slice(0, 41) + "..." : raw;
  }
  return obs.state ? helpful(obs.state) : "--";
}

function comparisonResult(result) {
  const ele = $("compare-results");
  if (!result.sides?.length) {
    ele.replaceChildren(noticePlate(result.status, result.reason, "is-warn"));
    return;
  }
  const decision = result.verdict || {};
  const outcome = decision.kind && decision.kind !== "insufficient_evidence"
    ? helpful(decision.kind) : "Insufficient evidence";
  const isPartial = result.status === "partial_comparison";
  const headline = add(element("article", "verdict-band"),
    add(element("div", "verdict-meta"),
      tag(helpful(result.status), isPartial ? "warn" : "good"),
      element("span", "", "Deterministic comparison")),
    element("h2", "verdict-claim", result.subject + " · " + outcome),
    element("p", "verdict-note", decision.event_release
      ? "Documented event in Django " + decision.event_release + "."
      : reasons[decision.reason] || (decision.kind === "insufficient_evidence"
        ? "Available source evidence cannot establish a verdict between these sides."
        : "Both sides resolved independently against their pinned partitions.")));

  const sideLabels = { from: "From", to: "To", framework: "Framework", template: "Template" };
  let bridgeHost;
  if (result.sides.length === 2) {
    const [left, right] = result.sides;
    const lTag = (sideLabels[left.side] || left.side) + " " + (left.resolved_version || left.requested_version || "--");
    const rTag = (sideLabels[right.side] || right.side) + " " + (right.resolved_version || right.requested_version || "--");
    const arrowIcon = add(svgEl("svg", { width: 16, height: 12, viewBox: "0 0 16 12", fill: "none", "aria-hidden": "true" }),
      svgEl("path", { d: "M1 6h13M10 2l4 4-4 4", stroke: "currentColor", "stroke-width": "1.75", "stroke-linecap": "round", "stroke-linejoin": "round" }));
    add(headline, add(element("div", "diff-strip"),
      element("span", "diff-pill", lTag + ": " + compactSideValue(left)),
      add(element("span", "diff-arrow"), arrowIcon),
      element("span", "diff-pill is-to", rTag + ": " + compactSideValue(right))));
    bridgeHost = element("div", "stage-3d-host");
  }

  const columns = element("div", "compare-columns");
  for (const side of result.sides) {
    const stateValue = side.observation || {};
    const head = add(element("div", "side-head"),
      add(element("div", "side-head-top"),
        element("h2", "", sideLabels[side.side] + " · " + (side.resolved_version || side.requested_version || "Unspecified")),
        tag(helpful(side.status), side.status === "evidence_found" ? "good" : "warn")),
      element("p", "side-sub", "Requested " + (side.requested_version || "--") + " · Resolved " + (side.resolved_version || "--")));

    const obs = add(element("div", "observation-box"),
      add(element("div", "observation-label"),
        element("span", "", "Observed state"),
        element("span", "", helpful(stateValue.state))));
    if (stateValue.value) add(obs, element("pre", "", literal(stateValue.value)));
    if (stateValue.event_release) add(obs, tag("Event " + stateValue.event_release, "warn"));

    const col = add(element("section", "compare-col"), head, obs);
    if (side.evidence?.length) {
      add(col, add(element("div", "passage-ledger"), ...side.evidence.map((item, i) => passageRow(item, i + 1))));
    } else {
      add(col, noticePlate(side.status, side.reason, "is-warn"));
    }
    if (side.trace?.length) add(col, traceBox(side.trace, "Side timings"));
    add(columns, col);
  }

  const topBlock = bridgeHost
    ? add(element("div", "compare-top-grid"), headline, bridgeHost)
    : headline;
  stages.compare?.destroy();
  ele.replaceChildren(topBlock, columns);

  if (bridgeHost) {
    const [left, right] = result.sides;
    stages.compare = createPartitionStage(bridgeHost, {
      title: "Cross-partition diff",
      activeVersion: left.resolved_version || "4.2.0",
      secondaryVersion: right.resolved_version || "5.0.0",
      wide: true,
    });
  }
}

async function request(path, body, signal) {
  const options = { signal };
  if (body) {
    Object.assign(options, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }
  const response = await fetch(path, options);
  return await response.json();
}

function bodyFor(page, form) {
  if (page === "compare") {
    const { subject, kind, from, to } = form.elements;
    return kind.value === "same"
      ? { subject: subject.value.trim(), version: from.value.trim() }
      : { subject: subject.value.trim(), from_version: from.value.trim(), to_version: to.value.trim(), kind: kind.value };
  }
  const body = {
    question: form.elements.question.value.trim(),
    version: form.elements.version.value.trim() || null,
  };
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
  showLoading(page);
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

function renderTable(headers, rows, rowClasses = [], numericCols = new Set()) {
  const table = element("table");
  const head = add(element("thead"), add(element("tr"),
    ...headers.map((label, idx) => element("th", numericCols.has(idx) ? "num" : "", label))));
  const body = element("tbody");
  rows.forEach((row, i) => {
    const tr = element("tr", rowClasses[i] || "");
    row.forEach((value, idx) => {
      const cls = numericCols.has(idx) ? "num" : "";
      add(tr, typeof value === "string" ? element("td", cls, value) : add(element("td", cls), value));
    });
    add(body, tr);
  });
  return add(element("div", "table-scroll"), add(table, head, body));
}

const ratio = (part, total) => part + "/" + total;

function svgBarDefs(prefix) {
  const defs = svgEl("defs");
  const solid = (id, col) => add(
    svgEl("linearGradient", { id, x1: 0, y1: 0, x2: 1, y2: 0 }),
    svgEl("stop", { offset: "0%", "stop-color": col }),
    svgEl("stop", { offset: "100%", "stop-color": col }));
  return add(defs,
    solid(prefix + "-focal", "#F06A30"),
    solid(prefix + "-main", "#332E28"),
    solid(prefix + "-seed", "#7B746B"),
    solid(prefix + "-warn", "#C43E29"));
}

function svgAnsweringChart(rows) {
  const prefix = "g-" + (++svgIdSeq);
  const rowH = 34;
  const padTop = 20;
  const barX = 188;
  const barMaxW = 228;
  const valX = 430;
  const width = 640;
  const height = padTop + rows.length * rowH + 6;
  const svg = svgEl("svg", {
    class: "lab-svg",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "Answer accuracy and exact citation rates by method",
  });
  add(svg, svgBarDefs(prefix));

  for (const pct of [0, 0.25, 0.5, 0.75, 1]) {
    const gx = barX + pct * barMaxW;
    add(svg,
      svgEl("line", { x1: gx, y1: 12, x2: gx, y2: height - 6, class: "svg-axis" }),
      svgEl("text", { x: gx - 8, y: 10, class: "svg-sub" }, Math.round(pct * 100) + "%"));
  }

  rows.forEach((r, idx) => {
    const y = padTop + idx * rowH;
    const ansFrac = r.answerable > 0 ? r.fully_correct_and_supported / r.answerable : 0;
    const citeFrac = r.proposed_citations > 0 ? r.valid_exact_proposed_citations / r.proposed_citations : 0;
    const pct = Math.round(ansFrac * 100);
    const barW = Math.round(ansFrac * barMaxW);
    const citeX = barX + Math.round(citeFrac * barMaxW);
    const fillUrl = r.id === "G3" ? `url(#${prefix}-focal)` : r.answerable < 40 ? `url(#${prefix}-seed)` : `url(#${prefix}-main)`;
    const bar = svgEl("rect", {
      x: barX, y: y + 4, width: barW, height: 15, rx: 4,
      fill: fillUrl, class: "svg-bar",
    });
    bar.style.setProperty("--stagger", String(idx));

    const scope = r.answerable < 40 ? `n=${r.answerable} seed` : `n=${r.answerable}`;
    const labelText = `${ratio(r.fully_correct_and_supported, r.answerable)} (${pct}% · ${scope})`;

    add(svg,
      svgEl("text", { x: 0, y: y + 16, class: "svg-label" }, r.name),
      svgEl("rect", { x: barX, y: y + 4, width: barMaxW, height: 15, rx: 4, class: "svg-track" }),
      bar,
      svgEl("line", { x1: citeX, y1: y + 1, x2: citeX, y2: y + 22, class: "svg-cite-line" }),
      svgEl("circle", { cx: citeX, cy: y + 1, r: 2.5, class: "svg-cite-dot" }),
      svgEl("text", { x: valX, y: y + 16, class: "svg-val" }, labelText));
  });

  return add(element("div", "svg-chart-wrap"), svg);
}

function svgRetrievalChart(rows) {
  const prefix = "r-" + (++svgIdSeq);
  const rowH = 40;
  const padTop = 20;
  const barX = 224;
  const barMaxW = 276;
  const valX = 514;
  const width = 720;
  const height = padTop + rows.length * rowH + 6;
  const svg = svgEl("svg", {
    class: "lab-svg",
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "Hit at 5 and wrong-release leakage by retrieval method",
  });
  add(svg, svgBarDefs(prefix));

  for (const pct of [0, 0.25, 0.5, 0.75, 1]) {
    const gx = barX + pct * barMaxW;
    add(svg,
      svgEl("line", { x1: gx, y1: 12, x2: gx, y2: height - 4, class: "svg-axis" }),
      svgEl("text", { x: gx - 8, y: 10, class: "svg-sub" }, Math.round(pct * 100) + "%"));
  }

  rows.forEach((r, idx) => {
    const y = padTop + idx * rowH;
    const hitFrac = r.answerable > 0 ? r.hits_at_5 / r.answerable : 0;
    const wrongFrac = r.returned > 0 ? r.wrong_version / r.returned : 0;
    const hitBar = svgEl("rect", {
      x: barX, y: y + 2, width: Math.round(hitFrac * barMaxW), height: 12, rx: 4,
      fill: r.id === "R0" ? `url(#${prefix}-focal)` : `url(#${prefix}-main)`,
      class: "svg-bar",
    });
    hitBar.style.setProperty("--stagger", String(idx));

    const wrongBar = svgEl("rect", {
      x: barX, y: y + 17, width: Math.round(wrongFrac * barMaxW), height: 7, rx: 3.5,
      fill: `url(#${prefix}-warn)`,
      class: "svg-bar",
    });
    wrongBar.style.setProperty("--stagger", String(idx));

    const display = `${ratio(r.hits_at_5, r.answerable)} hit@5 · ${r.wrong_version}/${r.returned} wrong`;
    add(svg,
      svgEl("text", { x: 0, y: y + 12, class: "svg-label" }, r.id + " · " + r.name),
      svgEl("rect", { x: barX, y: y + 2, width: barMaxW, height: 12, rx: 4, class: "svg-track" }),
      hitBar,
      svgEl("rect", { x: barX, y: y + 17, width: barMaxW, height: 7, rx: 3.5, class: "svg-track" }),
      wrongBar,
      svgEl("text", { x: valX, y: y + 14, class: "svg-val" }, display));
  });

  return add(element("div", "svg-chart-wrap"), svg);
}

function labSummaryStrip() {
  const byId = Object.fromEntries(lab.answering.map((r) => [r.id, r]));
  const g3 = byId["G3"];
  const groq = byId["Groq-prose"];
  const r0 = lab.retrieval.existing.find((r) => r.id === "R0");
  const r1Ex = lab.retrieval.existing.find((r) => r.id === "R1");
  const r1Ch = lab.retrieval.challenge.find((r) => r.id === "R1");
  const r1Wrong = (r1Ex?.wrong_version || 0) + (r1Ch?.wrong_version || 0);
  const r1Returned = (r1Ex?.returned || 0) + (r1Ch?.returned || 0);

  const cells = [
    ["G3 deterministic", g3.fully_correct_and_supported, g3.answerable,
      "Exact citations " + ratio(g3.valid_exact_proposed_citations, g3.proposed_citations) + " · 0 wrong version", "is-accent"],
    ["Hosted GPT-OSS-120B", groq.fully_correct_and_supported, groq.answerable,
      "Groq Free · 40 eligible pairs · serving off", ""],
    ["BM25 R0 hit@5", r0.hits_at_5, r0.answerable,
      "MRR " + r0.mrr_at_5.toFixed(3) + " · " + r0.wrong_version + " wrong version", ""],
    ["Mixed-version R1 leakage", r1Wrong, r1Returned,
      "Wrong-release passages across control", ""],
  ];

  const strip = element("div", "summary-strip");
  for (const [label, num, den, sub, cls] of cells) {
    const valEl = add(element("strong", ("summary-value " + cls).trim(), String(num)),
      element("span", "summary-den", "/" + den));
    add(strip, add(element("div", "summary-cell"),
      element("span", "summary-label", label),
      valEl,
      element("span", "summary-sub", sub)));
  }
  return strip;
}

function labGeneration(root) {
  const rows = lab.answering;
  const byId = Object.fromEntries(rows.map((r) => [r.id, r]));

  const legend = add(element("div", "chart-legend"),
    add(element("span", "legend-item"), element("i", "legend-swatch is-focal"), document.createTextNode("G3 (served)")),
    add(element("span", "legend-item"), element("i", "legend-swatch"), document.createTextNode("n=40 eligible")),
    add(element("span", "legend-item"), element("i", "legend-swatch is-seed"), document.createTextNode("n=23 seed only")),
    add(element("span", "legend-item"), element("i", "legend-swatch is-cite"), document.createTextNode("Exact citation tick")));

  const chartBlock = add(element("article", "lab-block"),
    add(element("div", "plate-head"),
      add(element("div"),
        element("h2", "", "Answer quality across matched pairs"),
        element("p", "", "Bars normalize to each method's own denominator. Vertical ticks mark valid exact citation rates.")),
      legend),
    svgAnsweringChart(rows));

  const maxLog = Math.max(...rows.map((r) => Math.log10((r.p50_ms || 0) + 1)), 1);
  const scopeOrder = [
    byId["G3"],
    byId["Groq-prose"],
    byId["G2"],
    byId["G2-slots"],
    byId["G0 frozen"],
    byId["G1"],
  ].filter(Boolean);

  const scopePanel = add(element("aside", "scope-panel"),
    add(element("div", "plate-head"),
      add(element("div"),
        element("h2", "", "Latency scopes (log10 p50)"),
        element("p", "", "Renderer-only G3, local CPU inference, and hosted HTTP times measure different system boundaries."))),
    add(element("div", "scope-scale-ticks"),
      element("span", "", "0 ms"),
      element("span", "", "10 ms"),
      element("span", "", "100 ms"),
      element("span", "", "3 s+")));

  for (const r of scopeOrder) {
    const pct = Math.max(4, Math.round((Math.log10(r.p50_ms + 1) / maxLog) * 100));
    const tier = element("div", r.id === "G3" ? "scope-tier is-focal" : "scope-tier");
    const num = r.p50_ms < 1 ? r.p50_ms.toFixed(3) + " ms" : r.p50_ms.toLocaleString(undefined, { maximumFractionDigits: 1 }) + " ms";
    const track = element("div", "scope-bar-track");
    const fill = element("div", "scope-bar-fill");
    fill.style.width = pct + "%";
    add(scopePanel, add(tier,
      add(element("div", "scope-tier-top"), element("strong", "", r.name), element("span", "scope-num", num)),
      add(track, fill),
      element("span", "scope-note", r.latency_scope)));
  }

  const workbench = add(element("div", "lab-workbench"), chartBlock, scopePanel);

  const tableBlock = add(element("article", "lab-block"),
    add(element("div", "plate-head"),
      add(element("div"),
        element("h2", "", "Full answering qualification ledger"),
        element("p", "", "Exact counts preserved from SHA-256 verified generation-requalification and hosted-qualification receipts."))));

  const tableRows = rows.map((r) => [
    add(element("div"), element("strong", "", r.name), element("small", "", r.description)),
    ratio(r.fully_correct_and_supported, r.answerable),
    ratio(r.covered, r.opportunities),
    ratio(r.valid_exact_proposed_citations, r.proposed_citations),
    ratio(r.raw_semantically_supported_claims, r.raw_material_claims),
    ratio(r.candidates_wrong_version, r.version_sensitive),
    add(element("div"),
      element("span", "", r.p50_ms.toFixed(r.p50_ms < 1 ? 3 : 1) + " ms"),
      element("small", "", r.latency_scope)),
  ]);
  add(tableBlock, renderTable(
    ["Method", "Correct", "Coverage", "Exact citations", "Semantic support", "Wrong version", "Recorded p50"],
    tableRows,
    rows.map((r) => (r.id === "G3" ? "is-highlight" : "")),
    new Set([1, 2, 3, 4, 5, 6])));

  const section = add(element("div", "lab-section"), labSummaryStrip(), workbench, tableBlock);
  section.dataset.tabPanel = "generation";
  stages.lab?.destroy();
  root.replaceChildren(section);
}

function labRetrieval(root) {
  const sw = add(element("div", "seg-switch"));
  for (const [value, title] of [
    ["existing", "Established development (n=22)"],
    ["challenge", "Provisional semantic challenge (n=11)"],
  ]) {
    const btn = element("button", "", title);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(labDataset === value));
    btn.addEventListener("click", () => {
      if (labDataset === value) return;
      labDataset = value;
      flashFeedback("Dataset: " + (value === "existing" ? "Established (n=22)" : "Challenge (n=11)"));
      renderLab();
    });
    add(sw, btn);
  }

  const rows = lab.retrieval[labDataset];
  const legend = add(element("div", "chart-legend"),
    add(element("span", "legend-item"), element("i", "legend-swatch is-focal"), document.createTextNode("Hit@5 (served R0)")),
    add(element("span", "legend-item"), element("i", "legend-swatch"), document.createTextNode("Hit@5 (dense / hybrid)")),
    add(element("span", "legend-item"), element("i", "legend-swatch is-warn"), document.createTextNode("R1 wrong-release leakage")));

  const chartBlock = add(element("article", "lab-block"),
    add(element("div", "plate-head"),
      add(element("div"),
        element("h2", "", "Retrieval ablations: partition isolation vs. paraphrase recall"),
        element("p", "", "Top bar shows Hit@5. Lower vermilion bar shows wrong-release passage leakage (R1 mixed-version control vs 0% across R0/R2/R3).")),
      legend),
    add(element("div", "lab-filter-row"), sw,
      element("span", "meta-line", "End-to-end retrieval p50 measured per request")),
    svgRetrievalChart(rows));

  const tableBlock = add(element("article", "lab-block"),
    add(element("div", "plate-head"),
      add(element("div"),
        element("h2", "", "Retrieval benchmark measurements"),
        element("p", "", "Exact pass/recall counts and p50 latency across selected development split."))),
    renderTable(
      ["Method", "Hit@5", "Gold recalled", "MRR@5", "Eligible", "Wrong version", "Retrieval p50"],
      rows.map((r) => [
        r.id + " · " + r.name,
        ratio(r.hits_at_5, r.answerable),
        ratio(r.recalled_at_5, r.gold_passages),
        r.mrr_at_5 === null ? "--" : r.mrr_at_5.toFixed(3),
        ratio(r.eligible, r.returned),
        String(r.wrong_version),
        r.p50_ms.toFixed(2) + " ms",
      ]),
      rows.map((r) => (r.wrong_version > 0 ? "is-alert" : r.id === "R0" ? "is-highlight" : "")),
      new Set([1, 2, 3, 4, 5, 6])));

  const simHost = element("div", "stage-3d-host");
  const workbench = add(element("div", "lab-workbench"), chartBlock, simHost);

  const section = add(element("div", "lab-section"), labSummaryStrip(), workbench, tableBlock);
  section.dataset.tabPanel = "retrieval";
  stages.lab?.destroy();
  root.replaceChildren(section);
  stages.lab = createPartitionStage(simHost, {
    title: "3D retrieval ray isolation",
    activeVersion: "5.0.0",
    modeToggle: true,
    defaultLeak: true,
    tall: true,
  });
}

function labExamples(root) {
  const examples = element("div", "examples-ledger");
  for (const example of lab.examples) {
    const isFail = /failed|contradictory/i.test(example.outcome);
    const isWin = /verified/i.test(example.outcome);
    const main = add(element("div", "specimen-main"),
      add(element("div", "verdict-meta"),
        tag(example.outcome, isFail ? "error" : isWin ? "good" : "warn"),
        element("span", "meta-line", "Archived · " + helpful(example.condition))),
      element("h3", "", example.title));
    for (const claim of example.output) {
      add(main, element("blockquote", "", claim.text));
      if (claim.quote) add(main, element("pre", "", claim.citation + " · " + claim.quote));
    }
    if (example.typed_fields) add(main, element("pre", "", JSON.stringify(example.typed_fields, null, 2)));

    const side = add(element("div", "specimen-side"),
      element("h4", "", "Verification takeaway"),
      element("p", "", example.takeaway));

    add(examples, add(element("article", "specimen-row"), main, side));
  }

  const maxBytes = Math.max(...lab.resources.map((r) => r.peak_working_set_bytes || 0), 1);
  const resources = element("div", "resources-grid");
  for (const r of lab.resources) {
    const card = add(element("article", "resource-plate"),
      element("h3", "", r.name),
      element("p", "meta-line", r.runtime),
      pairList([
        ["Context tokens", r.context_tokens],
        ["Output cap", r.output_tokens],
        ["CPU threads", r.threads],
        ["Dimensions", r.dimensions],
        ["Cold ready", r.cold_seconds ? r.cold_seconds.toFixed(2) + " s" : null],
        ["Peak working set", r.peak_working_set_bytes ? (r.peak_working_set_bytes / (2 ** 30)).toFixed(2) + " GiB" : null],
        ["Attempts", r.attempts],
        ["Reported tokens", r.reported_tokens?.toLocaleString()],
      ]));
    if (r.peak_working_set_bytes) {
      const pct = Math.max(4, Math.round((r.peak_working_set_bytes / maxBytes) * 100));
      const track = element("div", "scope-bar-track");
      const fill = element("div", "scope-bar-fill");
      fill.style.width = pct + "%";
      add(card, add(element("div", "res-gauge"),
        element("span", "meta-line", "Relative memory footprint"),
        add(track, fill)));
    }
    add(resources, card);
  }

  const section = add(element("div", "lab-section"),
    labSummaryStrip(),
    add(element("div"),
      add(element("div", "ledger-head"), element("h2", "", "Representative model failures & G3 wins"),
        element("span", "ledger-meta", lab.examples.length + " archived cases")),
      examples),
    add(element("div", "lab-block"),
      add(element("div", "ledger-head"), element("h2", "", "Runtime configurations & resource measurements"),
        element("span", "ledger-meta", lab.resources.length + " measured runtimes")),
      resources));
  section.dataset.tabPanel = "examples";
  stages.lab?.destroy();
  root.replaceChildren(section);
}

async function renderLab() {
  const root = $("lab-content");
  if (!lab) {
    root.replaceChildren(add(element("div", "skeleton-box"),
      element("p", "skeleton-status", "Loading archived evaluation receipts…"),
      element("div", "skeleton-line mid")));
    try {
      const result = await request("/v1/lab");
      if (result.status !== "archived") {
        root.replaceChildren(noticePlate(result.status, result.reason, "is-error"));
        return;
      }
      lab = result;
    } catch {
      root.replaceChildren(noticePlate("lab_unavailable", "archive_unavailable", "is-error"));
      return;
    }
  }
  ({ generation: labGeneration, retrieval: labRetrieval, examples: labExamples })[labView](root);
}

function closeMobileNav(returnFocus = false) {
  const nav = $("primary-nav");
  const toggle = $("nav-toggle");
  if (nav && toggle && nav.classList.contains("is-open")) {
    nav.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
    if (returnFocus) toggle.focus();
  }
}

function showScreen() {
  const selected = location.hash.slice(1);
  const page = Object.hasOwn(pageNames, selected) ? selected : "evidence";
  for (const screen of document.querySelectorAll("[data-screen]")) screen.hidden = screen.id !== page;
  for (const link of document.querySelectorAll("[data-page]")) {
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  document.title = "DRIFT | " + pageNames[page];
  closeMobileNav(false);
  window.scrollTo({ top: 0, behavior: "instant" });
  requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: "instant" }));
  stages[page]?.update();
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

forms.evidence.elements.retrieval.addEventListener("change", (e) => {
  const txt = e.target.options[e.target.selectedIndex]?.text || e.target.value;
  flashFeedback("Mode: " + txt);
  forms.evidence.requestSubmit();
});

forms.compare.elements.kind.addEventListener("change", (e) => {
  comparisonFields();
  const txt = e.target.options[e.target.selectedIndex]?.text || e.target.value;
  flashFeedback("Scope: " + txt);
});

for (const button of document.querySelectorAll("[data-example]")) {
  button.addEventListener("click", () => {
    const form = forms[button.dataset.example];
    form.elements.question.value = button.dataset.question;
    form.elements.version.value = button.dataset.version;
    flashFeedback("Preset · Django " + button.dataset.version);
    form.requestSubmit();
  });
}

for (const button of document.querySelectorAll("[data-comparison]")) {
  button.addEventListener("click", () => {
    const form = forms.compare;
    Object.assign(form.elements.subject, { value: button.dataset.comparison });
    form.elements.kind.value = button.dataset.kind;
    form.elements.from.value = button.dataset.from;
    form.elements.to.value = button.dataset.to;
    comparisonFields();
    flashFeedback("Preset · " + button.dataset.comparison);
    form.requestSubmit();
  });
}

const labTabs = Array.from(document.querySelectorAll("[data-lab]"));
labTabs.forEach((button, index) => {
  button.addEventListener("click", () => {
    labView = button.dataset.lab;
    for (const item of labTabs) item.setAttribute("aria-selected", String(item === button));
    renderLab();
  });
  button.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const next = (index + (event.key === "ArrowRight" ? 1 : -1) + labTabs.length) % labTabs.length;
      labTabs[next].focus();
      labTabs[next].click();
    }
  });
});

$("nav-toggle").addEventListener("click", () => {
  const nav = $("primary-nav");
  const open = nav.classList.toggle("is-open");
  $("nav-toggle").setAttribute("aria-expanded", String(open));
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeMobileNav(true);
});

stages.evidence = createPartitionStage($("evidence-3d"), {
  title: "Partition topology",
  activeVersion: forms.evidence.elements.version.value || "5.0.0",
  onSelect: (ver) => {
    forms.evidence.elements.version.value = ver;
    flashFeedback("Partition switched · Django " + ver);
    forms.evidence.requestSubmit();
  },
});

stages.answers = createPartitionStage($("answers-3d"), {
  title: "Verified partition",
  activeVersion: forms.answers.elements.version.value || "4.2.0",
  tone: "good",
  onSelect: (ver) => {
    forms.answers.elements.version.value = ver;
    flashFeedback("Partition switched · Django " + ver);
    forms.answers.requestSubmit();
  },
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
    status.textContent = ready.status === "ready" ? "Local index ready" : "Index needs setup";
  } catch {
    status.classList.add("warning");
    status.textContent = "Local service unavailable";
  }
}

const redrawSurvey = initSurveyMap();
window.addEventListener("hashchange", () => {
  showScreen();
  redrawSurvey?.();
});
loadStatus();
showScreen();
redrawSurvey?.();
