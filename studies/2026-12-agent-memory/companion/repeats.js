// Show a selected pattern on the original draw and on three fresh draws separately.
function repeatPanel() {
  const s = db.recurring;
  if (!s) return;
  const all = Object.entries(db.public.strong.jobs)
    .filter(([k]) => db.sources[k].again)
    .map(([id, j]) => {
      const info = db.sources[id];
      const pair = (r) => [Number(r.archive), Number(r.summary)];
      const initial = [j.archive[0].ok, j.summary[0].ok],
        fresh = info.again.map(pair);
      return {
        id,
        initial,
        fresh,
        group: info.transfer,
        visible: info.opportunity.point === "visible" && info.opportunity.conveys === "yes",
      };
    });
  if (all.length !== 107 || all.some((j) => j.fresh.length !== 3))
    throw new Error("Reminder panel does not match the allocation");
  const gain = ([a, b]) => b - a;
  const titles = {
    restates: "Restates a rule",
    adjacent: "Related concept",
    visible: "Visible and conveyed",
    remainder: "Other in sample",
  };
  el("summary").insertAdjacentHTML(
    "beforeend",
    `<details class="signal-view" id="repeatPanel">
    <summary>Does the same note help again?</summary>
    <p class="caption">Three more paired readings of 107 issues. Each job has the same localized source, base and note as before. We chose the two groups after seeing their original scores. The assignment and note stay fixed across samples.</p>
    <div class="later-filter"><label for="repeatGroup">Group by</label><select id="repeatGroup">
      <option value="transfer">What the note restated</option><option value="visible">Evidence already visible</option>
    </select><label for="repeatSample">Show</label><select id="repeatSample">
      <option value="all">All three new rounds</option><option value="0">Round 1</option><option value="1">Round 2</option><option value="2">Round 3</option></select></div>
    <div id="repeatBody" aria-live="polite"></div>
    <p class="caption">The original gaps motivated both splits. The experiment estimates how the scores vary across draws on the same jobs. It cannot tell us the effect of changing a note’s wording.</p>
  </details>`,
  );
  function table() {
    const type = el("repeatGroup").value,
      sample = el("repeatSample").value;
    const by = type === "visible" ? ["visible", "remainder"] : ["restates", "adjacent"];
    const values = all.map((x) => ({
      ...x,
      k: type === "visible" ? (x.visible ? "visible" : "remainder") : x.group,
    }));
    const stats = (pairs) => {
      const ds = pairs.map(gain);
      return {
        n: pairs.length,
        a: mean(pairs.map((x) => x[0])),
        b: mean(pairs.map((x) => x[1])),
        up: ds.filter((x) => x > 0).length,
        down: ds.filter((x) => x < 0).length,
        delta: mean(ds),
      };
    };
    const scores = by.map((k) => {
      const subset = values.filter((x) => x.k === k);
      const observed = stats(subset.map((x) => x.initial));
      const again = stats(subset.flatMap((x) => (sample === "all" ? x.fresh : [x.fresh[Number(sample)]])));
      return { k, observed, again };
    });
    const gap = (k) => scores[0][k].delta - scores[1][k].delta;
    const shift = gap("again");
    if (sample === "all" && type === "transfer" && Math.abs(shift - s.estimate) > 1e-7)
      throw new Error("Reminder gap");
    const label = sample === "all" ? "All new" : "Round " + (1 + Number(sample));
    const intervals =
      sample === "all" && type === "transfer"
        ? ` The 95% Welch interval across jobs is ${pp(s.welch[0])} to ${pp(s.welch[1])} points.`
        : "";
    const row = (
      k,
      v,
      initial,
    ) => `<tr class="${initial ? "" : "active"}"><td>${titles[k]}</td><td>${initial ? "Original" : label}</td><td>${v.n}</td>
      <td>${pct(v.a)}</td><td>${pct(v.b)}</td><td>${v.up}</td><td>${v.down}</td><td>${pp(v.delta)}</td></tr>`;
    const changed = values.filter((x) => gain(x.initial));
    const recur = changed.filter((x) => x.fresh.some((d) => gain(d) === gain(x.initial)));
    const check = changed.concat(values.filter((x) => !gain(x.initial)));
    into(
      "repeatBody",
      `<p class="explain">${type === "transfer" ? "Did the note repeat a rule that would help choose a fix, or just mention a related mechanism?" : "Did the note clearly convey a point already present in the base packet? This alternative split covers the same 107 jobs."}</p>
      <div class="tablewrap" role="region" aria-label="Repeating a handoff comparison" tabindex="0"><table>
      <thead><tr><th>Classification</th><th>Draw</th><th>Pairs</th><th>Base</th><th>Note</th><th>Up</th><th>Down</th><th>Net, pts</th></tr></thead>
      <tbody>${join(scores, (x) => row(x.k, x.observed, true) + row(x.k, x.again, false))}</tbody></table></div>
      <p class="caption">The first group’s gain minus the second’s moved from <b>${pp(gap("observed"))}</b> to <b>${pp(shift)} points</b>.${intervals} In “All new” every job contributes three pairs.</p>
      <p class="explain">Across all three rounds, ${recur.length} of the ${changed.length} original differences recurred at least once in the original direction.</p>
      <div class="later-filter"><label for="repeatExample">Inspect</label><select id="repeatExample">
        ${join(check, (x) => opt(x.id, heading(db.sources[x.id], x.id) + " · " + titles[x.k], check[0].id))}</select>
       <button class="signal-jump" id="repeatOpen">View case ↓</button></div>
      <p class="caption" id="repeatScores"></p>`,
    );
    function track() {
      const q = check.find((x) => x.id === el("repeatExample").value);
      const fate = (d) =>
        gain(d) > 0 ? "Note only" : gain(d) < 0 ? "Base only" : d[0] ? "Both passed" : "Neither passed";
      el("repeatScores").textContent =
        "Original · " + fate(q.initial) + ". Three new rounds · " + q.fresh.map(fate).join(", ") + ".";
    }
    change("repeatExample", track);
    track();
    el("repeatOpen").onclick = () => inspectRepeat(el("repeatExample").value);
  }
  change("repeatGroup", table);
  change("repeatSample", table);
  table();
  variationPanel();
}

