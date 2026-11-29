// Browser source. Edit this file, then run npm run build.
"use strict";
function $<K extends keyof DOMElements>(id: K): DOMElements[K];
function $(id: string): HTMLElement;
function $(id: string): HTMLElement {
  const element = document.getElementById(id);
  if (!element) throw new Error(`Missing UI element: ${id}`);
  return element;
}
const errorMessage = (cause: unknown): string =>
  cause instanceof Error ? cause.message : "Unexpected request error.";
function isReviewKey(value: string | undefined): value is ReviewKey {
  return value === "claims" || value === "inventory" || value === "schemes";
}
function isTabName(value: string | undefined): value is TabName {
  return value === "overview" || value === "audit" || isReviewKey(value);
}
// Stored data is untrusted; malformed records must not prevent the app from loading.
function isReviewRecord(value: unknown): value is ReviewRecord {
  if (!value || typeof value !== "object") return false;
  const r = value as Record<string, unknown>;
  if (
    typeof r.reviewer !== "string" ||
    typeof r.disposition !== "string" ||
    typeof r.note !== "string" ||
    typeof r.reviewed_at !== "string"
  )
    return false;
  if (!r.result || typeof r.result !== "object") return false;
  const result = r.result as Record<string, unknown>;
  return (
    typeof result.run_id === "string" &&
    typeof result.task === "string" &&
    ["claims", "inventory", "schemes", "batch"].includes(result.task)
  );
}
const esc = (value: unknown): string =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ]!,
  );
const money = (value: number | null | undefined): string =>
  value == null
    ? "—"
    : new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
      }).format(value);
const compactMoney = (value: number): string =>
  value >= 1e7
    ? `₹${(value / 1e7).toFixed(2)} cr`
    : value >= 1e5
      ? `₹${(value / 1e5).toFixed(2)} L`
      : money(value);
const number = (value: number | null | undefined): string =>
  value == null
    ? "—"
    : new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(
        value,
      );
const policyLink = (text: string): string => {
  const file = String(text).match(
    /(?:01_company_and_channel_overview|02_trade_terms_and_returns_policy|03_cnf_agreement_and_sop)\.pdf/,
  );
  return file
    ? `<a href="/api/policy/${file[0]}" target="_blank" rel="noopener">${esc(text)}</a>`
    : esc(text);
};
const title = (value: unknown): string =>
  String(value)
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
const badge = (status: string | undefined): string =>
  `<span class="pill ${esc(status)}">${esc(title(status))}</span>`;
const metric = (label: string, value: string, note = ""): string =>
  `<div class="metric"><span class="metric-label">${esc(label)}</span><strong class="metric-value">${esc(value)}</strong><span class="metric-foot">${esc(note)}</span></div>`;
const state: AppState = {
  catalog: null,
  results: {},
  batch: [],
  history: [],
  active: "overview",
  busy: false,
};
try {
  const stored: unknown = JSON.parse(
    localStorage.getItem("sankalp-history") || "[]",
  );
  state.history = Array.isArray(stored)
    ? stored.filter(isReviewRecord).slice(0, 20)
    : [];
} catch {
  state.history = [];
}

