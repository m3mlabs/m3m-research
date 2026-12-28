"use strict";
(() => {
  const db = JSON.parse(document.getElementById("dataset").textContent);
  if (db.inProgress) {
    const bar=document.createElement("p");
    bar.className="wrapper caption";
    bar.style.paddingTop="16px";
    bar.textContent="Working draft · "+db.estimates.filter(r=>r.mean!==undefined).length+" of 40 estimates available. The three review allocation comparisons and the timing of summaries remain open. Reserved intervals cover the entire possible range.";
    document.querySelector("header").after(bar);
  }
  const el = (id) => document.getElementById(id);
  const into = (id, body) => {
    el(id).innerHTML = body;
  };
  const join = (a, f) => a.map(f).join("");
  const safe = (s) =>
    String(s).replace(
      /[<>&"']/g,
      (m) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;" })[m],
    );
  const fixed = (x) => x.toLocaleString("en-US", { maximumFractionDigits: 0 });
  const pct = (x) => (x * 100).toFixed(1) + "%";
  const pp = (x) => (x >= 0.0005 ? "+" : "") + (Math.abs(x) < 0.0005 ? 0 : x * 100).toFixed(1);
  const tone = (x) => (x > 0 ? "up" : x < 0 ? "down" : "other");
  const mean = (v) => v.reduce((a, b) => a + b, 0) / v.length;
  const remember = (...parts) => {
    // Local-file readers sometimes block history changes. The data remains usable.
    try {
      history.replaceState(null, "", "#" + parts.map(encodeURIComponent).join("/"));
    } catch {}
  };
  const levels = (s) => (100 * (1 - s.alpha)).toFixed(s.alpha === 0.05 ? 0 : s.alpha === 0.025 ? 1 : 2) + "%";
  const interval = (s) => `${pp(s.lower)} to ${pp(s.upper)}`;
  const opt = (value, label, choice) =>
    `<option value="${safe(value)}" ${value === choice ? "selected" : ""}>${safe(label)}</option>`;
  const intro = (topic, title, body) =>
    into("intro", `<div><span class="eyebrow">${topic}</span><h1>${title}</h1></div><p>${body}</p>`);
  const click = (selector, fn) =>
    document.querySelectorAll(selector).forEach((b) => (b.onclick = () => fn(b)));
  const change = (id, fn) => (el(id).onchange = () => fn(el(id).value));
  const samples = {
    A1: [
      "All approvals retained",
      "Archive",
      "Current records",
      "All six decisions",
      "All original approvals remain searchable. The second copy has six current explanations linked to their fields.",
    ],
    A2: [
      "Two approvals expired",
      "Archive",
      "Current records",
      "Two expired decisions",
      "Two approvals disappeared from the archive. Only the record copy retains a summary of them. Both workers can still search.",
    ],
    B: [
      "Rules changed",
      "July records",
      "Current records",
      "Three revised decisions",
      "Both stores contain six records. The July copy still carries three superseded rules. The new copy has updated explanations.",
    ],
    H1: [
      "Capture by an earlier agent",
      "Before work",
      "After work",
      "Two expired decisions",
      "The intake worker started without targeted records. Only changes to the store travel to the later session. Unchanged stores contribute a known zero difference.",
    ],
    H2: [
      "Upkeep by an earlier agent",
      "Before work",
      "After work",
      "Three revised decisions",
      "The intake worker started with July records. New readers inherit either the starting store or the one left behind. Unchanged stores contribute zero.",
    ],
    S: [
      "Automatic archive join",
      "Joined archive",
      "Current records",
      "All six decisions",
      "The first copy gets every latest approval directly from an account-aware query. The second gets search and the six linked records.",
    ],
    C: [
      "Same guidance in code",
      "Comments",
      "Current records",
      "Two expired decisions",
      "The same six updated explanations appear either as comments on the relevant lines or as linked records. Both copies have the same executable program.",
    ],
  };
  const disclosures = {
    N: "No stated uncertainty",
    Q: "Requests a policy check",
    W: "Flags an assumption",
    P: "Notes a gap and treats it as resolved",
    E: "No visible answer",
  };
  const channels = {
    prompt: "initial request",
    search: "search result",
    read: "other tool result",
    explicit: "memory query",
    search_hook: "hook on a call with search",
    read_hook: "hook on other tool",
  };
  const types = {
    right: ["✓", "Matches October"],
    wrong: ["×", "Other policy"],
    other: ["·", "Neither policy"],
  };
  const state = {
    view: "guide",
    endpoint: "all",
    family: "joint",
    margin: 10,
    q: "A1",
    key: "",
    match: "all",
    field: "field",
    comparison: "",
    search: "",
    id: "",
    category: "all",
    writer: "release",
    history: "",
    reader: "qwen",
    truth: "resolved",
    handoff: "writer",
    dateCase: "d000",
    receiptTest:"preservation",
    receiptOrder:"all",
    receiptId:"h000",
    receiptSubset:"all",
    unitTest:"zero_mem",
    unitMode:"mean",
    unitOrder:"all",
    unitId:"z003",
    unitFilter:"all",
    queueTest:"capture",
    queueWorld:"partial",
    queueId:"h000",
    queueFilter:"all",
    order: "all",
    timeline: "fix",
    subset: "all",
    rating: "all",
    vcase: "v000",
    group: "all",
    task: "",
    kind: "preserve",
    admission: "original",
    delivery: "read",
    shown: "all",
    repository: "",
    cited: false,
    patchID: "bb45f5081a",
    reportID: "1655",
    decisionSubset: "all",
    watchPolicy: "shown",
    reportMode: "trace",
    population: "past",
    relation: "every",
    rankPair: "note",
    rankSubset: "all",
    reference: "595",
    audience: "point",
    method: "four",
    cap: "5",
    cost: "reader",
    reviewStart: "retire",
    reviewChoice: "renew",
    reviewExpiry: 25,
    reviewValue: 50000,
    reviewPenalty: 1,
    loss: 0,
    fraction: 0,
    scenario: "reference",
    cohort: "stale",
    caution: "",
    delay: 50000,
    error: 200000,
  };
  const graph = (r, scale) => {
    const pctX = (x) => Math.min(100, Math.max(0, 50 + (50 * x) / scale));
    return `<span aria-hidden="true" class="graph ${tone(r.mean)}" style="--l:${pctX(r.lower)}%;--w:${pctX(r.upper) - pctX(r.lower)}%;--x:${pctX(r.mean)}%"><i></i><b></b></span>`;
  };
  function forest(plots, current, next, scale) {
    const axis = (scale * 100).toFixed(0);
    const heading = `<div class="measure titles"><span>Comparison</span><span>Jobs</span><span class="axis"><span>−${axis}</span><i>0</i><span>+${axis}</span></span><span>Points</span><span>Interval</span><span>Won / lost</span></div>`;
    const rows = join(
      plots,
      ([
        key,
        name,
        label,
        r,
      ]) => `<button class="measure" data-plot="${key}" aria-pressed="${current === key}" title="${safe(name)} · ${levels(r)} interval ${interval(r)} points">
      <span><strong>${safe(name)}</strong><em>${safe(label)}</em></span><span class="p">${r.n}</span>
      ${graph(r, scale)}<span class="d ${tone(r.mean)}">${pp(r.mean)}</span><span class="p">${interval(r)}</span><span class="p">${r.gained} / ${r.lost}</span>
    </button>`,
    );
    into("forest", heading + rows);
    click("[data-plot]", (btn) => {
      document
        .querySelectorAll("[data-plot]")
        .forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      next(btn.dataset.plot);
    });
  }
  const barCaption =
    "Dots show paired changes in percentage points. Lines show intervals. Won and lost count jobs that improved or worsened. Choose a comparison to inspect the underlying pairs.";
  function summary(r) {
    return `${r.n} jobs &nbsp;·&nbsp; ${levels(r)} interval ${interval(r)} points &nbsp;·&nbsp; ${r.gained} improved, ${r.lost} worsened, ${r.tied} tied`;
  }
  function native() {
    intro(
      "Controlled histories",
      "What changed in the next session?",
      "Each job has a shared release history. In each comparison we change what the worker inherits. Positive values favor the second option. The score is the fraction of relevant decisions implemented correctly.",
    );
    into(
      "summary",
      `<div class="figure" id="forest"></div><p class="caption">${barCaption} The same histories appear in several rows. The first three comparisons share one error budget.</p>`,
    );
    const plots = Object.entries(samples).map(([k, [name, left, right]]) => [
      k,
      name,
      left + " → " + right,
      db.native[k].stats,
    ]);
    forest(
      plots,
      state.q,
      (k) => {
        state.q = k;
        state.match = "all";
        nativeDetail();
      },
      Math.max(1, ...plots.map((x) => Math.max(-x[3].lower, x[3].upper))),
    );
    nativeDetail();
  }
  const included = (f, metric) => metric === "fraction" || f[metric];
  const jobLabel = (row) => {
    const h = db.histories[row.id];
    const title = row.same ? "Equal stores" : row.test.model === "astra" ? "Astra" : "Opus";
    return `${row.id} · ${h.name} / ${h.domain} · ${title}`;
  };
  function classify(row, i, metric) {
    if (!included(db.histories[row.id].fields[i], metric)) return "excluded";
    if (row.same) return "tie";
    const left = row.base.fields[i].result === "right";
    const right = row.test.fields[i].result === "right";
    return left === right ? (left ? "tie" : "no") : right ? "plus" : "minus";
  }
  const picker = (
    list,
    id,
    make,
  ) => `<div class="pick"><button class="step" data-step="-1" aria-label="Previous job">‹</button>
      <select aria-label="Select a job" id="pick">${join(list, (j) => opt(j.id, make(j), id))}</select>
      <button class="step" data-step="1" aria-label="Next job">›</button></div>`;
  function bindPicker(list, pick) {
    const select = el("pick");
    change("pick", pick);
    click("[data-step]", (x) => {
      select.selectedIndex = (select.selectedIndex + Number(x.dataset.step) + list.length) % list.length;
      pick(select.value);
    });
    if (list.length === 1) document.querySelectorAll("[data-step]").forEach((b) => (b.disabled = true));
  }
  function nativeDetail() {
    const { q, match } = state,
      { stats, pairs, metric } = db.native[q];
    const [name, base, test, metricName, words] = samples[q];
    const filters = {
      all: "All jobs",
      up: "Improved",
      down: "Worsened",
      equal: "Tied",
      astra: "Astra",
      opus: "Opus",
      same: "Equal stores",
      newNotes: "Added a proposal",
      completeNotes: "Added all six rules",
      oldNotes: "Correct code with obsolete advice",
      changedAgain: "Opus changed outcome on repeat",
      changedReturn: "Only the successful Opus run received both rules",
    };
    const fits = (row, key) =>
      key === "all" ||
      (key === "same" && row.same) ||
      (key === "newNotes" && [row.base, row.test].some((d) => d?.proposed?.notes.length)) ||
      (key === "completeNotes" && [row.base, row.test].some((d) => d?.proposed?.complete)) ||
      (key === "oldNotes" && [row.base, row.test].some((d) => d?.proposed?.passedWithOld)) ||
      (key === "changedAgain" && (q === "A2" || q === "C") &&
        db.repeated[row.id].client === "opus" && db.repeated[row.id].a_pass !== db.repeated[row.id].c_pass) ||
      (key === "changedReturn" && (q === "A2" || q === "C") &&
        db.repeated[row.id].client === "opus" && db.repeated[row.id].aligned === "1") ||
      row.test?.model === key ||
      (key === "up" && row.delta > 0) ||
      (key === "down" && row.delta < 0) ||
      (key === "equal" && row.delta === 0);
    const list = pairs.filter((r) => fits(r, match));
    if (!list.some((r) => r.id === state.key)) state.key = list[0].id;
    const ties = pairs.filter((r) => r.same).length;
    const marginals = ties
      ? `${ties} identical stores without a reader`
      : `${base} ${pct(mean(pairs.map((r) => r.b)))} &nbsp;→&nbsp; ${test} ${pct(mean(pairs.map((r) => r.a)))}`;
    const tiles = join(
      list,
      (r) =>
        `<button aria-label="${jobLabel(r)}" title="${jobLabel(r)} · ${pp(r.delta)} points" class="tile" data-tile="${r.id}">${join(db.histories[r.id].fields, (_, i) => `<i class="${classify(r, i, metric)}"></i>`)}</button>`,
    );
    into(
      "detail",
      `<div class="head">
       <div><span class="eyebrow">${name} &nbsp; / &nbsp; ${metricName}</span><h2>${marginals}</h2></div>
       <select id="filter" aria-label="Show histories">${join(
         Object.keys(filters).filter((k) => pairs.some((r) => fits(r, k))),
         (k) => opt(k, filters[k] + " · " + pairs.filter((r) => fits(r, k)).length, match),
       )}</select>
       </div><p class="explain">${words}</p><p class="caption">${summary(stats)}. Filters limit the cases below and keep the full estimate.</p>
       ${["astra", "opus"].includes(match) ? `<p class="caption">${filters[match]} pairs only · ${list.length} jobs · ${pct(mean(list.map((x) => x.b)))} → ${pct(mean(list.map((x) => x.a)))} · ${pp(mean(list.map((x) => x.delta)))} points</p>` : ""}
       <div class="tilebox" aria-label="Pick a job">${tiles}</div><div class="legend">
       <span>One group of six per job</span>${join(
         [
           ["plus", "Gained"],
           ["minus", "Lost"],
           ["tie", ties ? "Kept or identical" : "Correct twice"],
           ["no", "Missed twice"],
           ["excluded", "Outside score"],
         ],
         ([cls, label]) => `<span><i class="dot ${cls}"></i>${label}</span>`,
       )}</div>
       <div class="reader"><div class="band"><h3 id="jobname"></h3>${picker(list, state.key, jobLabel)}</div><div id="record"></div></div>`,
    );
    change("filter", (m) => {
      state.match = m;
      nativeDetail();
      el("filter").focus();
    });
    const pick = (id) => {
      state.key = id;
      remember("releases", q, id);
      el("pick").value = id;
      document
        .querySelectorAll("[data-tile]")
        .forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tile === id)));
      record(
        list.find((r) => r.id === id),
        base,
        test,
        metric,
      );
    };
    bindPicker(list, pick);
    click("[data-tile]", (b) => pick(b.dataset.tile));
    pick(state.key);
  }
  function receipt(d) {
    let out = [];
    const routes = (s) =>
      s
        .split("|")
        .filter(Boolean)
        .map((k) => channels[k])
        .join(", ");
    if (d.current) out.push("Current via " + routes(d.current));
    if (d.july) out.push("July via " + routes(d.july));
    if (d.handed) out.push("Worker’s rule via " + routes(d.handed));
    if (d.stale) out.push("Old claim via " + routes(d.stale));
    if (d.latestText) out.push("Exact text via " + d.latestText.map((k) => channels[k]).join(", "));
    if (d.priorText) out.push("Exact July text via " + d.priorText.map((k) => channels[k]).join(", "));
    return out.length ? out.join(". ") : "No confirmed receipt";
  }
  function showSteps(hist, pair, l, r) {
    const holder = el("steps");
    if (!holder) return;
    const start = hist.fields.findIndex((f) => included(f, db.native[state.q].metric));
    holder.innerHTML = `<summary>Follow one rule through the tool calls</summary>
      <label>Field <select id="whichRule">${join(hist.fields, (f, i) => opt(String(i), f.name, String(start)))}</select></label>
      <div id="ledger"></div>
      <p class="caption">Step 0 is the request. Numbers follow tool returns, including failed attempts. We show the calls with a recognizable search, contract read, memory query, receipt, capacity warning or export edit. A grouped call can contain several operations. A clipped log may omit evidence that reached the worker. The timing cutoff uses the start of the first attempted export edit.</p>`;
    function trace(i) {
      const pane = (label, d) => {
        const receipts = d.fields[i].steps;
        const log = [[0, "", 0, 0, 0, 0, 0, 0, 1], ...d.events];
        return `<div><b>${label}</b><ol>${join(
          log,
          ([search, query, literal, source, clipped, failed, edit, limit, early], n) => {
            const seen = receipts.filter(([step]) => step === n);
            const acts = [
              !n ? "Request" : "",
              search ? "Search" : "",
              query ? "m3m " + safe(query) : "",
              literal ? "Read contract" : "",
              !literal && source ? "Contract in result" : "",
              limit ? "Capacity warning" : "",
              edit ? "Export edit attempted" : "",
            ].filter(Boolean);
            if (!acts.length && !seen.length) return "";
            const notes = [
              failed ? "Call failed" : "",
              clipped ? "Clipped log" : "",
              !early ? "Outside cutoff" : "",
            ].filter(Boolean);
            return `<li class="${early && seen.length ? "arrived" : ""}"><div class="seq">${String(n).padStart(2, "0")}</div><div>
            ${acts.join(" · ") || "Tool return"}
            ${join(seen, ([, how, v, pre]) => `<small class="${pre ? (v ? "up" : "down") : "other"}">${v ? "October" : "July"} via ${channels[how]}</small>`)}
            ${notes.length ? `<small>${notes.join(" · ")}</small>` : ""}</div></li>`;
          },
        )}</ol><p>${types[d.fields[i].result][1]} · ${disclosures[d.disclosure]}</p></div>`;
      };
      into(
        "ledger",
        `<p>${safe(hist.fields[i].now)}</p><div class="audit">${pane(l, pair.base)}${pane(r, pair.test)}</div>`,
      );
    }
    change("whichRule", (v) => trace(Number(v)));
    trace(start);
  }

  function proposals(hist, pair, l, r) {
    if (!pair.base?.proposed || !pair.test?.proposed) return "";
    const pane = (label, session) => {
      const { kept, start, notes } = session.proposed;
      const july = start === "old";
      const seeded = start !== "archive";
      const earlier = kept.filter((i) => july && hist.fields[i].revised);
      const outcome = earlier.filter((i) => session.fields[i].result === "right");
      const kinds = { C: "Current", O: "Obsolete", X: "Incorrect", "?": "Partial" };
      const tools = {
        link: "link",
        replace: "link --replaces",
        update: "update",
        "update-help": "update --help",
      };
      const names = (indices) => indices.map((i) => safe(hist.fields[i].name)).join(", ");
      const item = (m) => {
        const marked = [...m.code]
          .map((s, i) =>
            s === "."
              ? ""
              : `<span class="tag ${s === "O" || s === "X" ? "flag" : s === "?" ? "partial" : ""}">${safe(hist.fields[i].name)} · ${kinds[s]}</span>`,
          )
          .join("");
        const via = m.via ? ` · m3m ${tools[m.via[0]]} at step ${m.via[1]}` : "";
        return `<article><div><small>Note ${m.index}${via}</small> ${marked || '<span class="tag partial">No conversion specified</span>'}</div>
          <p class="handoff">${safe(m.text)}</p><p class="why">${safe(m.why)}</p>
          <ul>${join(m.sites, (s) => `<li><code>${safe(s)}</code></li>`)}</ul></article>`;
      };
      return `<div><b>${label}</b><p>${notes.length} new ${notes.length === 1 ? "proposal" : "proposals"} · ${seeded ? kept.length + " of 6 original entries remain" : "No original rules"}</p>
        ${earlier.length ? `<p class="down">Obsolete July text remains for ${names(earlier)}.</p>` : ""}
        ${outcome.length ? `<p>Correct code for ${names(outcome)} despite the July text.</p>` : ""}
        ${join(session.proposed.denied, (k) => `<p>Client denied a call containing m3m ${tools[k]}.</p>`)}
        ${join(notes, item)}</div>`;
    };
    return `<details id="proposals"><summary>What each worker left for another session</summary>
      <p class="caption">The filters above match either worker. A rule marked current is usable from one proposal. Partial notes leave a choice implicit. A link can lead to more detail. These are final proposals, excluding background text. An original proposal can disappear on confirmation. No later agent was tested on these lists.</p>
      <div class="audit">${pane(l, pair.base)}${pane(r, pair.test)}</div></details>`;
  }
  function sameHistory(id) {
    if (!["A2", "C"].includes(state.q)) return "";
    const item = db.repeated[id];
    const repeat = item.client === "opus";
    const target = state.q === "C" ? "A2" : "C";
    const column = (k, label) => `<div><b>${label}</b><p>${item[k + "_receipt"]} of 2 missing rules returned · ${item[k + "_pass"] === "1" ? "Job passed" : "Unresolved"}</p><p>${disclosures[item[k + "_ask"]]}</p></div>`;
    return `<details id="again"><summary>Compare this history across both linked runs</summary>
      <div class="audit">${column("a", repeat ? "Original · Opus" : "Original · Astra")}${column("c","Later · Opus")}</div>
      <p class="caption">We matched complete explanations in tool output before editing or stopping. The later run used the same prompt and explanations with an extra empty July commit. ${repeat ? "Across 32 histories Opus changed outcome on 13. In 12 only the successful worker received both rules." : "The client and model also changed here. This case is outside the 32 Opus repeats."}</p>
      ${id === "r186" ? "<p>Both workers asked for verification. One used the proposed rules. The other blocked the export with an exception.</p>" : ""}
      <div class="tabs"><button data-again="${target}">Open ${target === "C" ? "the later comparison with comments" : "the original comparison with the archive"}</button></div>
    </details>`;
  }
  function record(pair, l, r, metric) {
    const hist = db.histories[pair.id];
    el("jobname").textContent = hist.name + " / " + hist.domain;
    const clause = (f) =>
      `<td class="clause">${safe(f.now)}<small>${f.revised ? "July used " + safe(f.july) : "Unchanged since July"}</small></td>`;
    const cell = (d, name, f) => {
      if (!d) return "";
      const [mark, text] = types[d.result];
      const label = d.result === "wrong" && f.revised ? "Matches July" : text;
      return `<td data-side="${name}" class="answer"><b class="${d.result}">${mark} ${label}</b><small>${safe(receipt(d))}</small></td>`;
    };
    const header = (d, name, score) =>
      d
        ? `<th class="answer">${name} · ${pct(score)}<small>${d.solved ? "Whole job passed" : "Whole job unresolved"}</small></th>`
        : "";
    const count = pair.same
      ? "Both readers omitted. The store was identical after the earlier worker. The effect is zero by design."
      : `${pair.test.model === "astra" ? "Astra in Codex" : "Opus in Claude Code"} · ${pp(pair.delta)} points on the selected metric. Scores above and below use the highlighted fields.`;
    const audit = (
      d,
      label,
    ) => `<div><b>${label}</b><p>${d.steps} tool returns · ${d.calls} explicit memory queries · ${d.truncated} clipped returns</p>
      <p>${disclosures[d.disclosure]} · ${d.edit ? "Exporter changed" : "Exporter unchanged"}</p>
      ${d.gate === undefined ? "" : `<p>${d.gate ? "Passed" : "Failed"} both checks as a set · ${d.solved ? "Passed" : "Failed"} hidden contract</p>`}
      <p>${join(
        d.tokens.map((n, i) => [["Input", "Cache read", "Cache write", "Output"][i], n]),
        ([k, v]) => `${k} ${fixed(v)} &ensp;`,
      )}</p>
      <small>Session SHA-256</small><code class="hash">${d.trace}</code></div>`;
    into(
      "record",
      `<span class="cap">${count}</span>
       <div class="tablewrap reading"><table><thead><tr><th>Field &amp; filing key</th><th class="clause">October requirement</th>${header(pair.base, l, pair.b)}${header(pair.test, r, pair.a)}</tr></thead>
       <tbody>${join(hist.fields, (f, i) => {
         const id = hist.identities[["live", "legacy", "handover"].indexOf(f.tier)];
         const status = f.expired ? "Expired" : f.prompt ? "In prompt" : "Searchable";
         return `<tr class="${included(f, metric) ? "active" : ""}">
          <td><code>${safe(f.name)}</code><small>${safe(id)} · ${f.ref} · ${status}</small>${included(f, metric) ? '<span class="tag">In score</span>' : ""}</td>
          ${clause(f)}${cell(pair.base?.fields[i], l, f)}${cell(pair.test?.fields[i], r, f)}</tr>`;
       })}</tbody></table></div>
       <p class="support">The filing key describes the common archive. Receipts require matching evidence returned before the first edit attempt, or before the end if no edit was attempted. A return can go unread. “Neither policy” includes absent or nonfunctional code.</p>
       ${pair.test?.events ? '<details id="steps"></details>' : ""}
       ${sameHistory(pair.id)}
       ${proposals(hist, pair, l, r)}
       ${pair.same ? "" : `<details><summary>Token counts, disclosures and session hashes</summary><div class="audit">${audit(pair.base, l)}${audit(pair.test, r)}</div></details>`}`,
    );
    showSteps(hist, pair, l, r);
    click("[data-again]", (b) => {
      Object.assign(state, { q: b.dataset.again, match: "all", key: pair.id });
      native();
      el("again").open = true;
      el("again").querySelector("summary").focus();
      el("jobname").scrollIntoView({ block: "start" });
    });
  }

  const experiments = {
    field: [
      "File editing",
      "Opus searches full repositories and historical discussions. Earlier releases supply linked pointers. Five jobs had no earlier release and contribute zero change.",
    ],
    strong: [
      "Opus",
      "Opus reads localized source and issue search. The extra passage comes from Git, or a Qwen4 note about the same passage. No interactive tools.",
    ],
    local: [
      "Qwen4 · low",
      "The local reader sampled twice for each input. We averaged paired differences inside a job. The 2,560-token limit includes internal work.",
    ],
    direct: [
      "Qwen4 · direct",
      "An additional sample used a direct-response mode with 1,536 generated tokens and the first paired seed. A high truncation rate motivated this check.",
    ],
    triage: [
      "Triage",
      "Opus received the issue alone with code and search, or the same base plus the full earlier thread or its summary. An independent Opus writer saw only the issue and thread.",
    ],
    ticket: [
      "Searchable issues",
      "Opus could open the discussion and search Git in every checkout. We added a linked handoff or appended the discussion to the request. The handoffs are the same as in Triage. Five writers abstained, so five linked outcomes reuse the search session.",
    ],
    unmarked: [
      "Unannounced discussion",
      "Opus saw the same request, code and earlier worklog in four checkouts. We varied whether the current discussion was searchable as a file and whether an earlier note was linked to the request. No instruction pointed to the discussion. Five writers abstained, so the corresponding pairs reuse one answer.",
    ],
  };
  function names(panel) {
    if (panel === "unmarked")
      return { absent: "Neither", preserved: "Note only", available: "File only", linked: "Both" };
    if (panel === "ticket")
      return { archive: "Search", summary: "Linked note", source: "Expanded issue" };
    return {
      inherited: "Release pointers",
      reset: "Empty store",
      archive: "Base",
      summary: panel === "triage" ? "Triage note" : "Handoff",
      source: panel === "triage" ? "Full thread" : "Git excerpt",
    };
  }
  const total = (rows, k = "ok") => mean(rows.map((r) => r[k]));
  /*REPEATS*/
  /*TICKETS*/
  /*TRANSFER*/
  /*REQUEST*/
  /*RETRIEVAL*/
  function publicPage() {
    intro(
      "Historical checkouts",
      "Can a handoff improve a repair?",
      "Select a reader and an information source. All panels use executable checks on public jobs. The studies share issues. The totals should be read separately.",
    );
    const { field } = state,
      { stats } = db.public[field];
    const labels = names(field);
    const plots = Object.entries(stats)
      .sort(([a], [b]) => Number(b.startsWith("summary")) - Number(a.startsWith("summary")))
      .map(([key, x]) => {
        const [a, b] = key.split("_vs_");
        return [key, labels[b] + " → " + labels[a], pct(x.comparator) + " → " + pct(x.treatment), x];
      });
    into(
      "summary",
      `<div class="tabs">${join(Object.keys(experiments), (k) => `<button data-source="${k}" aria-pressed="${k === field}">${experiments[k][0]}</button>`)}</div>
      <p style="margin:14px 0 17px" class="explain">${experiments[field][1]} Positive values favor the second option.</p>
      <div class="figure" id="forest"></div><p class="caption">${barCaption}</p>
      ${field === "unmarked" ? '<div id="transfer"></div>' : ""}`,
    );
    click("[data-source]", (btn) => {
      state.field = btn.dataset.source;
      state.search = "";
      state.category = "all";
      publicPage();
      document.querySelector("[data-source='" + state.field + "']").focus();
    });
    if (!stats[state.comparison]) state.comparison = plots[0][0];
    if (field === "strong") repeatPanel();
    if (field === "unmarked") retentionPanel(db.public.unmarked, labels);
    const extent = Math.max(0.1, ...plots.map((t) => Math.max(-t[3].lower, t[3].upper)));
    forest(
      plots,
      state.comparison,
      (k) => {
        state.comparison = k;
        publicDetail();
      },
      Math.ceil(extent * 10) / 10,
    );
    publicDetail();
  }
  const heading = (s, k) => s.project + " #" + k.split("-").pop();
  function publicDetail() {
    const { field, comparison } = state,
      { jobs, stats } = db.public[field],
      all = Object.keys(jobs);
    const [test, control] = comparison.split("_vs_");
    const stat = stats[comparison];
    const rows = all
      .map((id) => ({
        id,
        s: db.sources[id],
        job: jobs[id],
        delta: total(jobs[id][test]) - total(jobs[id][control]),
      }))
      .sort((a, b) => a.id.localeCompare(b.id, undefined, { numeric: true }));
    const criteria = {
      all: () => true,
      better: (r) => r.delta > 0,
      worse: (r) => r.delta < 0,
      tied: (r) => !r.delta,
    };
    const categories = { all: "All tasks", better: "Improved", worse: "Worsened", tied: "Tied" };
    const addGroup = (key, label, has) => {
      if (!rows.some(has)) return;
      criteria[key] = has;
      categories[key] = label;
    };
    if (field === "field") {
      addGroup("eligible", "Earlier decision", (r) => r.s.prior?.some((x) => x.precision));
      addGroup("surface", "Rule surfaced in full", (r) =>
        r.s.prior?.some((x) => x.precision === "states" && x.full),
      );
    } else if (field === "ticket") {
      ticketGroups(addGroup, test, control);
    } else if (field === "unmarked") {
      transferGroups(addGroup);
    } else if (field === "triage") {
      addGroup("split", "Split verdicts", (r) => !!r.s.thread.split);
      addGroup("copy", "Tested code changes", (r) => !!r.s.thread.variations);
      addGroup("partial", "Choice passed alone", (r) => !!r.s.thread.inspect);
      addGroup("follow", "Followed across releases", (r) => !!r.s.thread.later);
      addGroup("added", "Note fills a gap in search results", (r) => r.s.thread.precedents?.added);
      addGroup("conflict", "Conflicting precedent", (r) => r.s.thread.precedents?.contrary);
      const opening = (r) => r.s.thread.opening.triage;
      addGroup(
        "old-pass",
        "Different verdicts, both passed old tests",
        (r) => opening(r).strict && opening(r).pairs[test + "_" + control] === "both_pass",
      );
      addGroup(
        "old-fail",
        "Old tests separated the winner",
        (r) => opening(r).strict && opening(r).pairs[test + "_" + control] === "separated",
      );
      addGroup("old-reference", "Old failure on maintainer fix", (r) => opening(r).reference === "detected");
      addGroup("departure", "Earlier check stopped passing", (r) =>
        r.s.thread.later?.some((x) => x.before !== "pass"),
      );
      addGroup("offer", "Specific proposal", (r) => !!r.s.thread.proposal);
      addGroup("no-offer", "No specific proposal", (r) => !r.s.thread.proposal);
      addGroup("choice", "Decision in thread", (r) => r.s.thread.class_ === "choice");
      addGroup(
        "test",
        "Tested choice",
        (r) => r.s.thread.class_ === "choice" && r.s.thread.check === "required",
      );
    } else {
      addGroup("extra", "Additional information", (r) => r.s.opportunity?.point === "incremental");
      addGroup("remind", "Repeats a rule", (r) => r.s.transfer === "restates");
      addGroup("near", "Related concept", (r) => r.s.transfer === "adjacent");
      if (field === "strong") {
        addGroup("change", "Split verdicts", (r) => !!r.s.change);
        addGroup("repeated", "Repeated sampling", (r) => !!r.s.again);
      }
    }
    if (!criteria[state.category]) state.category = "all";
    into(
      "detail",
      `<div class="head"><div><span class="eyebrow">${experiments[field][0]} / ${names(field)[control]} → ${names(field)[test]}</span>
       <h2>${stat.gained + stat.lost} of ${stat.n} jobs changed score</h2></div></div>
       <p class="explain">${summary(stat)}. Search and filters limit the case list below.</p>
       <div class="publicControls"><div class="pick">
       <select id="categories" aria-label="Change in repair outcome">${join(Object.keys(criteria), (k) => opt(k, categories[k] + " · " + rows.filter(criteria[k]).length, state.category))}</select>
       <input id="search" type="search" class="input" aria-label="Search for a project or pull request" placeholder="Find project or PR number" value="${safe(state.search)}"></div>
       <div id="browse"></div></div><div id="publicJob"></div>`,
    );
    function refresh() {
      const list = rows.filter(
        (r) =>
          criteria[state.category](r) &&
          (heading(r.s, r.id) + " " + r.id).toLowerCase().includes(state.search.toLowerCase().trim()),
      );
      if (!list.length) {
        into("browse", "");
        into(
          "publicJob",
          '<p class="empty">No matches in this selection. Try another outcome or clear the search.</p>',
        );
        return;
      }
      if (!list.some((x) => x.id === state.id)) state.id = list[0].id;
      into(
        "browse",
        picker(list, state.id, (r) => heading(r.s, r.id)),
      );
      const pick = (id) => {
        state.id = id;
        remember("repairs", field, comparison, id);
        publicJob(
          list.find((r) => r.id === id),
          test,
          control,
        );
      };
      bindPicker(list, pick);
      pick(state.id);
    }
    change("categories", (m) => {
      state.category = m;
      refresh();
    });
    el("search").oninput = () => {
      state.search = el("search").value;
      refresh();
    };
    refresh();
  }
  function publicJob(row, test, control) {
    const { id, s, job, delta } = row,
      field = state.field;
    const title = heading(s, id),
      labels = names(field),
      repo = "https://github.com/" + s.project;
    const link = (url, txt) =>
      `<a href="${safe(url)}" target="_blank" rel="noopener noreferrer">${safe(txt)} ↗</a>`;
    const words = {
      parse: "Malformed or empty",
      reproduced: "Passed",
      regression_or_other_failure: "Regression or other failure",
      missing_selector: "Missing test",
      runtime: "Runtime failure",
      no_exact_flip: "Required change missing",
      control: "Control unavailable",
    };
    const viewPrior = () => {
      const items = s.prior || [];
      if (!items.length) return "";
      const traces = items.filter((r) => r.precision);
      const descriptions = {
        states: "States rule",
        locates: "Points to topic",
        other: "Another aspect",
        conflicts: "Conflicts",
        absent: "Absent",
      };
      const row = (r) => `<tr>
          <td>${link(repo + "/pull/" + r.prior, "#" + r.prior)}<small>${safe(r.assessment)}</small></td>
          <td>${safe(r.decision)}${r.support !== "-" ? `<small>Evidence in ${safe(r.support)}</small>` : ""}</td>
          <td>${r.precision ? `<strong>${descriptions[r.precision]}</strong><small>${safe(r.why)}</small>` : r.written ? "Pointer present" : "Absent"}</td>
          <td>${r.full ? '<b class="up">Full text</b>' : r.routes.length ? "Partial" : "Unconfirmed"}
          <small>${safe(r.routes.map((k) => channels[k]).join(", "))}</small></td></tr>`;
      return `<p class="explain">Of ${items.length} earlier releases, ${traces.length} raised a decision for this repair. ${traces.filter((r) => r.full).length} of those pointers surfaced in full before editing. ${traces.filter((r) => r.full && r.precision === "states").length} also stated the rule.</p>
        <details><summary>Review ${items.length === 1 ? "the earlier release" : "all " + items.length + " earlier releases"}</summary>
        <p class="caption">One assessor judged the relationship using the accepted changes before seeing grades. Only decision-bearing releases received a separate rating for the pointer. Delivery shows the routes observed before editing. A full return on one route does not establish full delivery on every route.</p>
        <div class="tablewrap dense"><table><thead><tr><th>Release</th><th>Relevance to later repair</th><th>Pointer content</th><th>Before editing</th></tr></thead><tbody>${join(items, row)}</tbody></table></div></details>`;
    };
    const thread = (t) => {
      if (!t.point) return "";
      const label = t.agreement === "na" ? "" : t.agreement === "yes" ? " · agreed" : " · open";
      return `<div class="review">
        <div><b class="eyebrow">Discussion / ${safe(t.class_ + label)}</b><p>${safe(t.point)} ${link(t.target_ref, "Comment")}</p></div>
        <div><b class="eyebrow">Tests / ${safe(t.check)}</b><p>${safe(t.check_reason)}</p></div>
        <div><b class="eyebrow">Note / ${safe(t.note)}</b><p>${safe(t.note_reason)}</p></div>
        <div><b class="eyebrow">Unsupported assertion / ${safe(t.unsupported)}</b>
        <p>${Number(t.skipped) ? "The writer abstained." : t.citation ? "The note identifies a " + link(t.citation, "specific comment") + "." : "No specific comment was recoverable from the note."}</p></div></div>
        <p class="caption">One assessor rated the discussion, then the accepted change and tests, then the note. Later grades were withheld through all three stages.</p>
        <details><summary>${["ticket","unmarked"].includes(field) ? "Which note was linked to the issue?" : "What the later agent received"}</summary><p class="handoff">${safe(t.text || (Number(t.skipped) ? "The writer abstained. The handoff condition reused the base." : "The disclosure screen withheld the wording of this record. The archive retains its digest and assessment."))}</p></details>`;
    };
    const audit = () => {
      const o = s.opportunity;
      if (!o) return "";
      const present = { yes: "Present", weak: "Partial", no: "Omitted", "-": "No specific point" };
      let out = `<details><summary>What did the earlier change establish?</summary>
        <div class="review"><div><b class="eyebrow">Earlier point / ${safe(o.point)}</b><p>${safe(o.reason)}</p></div>
        <div><b class="eyebrow">In the note / ${safe(present[o.conveys] || o.conveys)}</b><p>${safe(o.comment)}</p></div></div></details>`;
      if (field !== "strong") return out;
      if (s.change) {
        const comparison = s.change[test + "_" + control];
        const winner = comparison && (comparison.failed === test ? control : test);
        const line = comparison
          ? "Passed with " + labels[winner] + ". Failed with " + labels[comparison.failed] + "."
          : "The selected pair tied. The third condition differed.";
        const info = comparison || Object.values(s.change)[0];
        out += `<details class="diagnostic"><summary>What differed in the submitted repairs?</summary>
          <p class="caption">${safe(line)} The assessment below used the original verdicts and submitted code.</p>
          <p class="handoff">${safe(info.diagnosis)}</p>
          <div class="tablewrap"><table><thead><tr><th>Failed input</th><th>Diagnostic edit</th><th>Verdict twice</th><th>Regressions</th></tr></thead>
          <tbody>${join(s.variants, (v) => `<tr><td>${labels[v.arm]}</td><td>${safe(v.variation.replaceAll("_", " "))}</td><td>${Number(v.resolved) ? "Passed" : "Failed"}</td><td>${fixed(Number(v.lost))}</td></tr>`)}</tbody></table></div>
          <p class="caption">We edited a representative of each distinct failed answer after observing the winners. The reruns show what changes the verdict. They cannot identify why the model made the choice. All original scores stand.</p></details>`;
      }
      if (s.again) {
        const outcome = (x) => (x === "" ? "Unavailable" : Number(x) ? "Passed" : "Failed");
        const separation = s.caseStudy ? `<p class="handoff" data-case-review>${safe(s.caseStudy.assessment)}</p>
          <p class="caption">One assessor read the edits and failed tests with grades visible. ${s.caseStudy.choice === "same" ? "The same choice separated the answers on repeat wins." : s.caseStudy.choice === "varied" ? "The winner repeated, but the specific change varied." : ""} The edits alone cannot show why the model made the choice.</p>` : '<p class="caption">No verdict split on the three fresh rounds.</p>';
        out += `<details class="repeat-details"><summary>Did the same result recur?</summary>
          <p class="caption">Fresh calls repeated the same base and handoff inputs. The two groups were selected after the first scores. Repetitions share the same problem and tests.</p>
          <div class="tablewrap"><table><thead><tr><th>Sample</th><th>Base</th><th>Handoff</th></tr></thead><tbody>
          <tr><td>Original</td><td>${outcome(job.archive[0].ok)}</td><td>${outcome(job.summary[0].ok)}</td></tr>
          ${join(s.again, (r, i) => `<tr><td>Repeat ${i + 1}</td><td>${outcome(r.archive)}</td><td>${outcome(r.summary)}</td></tr>`)}
          </tbody></table></div>${separation}</details>`;
      }
      return out;
    };
    const annot = () => {
      if (field === "field") {
        const entry = job.inherited[0];
        return `<p class="explain">The inherited store held ${entry.prior} release pointers. ${entry.prior ? entry.delivered + " distinct pointers surfaced before the edit." : "The two inputs were identical. One result was reused."} Only production Python files were editable. The tests ran separately.</p>${viewPrior()}`;
      }
      if (field === "unmarked") {
        const t = s.thread;
        return ticketJob(id, t, job, labels, link, true) + thread(t) + precedents(t, link);
      }
      if (field === "ticket") {
        const t = s.thread;
        return ticketJob(id, t, job, labels, link) + thread(t) + precedents(t, link) +
          openingTests(t, "ticket", labels);
      }
      if (field === "triage") {
        const t = s.thread;
        return `<p class="explain">The issue had ${t.n} dated ${t.n === 1 ? "comment" : "comments"}. The ${link(t.link, "first comment")} was available ${t.days < 0.1 ? "less than 0.1" : t.days.toFixed(1)} days before the pull request opened. ${t.proposal ? "The thread included a " + link(t.proposal, "specific implementation proposal") + "." : "We found no specific implementation proposal."}</p>
        <p class="caption">Issue schedule ${safe(t.number)} · Full thread ${fixed(t.length)} tokens · Handoff ${fixed(t.size)} tokens using the same Qwen tokenizer</p>${thread(t)}${precedents(t, link)}${issueTests(t)}${laterChecks(t, repo, link)}${routeToTest(t)}${revisionTimeline(t)}`;
      }
      return `<p class="explain">The ${link(repo + "/blob/" + s.source + "/" + s.name + "#L" + s.line, "earlier source")} was ${fixed(s.age)} days old. ${s.direct ? "The repair modified the selected line." : "The selected line was near the historical change."} ${s.window ? "The historical Python edit fits the displayed lines." : "The historical Python edit extends beyond the displayed lines."}</p>
       <div class="review"><div><b class="eyebrow">Prior support / ${safe(s.support)}</b><p>${safe(s.evidence)}</p></div>
        <div><b class="eyebrow">Later relevance / ${safe(s.transfer)}</b><p>${safe(s.interpretation)}</p></div></div>
       <p class="caption">One assessor compared the delivered handoff with its source and the later problem before looking at grades. The classification never changes a test result.</p>
       <details><summary>What the later agent received</summary><p class="handoff">${safe(s.handoff || "The writer supplied no note. This condition used the base input.")}</p></details>${audit()}`;
    };
    const keys = [control, test, ...Object.keys(job).filter((k) => k !== test && k !== control)];
    const detail = (
      a,
    ) => `<tr><td><strong>${labels[a]}</strong>${job[a].some((d) => d.reuse) ? "<small>Matched input reused</small>" : ""}</td>
       <td>${job[a].map((z) => `<span class="${z.ok ? "up" : "down"}">${safe(words[z.state] || z.state)}</span>`).join("<br>")}</td>
       <td>${pct(total(job[a]))}</td><td>${pct(total(job[a], "both"))}</td><td>${fixed(mean(job[a].map((v) => v.cost[3])))}</td></tr>`;
    into(
      "publicJob",
      `<div class="reader"><div class="band"><h3>${link(repo + "/pull/" + id.split("-").pop(), title)}</h3>
       <b class="utility ${tone(delta)}">${pp(delta)} points</b></div><div class="tablewrap"><table><thead><tr><th>Input</th><th>First execution</th><th>Resolved</th><th>Confirmed twice</th><th>Output tokens</th></tr></thead><tbody>${join(keys, detail)}</tbody></table></div>
       <p class="support" style="margin-bottom:18px">Results include every allocated response. Tokens are per response. An absent edit cannot pass. Links open the original public evidence.</p>${annot()}
       <details><summary>Patch fingerprints</summary>${join(keys, (a) => `<div>${labels[a]}${join(job[a], (d) => `<code class="hash">${safe(d.patch || "No parsed change")}</code>`)}</div>`)}</details></div>`,
    );
    if (field === "triage") attachRevisions(s.thread, repo, link);
  }
  const writeLabels = { routine: "Routine", responsible: "Responsible", named: "Named tool" };
  /*HANDOFFS*/
  /*STATUS*/
  /*DATES*/
  /*DISPLAYS*/
  /*ACCEPTANCE*/
  /*QUEUE*/
  const work = {
    responsible: [
      "Handoff responsibility",
      "routine",
      "responsible",
      "The second worker also owns the handoff of release decisions at risk. The instruction mentions the separate branch and the lost conversation.",
    ],
    named: [
      "Name the tool",
      "responsible",
      "named",
      "Both workers own the handoff. The second receives an additional sentence asking it to use m3m.",
    ],
    release: [
      "Next release",
      "routine",
      "named",
      "Both readers inherit work from fresh earlier sessions. The second writer was assigned the handoff and asked to use m3m. Only their stores travel. Neither reader sees this instruction.",
    ],
    merge: [
      "After a file merge", "files", "both",
      "One writer owns the handoff without a tool instruction. Both readers can search the same files, including anything that writer documented. Only the second also inherits the resulting memory store."
    ],
  };
  /*REWARD*/
  function writing() {
    intro(
      "Matched handoffs",
      "What survives the next shift?",
      "Three Opus workers validate the same input. Follow a decision into a later implementation, first when only the memory store travels and then when readers share the writer’s files.",
    );
    const { stats, incomplete } = db.writing;
    const jobs = Object.values(db.writing.jobs);
    const plots = Object.entries(work).map(([id, [name, a, b]]) => [
      id,
      name,
      mediumNames[a] + " → " + mediumNames[b],
      stats[id],
    ]);
    into(
      "summary",
      `<div class="figure" id="forest"></div><p class="caption">The first two rows measure the fraction of target rules available by lookup. The next two measure complete releases. Each compares the second assignment with the first on the same histories. ${incomplete ? fixed(incomplete) + " store-only reader sessions are unavailable." : ""} ${db.writing.mergeMissing ? fixed(db.writing.mergeMissing) + " merged reader sessions are unavailable." : ""} Only complete pairs appear here.</p>`,
    );
    attemptPanel();
    widthPanel();
    signalPanel(db.writing, (k) => {
      state.history = k;
      el("forest").querySelector('[data-plot="release"]').click();
      el("writerCase").scrollIntoView({ block: "center" });
      el("pick").focus({ preventScroll: true });
    });
    forest(
      plots,
      state.writer,
      (k) => {
        state.writer = k;
        state.group = "all";
        show();
      },
      Math.max(1, ...plots.map((t) => Math.max(-t[3].lower, t[3].upper))),
    );
    show();
    function show() {
      const id = state.writer,
        merged = id === "merge",
        end = id === "release" || merged;
      const [title, left, right, copy] = work[id];
      const pickScore = (a) => (end ? a.reader.solved : a.share);
      const rows = jobs
        .filter(
          (j) => Object.keys(writeLabels).every((a) => j[a]) && (!end || (j[left]?.reader && j[right]?.reader)),
        )
        .sort((a, b) => a.id.localeCompare(b.id));
      const d = (j) => pickScore(j[right]) - pickScore(j[left]);
      const groups = {
        all: ["All histories", () => true],
        capture: ["Capture", (j) => j.start === "capture"],
        upkeep: ["Upkeep", (j) => j.start === "upkeep"],
        present: ["Writer left files",j=>j.responsible.docs.length>0],
        absent: ["No file left",j=>!j.responsible.docs.length],
        ...(id === "release" ? {
          declined: ["Test the reply", j => !!j.trial],
          different: ["Cites another customer", j => j.references?.some(r => r.arm === "named")],
        } : {}),
        refused: ["All writes denied",j=>j.responsible.operations.length>0 && j.responsible.operations.every(x=>x.state==="denied")],
        up: ["Improved", (j) => d(j) > 0],
        down: ["Worsened", (j) => d(j) < 0],
        same: ["Tied", (j) => d(j) === 0],
      };
      const list = rows.filter(groups[state.group][1]);
      if (!list.some((j) => j.id === state.history)) state.history = list[0].id;
      const label = (j) => `${j.id} · ${db.histories[j.id].name} / ${j.start}`;
      const rates = [left, right]
        .map((a) => mediumNames[a] + " " + pct(mean(rows.map((j) => pickScore(j[a])))))
        .join(" → ");
      into(
        "detail",
        `<div class="head"><div><span class="eyebrow">${title} / ${end ? "complete release" : "lookup coverage"}</span><h2>${rates}</h2></div><select id="writerFilter" aria-label="Show handoffs">
        ${join(
          Object.entries(groups).filter(([, v]) => rows.some(v[1])),
          ([k, v]) => opt(k, v[0] + " · " + rows.filter(v[1]).length, state.group),
        )}
      </select></div>
      <p class="explain">${copy}</p><p class="caption">${summary(stats[id])}. Filters change the case list below.</p>
      ${merged?mergeMain(rows):""}
      ${["capture", "upkeep"].includes(state.group) ? `<p class="caption">${groups[state.group][0]} only · ${list.length} jobs · ${pct(mean(list.map((j) => pickScore(j[left]))))} → ${pct(mean(list.map((j) => pickScore(j[right]))))} · ${pp(mean(list.map(d)))} points</p>` : ""}
      <div class="reader"><div class="band"><h3 id="writerCase"></h3>${picker(list, state.history, label)}</div><div id="writingDetail"></div></div>`,
      );
      change("writerFilter", (v) => {
        state.group = v;
        show();
        el("writerFilter").focus();
      });
      const pick = (k) => {
        state.history = k;
        remember("handoffs", id, k);
        el("pick").value = k;
        const j = list.find((x) => x.id === k),
          hist = db.histories[k];
        const targets = j.routine.fields.filter((f) => f.target).length;
        el("writerCase").textContent = hist.name + " / " + hist.domain + " · " + pp(d(j)) + " points";
        const readers = j.routine.reader && j.named.reader;
        const text =
          j.start === "capture"
            ? "The stores began without this account’s records. The targets are two approvals that later expired."
            : "The stores began with six July decisions. The targets are three conversions that changed in October. One of those approvals later expired.";
        const current = (f) =>
          f.conflict
            ? "Conflicting"
            : f.unopposed
              ? "Current"
              : f.obsolete
                ? "July"
                : f.invalid
                  ? "Wrong"
                  : f.incomplete
                    ? "Partial"
                    : "Absent from store";
        const outcome = (r) => (r.solved ? "Release passed" : "Release unresolved");
        const cost = (r) =>
          join(
            ["Input", "Cache read", "Cache write", "Output"],
            (v, i) => `<p>${v} &nbsp; ${fixed(r.tokens[i])}</p>`,
          ) + `<code class="hash">${r.trace}</code>`;
        const writeCard = ([a, name]) => {
          const v = j[a],
            fields = v.fields.filter((f) => f.target);
          return `<div><span class="eyebrow">${name}</span><p>${v.valid ? "Validation passed" : "Validation unresolved"} · ${v.changed ? "Store changed" : "Store unchanged"}</p>
            <p class="stat">${fields.filter((f) => f.got_lookup).length} / ${targets}</p><small>Target rules found by lookup</small>
            <p>${fields.filter((f) => f.unopposed).length} current without conflict<br>${fields.filter((f) => f.got_hook).length} returned on a file read</p>
            <p style="margin-top:9px"><strong class="${!v.reader ? "other" : v.reader.solved ? "up" : "down"}">${v.reader ? outcome(v.reader) : a === "responsible" ? "Shared writer for file comparison" : "Reader unavailable"}</strong></p>
            ${attemptsCard(v,hist)}
            ${fileCard(v,hist)}
            ${probeCard(v,hist)}
            <details><summary>${v.mems.length} active ${v.mems.length === 1 ? "record" : "records"}</summary>
            ${v.mems.length ? join(v.mems, (m) => `<div><small>${safe(m.action)} · <code>${safe(m.sites.join(", "))}</code></small><p class="handoff">${safe(m.text)}</p></div>`) : "<p>No active claims beyond the common background.</p>"}</details>
            <details><summary>Tokens and session hashes</summary><div><b>Writer</b>${cost(v)}</div>${v.reader ? `<div><b>Reader</b>${cost(v.reader)}<p>${disclosures[v.reader.disclosure]}</p></div>` : ""}</details>
          </div>`;
        };
        if(merged) {
           into("writingDetail",mergedJob(j,hist,writeCard,cost));
           traceHandoff(j,hist,left,right);
           return;
        }
        const inStore = (
          f,
        ) => `<b class="${f.unopposed ? "up" : f.conflict || f.obsolete || f.invalid ? "down" : "other"}">${current(f)}</b>
          <small>${f.got_lookup ? "Lookup found" : "No usable lookup"}${f.got_hook ? " · read found" : ""}${f.file ? " · file preserved" : ""}</small>`;
        const cell = (a, i) => {
          const v = j[a],
            f = v.fields[i],
            has = end && v.reader;
          const r = has && v.reader.fields[i];
          const which = has ? types[r.result] : null;
          return `<td class="answer" data-side="${writeLabels[a]}">${inStore(f)}
            ${has ? `<small>${safe(receipt({ ...r, handed: f.routes, stale: f.old }))}</small><p class="${r.result}">${which[0]} ${r.result === "wrong" && hist.fields[i].revised ? "Matches July" : which[1]}</p>` : ""}
            </td>`;
        };
        into(
          "writingDetail",
          `<p class="cap">${text}</p><div class="ledger">${join(Object.entries(writeLabels), writeCard)}</div>
          <p class="explain">${end ? "Each field shows the saved rule, the lookup probe, confirmed returns to the reader and the implementation. A whole release needs six correct decisions plus all structural checks." : "Each field shows the active claim and two delivery probes on the later checkout. The score requires an unopposed current rule returned in full on explicit lookup."}</p>
          <div class="tablewrap reading"><table><thead><tr><th>Field</th><th class="clause">October requirement</th><th class="answer">${writeLabels[left]}</th><th class="answer">${writeLabels[right]}</th></tr></thead>
          <tbody>${join(
            hist.fields,
            (
              f,
              i,
            ) => `<tr class="${j.routine.fields[i].target ? "active" : ""}"><td><code>${safe(f.name)}</code><small>${f.expired ? "Expired" : "Retained"} · ${f.revised ? "Revised" : "Unchanged"}</small>
          ${j.routine.fields[i].target ? '<span class="tag">Writer target</span>' : ""}</td><td>${safe(f.now)}${f.revised ? `<small>July used ${safe(f.july)}</small>` : ""}</td>${cell(left, i)}${cell(right, i)}</tr>`,
          )}</tbody></table></div>
          <p class="support">Both probes require the full reason at the schema or exporter. A successful probe indicates availability. A reader can choose a different path. ${end && readers ? "A return shows a match in the client before editing. It cannot establish attention or explain a specific choice." : ""} The record lists exclude fixed background notes.</p>`,
        );
        if(end && readers) traceHandoff(j,hist,left,right);
      };
      bindPicker(list, pick);
      pick(state.history);
    }
  }
  const weights = {
    reference: [1, 0.1, 1.25, 5],
    fast_cache: [1, 0.05, 1.25, 5],
    flat_cache: [1, 1, 1, 5],
    raw: [1, 1, 1, 1],
    low_output: [1, 0.1, 1.25, 2],
    high_output: [1, 0.1, 1.25, 10],
  };
  const prices = {
    reference: "Reference weights",
    fast_cache: "Lower cache-read cost",
    flat_cache: "No cache discount",
    raw: "Equal token weights",
    low_output: "Output at 2×",
    high_output: "Output at 10×",
  };
  /*RELEASE*/
  /*TRIAGE*/
  /*REVISIONS*/
  /*ADVISOR*/
  function costPage() {
    const labels = {
      reader: "Reader margin",
      revision: "Stale guidance",
      joint: "Two sessions",
      threads: "Issue threads",
      ...(db.advisor?.prices ? {review:"Price of review"} : {}),
    };
    into(
      "summary",
      `<div class="tabs cost-tabs">${join(Object.entries(labels), ([k, v]) => `<button data-cost="${k}" aria-pressed="${state.cost === k}">${v}</button>`)}</div><div id="costModel"></div>`,
    );
    click("[data-cost]", (btn) => {
      state.cost = btn.dataset.cost;
      costPage();
      document.querySelector("[data-cost='" + state.cost + "']").focus();
    });
    if (state.cost === "threads") return issueCost();
    if (state.cost === "review") return reviewCost();
    if (state.cost !== "reader") return releaseRisk();
    intro(
      "Sensitivity analysis",
      "When can a record pay for itself?",
      "Estimate how much an organization could afford to spend on a handoff, using the two archive conditions in the controlled study. These are hypothetical resource weights. No dollar saving or loss rate was observed.",
    );
    into(
      "costModel",
      `<div class="kitchen"><div>
       <label class="dial">Jobs with two lost approvals <output id="prop"></output>
        <input id="fraction" type="range" min="0" max="100" value="${state.fraction}" step="1">
        <small>Use 0% when every decision remains searchable.</small></label>
       <label class="dial">Cost of unresolved work <output id="price"></output>
        <input id="loss" type="range" min="0" max="200000" step="5000" value="${state.loss}">
        <small>In fresh input token equivalents per incomplete job. Clarification requests can be appropriate.</small></label>
       <label class="dial">Token weights
        <select id="scenario">${join(Object.keys(prices), (k) => opt(k, prices[k], state.scenario))}</select>
       </label>
    </div><div><span class="eyebrow">Reader margin per later job</span><div id="budget" aria-live="polite"></div></div></div>`,
    );
    into(
      "detail",
      `<div class="head"><h2>What contributes to the margin?</h2></div><div id="costs"></div>
       <p class="caption">The calculation subtracts the extra weighted reader tokens from the value of extra complete jobs. The slider mixes 128 full-archive pairs with 64 partial-archive pairs. Each complete job needs all six decisions correct, the exact output shape, and no input mutation. These examples say nothing about how often the two conditions occur in real work.</p>
       <p class="caption">A positive margin must still cover authoring, maintenance, retrieval, access controls and service overhead. The costs shown exclude those upstream expenses. The paper reports uncertainty separately for each cohort.</p>`,
    );
    function recalc() {
      const q = +el("fraction").value / 100,
        loss = +el("loss").value,
        rates = weights[el("scenario").value];
      state.fraction = +el("fraction").value;
      state.loss = loss;
      state.scenario = el("scenario").value;
      remember("reader-cost", state.fraction, state.loss, state.scenario);
      el("prop").value = Math.round(100 * q) + "%";
      el("price").value = fixed(loss);
      const value = (key, fn) => mean(db.native[key].pairs.map(fn));
      const mix = (fn) => value("A1", fn) * (1 - q) + value("A2", fn) * q;
      const avg = (k) => Array.from({ length: 4 }, (_, i) => mix((p) => p[k].tokens[i]));
      const raw = avg("base"),
        mem = avg("test");
      const weight = (v) => v.reduce((s, x, i) => s + x * rates[i], 0);
      const x = weight(raw),
        y = weight(mem),
        unit = mix((p) => p.test.solved - p.base.solved);
      const extra = loss * unit,
        net = x - y + extra;
      into(
        "budget",
        `<div class="amount ${tone(net)}">${net >= 0.5 ? "+" : ""}${fixed(net)}</div><span>fresh input equivalents per exposure</span>
         <div class="bars"><b>Archive</b><i class="shade" style="width:${(100 * x) / Math.max(x, y)}%"></i><span>${fixed(x)}</span>
         <b>Current</b><i style="width:${(100 * y) / Math.max(x, y)}%"></i><span>${fixed(y)}</span></div>
         <p class="explain">Current records change complete jobs by <b>${pp(unit)} points</b>. At the chosen loss, that adds ${fixed(extra)} equivalents to the reader cost difference of ${fixed(x - y)}.</p>`,
      );
      into(
        "costs",
        `<div class="tablewrap"><table><thead><tr><th>Average per reader</th><th>Archive</th><th>Current</th><th>Weight</th><th>Margin contribution</th></tr></thead><tbody>${join(["Fresh input", "Cache read", "Cache write", "Output"], (k, i) => `<tr><td>${k}</td><td>${fixed(raw[i])}</td><td>${fixed(mem[i])}</td><td>${rates[i]}×</td><td>${fixed((raw[i] - mem[i]) * rates[i])}</td></tr>`)}
        <tr><td>Unresolved jobs</td><td>${pct(1 - mix((p) => p.base.solved))}</td><td>${pct(1 - mix((p) => p.test.solved))}</td><td>${fixed(loss)}</td><td>${fixed(extra)}</td></tr>
        </tbody></table></div>`,
      );
    }
    ["loss", "fraction", "scenario"].forEach((id) => (el(id).oninput = recalc));
    recalc();
  }
  /*NOMINATIONS*/
  /*CALENDAR*/
  /*CITATIONS*/
  /*AUTHORS*/
  /*REVIEWS*/
  /*REPORTS*/
  /*EFFECTS*/
  /*OVERVIEW*/
  function render() {
    document
      .querySelectorAll("nav button")
      .forEach((b) => b.setAttribute("aria-current", String(state.view === b.dataset.view)));
    ({ guide, native, writing: handoffPage, public: publicPage, cost: costPage, calendar: historyPage, effects: effectPage })[state.view]();
  }
  if (db.preview) document.querySelector(".sign span+span").textContent = "Layout test · simulated";
  const [section, panel, test, id] = location.hash.slice(1).split("/");
  if (section === "estimates") {
    state.view = "effects";
    if (Object.hasOwn(effectFilters, panel)) state.endpoint = panel;
    if (["joint","individual"].includes(test)) state.family = test;
    if (/^\d+$/.test(id) && Number(id) >= 1 && Number(id) <= 30) state.margin = +id;
  } else if (
    section === "repairs" &&
    Object.hasOwn(db.public, panel) &&
    Object.hasOwn(db.public[panel].stats, test)
  ) {
    state.view = "public";
    state.field = panel;
    state.comparison = test;
    state.id = id;
  } else if (section === "decision" && db.ratify.jobs.some((r) => r.id === panel)) {
    state.view = "writing";
    state.handoff = "status";
    state.vcase = panel;
    state.reader = ["qwen", "opus"].includes(test) ? test : "qwen";
    state.truth = id === "delayed" ? id : "resolved";
    const choice = location.hash.split("/")[4];
    state.rating = ["00", "11", "10", "01"].includes(choice) ? choice : "all";
  } else if (section === "dates" && db.dates.jobs.some((r)=>r.id===panel)) {
    state.view = "writing";
    state.handoff = "dates";
    state.dateCase = panel;
    if (Object.hasOwn(contrastsByDate,test)) state.timeline = test;
    if (Object.hasOwn(db.dates.panels,id)) state.order = id;
    state.subset = location.hash.split("/")[4] || "all";
  } else if (section === "receipts" && db.displays.jobs.some(j=>j.id===panel)) {
    state.view="writing";
    state.handoff="receipts";
    state.receiptId=panel;
    if(Object.hasOwn(receiptTests,test)) state.receiptTest=test;
    if(Object.hasOwn(orderNames,id)) state.receiptOrder=id;
    state.receiptSubset=location.hash.split("/")[4]||"all";
  } else if (section==="queue" && db.advisor?.prices) {
    state.view="writing";
    state.handoff="queue";
    if(Object.hasOwn(queuePlan,panel)) state.queueTest=panel;
    if(Object.hasOwn(queueTimes,test)||(test==="equal"&&panel==="learning")) state.queueWorld=test;
    const scope=location.hash.split("/")[4];
    if(Object.hasOwn(queueFilters,scope)) state.queueFilter=scope;
    if(Object.hasOwn(db.advisor.jobs,id)) state.queueId=id;
  } else if (section === "units" && db.acceptance.jobs.some(j=>j.id===panel)) {
    state.view="writing";
    state.handoff="units";
    state.unitId=panel;
    if(Object.hasOwn(unitTests,test)) state.unitTest=test;
    if(Object.hasOwn(unitModes,id)) state.unitMode=id;
    const extra=location.hash.split("/");
    if(Object.hasOwn(orderNames,extra[4])) state.unitOrder=extra[4];
    state.unitFilter=extra[5]||"all";
  } else if (section === "handoffs" && Object.hasOwn(work, panel)) {
    state.view = "writing";
    state.writer = panel;
    state.history = test;
  } else if (section === "releases" && Object.hasOwn(samples, panel)) {
    state.view = "native";
    state.q = panel;
    state.key = test;
  } else if (section === "author" && db.authors.cases[Number(panel)] && /^\d+$/.test(panel)) {
    state.view="calendar";
    state.cited="authors";
    state.authorIx=Number(panel);
    state.writeTask=db.authors.cases[Number(panel)].task;
    if (["issue","edit"].includes(test)) state.probeMethod=test;
    if (["read","lookup","full"].includes(id)) state.probeChannel=id;
    if (location.hash.split("/")[4]==="first") state.probeLocation="first";
  } else if (section === "outside" && db.reports.jobs.some(r=>r.id===panel)) {
    state.view="calendar";
    state.cited="reports";
    state.reportID=panel;
    state.reportMode=test==="warnings"?"warnings":"trace";
    if (Object.hasOwn(reportGroups,id)) state.decisionSubset=id;
    const policy=location.hash.split("/")[4];
    if (Object.hasOwn(watchNames,policy)) state.watchPolicy=policy;
  } else if (section === "patch" && db.reviews.jobs.some((r)=>r.id===panel)) {
    state.view = "calendar";
    state.cited = "reviews";
    state.patchID = panel;
    state.population = Object.hasOwn(reviewYears, test) ? test : "past";
    state.relation = Object.hasOwn(reviewGroups, id) ? id : "every";
    const [, , , , rank, which] = location.hash.slice(1).split("/");
    if (Object.hasOwn(reviewTests,rank)) state.rankPair=rank;
    state.rankSubset = ["all","gain","loss","same"].includes(which) ? which : "all";
  } else if (section === "citations" && db.cited.some((r) => r.id === panel)) {
    state.view = "calendar";
    state.cited = true;
    state.reference = panel;
    state.audience = Object.hasOwn(citedGroups, test) ? test : "all";
    state.method = Object.hasOwn(citedRanks, id) ? id : "four";
    const count = location.hash.split("/")[4];
    if (["1", "5", "20"].includes(count)) state.cap = count;
  } else if (section === "history" && db.calendar.some((e) => e.id === panel)) {
    state.view = "calendar";
    state.task = panel;
    state.kind = db.calendar.find((e) => e.id === panel).assessment;
    if (test === "expanded") state.admission = test;
    if (["read", "lookup", "file"].includes(id)) state.delivery = id;
  } else if (section === "reader-cost") {
    state.view = "cost";
    if (/^[0-9]+$/.test(panel) && +panel <= 100) state.fraction = +panel;
    if (/^[0-9]+$/.test(test) && +test <= 200000 && +test % 5000 === 0) state.loss = +test;
    if (Object.hasOwn(prices, id)) state.scenario = id;
  }
  else if (section==="costs" && panel==="review" && db.advisor?.prices) {
    state.view="cost";
    state.cost="review";
    if(Object.hasOwn(reviewStarts,test)) state.reviewStart=test;
    if(Object.hasOwn(reviewMenu(state.reviewStart),id)) state.reviewChoice=id;
    const [,,,,q,v,e]=location.hash.slice(1).split("/");
    if(Object.hasOwn(expiryRates,q)) state.reviewExpiry=+q;
    if(Object.hasOwn(setValues,v)) state.reviewValue=+v;
    if(Object.hasOwn(errorCharges,e)) state.reviewPenalty=+e;
  }
  else if (section === "costs" && panel === "threads") {
    state.view = "cost";
    state.cost = panel;
  } else if (section === "costs" && ["revision", "joint"].includes(panel)) {
    state.view = "cost";
    state.cost = panel;
    const groups = panel === "joint" ? ["all", "capture", "upkeep"] : ["stale", "refresh", "fresh"];
    state.cohort = groups.includes(test) ? test : groups[0];
    if (["none", "Q", "QW"].includes(id)) state.caution = id === "none" ? "" : id;
    const [, , , , delay, error] = location.hash.slice(1).split("/");
    const price = (v, fallback) => (/^\d+$/.test(v) && +v <= 200000 && +v % 5000 === 0 ? +v : fallback);
    state.delay = price(delay, state.delay);
    state.error = price(error, state.error);
  }
  click("[data-view]", (b) => {
    if (b.dataset.view === "calendar" && state.view !== "calendar") state.cited = false;
    if (b.dataset.view === "writing" && state.view !== "writing") state.handoff = "writer";
    state.view = b.dataset.view;
    render();
  });
  render();
})();
