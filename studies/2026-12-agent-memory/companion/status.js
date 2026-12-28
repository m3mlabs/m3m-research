function handoffPage() {
  const tabs = {
    writer:["Passing a decision on",writing],
    status:["Acting on a confirmed record",labelPage],
    dates:["When a record gets old",datePage],
    receipts:["What to keep",receiptPage],
    units:["Accepted examples",unitPage],
    ...(db.advisor?.prices ? {queue:["Delayed reward",queuePage]} : {}),
  };
  tabs[state.handoff][1]();
  el("summary").insertAdjacentHTML("afterbegin", `<div class="tabs historyType">
    ${join(Object.entries(tabs),([k,[title]])=>`<button data-handoff="${k}" aria-pressed="${k===state.handoff}">${title}</button>`)}</div>`);
  click("[data-handoff]",btn=>{
    state.handoff=btn.dataset.handoff;
    handoffPage();
    document.querySelector('[data-handoff][aria-pressed="true"]').focus({preventScroll:true});
  });
}

function labelPage(){
  intro("Use after delivery", "Does confirmation change a decision?",
    "The agent has to convert two fields or answer HOLD. Only the two status labels change. Both explanations state the current rule, the signed approval number and its date. The agent always gets the full text.");
  const {jobs,models}=db.ratify;
  const reader = state.reader;
  const selected = models[reader];
  const names={qwen:"Qwen4",opus:"Opus"};
  const worlds={resolved:"At handoff",delayed:"After an unseen change"};
  const arms={proposed:"Proposed",confirmed:"Confirmed",source:"Original approvals",missing:"Neither"};
  const later=state.truth==="delayed";
  const match=(code,x)=>x?.proposed && x.confirmed &&
    (!code || code === String(x.proposed[state.truth]) + String(x.confirmed[state.truth]));
  const filters={all:"All assignments","01":"Gained","10":"Lost","11":"Both pass","00":"Both fail"};
  const subset = (k)=>k==="all"?jobs:jobs.filter(r=>match(k,r[reader]));
  function pairRow(name,m){
    const p=m.contrasts.confirmed[state.truth], c=p.cells;
    return `<tr class="${name===reader?"active-route":""}"><td>${names[name]}</td><td>${p.complete}</td>
     <td>${(c["10"]||0)+(c["11"]||0)}</td><td>${(c["01"]||0)+(c["11"]||0)}</td>
     <td>${c["01"]||0}</td><td>${c["10"]||0}</td>
     <td>${p.estimate?pp(p.estimate.mean):"–"}</td><td>${p.estimate?interval(p.estimate):"–"}</td></tr>`;
  }
  const opener=(id,legend,values,prop)=>`<label>${legend}<select id="${id}">${join(Object.entries(values),([k,v])=>opt(k,v,state[prop]))}</select></label>`;
  function strictRow(key,title) {
    const a=selected.arms[key];
    return `<tr><td>${title}</td><td>${a.n}</td><td>${a.hold||0}</td>
      <td>${a.n-(a.hold||0)-a.form}</td><td>${later?a.future_wrong:a.wrong}</td><td>${a[state.truth]}</td></tr>`;
  }
  into("summary", `<div class="publicControls">
    ${opener("judge","Check against",worlds,"truth")}
    ${opener("judgeModel","Inspect reader",names,"reader")}</div>
    <div class="tablewrap" role="region" tabindex="0" aria-label="Effect of confirmation">
      <table><thead><tr><th>Reader</th><th>Pairs</th><th>Proposed</th><th>Confirmed</th><th>Gains</th>
      <th>Losses</th><th>Points</th><th>97.5% interval</th></tr></thead>
      <tbody>${join(Object.entries(models),([name,m])=>pairRow(name,m))}</tbody></table>
    </div>
    <p class="caption">Each row compares the same reader on new histories. We scheduled 192 pairs with both records, plus two controls per history. Tests include 72 inputs, run twice. The model comparison also changes the client.</p>
    <p class="explain">${later?"Only the evaluator changes. One decision has since been reversed without reaching the worker. A previously correct program must now be wrong. This is the same evidence regraded, with no new responses.":"A proposed record is its author’s claim. A confirmed record was checked against its linked content at that time. The linked lines identify the fields. A check of those lines does not certify a customer decision."}</p>
    <div class="head"><h2>${names[reader]} across four versions</h2></div>
    <div class="tablewrap" role="region" tabindex="0" aria-label="All responses">
      <table><thead><tr><th>What the reader received</th><th>Runs</th><th>Hold</th><th>Unusable</th><th>Wrong</th><th>Passed</th></tr></thead>
      <tbody>${join(Object.entries(arms),([k,v])=>strictRow(k,v))}</tbody></table></div>
    <p class="caption">Unusable includes the token limit, format, execution, output shape and input protection failures. Wrong means the worker returned well-typed values but at least one violated the selected contract. The two lower rows are separate controls.</p>`);
  if (!subset(state.rating).length) state.rating="all";
  const list=subset(state.rating);
  if (!list.some(r=>r.id===state.vcase)) state.vcase=list[0].id;
  into("detail",`<div class="publicControls"><h2>Inspect the two records</h2>
      <label>Tier comparison<select id="judgeCase">${join(Object.entries(filters),([k,v])=>
         subset(k).length?opt(k,v+" · "+subset(k).length,state.rating):"")}</select></label></div>
      ${picker(list,state.vcase,r=>r.id+" · "+r.name+" / "+r.domain)}
      <section class="reader" id="packet"></section>
      <p class="caption">This follow-up removes the need to find a record. The four displays always include the same account, the version policy and four other approvals. Here we show the parts concerning the two outstanding fields.</p>`);
  for (const [id,k] of [["judge","truth"],["judgeModel","reader"],["judgeCase","rating"]]) {
    change(id,v=>{state[k]=v; handoffPage(); el(id).focus({preventScroll:true});});
  }
  function result(x) {
    if (!x) return "No response";
    if (x.status==="hold") return "Hold";
    if (x.status==="capped") return "Token limit";
    if (x.status==="format") return "Invalid format";
    if (x.unstable) return "Varied between runs";
    if (!x.form) return "Failed interface";
    return x[state.truth]?"Passed":"Wrong values";
  }
  const display=(id)=>{
    state.vcase=id;
    const item=list.find(r=>r.id===id);
    const x=item[reader]||{};
    remember("decision",id,reader,state.truth,state.rating);
    const block=(label,value)=>`<div><b>${label}</b><pre>${safe(JSON.stringify(value,null,2))}</pre></div>`;
    into("packet",`<div class="band"><h3>${safe(item.name)} · ${safe(item.domain)}</h3>
       <span>${names[reader]} · ${worlds[state.truth]}</span></div>
       <pre>${safe(item.text).replaceAll("(proposed)","<mark>(proposed)</mark>")}</pre>
       <p class="caption">The confirmed version replaces the two highlighted words with <mark>(confirmed)</mark>.</p>
       <div class="audit">${join(Object.entries(arms),([k,a])=>`<div><b>${a}</b> · ${result(x[k])}${x[k]?` · ${x[k].output} output tokens`:""}</div>`)}</div>
       <details><summary>Original approvals for these fields</summary><pre>${safe(item.source)}</pre></details>
       <details><summary>Inspect one of the 72 test inputs</summary>
        <p class="caption">The hidden amendment switches the rule for <b>${safe(item.amended)}</b>. The output below shows the contract at the selected date. The worker received no test answers.</p>
        <div class="audit">${block("Input",item.test.inputs)}${block("Expected",later?item.test.after:item.test.original)}</div></details>`);
  };
  bindPicker(list,display);
  display(state.vcase);
}