function inspectRepeat(id) {
  state.id = id;
  state.search = "";
  state.category = "all";
  el("forest").querySelector('[data-plot="summary_vs_archive"]').click();
  const detail = el("publicJob").querySelector(".repeat-details");
  detail.open = true;
  detail.scrollIntoView({ block: "center" });
  detail.querySelector("summary").focus({ preventScroll: true });
}

function variationPanel() {
  if (!db.variation) return;
  el("summary").insertAdjacentHTML("beforeend", `<details id="draws" class="signal-view">
    <summary>Would the verdict change on another draw?</summary>
    <p class="explain">We compared fresh answers from different rounds on the same 107 jobs. First we held the input fixed, then switched between the base and the note. Each job supplies six comparisons in each column.</p>
    <div class="later-filter">
      <label for="drawMetric">Compare</label>
      <select id="drawMetric"><option value="resolved">Pass or fail</option>
         <option value="double">Pass both test runs</option><option value="patch">Exact edit</option></select>
    </div>
    <div id="drawReport" aria-live="polite"></div>
    <div class="later-filter"><label for="drawJob">Inspect</label><select id="drawJob"></select>
      <button class="signal-jump" id="drawOpen">View case ↓</button></div>
    <div id="drawExample" aria-live="polite"></div>
    <p class="caption">For rounds 1 and 2, compare Base 1 to Base 2 and Note 1 to Note 2. Then compare Base 1 to Note 2 and Note 1 to Base 2. Repeat with the other two pairs of rounds. Consistent wins and consistent losses both contribute to a positive difference. A fresh draw counts even if it reproduced an earlier answer.</p>
  </details>`);
  const survey = ([[a,b],[c,d],[e,f]]) => {
    const change = (x,y) => Number(x !== y);
    const base = change(a,c) + change(c,e) + change(a,e);
    const note = change(b,d) + change(d,f) + change(b,f);
    const across = change(a,d) + change(b,c) + change(c,f) + change(d,e) +
      change(a,f) + change(b,e);
    return { within: base+note, across, diff: across-base-note };
  };
  function refresh(){
    const v = el("drawMetric").value, current=db.variation[v];
    const scores = Object.entries(current.values).map(([id,block]) =>
      ({id, ...survey(block),block})).sort((a,b) => b.diff-a.diff || a.id.localeCompare(b.id));
    const sum = (field) => scores.reduce((n,d) => n+d[field],0);
    if (sum("within")!==current.within || sum("across")!==current.across)
      throw new Error("Comparison count changed");
    const m = scores.length * 6;
    into("drawReport", `<div class="tablewrap"><table><thead><tr><th>Differences</th>
       <th>Same input</th><th>Switch input</th><th>Change, pts</th></tr></thead><tbody>
       <tr><td>Out of ${m} each</td><td>${sum("within")} · ${pct(sum("within")/m)}</td>
       <td>${sum("across")} · ${pct(sum("across")/m)}</td><td>${pp(sum("diff")/m)}</td></tr>
       </tbody></table></div>
       <p class="caption">Descriptive 95% interval across jobs, ${pp(current.interval[0])} to ${pp(current.interval[1])} percentage points. The original responses that motivated this comparison were excluded.</p>`);
    const previous = el("drawJob").value || scores[0].id;
    into("drawJob", join(scores, (r) => opt(r.id, heading(db.sources[r.id], r.id),previous)));
    function job(){
      const r=scores.find((item)=>item.id===el("drawJob").value);
      const label=(x)=>v==="patch" ? "Edit "+safe(x) : x ? "Pass" : "Fail";
      const line=(p,i)=>`<tr><td>${i+1}</td><td>${label(p[0])}</td><td>${label(p[1])}</td></tr>`;
      into("drawExample", `<div class="tablewrap"><table><thead><tr>
        <th>Round</th><th>Base</th><th>Note</th></tr></thead>
        <tbody>${join(r.block,line)}</tbody></table></div>
        <p class="caption">For this issue the answer changed ${r.within} of six times with the same input and ${r.across} of six times after switching. ${v==="patch" ? "Matching letters indicate an identical change on this issue. A dash indicates no applicable edit." : ""}</p>`);
    }
    change("drawJob",job);
    el("drawOpen").onclick = () => inspectRepeat(el("drawJob").value);
    job();
  }
  change("drawMetric",refresh);
  refresh();
}