function error(message: string) {
  $("error").textContent = message;
  $("error").classList.remove("hidden");
}
async function api<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    let msg: unknown;
    try {
      msg = await response.json();
    } catch {
      msg = {};
    }
    throw Error(
      msg !== null &&
        typeof msg === "object" &&
        "detail" in msg &&
        typeof msg.detail === "string"
        ? msg.detail
        : `Request failed (${response.status}). Check the input and try again.`,
    );
  }
  return response.json() as Promise<T>;
}
function tab(name: TabName) {
  state.active = name;
  document.querySelectorAll(".page").forEach((e) => e.classList.add("hidden"));
  $(`page-${name}`).classList.remove("hidden");
  document
    .querySelectorAll<HTMLElement>(".nav-item")
    .forEach((e) => e.classList.toggle("active", e.dataset.tab === name));
  if (name === "audit") renderHistory();
}
function sources(refs: SourceRef[] = []) {
  return `<div class="source-list">${refs
    .slice(0, 12)
    .map((r) =>
      r.row
        ? `<button type="button" class="source-btn" data-file="${esc(r.file)}" data-row="${r.row}">${esc(r.file)} · row ${r.row}</button>`
        : `<span class="detail-text">${esc(r.file)} · ${number((r.rows || []).length)} source records <a href="/api/data/${encodeURIComponent(r.file)}" download>CSV <svg class="external-icon" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 12 12 4M4 4h8v8" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></a></span>`,
    )
    .join(
      "",
    )}</div>${refs.length > 12 ? `<p class="footnote">Showing 12 source links. The JSON export includes all ${number(refs.length)} references.</p>` : ""}`;
}
function rowsTable(headers: string[], rows: string[][]) {
  return `<div class="table-wrap" role="region" aria-label="Scrollable data table" tabindex="0"><table><thead><tr>${headers.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function renderOverview(data: Overview) {
  const q = data.quarters.at(-1);
  if (!q) throw new Error("No quarterly data available.");
  $("source-version").textContent = `SOURCE ${data.source_version}`;
  $("overview-metrics").innerHTML =
    metric("Primary sales", compactMoney(q.sales_inr), "FY27 Q2 · master PTS") +
    metric(
      "Physical fill rate",
      `${q.fill_pct.toFixed(2)}%`,
      "Includes invoiced + free packs",
    ) +
    metric(
      "Expiry claims logged",
      compactMoney(q.expiry_claims_inr),
      "Claims value ≠ credits paid",
    ) +
    metric(
      "Free-goods spend",
      `${q.free_goods_pct.toFixed(2)}%`,
      "Actual · 3% portfolio benchmark",
    );
  const recent = data.quarters.slice(-6);
  const W = 640,
    H = 235,
    L = 40,
    R = 28,
    T = 24,
    B = 35;
  const x = (i: number) => L + (i * (W - L - R)) / (recent.length - 1),
    y = (v: number) => T + ((105 - v) * (H - T - B)) / 35;
  const grid = [80, 90, 100]
    .map(
      (v) =>
        `<line x1="${L}" y1="${y(v)}" x2="${W - R}" y2="${y(v)}" stroke="#e9efea" stroke-dasharray="4 5"/><text x="0" y="${y(v) + 4}" fill="#7a8d86" font-size="10">${v}%</text>`,
    )
    .join("");
  const points = recent.map((r, i) => `${x(i)},${y(r.fill_pct)}`).join(" ");
  $("trend").innerHTML =
    `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Physical fill declined to ${q.fill_pct.toFixed(2)} percent in FY27 Q2">${grid}<polygon points="${L},${H - B} ${points} ${W - R},${H - B}" fill="#eaf4ed"/><polyline points="${points}" stroke="#278273" fill="none" stroke-width="2.5"/>${recent.map((r, i) => `<circle cx="${x(i)}" cy="${y(r.fill_pct)}" r="4" fill="#fff" stroke="#278273" stroke-width="2"/><text text-anchor="middle" x="${x(i)}" y="${H - 10}" font-size="10" fill="#7a8d86">${r.quarter.replace("Q", " Q")}</text>${i === recent.length - 1 ? `<text text-anchor="end" x="${x(i) - 8}" y="${y(r.fill_pct) - 13}" font-size="12" font-weight="600" fill="#176f60">${r.fill_pct.toFixed(2)}%</text>` : ""}`).join("")}</svg>`;
  $("quality").innerHTML = rowsTable(
    ["Source", "Raw records", "Retained", "Duplicates removed"],
    Object.entries(data.quality).map(([name, q]) => [
      `<a href="/api/data/${name}.csv" download>${esc(name)}.csv</a>`,
      number(q.raw),
      number(q.retained),
      number(q.removed_exact_duplicates),
    ]),
  );
}
function emailPreview() {
  const e = state.catalog?.emails.find(
    (r) => r.email_id === $("email-select").value,
  );
  if (!e) return;
  $("email-preview").innerHTML =
    `<strong>${esc(e.from_name)}</strong><div class="detail-text">${esc(e.received_date)} · ${esc(e.stockist_code_by_mailbox_rule || "Identity missing")}</div><pre>${esc(e.body.replaceAll("\\n", "\n"))}</pre>`;
}
function inputMode() {
  const mode = $("claim-mode").value;
  $("email-fields").classList.toggle("hidden", mode !== "email");
  $("reference-fields").classList.toggle(
    "hidden",
    !["claim", "batch"].includes(mode),
  );
  $("custom-fields").classList.toggle("hidden", mode !== "custom");
  $("reference").placeholder = mode === "batch" ? "K2300101" : "CLM-2605-04488";
  $("status-only").parentElement?.classList.toggle("hidden", mode === "batch");
  $("received").required = mode === "custom";
  $("email-text").required = mode === "custom";
}
function checkTable(checks: Check[]) {
  return rowsTable(
    ["Check", "Result", "Evidence / reason"],
    checks.map((c) => [
      esc(c.name),
      badge(c.status),
      `${esc(c.detail)}${c.supplied_packs !== undefined ? `<div class="detail-text">Supplied ${number(c.supplied_packs)} · Prior claims ${number(c.earlier_claimed_packs)} · Excess ${number(c.excess_packs)}</div>` : ""}<div class="detail-text">${policyLink(c.source)}</div>`,
    ]),
  );
}
function claimItem(item: ClaimItem) {
  if (!item.checks || !item.input) {
    return `<article class="panel">${rowsTable(
      ["Field", "Value"],
      Object.entries(item)
        .filter(([k]) => !k.startsWith("_"))
        .map(([k, v]) => [
          esc(title(k)),
          esc(typeof v === "object" ? JSON.stringify(v) : v),
        ]),
    )}</article>`;
  }
  return `<article class="panel line-card"><div class="line-title"><div><h2>${esc(item.product || item.input.batch_no || "Unresolved item")}</h2><p>${esc(item.batch_no || item.input.batch_no)} ${item.sku_code ? `· ${esc(item.sku_code)}` : ""}</p></div>${badge(item.status)}</div>
 <div class="fact-row"><div><span>REQUESTED</span><b>${number(item.input.qty)} ${esc(item.input.unit || "unit unknown")}</b></div><div><span>MASTER EXPIRY</span><b>${esc(item.expiry_date || "Not found")}</b></div><div><span>REQUEST VALUE · PTS</span><b>${item.requested_value_inr !== undefined ? money(item.requested_value_inr) : "Needs unit / batch confirmation"}</b></div></div>
 ${item.input.conversion ? `<p class="footnote">${esc(item.input.conversion)}</p>` : ""}${item.batch_candidate ? `<div class="warnings">Possible batch: <strong>${esc(item.batch_candidate)}</strong>. Confirm the source; the original input has not been replaced.</div>` : ""}
 ${checkTable(item.checks)}${
   item.prior_claims?.length
     ? `<details><summary>Prior claim records (${item.prior_claims.length})</summary>${rowsTable(
         ["Claim", "Date", "Packs", "Status", "Credit note"],
         item.prior_claims.map((r) => [
           esc(r.claim_no),
           esc(r.claim_date),
           number(r.qty_claimed),
           esc(r.status),
           esc(r.credit_note_no || "—"),
         ]),
       )}</details>`
     : ""
 }
 <details><summary>Source records</summary>${sources(item.evidence)}</details></article>`;
}
function decision(r: ReviewResult, key: ReviewKey) {
  return `<article class="panel decision"><div class="line-title">${badge(r.status)}<span class="detail-text">${esc(r.owner)}</span></div><h2>${esc(r.task === "inventory" ? "Allocation review" : r.task === "schemes" ? "Scheme assessment" : "Evidence-backed review")}</h2><p class="decision-summary">${esc(r.summary)}</p><div class="trace">${r.trace.map((n) => `<span>${esc(title(n))}</span>`).join("")}</div><div class="decision-meta"><span>Snapshot: ${esc(r.snapshot_date)}</span><span>${r.model_calls} model call${r.model_calls === 1 ? "" : "s"}</span><span>${number(r.latency_ms)} ms</span>${r.token_usage.total_tokens ? `<span>${number(r.token_usage.total_tokens)} tokens</span>` : ""}<span>Run ${esc(r.run_id.slice(0, 8))}</span></div></article>
 <div class="result-actions"><button class="secondary" data-export="${key}" data-format="json">Download evidence JSON ↓</button><button class="secondary" data-export="${key}" data-format="csv">Download review CSV ↓</button></div>${r.warnings?.length ? `<div class="warnings"><strong>Review conditions</strong><ul>${r.warnings.map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div>` : ""}`;
}
function annotation(key: ReviewKey) {
  return `<details class="panel"><summary>Record a human review</summary><form class="annotate" data-review-key="${key}"><div><label>Reviewer name<input name="reviewer" required maxlength="100" placeholder="Your name"></label></div><div><label>Disposition<select name="disposition"><option>Request missing evidence</option><option>Escalate policy exception</option><option>Reviewed — no execution</option></select></label></div><div class="wide"><label>Review note<textarea name="note" required maxlength="2000" rows="3" placeholder="Record what was checked and the next action."></textarea></label></div><p class="footnote wide">Stored in this browser only. This record does not approve a credit, update a claim register or move stock.</p><button type="submit" class="secondary">Save review locally</button></form></details>`;
}
function renderClaims(r: ClaimsResult) {
  $("claims-result").innerHTML =
    decision(r, "claims") +
    r.items.map(claimItem).join("") +
    (r.evidence.length
      ? `<article class="panel"><h2>Request evidence</h2>${sources(r.evidence)}</article>`
      : "") +
    (r.policy_sources?.length
      ? `<p class="footnote">${r.policy_sources.map(policyLink).join(" · ")}</p>`
      : "") +
    annotation("claims");
}
function renderInventory(r: InventoryResult) {
  let body = decision(r, "inventory");
  if (r.metrics) {
    body += `<div class="metrics">${metric("Zero-stock SKUs", `${r.metrics.zero_stock_skus} / ${r.metrics.sku_count}`, "Selected location and snapshot")}${metric("Stock value", compactMoney(r.metrics.stock_value_inr), "SKU master PTS")}${metric("Below RSL screen", compactMoney(r.metrics.below_rsl_screen_inr), "Provisional batch-date denominator")}${metric("Above 4 months cover", number(r.metrics.overstock_skus), "Planning exception screen")}</div>`;
  }
  body += `<article class="panel"><div class="panel-heading"><div><h2>SKU exceptions</h2><p>Expand a row for batches, candidates and original evidence.</p></div></div><input class="table-search" data-search="stock-table" aria-label="Filter inventory rows" placeholder="Filter by product or SKU…">${rowsTable(
    ["Product / SKU", "On hand", "Cover", "Status", "Evidence & candidates"],
    r.items.map((i, index) => [
      `<strong>${esc(i.product)}</strong><div class="detail-text">${esc(i.sku_code)}</div>`,
      number(i.qty_on_hand),
      `${number(i.months_cover)} mo`,
      badge(i.zero_stock ? "fail" : i.overstock ? "review" : "pass"),
      `<details class="stock-detail"><summary>${i.candidates.length ? `${i.candidates.length} donor candidate(s)` : "View batch evidence"}</summary>${
        i.batches.length
          ? rowsTable(
              ["Batch", "Packs", "Expiry", "RSL", "Eligible"],
              i.batches.map((b) => [
                esc(b.batch_no),
                number(b.qty),
                esc(b.expiry_date),
                `${number(b.rsl_pct)}%`,
                b.eligible ? "Yes" : "No",
              ]),
            )
          : "No on-hand batch."
      }${i.candidates.map((c) => `<p><strong>${esc(c.donor)}</strong> · ${number(c.candidate_packs)} screened packs · ${money(c.candidate_value_inr)}</p>${sources(c.evidence)}`).join("")}${sources(i.evidence)}</details>`,
    ]),
  )}</article>`;
  $("inventory-result").innerHTML =
    body +
    `<p class="footnote">${(r.policy_sources || []).map(policyLink).join(" · ")}</p>` +
    annotation("inventory");
  $("inventory-result")
    .querySelector(".table-wrap table")
    ?.setAttribute("id", "stock-table");
}
function renderSchemes(r: SchemeResult) {
  let body = decision(r, "schemes");
  if (r.metrics) {
    const m = r.metrics;
    body += `<div class="metrics">${metric("Primary sales", compactMoney(m.sales_inr), r.quarter ?? "")}${metric("Free goods", compactMoney(m.free_goods_inr), "Valued at master PTS")}${metric("Actual free-goods ratio", `${m.free_goods_pct.toFixed(2)}%`, "3% portfolio benchmark")}${metric("Above benchmark", compactMoney(m.excess_benchmark_inr), "Review exposure; not savings")}</div><article class="panel"><h2>Ordering concentration</h2><div class="fact-row"><div><span>FINAL QUARTER MONTH</span><b>${m.last_month_sales_pct}% of quarter sales</b></div><div><span>FINAL NINE DAYS</span><b>${m.final_nine_days_sales_pct}% of quarter sales</b></div></div><p class="footnote">Primary ordering spikes do not establish consumer demand or stockist closing inventory.</p></article>`;
  }
  body += `<article class="panel"><h2>Spend by SKU</h2><p class="footnote">SKU ratios are descriptive. The policy cap is assessed at portfolio level.</p>${rowsTable(
    ["Product / SKU", "Primary sales", "Free goods", "SKU ratio"],
    r.items.map((i) => [
      `<strong>${esc(i.product)}</strong><div class="detail-text">${esc(i.sku_code)}</div>${sources(i.evidence)}`,
      money(i.sales_inr),
      money(i.free_goods_inr),
      `${number(i.free_goods_pct)}%`,
    ]),
  )}<details><summary>Calculation source records</summary>${sources(r.evidence)}<p class="footnote">The exported JSON contains every source-row number used in these aggregates.</p></details></article>`;
  $("schemes-result").innerHTML =
    body +
    `<p class="footnote">${(r.policy_sources || []).map(policyLink).join(" · ")}</p>` +
    annotation("schemes");
}
async function run(
  key: ReviewKey,
  payload: ReviewRequest,
  button: HTMLElement | null,
) {
  if (state.busy || !(button instanceof HTMLButtonElement)) return;
  state.busy = true;
  $("error").classList.add("hidden");
  const original = button.innerHTML;
  button.disabled = true;
  button.textContent = "Reviewing…";
  try {
    if (key === "claims") {
      const r = await api<ClaimsResult>("/api/review", payload);
      state.results[key] = r;
      renderClaims(r);
    } else if (key === "inventory") {
      const r = await api<InventoryResult>("/api/review", payload);
      state.results[key] = r;
      renderInventory(r);
    } else {
      const r = await api<SchemeResult>("/api/review", payload);
      state.results[key] = r;
      renderSchemes(r);
    }
  } catch (e) {
    error(errorMessage(e));
  } finally {
    state.busy = false;
    button.disabled = false;
    button.innerHTML = original;
  }
}
function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function csvCell(v: unknown) {
  let s = String(v ?? "");
  if (/^[=+@\-\t\r]/.test(s)) s = "'" + s;
  return '"' + s.replaceAll('"', '""') + '"';
}
function resultCSV(r: ReviewResult) {
  const rows: unknown[][] = [
    [
      "run_id",
      "task",
      "snapshot",
      "item",
      "check",
      "result",
      "detail",
      "source",
    ],
  ];
  for (const item of r.items) {
    if (item.checks) {
      for (const c of item.checks)
        rows.push([
          r.run_id,
          r.task,
          r.snapshot_date,
          item.batch_no || item.input?.batch_no,
          c.name,
          c.status,
          c.detail,
          c.source,
        ]);
    } else
      rows.push([
        r.run_id,
        r.task,
        r.snapshot_date,
        item.sku_code || item.claim_no || item.batch_no,
        "Review",
        r.status,
        JSON.stringify(item),
        "See JSON export for complete source rows",
      ]);
  }
  if (!r.items.length)
    rows.push([
      r.run_id,
      r.task,
      r.snapshot_date,
      "",
      "Summary",
      r.status,
      r.summary,
      JSON.stringify(r.evidence),
    ]);
  return rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
}
function renderHistory() {
  $("history").innerHTML = state.history.length
    ? state.history
        .map(
          (h, i) =>
            `<article class="panel history-card"><div class="line-title"><h2>${esc(title(h.result.task))} · ${esc(h.disposition)}</h2><span class="detail-text">${esc(new Date(h.reviewed_at).toLocaleString())}</span></div><p>${esc(h.reviewer)} · Run ${esc(h.result.run_id.slice(0, 8))}</p><p>${esc(h.note)}</p><button class="secondary" data-history="${i}">Download review record ↓</button></article>`,
        )
        .join("")
    : '<article class="empty panel"><span class="empty-icon">◷</span><h2>No reviews saved yet</h2><p>Run a workflow and record a human review to create a handoff record.</p></article>';
}
// All displayed source/model/user strings pass through esc or textContent.
document.addEventListener("click", async (event) => {
  if (!(event.target instanceof Element)) return;
  const nav = event.target.closest<HTMLElement>("[data-tab]");
  if (nav && isTabName(nav.dataset.tab)) {
    tab(nav.dataset.tab);
    return;
  }
  const example = event.target.closest<HTMLElement>("[data-example]");
  if (example?.dataset.example) {
    $("email-select").value = example.dataset.example;
    emailPreview();
    return;
  }
  const source = event.target.closest<HTMLElement>("[data-file]");
  if (source?.dataset.file && source.dataset.row) {
    try {
      const r = await api<SourceRecord>(
        `/api/source/${encodeURIComponent(source.dataset.file)}/${source.dataset.row}`,
      );
      $("source-content").innerHTML =
        `<p class="footnote">${esc(r.file)} · record ${r.row}</p>${rowsTable(
          ["Field", "Original value"],
          Object.entries(r.record).map(([k, v]) => [esc(k), esc(v)]),
        )}<p class="footnote">${esc(r.row_convention)}</p>`;
      $("source-dialog").showModal();
    } catch (e) {
      error(errorMessage(e));
    }
    return;
  }
  const exp = event.target.closest<HTMLElement>("[data-export]");
  if (exp && isReviewKey(exp.dataset.export)) {
    const r = state.results[exp.dataset.export];
    if (!r) return;
    download(
      `sankalp-${r.task}-${r.run_id.slice(0, 8)}.${exp.dataset.format}`,
      exp.dataset.format === "json" ? JSON.stringify(r, null, 2) : resultCSV(r),
      exp.dataset.format === "json" ? "application/json" : "text/csv",
    );
    return;
  }
  const h = event.target.closest<HTMLElement>("[data-history]");
  if (h) {
    download(
      "sankalp-review-record.json",
      JSON.stringify(state.history[Number(h.dataset.history)], null, 2),
      "application/json",
    );
  }
});
document.addEventListener("input", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLInputElement)) return;
  if (target.dataset.search) {
    const term = target.value.toLowerCase();
    document
      .querySelectorAll<HTMLElement>(`#${target.dataset.search} > tbody > tr`)
      .forEach(
        (row) =>
          (row.hidden = !(row.textContent ?? "").toLowerCase().includes(term)),
      );
  }
});
document.addEventListener("submit", (event) => {
  const form = event.target;
  if (
    !(form instanceof HTMLFormElement) ||
    !isReviewKey(form.dataset.reviewKey)
  )
    return;
  event.preventDefault();
  const result = state.results[form.dataset.reviewKey];
  if (!result) return;
  const data = new FormData(form);
  const record: ReviewRecord = {
    reviewer: String(data.get("reviewer") ?? ""),
    disposition: String(data.get("disposition") ?? ""),
    note: String(data.get("note") ?? ""),
    reviewed_at: new Date().toISOString(),
    result,
  };
  const next = [record, ...state.history].slice(0, 20);
  try {
    localStorage.setItem("sankalp-history", JSON.stringify(next));
    state.history = next;
    tab("audit");
  } catch {
    error(
      "Browser storage is full or unavailable. Download the evidence JSON instead.",
    );
  }
});
$("close-dialog").onclick = () => $("source-dialog").close();
$("toggle-quality").onclick = () => $("quality").classList.toggle("hidden");
$("claim-mode").onchange = inputMode;
$("email-select").onchange = emailPreview;
$("claims-form").onsubmit = (event) => {
  event.preventDefault();
  const mode = $("claim-mode").value;
  const payload: ReviewRequest = {
    task: mode === "batch" ? "batch" : "claims",
    use_model: $("use-model").checked,
  };
  if (mode === "email") payload.reference = $("email-select").value;
  else if (mode === "custom")
    Object.assign(payload, {
      text: $("email-text").value,
      stockist_code: $("stockist").value.trim().toUpperCase(),
      received_date: $("received").value,
    });
  else
    Object.assign(payload, {
      reference: $("reference").value,
      status_only: mode === "claim" && $("status-only").checked,
    });
  run("claims", payload, event.submitter);
};
$("inventory-form").onsubmit = (event) => {
  event.preventDefault();
  run(
    "inventory",
    {
      task: "inventory",
      cnf_code: $("location").value,
      snapshot_date: $("snapshot").value,
      sku_code: $("sku").value,
      donor_keep_months: Number($("retention").value),
    },
    event.submitter,
  );
};
$("schemes-form").onsubmit = (event) => {
  event.preventDefault();
  run(
    "schemes",
    { task: "schemes", quarter: $("quarter").value },
    event.submitter,
  );
};
$("run-batch").onclick = async () => {
  const button = $("run-batch");
  if (state.busy) return;
  const refs = $("batch-refs")
    .value.split(/[\s,]+/)
    .filter(Boolean);
  if (!refs.length || refs.length > 30) {
    error("Enter between 1 and 30 references.");
    return;
  }
  state.busy = true;
  button.disabled = true;
  try {
    const r = await api<BatchResult>("/api/batch-review", { references: refs });
    state.batch = r.results;
    $("claims-result").innerHTML =
      `<article class="panel"><h2>Batch review completed</h2><p class="footnote">${r.results.length} records processed. No credits issued.</p>${rowsTable(
        ["Reference", "Result", "Summary"],
        r.results.map((x, i) => [
          esc(refs[i]),
          badge(x.status),
          esc(x.summary),
        ]),
      )}<button id="download-batch" class="secondary">Download full batch evidence ↓</button></article>`;
    $("download-batch").onclick = () =>
      download(
        "sankalp-batch-review.json",
        JSON.stringify(r, null, 2),
        "application/json",
      );
  } catch (e) {
    error(errorMessage(e));
  } finally {
    state.busy = false;
    button.disabled = false;
  }
};
$("export-history").onclick = () =>
  download(
    "sankalp-review-history.json",
    JSON.stringify(state.history, null, 2),
    "application/json",
  );
