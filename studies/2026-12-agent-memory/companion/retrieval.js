function fullSurvey() {
  const {pairs, compare} = db.retrieval;
  const sign = (n) => n > 0 ? "+" + n : n < 0 ? "−" + (-n) : "0";
  el("summary").insertAdjacentHTML("beforeend", `<details id="fullSurvey" class="signal-view">
    <summary>Which earlier decisions would a deeper Git search find?</summary>
    <p class="explain">This comparison starts with 952 requests across 51 projects, independent of the Qwen4 choices and tabs above. Each search starts from the three files located with the issue. We compare m3m’s regional results with every earlier release in those files’ first-parent Git histories. Both pools use the same ranking by discussion and patch similarity.</p>
    <div class="later-filter"><label for="scope">Candidates</label>
      <select id="scope"><option value="additional">After initial history hits</option>
        <option value="all">Include prior hits</option></select>
      <label for="depth">Read per assignment</label>
      <select id="depth"><option value="regional_budget">Match regional count</option>
        <option value="cap1">Up to one record</option><option value="cap3">Up to three records</option></select>
      <label for="objective">Find</label>
      <select id="objective"><option value="decision">Any decision</option><option value="revision">Advice to revise</option></select>
    </div>
    <div id="surveyCount" aria-live="polite"></div>
    <p class="caption">Initial history hits include citations, up to five discussions, code attribution and the last five changes to each read file. Removing these hits excludes individual records. Another record can lead to the same job. Each count uses the full earlier change, even if the agent would see a shorter note. We measured discovery opportunities here. The comparison does not measure repairs.</p>
    <div class="signal-view"><span class="eyebrow">Inspect the judgments</span>
    <p class="caption">The seven reviews together cover 3,966 distinct pairs. The first judgment identifies 532 decisions on 302 jobs. The comparison above uses a separate order of precedence among those reviews. Use these filters to inspect individual examples. They leave the totals above unchanged.</p>
    <div class="later-filter">
      <label for="subset">Show</label>
      <select id="subset">
        <option value="picked">Either search</option><option value="1">Only regional</option>
        <option value="2">Only Git</option><option value="3">Both</option>
        <option value="all">All seven reviews</option><option value="direct">Direct edit check</option>
        <option value="dispute">Any disagreement</option></select>
      <label for="opinion">First reading</label>
      <select id="opinion"><option value="any">Any judgment</option><option value="decision">Any decision</option>
        <option value="preserve">Preserve</option><option value="revise">Revise</option><option value="pointer">Pointer</option>
        <option value="unrelated">Unrelated</option><option value="uncertain">Uncertain</option></select>
      <label for="findPair">Search</label>
      <input type="search" class="input" id="findPair" placeholder="Project, number or wording">
    </div>
    <div class="later-filter"><label for="surveyCase">Pair</label>
      <select id="surveyCase"></select>
      <span id="surveyN" aria-live="polite" class="cap"></span></div>
    <div id="surveyReading"></div></div>
  </details>`);
  const mode = () => el("scope").value + "/" + el("depth").value;
  const hits = (r) => r.selected?.[mode()] || 0;
  const disagreement = (r) => new Set(r.prior.concat(r.recheck ? [r.recheck[0]] : [])).size > 1;
  const path = (u) => u.split("/").pop();
  const heading = (r) => `${r.project} · #${path(r.links[1])} → #${path(r.links[3])}`;
  const index = pairs.map((r) => [r.project, ...r.links, r.first[2], r.recheck?.[2], r.control?.[2]].join(" ").toLowerCase());
  const linkTo = (u,k) => `<a href="${safe(u)}" rel="noreferrer" target="_blank">${k} #${safe(path(u))}</a>`;
  function renderCase() {
    const i = el("surveyCase").value;
    if (i === "") return into("surveyReading", "");
    const r = pairs[Number(i)];
    const who = ["Neither search selected this pair.", "Only regional selected this pair.",
       "Only Git selected this pair.", "Both searches selected this pair."][hits(r)];
    const explain = (name,note,empty) => `<div><small>${name}</small>${note
      ? `<strong>${safe(note[0])}</strong>${note[1] === "-" ? "" : " · " + safe(note[1])}<p>${safe(note[2])}</p>`
      : `<p>${empty}</p>`}</div>`;
    into("surveyReading", `<p class="caption"><b>${safe(r.project)}</b> · ${r.age.toLocaleString("en-US")} days elapsed.
      Earlier ${linkTo(r.links[0],"issue")} and ${linkTo(r.links[1],"change")}.
      Later ${linkTo(r.links[2],"issue")} and ${linkTo(r.links[3],"change")}.</p>
      <p class="caption">${r.control ? (r.initial ? "Initial hit. " : "Outside initial hits. ") + who :
        "Outside the file comparison."} Judgments before the direct check · ${safe(r.prior.join(" → "))}.</p>
      <div class="ledger">
        ${explain("First assessment",r.first)}
        ${explain("Used for the file comparison",r.control,"Outside the candidate pools.")}
        ${explain("Direct edit check",r.recheck,"This pair had no additional direct edit reading.")}
      </div>`);
  }
  function listCases() {
    const kind = el("subset").value;
    const opinion = el("opinion").value;
    const terms = el("findPair").value.toLowerCase().replace(/#/g,"").trim().split(/\s+/);
    const rows = [];
    const cur = el("surveyCase").value;
    pairs.forEach((r,i) => {
      if(opinion === "decision" ? !["preserve","revise"].includes(r.first[0]) :
          opinion !== "any" && r.first[0] !== opinion) return;
      if(!(kind === "all" || (kind === "picked" && hits(r)) || kind === String(hits(r))
        || (kind === "direct" && r.recheck) || (kind === "dispute" && disagreement(r)))) return;
      if(terms.every((t) => index[i].includes(t))) rows.push(i);
    });
    into("surveyCase",join(rows,(i)=>opt(String(i),heading(pairs[i]),cur)));
    el("surveyCase").disabled = !rows.length;
    into("surveyN",rows.length ? fixed(rows.length)+(rows.length === 1 ? " pair" : " pairs") : "No match. Try a shorter search or a wider selection.");
    renderCase();
  }
  function report() {
    const summary = compare[mode()];
    const r = summary[el("objective").value];
    const card = (title,n,total) => `<div><small>${title}</small><div class="stat"><b>${n}</b> jobs</div><p>${fixed(total)} records inspected</p></div>`;
    into("surveyCount",`<div class="ledger">
      ${card("Regional lookup",r.memory,summary.records[0])}
      ${card("Ranked Git history",r.history,summary.records[1])}
      <div><small>Regional minus Git</small><div class="stat">${sign(r.difference)} jobs</div>
      <p>${sign(r.low)} to ${sign(r.high)} across recorded judgments</p></div></div>
      <p class="caption">${el("depth").value === "regional_budget"
        ? "Git may read as many records as regional lookup returned on that job. It has no slots where lookup was empty."
        : "Each method can fill its own slots. The two methods can return different numbers of records."}
      Of ${fixed(r.union)} distinct pairs, ${r.disputed} received conflicting judgments about this outcome.
      The range gives the extremes if each disputed pair takes any of its recorded judgments, consistently across searches. It does not include sampling uncertainty. One AI assessor performed all readings.</p>`);
    listCases();
  }
  for (const id of ["scope","depth","objective"]) change(id,report);
  for (const id of ["subset","opinion"]) change(id,listCases);
  change("surveyCase", renderCase);
  el("findPair").oninput = listCases;
  report();
}
