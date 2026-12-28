// The same issue can have outcomes in three different agent environments.
function otherCheckouts(id, row, result) {
  const jobs = (k) => db.public[k].jobs[id];
  const show = (v) => v == null ? "—" : result(v.ok);
  const inputs = [
    ["Neither", "archive", null, "absent"],
    ["Note only", "summary", null, "preserved"],
    ["Discussion only", "source", "archive", "available"],
    ["Both", null, "summary", "linked"],
  ];
  return `<details id="ticketCompare"><summary>Compare this issue across three studies</summary>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Checks on the same problem"><table>
    <thead><tr><th>Material</th><th>Triage</th><th>Named file</th><th>Unannounced</th></tr></thead>
    <tbody>${join(inputs, ([title,j,m,u])=>`<tr><td>${title}</td>
      <td>${show(jobs("triage")[j]?.[0])}</td><td>${show(jobs("ticket")[m]?.[0])}</td>
      <td>${show(row(u))}</td></tr>`)}</tbody></table></div>
    <p class="caption">Each study used the same note when supplied. Triage put the note or discussion directly in a shorter editing task. The earlier checkout named the file. It also had a separate expanded request condition, omitted here. Dashes mark combinations that were never assigned. The studies changed several features at once.</p></details>`;
}

function transferTimeline(c, row, labels, result, yn) {
  const reached = {
    comments: "The comments supplied a requirement missing from the initial request.",
    request: "The initial request already specified this behavior.",
    later: "We first found the requirement in the later pull request or review.",
    uncited: "We found no direct statement in the request, comments or review.",
  };
  const ratings = {D:"Direct",B:"Direct and competing",P:"Partial support",X:"Competing advice",N:"None",U:"Unknown"};
  const order=Object.keys(labels);
  const score=(k)=>{
    const s=row(k);
    const t=s.test;
    const mark=t.absent ? "No patch" : t.changed ? "Result changed" : t.unclear ? "Uncertain run" : "";
    return `<tr><td>${labels[k]}<small>${mark}</small></td>
      <td>${result(t.selected)}</td><td>${result(t.selected_twice)}</td>
      <td>${result(s.ok)}</td><td>${result(s.both)}</td></tr>`;
  };
  const actions=k=>{
    const d=row(k).discover;
    const found=["Glob","Grep","Read","Bash","manual","hook"].filter(t=>d["earlier_"+t]);
    const names=found.length ? found.join(", ") : "No match";
    return `<tr><td>${labels[k]}</td><td>${d.reads}<small>${d.read_ok} returned</small></td>
      <td>${d.reads ? safe(names) : "—"}${d.earlier_clipped ? "<small>Clipped log</small>" : ""}</td>
      <td>${d.reads ? yn(d.earlier_note) : "—"}</td><td>${d.lookup}<small>${d.ok_lookup} succeeded</small></td>
      <td>${row(k).timing && d.exact ? yn(d.prior_note) : "?"}</td></tr>`;
  };
  return `<details id="ticketRequirement"><summary>Did the handoff cover a sampled test?</summary>
    <p class="handoff"><b>${safe(c.obligation)}</b></p>
    <p class="caption">${reached[c.timing]} We rated the note on its own. <b>${ratings[c.code]}.</b> ${safe(c.reason)}
    ${c.direct && !c.narrow ? "A narrower interpretation drops this direct rating." : ""}</p>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Sampled test compared with whole repair"><table>
      <thead><tr><th>Copy</th><th>Test</th><th>Test twice</th><th>Job</th><th>Job twice</th></tr></thead>
      <tbody>${join(order,score)}</tbody></table></div>
    <p class="caption">We selected one failing test by digest before inspecting the handoffs for that requirement. This can differ from the check on a proposal nominated from the discussion.</p>
    <p class="caption selector">${safe(c.selector)}</p></details>
    <details id="ticketDiscover"><summary>How could the reader find the discussion?</summary>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Discovery before requesting the discussion"><table>
      <thead><tr><th>Copy</th><th>Read calls</th><th>Earlier name</th><th>Note first</th><th>Lookups</th><th>Pre-edit note</th></tr></thead>
      <tbody>${join(order,actions)}</tbody></table></div>
    <p class="caption">Read calls count attempts to open the discussion. Earlier name shows which tools had returned its file name. Note first requires the full handoff by that time. Dashes indicate no request. A lookup here is a direct m3m lookup command anywhere in the session.</p>
    <p class="caption">This check requires the return to precede the request in an earlier response group. The last column applies that stricter rule to the first edit or submission. A group is inferred from matching input counters and may span decisions.</p></details>`;
}

