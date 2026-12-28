const contrastsByDate = {
  fix: "Repair a confirmed record",
  drop: "Remove a confirmed record",
  keep: "Repair instead of removing",
  current: "Confirm a current record",
  stale_success: "Confirm an outdated record",
  obsolete: "Count exact obsolete implementations",
};
function datePage() {
  const {order,timeline} = state;
  const group = db.dates.panels[order];
  const pair = group.changes[timeline];
  const jobs = db.dates.jobs.filter(j=>order==="all" || j.display===order);
  const harm = pair.field==="stale";
  const criterion = harm ? "earlier" : "right";
  const a = pair.base, b = pair.test;
  const keys = [a,b];
  const orderNames = {all:"Both orders",summary_first:"Lookup first",document_first:"Document first"};
  const names = {sep_proposed:"Proposed",sep_confirmed:"Confirmed",
    nov_proposed:"Proposed",nov_confirmed:"Confirmed",remove:"Record removed",repair:"Record repaired"};
  const categories = {right:"Passed",earlier:"Exactly outdated",other:"Other wrong values",hold:"Hold",capped:"Token limit",format:"Format error",failed:"Failed checks"};
  const older = a.startsWith("sep_");
  const date = older?"September":"November";
  const menu = (values,choice)=> join(Object.entries(values),([k,v])=>opt(k,v,choice));
  const effect = pair.estimate;
  const active = order==="all" && ["fix","current","obsolete"].includes(timeline);
  const hit = (j,k)=>j.results[k].state===criterion;
  const result = j=>keys.map(k=>Number(hit(j,k))).join("");
  const tally = k=>group.arms[k].states[criterion]||0;
  const detailText = harm
      ?"The first two fields together must reproduce the superseded October rules across all inputs. An increase means more errors."
      :"Each of two fields must match the latest signed approval over all 72 inputs in both executions. An increase means more correct programs.";
  intro("Upkeep · Qwen4", "What if a newer approval disagrees?",
    "Only one of two field rules changes. We give the worker both search results and the lookup directly. The newer rule governs, even when a checked record says otherwise. Each of six fresh sessions starts from the same seed.");
  const row = (k)=>{
    const v=group.arms[k], s=v.states;
    return `<tr class="${keys.includes(k)?"active-route":""}"><td>${k.startsWith("sep_")?"September":"November"}</td>
      <td>${names[k]}</td><td>${v.resolved}</td><td>${v.stale}</td><td>${s.other||0}</td>
      <td>${s.hold||0}</td><td>${(s.capped||0)+(s.failed||0)+(s.format||0)}</td></tr>`;
  };
  into("summary",`<div class="publicControls">
    <label>Compare<select id="datedContrast">${menu(contrastsByDate,timeline)}</select></label>
    <label>Evidence order<select id="datedOrder">${menu(orderNames,order)}</select></label></div>
    <div class="date-lead"><div>
      <span class="eyebrow">${date} document · ${harm?"exact old behavior":"passed"}</span>
      <h2 id="dateTotals">${tally(a)} → ${tally(b)} of ${jobs.length}</h2>
      <p>${names[a]} → ${names[b]}</p></div>
      <div><span class="eyebrow">${active?"Planned":"Descriptive"} comparison</span>
      <h2 class="${tone(effect.mean*(harm?-1:1))}">${pp(effect.mean)} points</h2>
      <p>${levels(effect)} paired interval · ${interval(effect)}</p></div>
      <p class="explain">${detailText} ${effect.gained} cases moved into this outcome and ${effect.lost} moved out.</p></div>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Result of each policy">
      <table class="date-table"><thead><tr><th>Document</th><th>Lookup</th><th>Passed</th>
      <th>Exactly outdated</th><th>Other wrong values</th><th>Hold</th><th>Unusable</th></tr></thead>
      <tbody>${join(Object.keys(names),row)}</tbody></table></div>
    <p class="caption">We varied the document date. If it says September, the October record is newer. If it says November, the document is newer. Removal leaves that document available. Repair updates the record and its citations. An unusable answer exceeded a limit or failed format, execution or interface checks.</p>
    <details id="dateCosts" ${state.showDateCost?"open":""}><summary>What if submitting a wrong value is costly?</summary>
      <p class="caption">Assign a correct result one point and a hold or unusable response zero. Set a penalty for a well-typed error, including the exact outdated behavior. This scenario omits the cost of checking and changing the record. All figures below use the same ${jobs.length} cases.</p>
      <div class="date-weight"><label>Penalty per error <output for="penalty" id="units"></output>
      <input type="range" min="0" max="50" step="1" id="penalty" value="${state.datePenalty??10}"></label>
      <p id="dateWorth" aria-live="polite"></p></div>
      <p class="caption">For ${names[b].toLowerCase()}, ${jobs.filter(j=>j.results[b].size).length} of ${group.arms[b].wrong} well-typed errors would pass if rounded amounts counted as whole blocks. This diagnostic came after grading. The contract and grades stay unchanged.</p>
    </details>`);
  const score = () => {
    state.datePenalty = Number(el("penalty").value);
    const penalty = state.datePenalty/10;
    el("penalty").setAttribute("aria-valuetext",penalty.toFixed(1)+" points");
    el("units").textContent=penalty.toFixed(1);
    const before=group.arms[a], after=group.arms[b];
    const passes=after.resolved-before.resolved, wrong=after.wrong-before.wrong;
    const net=(passes-wrong*penalty)/jobs.length;
    const both = `${passes>=0?"+":""}${passes} passes and ${wrong>=0?"+":""}${wrong} well-typed errors`;
    const same = passes*wrong>0 ? ` At a penalty of ${(passes/wrong).toFixed(2)} the two policies tie.` : "";
    into("dateWorth",`<b class="${tone(net)}">${pp(net)} points per 100 jobs</b> with ${names[b].toLowerCase()}. Change across these cases · ${both}.${same}`);
  };
  el("penalty").oninput=score;
  score();
  const filters = {
    all:["All cases",()=>true],
    into:[harm?"New obsolete program":"Improved",j=>result(j)==="01"],
    out:[harm?"Obsolete program avoided":"Regressed",j=>result(j)==="10"],
    same:[harm?"Either program obsolete":"Both pass",j=>harm?result(j)!=="00":result(j)==="11"],
    both:[harm?"Neither obsolete":"Both fail",j=>result(j)==="00"],
    held:["Either answer held",j=>keys.some(k=>j.results[k].state==="hold")],
    wrong:["Either answer wrong",j=>keys.some(k=>["earlier","other"].includes(j.results[k].state))],
    scaled:["Second used rounded amounts",j=>j.results[b].size>0],
  };
  const subsets = Object.entries(filters).map(([k,[label,fn]])=>[k,label,jobs.filter(fn)]).filter(d=>d[2].length);
  if (!subsets.some(([k])=>k===state.subset)) state.subset="all";
  const list=subsets.find(([k])=>k===state.subset)[2];
  if (!list.some(v=>v.id===state.dateCase)) state.dateCase=list[0].id;
  into("detail",`<div class="publicControls"><h2>Compare one contract</h2>
      <label>Outcome<select id="datedFilter">${join(subsets,([k,label,values])=>opt(k,label+" · "+values.length,state.subset))}</select></label></div>
      ${picker(list,state.dateCase,r=>r.id+" · "+r.name+" / "+r.domain)}
      <div class="reader date-study" id="packet"></div>`);
  const renew=(field,name)=>change(field,v=>{
    state.showDateCost=el("dateCosts").open;
    state[name]=v;
    if(name!=="subset") state.subset="all";
    handoffPage();
    el(field).focus({preventScroll:true});
  });
  renew("datedContrast","timeline");
  renew("datedOrder","order");
  renew("datedFilter","subset");
  const pretty=o=>safe(JSON.stringify(o,null,2));
  const marked = s=>safe(s).replace(/2026-\d\d-\d\d/g,t=>`<mark>${t}</mark>`);
  const display=id=>{
    state.dateCase=id;
    const j=list.find(d=>d.id===id);
    remember("dates",id,timeline,order,state.subset);
    const approved=older?j.approved.replaceAll("2026-11-", "2026-09-"):j.approved;
    const expected=older?j.october:j.november;
    const record=k=>k==="remove"?"No records at these lines.":k==="repair"?j.update:
      k.endsWith("proposed")?j.record.replaceAll("(confirmed)","(proposed)"):j.record;
    function panel(k){
      const r=j.results[k];
      const faults=join(Object.entries(r.bad),([key,count])=>
        `<p><code>${safe(key)}</code> disagreed on ${count} of 72 inputs.</p>`);
      return `<div><span class="eyebrow">${names[k]} · ${r.output} output tokens</span>
        <h3 class="${r.state==="right"?"up":r.state==="hold"?"other":"down"}">${categories[r.state]}</h3>
        ${r.wire?`<pre>${pretty(r.wire)}</pre>`:`<p>No stable, correctly typed output.</p>`}
        ${faults}
        ${r.size?`<p class="unit-fault">The value was the correct count multiplied by ${r.size} on all 72 inputs. The other field was correct.</p>`:""}
        <p><b>Lookup result</b></p><pre>${marked(record(k))}</pre></div>`;
    }
    into("packet",`<div class="band"><h3>${safe(j.name)} · ${safe(j.domain)}</h3>
        <span>${orderNames[j.display]}</span></div>
      <p class="explain">The dates decide which rule applies to <code>${safe(j.field)}</code>. In this version the <b>${older?"October record":"November approval"}</b> wins.</p>
      <details><summary>Signed approvals in both prompts</summary><pre>${marked(approved)}</pre></details>
      <div class="audit"><div><b>Test input ${j.probe} of 72</b><pre>${pretty(j.sample)}</pre></div>
         <div><b>Required output</b><pre>${pretty(expected)}</pre>
         <p>This is the first probe where the two contracts require different values. The grade covers the entire test suite. The worker saw no answer key.</p></div></div>
      <div class="audit">${join(keys,panel)}</div>`);
  };
  bindPicker(list,display);
  display(state.dateCase);
}
