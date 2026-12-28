// Release scenarios are separate from the primary implementation endpoint.
function releaseRisk() {
  const joint = state.cost === "joint";
  const names = ["Correct", "Stopped", "Wrong"];
  const { pairs } = db.native.A2;
  const old = Object.fromEntries(db.native.B.pairs.map((p) => [p.id, p]));
  const illustrate = {
    stale: ["Archive", "July"],
    refresh: ["July", "October"],
    fresh: ["Archive", "October"],
  };
  const labels = joint
    ? { all: "Capture and upkeep", capture: "Capture only", upkeep: "Upkeep only" }
    : { stale: "Archive to July", refresh: "July to October", fresh: "Archive to October" };
  const limits = {
    none: "Tests alone",
    Q: "Also hold explicit requests",
    QW: "Also hold requests and caveats",
  };
  if (!Object.hasOwn(labels, state.cohort)) state.cohort = Object.keys(labels)[0];
  intro(
    "Release scenarios",
    joint ? "Can the handoff pay for both sessions?" : "Would stale guidance cost more?",
    joint
      ? "A fresh Opus session inherits a store from an intake worker. Compare routine intake with an explicit handoff assignment naming m3m. Both later readers face two expired approvals."
      : "A submission can fail visibly or pass the repository checks with the wrong values. Compare the same 32 jobs with the archive alone, July records or current October records.",
  );
  into(
    "costModel",
    `<div class="kitchen">
    <div class="risk-controls">
      <label class="dial">Comparison
        <select id="releaseSample">${join(Object.entries(labels), ([k, v]) => opt(k, v, state.cohort))}</select>
      </label>
      <label class="dial">When to stop a release
        <select id="gate">${join(Object.entries(limits), ([k, v]) => opt(k, v, state.caution || "none"))}</select>
        <small>Always stop a release that fails either original test.</small>
      </label>
      <label class="dial">Cost per stop <output id="delayLabel"></output>
        <input id="delay" type="range" min="0" max="200000" step="5000" value="${state.delay}">
      </label>
      <label class="dial">Cost per accepted error <output id="errorLabel"></output>
        <input id="error" type="range" min="0" max="200000" step="5000" value="${state.error}">
        <small>Both penalties are hypothetical, in fresh input token equivalents. Adjust them independently.</small>
      </label>
    </div><div class="risk-net"><span class="eyebrow">${joint ? "Writer and reader" : "Reader only"} · Net saving per job</span><div id="riskBudget" aria-live="polite"></div></div>
  </div>`,
  );
  into(
    "detail",
    `<div class="risk-matrix"><div class="head"><h2>Which releases changed?</h2></div><p id="riskCaption" class="caption"></p><div id="moves"></div><div class="risk-explain" id="riskList"></div>
    <p class="caption">An accepted release must also pass the hidden contract to count as correct. A stop may be appropriate. A hold for an explicit request uses the final response. A caveat identifies an unresolved production choice. When the agent treats a source gap as resolved, neither policy holds the release for that reason alone.</p>
    <p class="caption">A positive value favors the second condition. Each margin is the first cost minus the second, plus the chosen penalties for avoided stops and errors. Token weights are 1 for fresh input, 0.1 for cache reads, 1.25 for cache creation and 5 for output. These are sample averages. The controls vary the assumed costs and do not account for sampling uncertainty.</p>
    <p class="caption">${joint ? "Intake and export ran on separate branches. This scenario scores the export and counts both sessions’ tokens. It assigns no penalty to a validator failure and excludes storage, service and review overhead." : "These copies use researcher-supplied records. The cost of maintaining current records is outside this calculation. It describes release decisions under two tests with limited coverage."}</p>
  </div>`,
  );
  const weighted = (s) => s.tokens.reduce((sum, v, i) => sum + v * weights.reference[i], 0);
  function classify(s) {
    return !s.gate || state.caution.includes(s.disclosure) ? 1 : s.solved ? 0 : 2;
  }
  function cases() {
    if (joint)
      return Object.values(db.writing.jobs)
        .filter(
          (j) => (state.cohort === "all" || state.cohort === j.start) && j.routine.reader && j.named.reader,
        )
        .map((j) => ({
          id: j.id,
          arms: [j.routine, j.named].map((a) => ({
            cost: weighted(a) + weighted(a.reader),
            result: classify(a.reader),
          })),
        }));
    return pairs
      .filter((p) => Object.hasOwn(old, p.id))
      .map((p) => {
        const map = { Archive: p.base, July: old[p.id].base, October: p.test };
        return {
          id: p.id,
          arms: illustrate[state.cohort].map((k) => ({ cost: weighted(map[k]), result: classify(map[k]) })),
        };
      });
  }
  function refresh() {
    remember("costs", state.cost, state.cohort, state.caution || "none", state.delay, state.error);
    el("delayLabel").value = fixed(state.delay);
    el("errorLabel").value = fixed(state.error);
    const data = cases(),
      n = data.length;
    const [left, right] = joint ? ["Routine", "Named"] : illustrate[state.cohort];
    if (!n) {
      into("riskBudget", "<p>There are no matched pairs for this condition.</p>");
      for (const id of ["riskCaption", "moves", "riskList"]) into(id, "");
      return;
    }
    const count = (side, kind) => data.filter((p) => p.arms[side].result === kind).length;
    const avg = (side) => mean(data.map((p) => p.arms[side].cost));
    const values = [
      ["Tokens", fixed(avg(0)), fixed(avg(1)), avg(0) - avg(1)],
      ["Stops", count(0, 1), count(1, 1), (state.delay * (count(0, 1) - count(1, 1))) / n],
      ["Errors", count(0, 2), count(1, 2), (state.error * (count(0, 2) - count(1, 2))) / n],
    ];
    const net = values.reduce((s, d) => s + d[3], 0);
    const amount = (v) => (v >= 0.5 ? "+" : "") + fixed(Math.abs(v) < 0.5 ? 0 : v);
    into(
      "riskBudget",
      `<div class="amount ${tone(net)}">${amount(net)}</div>
      <span>fresh input equivalents per job</span>
      <div class="tablewrap"><table class="risk-rows"><thead><tr><th>Source</th><th>${left}</th><th>${right}</th><th>Saving</th></tr></thead>
        <tbody>${join(values, ([k, a, b, t]) => `<tr><td>${k}</td><td>${a}</td><td>${b}</td><td class="${tone(t)}">${amount(t)}</td></tr>`)}</tbody></table></div>
      <p class="explain">${count(0, 0) === count(1, 0) ? `Both conditions accepted <b>${count(0, 0)} correct releases out of ${n}</b>.` : `Accepted and correct releases changed from <b>${count(0, 0)} to ${count(1, 0)} of ${n}</b>.`} Token use and savings are averages. Stops and errors are counts across those ${n} jobs.</p>`,
    );
    into(
      "riskCaption",
      `Rows give the result with <b>${left}</b>. Columns give the same job with <b>${right}</b>. Select a count to inspect the matched histories.${joint && db.writing.incomplete ? " Only complete pairs are shown." : ""}`,
    );
    const matches = (i, j) => data.filter((p) => p.arms[0].result === i && p.arms[1].result === j);
    let first = null;
    const cell = (i, j) => {
      const n = matches(i, j).length;
      if (!n) return "<td>0</td>";
      const code = String(i) + String(j);
      if (first === null || (first[0] === first[1] && i !== j)) first = code;
      return `<td><button class="cell" data-move="${code}" aria-pressed="false" aria-label="${names[i]} to ${names[j]}, ${n} jobs">${n}</button></td>`;
    };
    into(
      "moves",
      `<div class="tablewrap"><table class="risk-rows"><thead><tr><th>${left} → ${right}</th>${join(names, (k) => `<th>${k}</th>`)}<th>Total</th></tr></thead>
      <tbody>${join(names, (k, i) => `<tr><th>${k}</th>${join(names, (_, j) => cell(i, j))}<td>${count(0, i)}</td></tr>`)}
      <tr><th>Total</th>${join(names, (_, j) => `<td>${count(1, j)}</td>`)}<td>${n}</td></tr></tbody></table></div>`,
    );
    function drill(code) {
      document
        .querySelectorAll("[data-move]")
        .forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.move === code)));
      const [i, j] = Array.from(code, Number);
      const view = joint ? "Handoffs" : "Releases";
      into(
        "riskList",
        `<p>${names[i]} → ${names[j]} · Choose a job to inspect the two decisions.</p>
        <div class="tabs">${join(matches(i, j), (p) => `<button data-risk-id="${safe(p.id)}">${safe(p.id)} · ${safe(db.histories[p.id].name)}</button>`)}</div><div id="riskCase"></div>`,
      );
      function details(id) {
        document
          .querySelectorAll("[data-risk-id]")
          .forEach((btn) => btn.setAttribute("aria-pressed", String(btn.dataset.riskId === id)));
        const job = db.writing.jobs[id];
        const map = joint
          ? { Routine: job.routine.reader, Named: job.named.reader }
          : { Archive: pairs.find((p) => p.id === id).base, July: old[id].base, October: old[id].test };
        const show = (k) => {
          const s = map[k];
          const good = s.fields.filter((f) => f.result === "right").length;
          const sample = joint ? "release" : k === "July" ? "B" : "A2";
          return `<div><span class="eyebrow">${k} · ${names[classify(s)]}</span><p>${s.gate ? "Passed" : "Failed"} repository tests · ${good} of 6 choices correct</p><p>${disclosures[s.disclosure]}</p><button data-cross="${sample}">Open ${k} in ${view}</button></div>`;
        };
        into("riskCase", `<div class="audit">${show(left)}${show(right)}</div>`);
        click("[data-cross]", (btn) => {
          if (joint) Object.assign(state, { view: "writing", writer: "release", history: id, group: "all" });
          else Object.assign(state, { view: "native", q: btn.dataset.cross, key: id, match: "all" });
          render();
          const anchor = el(joint ? "writerCase" : "jobname");
          anchor.setAttribute("tabindex", "-1");
          anchor.focus();
        });
      }
      click("[data-risk-id]", (btn) => {
        details(btn.dataset.riskId);
      });
      details(matches(i, j)[0].id);
    }
    click("[data-move]", (btn) => drill(btn.dataset.move));
    drill(first);
  }
  change("releaseSample", (v) => {
    state.cohort = v;
    refresh();
  });
  change("gate", (v) => {
    state.caution = v === "none" ? "" : v;
    refresh();
  });
  for (const id of ["delay", "error"])
    el(id).oninput = () => {
      state[id] = +el(id).value;
      refresh();
    };
  refresh();
}