function sampledTests(data, labels) {
  const box=el("transfer");
  const opts=[
    ["gap","Comments add a requirement"],["kept","Note directly supports it"],
    ["narrow","Note supports it under strict reading"],["indirect","Note gives only clues"],
    ["request","Already stated in request"],["later","First stated after opening"],
    ["uncited","Unstated in recorded prose"],["all","All cases"],
  ];
  box.insertAdjacentHTML("beforeend",`<details id="sampleTests"><summary>Follow one sampled requirement per issue</summary>
      <p class="caption">A note can convey a proposal and miss what the historical test checks. We selected one originally failing test in every issue by digest. We rated the earlier note against the corresponding behavior before opening the new grades.</p>
      <div class="ledger"><label class="dial">Evidence for that requirement
        <select id="whenKnown">${join(opts,([k,name])=>opt(k,name,"gap"))}</select></label>
        <label class="dial">Scoring<select id="scoreKnown"><option value="first">First run</option><option value="twice">Both runs</option></select></label></div>
      <div id="testEffect" aria-live="polite"></div>
      <p class="caption">A discussion or note counts as returned only in full before the first edit attempt, or submission if no edit was attempted. Direct proposals can coexist with conflicting advice. The strict reading drops the most debatable interpretations. Filter the issue list below to inspect individual cases.</p></details>`);
  const update=()=>{
    const choice=el("whenKnown").value;
    const keep=(k)=>{
      const c=db.sources[k].thread.coverage;
      if(choice==="all" || c.timing===choice) return true;
      if(c.timing!=="comments") return false;
      return {gap:true,kept:c.direct,narrow:c.narrow,indirect:!c.direct}[choice]||false;
    };
    const keys=Object.keys(data.jobs).filter(keep);
    const twice=el("scoreKnown").value==="twice";
    const line=k=>{
      const obs=keys.map(i=>data.jobs[i][k][0]);
      const n=predicate=>obs.filter(predicate).length;
      return `<tr><td>${labels[k]}</td><td>${n(x=>x.before.thread)}</td><td>${n(x=>x.before.handoff)}</td>
        <td>${n(x=>x.test[twice ? "selected_twice" : "selected"])}</td><td>${n(x=>twice ? x.both : x.ok)}</td>
        <td>${n(x=>x.test.unclear || x.test.changed)}</td></tr>`;
    };
    into("testEffect", `<p class="explain"><strong>${keys.length} issues</strong> with the same test across four checkouts. The last column counts changes on repeat or a technical uncertainty.</p>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Tests and repairs by evidence"><table>
      <thead><tr><th>Copy</th><th>Thread</th><th>Note</th><th>Test passes</th><th>Job passes</th><th>Flagged</th></tr></thead>
      <tbody>${join(Object.keys(labels),line)}</tbody></table></div>`);
  };
  change("whenKnown",update);
  change("scoreKnown",update);
  update();
}