$("run-validation").onclick = async () => {
  const b = $("run-validation");
  b.disabled = true;
  b.textContent = "Running…";
  try {
    const r = await api<ValidationReport>("/api/validation");
    $("validation-results").innerHTML =
      `<h2>${r.passed} / ${r.total} checks passed</h2><p class="footnote">${esc(r.scope)}</p>${rowsTable(
        ["Case", "Expected", "Result"],
        r.results.map((c) => [
          esc(c.case),
          esc(c.expected),
          badge(c.passed ? "pass" : "fail"),
        ]),
      )}`;
  } catch (e) {
    error(errorMessage(e));
  } finally {
    b.disabled = false;
    b.textContent = "Run validation →";
  }
};
async function init() {
  try {
    const [catalog, data, health] = await Promise.all([
      api<Catalog>("/api/catalog"),
      api<Overview>("/api/overview"),
      api<{ model_key_set: boolean }>("/api/health"),
    ]);
    state.catalog = catalog;
    $("email-select").innerHTML = catalog.emails
      .map(
        (e) =>
          `<option value="${esc(e.email_id)}">${esc(e.email_id)} · ${esc(e.subject)}</option>`,
      )
      .join("");
    $("location").innerHTML = catalog.locations
      .map(
        ([code, name]) =>
          `<option value="${esc(code)}">${esc(name)} · ${esc(code)}</option>`,
      )
      .join("");
    $("location").value = "CF-N02";
    $("snapshot").innerHTML = catalog.snapshots
      .map((s) => `<option>${esc(s)}</option>`)
      .join("");
    $("snapshot").value = catalog.snapshots.at(-1) ?? "";
    $("sku").innerHTML =
      '<option value="">All SKUs</option>' +
      catalog.skus
        .map(
          (s) =>
            `<option value="${esc(s.code)}">${esc(s.code)} · ${esc(s.name)}</option>`,
        )
        .join("");
    $("quarter").innerHTML = catalog.quarters
      .map((q) => `<option value="${q}">${q.replace("Q", " Q")}</option>`)
      .join("");
    $("quarter").value = catalog.quarters.at(-1) ?? "";
    $("use-model").disabled = !health.model_key_set;
    $("model-hint").textContent = health.model_key_set
      ? "Optional model available. Rule calculations always run in Python."
      : "No model key configured. Literal extraction and all rule checks are available.";
    emailPreview();
    renderOverview(data);
  } catch (e) {
    $("overview-metrics").innerHTML =
      '<p class="loading">Data could not be loaded. Check the server and reload.</p>';
    error(errorMessage(e));
  }
}
init();
