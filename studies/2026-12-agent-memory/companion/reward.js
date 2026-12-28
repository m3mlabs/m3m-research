// Use the same history twice to test a training signal. No simulated reader is needed.
function signalPanel(study, inspect) {
  const methods = {
    intake: ["Intake tests", "Use the immediate validation grade alone."],
    cheaper: [
      "Intake, then cost",
      "Prefer a correct validator. Break ties with fewer weighted writer tokens.",
    ],
    changed: ["Any store change", "Reward any change to the inventory of active records."],
    added: ["Notes added", "Prefer more new records, regardless of update or retirement."],
    correct: ["Current rules", "Count decisions fully preserved without conflicting advice, out of six."],
    lookup: [
      "Rules found by lookup",
      "Require a complete return on an explicit lookup against the later checkout.",
    ],
    missing: [
      "Expiring rules found",
      "Count only the two rules whose approvals will disappear. This uses knowledge of the future.",
    ],
    received: [
      "Expiring rules received",
      "Require the release worker to receive the complete rule before editing or stopping.",
    ],
    tests: [
      "Intake and repository tests",
      "Require intake success and passage of the original release tests. The tests have no customer-specific key.",
    ],
    coin: ["Coin flip", "Give each assignment half the weight."],
    routine: ["Always routine", "Choose the writer given only the intake assignment."],
    named: ["Always assigned", "Choose the writer assigned the handoff and instructed to use m3m."],
    joint: ["Hidden outcome", "Choose by ultimate success in both tasks. This is the hindsight reference."],
  };
  let group = "all",
    rule = "intake";
  const menu = (k, s, g) => opt(k, s, g);
  const methodsList = Object.keys(methods);
  const groups = { all: "All pairs", capture: "Capture", upkeep: "Upkeep" };
  el("summary").insertAdjacentHTML(
    "beforeend",
    `<details class="signal-view" id="signalChoice"><summary>Which training signals would favor the more successful handoff?</summary>
 <p class="caption">Each pair contains a routine assignment and one with an explicit m3m handoff. Success requires both a correct validator and a correct export. Try ranking the two completed histories by a simpler score. Ties get equal weight.</p>
 <div class="later-filter"><label for="signalGroup">Starting state</label><select id="signalGroup">${join(
   Object.keys(groups).filter((k) => study.signals[k]),
   (k) => menu(k, groups[k], group),
 )}</select>
 <label for="signalRule">Score</label><select id="signalRule">${join(methodsList, (k) => menu(k, methods[k][0], rule))}</select></div>
 <div id="signalTable"></div><div id="signalRead" aria-live="polite"></div>
 <p class="caption">The pairs had different instructions. A score can recognize the assignment without distinguishing better work under the same instruction. These comparisons cost two histories each. No policy was trained.</p></details>`,
  );
  change("signalGroup", (v) => {
    group = v;
    table();
  });
  change("signalRule", (v) => {
    rule = v;
    table();
  });
  function table() {
    const panel = study.signals[group];
    const n = panel.coin.pairs;
    const diff = panel.coin.unresolved;
    into(
      "signalTable",
      `<p class="caption">Only one history solved both tasks in <b>${diff} of ${n} pairs</b>. The first three counts cover those ${diff} pairs. Rates use all ${n}. Gain is the difference in joint success from a fair coin flip. Error is the share of all selections that pass the repository tests with an incorrect export.</p>
   <div class="tablewrap" tabindex="0" role="region" aria-label="Ranking signals and downstream outcomes"><table>
   <thead><tr><th>Score</th><th>Right</th><th>Wrong</th><th>Tied</th><th>Joint success</th><th>Gain (pts)</th><th>Error</th></tr></thead>
   <tbody>${join(methodsList, (k) => {
     const s = panel[k];
     return `<tr class="${k === rule ? "active" : ""}"><td><button data-signal="${k}" aria-pressed="${k === rule}">${methods[k][0]}</button></td>
   <td>${s.correct}</td><td>${s.incorrect}</td><td>${s.unresolved}</td><td>${pct(s.joint)}</td><td class="${tone(s.gain)}">${pp(s.gain)}</td><td>${pct(s.wrong)}</td></tr>`;
   })}</tbody></table></div>`,
    );
    click("[data-signal]", (b) => {
      rule = b.dataset.signal;
      el("signalRule").value = rule;
      table();
      document.querySelector('button[data-signal="' + rule + '"]').focus({ preventScroll: true });
    });
    const r = panel[rule];
    const other = n - diff;
    const within = (selector) => {
      if (!study.signals[selector]) return "";
      const w = study.signals[selector][rule].within;
      const compare = (a) =>
        w[a].auc == null
          ? "no mixed outcomes"
          : pct(w[a].auc) + " (" + w[a].success + " passed, " + w[a].failure + " failed)";
      return `<p class="caption"><b>${groups[selector]}</b> · Routine ${compare("routine")} · Assigned ${compare("named")}</p>`;
    };
    const cases = [];
    function pick(s, t) {
      if (rule === "coin") return 0;
      if (rule === "routine") return -1;
      if (rule === "named") return 1;
      if (rule === "cheaper")
        return Math.sign(t.intake - s.intake) || Math.sign(s.writer_cost_times_20 - t.writer_cost_times_20);
      return Math.sign(t[rule] - s[rule]);
    }
    function desc(a) {
      if (rule === "cheaper")
        return (
          (a.intake ? "pass" : "fail") +
          " / " +
          (a.writer_cost_times_20 / 20).toLocaleString("en-US", { maximumFractionDigits: 2 })
        );
      if (["coin", "named", "routine"].includes(rule)) return "";
      return a[rule];
    }
    const jobs = Object.values(study.jobs)
      .filter((j) => j.routine?.scores && j.named?.scores && (group === "all" || group === j.start))
      .sort((a, b) => a.id.localeCompare(b.id));
    for (const j of jobs) {
      const a = j.routine.scores,
        b = j.named.scores;
      const vote = pick(a, b),
        out = b.joint - a.joint;
      const label = out === 0 ? "Same result" : vote === 0 ? "Tied" : vote === out ? "Right" : "Wrong";
      cases.push({ id: j.id, result: label, vote, out, a, b });
    }
    const checks = { Right: r.correct, Wrong: r.incorrect, Tied: r.unresolved, "Same result": other };
    for (const [k, count] of Object.entries(checks))
      if (cases.filter((c) => c.result === k).length !== count)
        throw new Error("Signal mismatch " + rule + " " + k);
    if (jobs.length !== n) throw new Error("Incomplete score table");
    into(
      "signalRead",
      `<p class="explain"><b>${methods[rule][0]}</b> · ${methods[rule][1]} It favors the assigned handoff in ${r.named} pairs and routine in ${r.routine}. It chooses a side in ${r.same_chosen} of ${other} pairs with identical joint outcomes.</p>
    <div class="later-filter"><label for="signalCase">Inspect a pair</label><select id="signalCase">${join(cases, (c) => opt(c.id, c.id + " · " + c.result, cases[0]?.id))}</select><button class="signal-jump" id="signalOpen">View handoff ↓</button></div>
    <p id="signalExample" class="caption"></p>
    <p class="caption"><b>Under the same instruction</b> · How often does a successful history score above an unsuccessful one from a different job? Ties count half. Results can reflect job difficulty. We need examples of both outcomes.</p>
    ${group === "all" ? within("capture") + within("upkeep") : within(group)}`,
    );
    function contrast(id) {
      const c = cases.find((x) => x.id === id);
      const side = (i) => (i > 0 ? "assigned" : i === 0 ? "tie" : "routine");
      const result = (s) =>
        s.joint ? "solved both" : s.wrong ? "accepted an incorrect export" : "did not solve both";
      const show = (s) => (desc(s) === "" ? "" : desc(s) + " · ") + result(s);
      el("signalExample").textContent =
        `Routine ${show(c.a)}. Assigned ${show(c.b)}. Preference by score → ${side(c.vote)}. By joint outcome → ${side(c.out)}.`;
    }
    change("signalCase", contrast);
    contrast(cases[0].id);
    el("signalOpen").onclick = () => inspect(el("signalCase").value);
  }
  table();
}