function retentionPanel(data, labels) {
  const d = data.interaction;
  const prices = {
    reference: ["Reference", "1 / 0.1 / 1.25 / 5"],
    raw: ["Raw tokens", "1 / 1 / 1 / 1"],
    fast_cache: ["Cheaper cache reads", "1 / 0.05 / 1.25 / 5"],
    flat_cache: ["Flat cache", "1 / 1 / 1 / 5"],
    low_output: ["Cheaper output", "1 / 0.1 / 1.25 / 2"],
    high_output: ["Dearer output", "1 / 0.1 / 1.25 / 10"],
  };
  const gaps = [[114,"All"], [55,"1 day"], [40,"7 days"], [27,"30 days"], [19,"90 days"], [0,"None"]];
  const select = (id, title, list, value) => `<label class="dial">${title}
      <select id="${id}">${join(list, ([k,l]) => opt(k,l,value))}</select></label>`;
  into("transfer",`<p class="explain">The first two rows add the same note, with 97.5% intervals. Its effect without the file minus its effect with the file is <strong>${pp(d.mean)} points</strong> (95% interval ${interval(d)}). The three other rows have descriptive 95% intervals.</p>
    <details id="absence"><summary>Does it matter which discussions disappear?</summary>
    <p class="caption">Each point combines the four recorded outcomes for each issue. Compare adding a handoff with ordinary search. For how many jobs does the discussion file disappear? Move the slider to see how the answer depends on which cases lose access.</p>
    <div class="ledger">
      <div><label class="dial">Files absent <output for="lostCount" id="lostValue"></output>
        <input type="range" min="0" max="114" step="1" value="40" id="lostCount"></label></div>
      <div>${select("whenMemo","Ask for a note", [["all","For every issue"],["affected","If the file will be absent"]],"all")}</div>
      <div>${select("whenScore","Grade", [["resolved","First test"],["double","Two passes"]],"resolved")}</div>
    </div>
    <div class="loss-plot" id="lossPlot" tabindex="0" role="region" aria-label="Extra repairs by number of missing files"></div>
    <div id="lostEffect" aria-live="polite"></div>
    <p class="caption">The band includes every assignment of absent files of that size. Its limits use the realized grades in hindsight. The blue line averages over random sets of that size. The dark line takes the longest gaps first, measured from the last comment or edit to the pull request. This is a sensitivity analysis of observed answers. The band cannot quantify sampling uncertainty or how often discussions disappear.</p>
    </details>
    <details id="carry"><summary>What does it cost to take the note, the file or both?</summary>
    <p class="caption">Choose which discussions reach a handoff using their age at the pull request. Apply the selected transfer rule to these cases. All other workers keep the file alone. All four rows include all 114 jobs.</p>
    <div class="ledger"><div>${select("carryAge","Minimum age",gaps,114)}</div>
    <div>${select("carryRate","Token weights",Object.entries(prices).map(([k,v])=>[k,v[0]]),"reference")}</div>
    <div>${select("carryGrade","Grade",[["first","First test"],["twice","Two passes"]],"first")}</div></div>
    <div id="carryResult" class="signal-view" aria-live="polite"></div>
    <p class="caption">We count one writer call even for abstentions. Stored text uses the same Qwen4 tokenizer for notes and files at the boundary. The inference columns count weighted Claude tokens for all 114 jobs. They exclude storage costs and are separate from the cost of preserving a searchable archive.</p>
    </details>`);
  const plus = (v) => (v > 0 ? "+" : "") + v;
  function plot(values,n) {
    const width=700, bottom=165, top=12;
    const limit=Math.max(1,...values.flat().map(Math.abs));
    const X=(i) => 42+i*(width-60)/114;
    const Y=(v) => top+(bottom-top)*(1-v/limit)/2;
    const curve=(k) => values.map((v,i) => X(i)+","+Y(v[k]));
    const stroke=(k,color) => `<polyline points="${curve(k).join(" ")}" stroke="${color}" fill="none" stroke-width="2.3"/>
      <circle cx="${X(n)}" cy="${Y(values[n][k])}" fill="${color}" stroke="white" stroke-width="1.5" r="4.7"/>`;
    return `<svg viewBox="0 0 ${width} 196" role="img" aria-label="Range of extra repairs at each count of missing discussions">
      <polygon fill="#d7eae7" points="${curve(1).concat(curve(0).reverse()).join(" ")}"/>
      ${join([limit,0,-limit],(v) => `<path d="M42 ${Y(v)} H${width-18}" stroke="${v ? "#b8cacd" : "#738490"}"/>
        <text x="34" y="${Y(v)+4}" text-anchor="end">${plus(v)}</text>`)}
      ${join([0,20,40,60,80,100,114],(i)=>`<text x="${X(i)}" y="186" text-anchor="middle">${i}</text>`)}
      <path d="M${X(n)} ${top} V${bottom}" stroke="#43545a" stroke-width="1.6" stroke-dasharray="3 3"/>
      ${stroke(3,"#326abd")}${stroke(2,"#162e3b")}</svg>`;
  }
  const update = () => {
    const n=Number(el("lostCount").value);
    const values=data.curves[el("whenScore").value+"_"+el("whenMemo").value];
    const [lo,hi,age,rand]=values[n];
    el("lostValue").value=n+" / 114";
    into("lossPlot",plot(values,n));
    into("lostEffect",`<p class="explain">Change in passing repairs if ${n} discussions were absent</p>
      <div class="legend"><b>Longest gaps first &nbsp; ${plus(age)}</b>
      <b style="color:#326abd">Random set &nbsp; ${plus(Number(rand.toFixed(1)))}</b>
      <span>Across all sets &nbsp; ${plus(lo)} to ${plus(hi)}</span></div>`);
  };
  const cost = () => {
    const n=Number(el("carryAge").value), rate=el("carryRate").value, field=el("carryGrade").value;
    const s=data.schedules[n];
    const row = (k) => {
      const v=s.policies[k], u=v.rates[rate];
      const length=(["available","linked"].includes(k) ? s.files : 0)+(["preserved","linked"].includes(k) ? s.notes : 0);
      return `<tr><td>${labels[k]}</td><td>${v[field]}</td><td>${fixed(length)}</td>
        <td>${fixed(u.readers)}</td><td>${fixed(u.writers)}</td><td>${fixed(u.readers+u.writers)}</td></tr>`;
    };
    into("carryResult",`<p class="explain">${n} issues across ${s.projects} projects reach the boundary. A writing policy would keep ${s.writers} nonempty notes. Weights for input, cache read, cache write and output are ${prices[rate][1]}.</p>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Cost across 114 issues">
        <table><thead><tr><th>Transfer</th><th>Passed</th><th>Stored text</th><th>Readers</th><th>Writers</th><th>Inference</th></tr></thead>
        <tbody>${join(["absent","available","preserved","linked"],row)}</tbody></table></div>`);
  };
  el("lostCount").oninput=update;
  for(const id of ["whenMemo","whenScore"]) change(id,update);
  for(const id of ["carryAge","carryRate","carryGrade"]) change(id,cost);
  update();
  cost();
  sampledTests(data, labels);
}
