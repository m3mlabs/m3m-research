// Each comparison is a paired contrast on the same independently generated histories.
const receiptTests={
  preservation:"Keep a summary after expiry",authorship:"Summarize or file the approval",
  redundancy:"Add a summary to full search",narrow:"Compare with a focused query",
  filtering:"Hide superseded search hits",focus:"Narrow the ordinary search",
  copies:"Repeat the original approval",format:"Restate a duplicate",
  restore:"Restore the primary evidence",remove:"Remove the obsolete summary",repair:"Update the obsolete summary",
};
const displayNames={
  gap:["Gap","July","Empty"],
  preserve:["Preserved","July","October summary"],
  copy:["Copied","July","October approval"],
  filter:["Filtered","Suppressed","October summary"],
  archive:["Current","October","Empty"],
  focus:["Focused","October only","Empty"],
  repeat:["Repeated","October","October approval"],
  current:["Summarized","October","October summary"],
  obsolete:["Obsolete","October","July summary"],
};
const orderNames={all:"Both orders",document_first:"Worklog first",summary_first:"Lookup first"};
const programState={right:"Passed",earlier:"Exact July behavior",other:"Other wrong values",
  hold:"Held",format:"Format error",capped:"Token limit",unusable:"Unusable program"};
const chooseValue=(map,k)=>join(Object.entries(map),([key,text])=>opt(key,text,k));

function receiptPage(){
  const {receiptTest:contrast,receiptOrder:order}=state;
  const group=db.displays.groups[order];
  const pair=group.pairs[contrast];
  const e=pair.estimate;
  const arms=[pair.left,pair.right];
  const [old,newer]=arms.map(k=>group.arms[k]);
  const names=arms.map(k=>displayNames[k][0]);
  const trial=db.displays.jobs.filter(j=>order==="all"||j.display===order);
  const main=order==="all"&&Object.keys(receiptTests).slice(0,4).includes(contrast);
  const code=j=>arms.map(k=>Number(j.outcomes[k].state==="right")).join("");
  intro("Preservation · Qwen4","What should the next worker see?",
    "A customer signed two decisions in July. In October one changed and one stayed the same. The model has to implement both current rules. We present the search and lookup results directly in nine fresh sessions per history.");
  const condition=k=>{
    const r=group.arms[k],d=displayNames[k];
    return `<tr class="${arms.includes(k)?"active-route":""}"><td>${d[0]}</td><td>${d[1]}</td><td>${d[2]}</td>
      <td>${r.resolved}</td><td>${r.old}</td><td>${r.wrong-r.old}</td><td>${r.hold}</td>
      <td>${r.n-r.hold-r.delivered}</td><td>${fixed(r.input/r.n)}</td><td>${fixed(r.output/r.n)}</td></tr>`;
  };
  const failures=newer.wrong-old.wrong;
  into("summary",`<div class="publicControls">
     <label>Comparison<select id="receiptTest">${chooseValue(receiptTests,contrast)}</select></label>
     <label>Evidence order<select id="receiptOrder">${chooseValue(orderNames,order)}</select></label>
    </div>
    <div class="date-lead"><div><span class="eyebrow">Both fields correct</span>
     <h2 id="receiptsPass">${old.resolved} → ${newer.resolved} of ${trial.length}</h2>
     <p>${names[0]} → ${names[1]}</p></div>
     <div><span class="eyebrow">${main?"Primary":"Descriptive"} comparison</span>
     <h2 class="${tone(e.mean)}">${pp(e.mean)} points</h2>
     <p>${levels(e)} paired interval · ${interval(e)}</p></div>
     <p class="explain">${e.gained} gains and ${e.lost} losses. ${failures===0?"No net change in well-typed errors.":Math.abs(failures)+" "+(failures>0?"more":"fewer")+" well-typed errors."}
     Every passing program gave the correct types and values on all 72 probes twice.</p></div>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Results of nine displays">
    <table class="date-table" id="receiptTable"><thead><tr><th>Display</th><th>Worklog</th><th>Lookup</th>
    <th>Passed</th><th>Exact July</th><th>Other wrong</th><th>Hold</th><th>Unusable</th><th>Input</th><th>Output</th></tr></thead>
    <tbody>${join(Object.keys(displayNames),condition)}</tbody></table></div>
    <p class="caption">Worklog shows which sign-offs the reader gets for the two fields. Focused search omits four unrelated results. Filtered search keeps only those four. A checked record can still be out of date. Input and output count mean tokens per session. No author or search costs are included.</p>`);

  const subsets={
    all:["All histories",()=>true],gain:["Improved",j=>code(j)==="01"],loss:["Regressed",j=>code(j)==="10"],
    both:["Both passed",j=>code(j)==="11"],neither:["Neither passed",j=>code(j)==="00"],
    earlier:["Either implemented July",j=>arms.some(k=>j.outcomes[k].state==="earlier")],
    wrong:["Either gave wrong values",j=>arms.some(k=>["earlier","other"].includes(j.outcomes[k].state))],
    swap:["Revised field switched rules",j=>arms.some(k=>j.outcomes[k].old)&&arms.some(k=>j.outcomes[k].new)],
    scaled:["Rounded amount instead of count",j=>arms.some(k=>j.outcomes[k].scaled)],
  };
  const parts=Object.entries(subsets).map(([k,[name,f]])=>[k,name,trial.filter(f)]).filter(x=>x[2].length);
  if(!parts.some(x=>x[0]===state.receiptSubset)) state.receiptSubset="all";
  const cases=parts.find(x=>x[0]===state.receiptSubset)[2];
  if(!cases.some(x=>x.id===state.receiptId)) state.receiptId=cases[0].id;
  into("detail",`<div class="publicControls"><h2>Follow the revised field</h2>
    <label>Outcome<select id="receiptSubset">${join(parts,([k,name,list])=>opt(k,name+" · "+list.length,state.receiptSubset))}</select></label></div>
    ${picker(cases,state.receiptId,j=>j.id+" · "+j.name+" / "+j.domain)}
    <div class="reader date-study" id="receiptJob"></div>`);
  for(const k of ["receiptTest","receiptOrder","receiptSubset"]) change(k,x=>{
    state[k]=x;
    if(k!=="receiptSubset") state.receiptSubset="all";
    handoffPage();
    el(k).focus({preventScroll:true});
  });
  function show(id){
    const job=cases.find(j=>j.id===id);
    state.receiptId=id;
    remember("receipts",id,contrast,order,state.receiptSubset);
    const pretty=obj=>safe(JSON.stringify(obj,null,2));
    const field=job.revised;
    const marked=s=>safe(s).replace(/2026-\d\d-\d\d/g,day=>`<mark>${day}</mark>`);
    function card(k) {
      const test=job.outcomes[k];
      const record={copy:job.copy,repeat:job.copy,obsolete:job.stale,filter:job.record,preserve:job.record,current:job.record}[k];
      const approvals=["gap","preserve","copy"].includes(k)?job.old:k==="filter"?[]:job.latest;
      const archive=[...approvals,...(k==="focus"?[]:job.others)].sort();
      const reply=test.new?"Matches October on all 72 probes.":test.old?"Matches July on all 72 probes.":
        test.wire?"Matches neither rule on the full test.":"No stable, well-typed result.";
      const lookup=`<details><summary>Lookup · ${displayNames[k][2]}</summary><pre>${marked(record||"No records at these lines.")}</pre></details>`;
      const search=`<details><summary>Worklog · ${archive.length} results</summary><pre>${marked(archive.map(x=>x.trim()).join("\n"))}</pre></details>`;
      return `<div><span class="eyebrow">${displayNames[k][0]} · ${test.tokens[0]} in · ${test.tokens[1]} out</span>
        <h3 class="${test.state==="right"?"up":test.state==="hold"?"other":"down"}">${programState[test.state]}</h3>
        ${test.wire?`<pre>${pretty(test.wire)}</pre>`:""}
        <p><b>${safe(field)}</b> · ${reply}</p>
        ${test.scaled?"<p>Sending the rounded amount instead of the required count explains every error on this job.</p>":""}
        ${job.display==="document_first"?search+lookup:lookup+search}</div>`;
    }
    into("receiptJob",`<div class="band"><h3>${safe(job.name)} · ${safe(job.domain)}</h3><span>${orderNames[job.display]}</span></div>
     <p>On probe ${job.probe}, <code>${safe(field)}</code> changes from <b>${safe(job.july[field])}</b> in July to <b>${safe(job.october[field])}</b> in October. This is the first test where the two rules differ.</p>
     <div class="audit"><div><b>Test input</b><pre>${pretty(job.observed)}</pre></div>
       <div><b>Required in October</b><pre>${pretty(job.october)}</pre></div></div>
     <div class="audit">${join(arms,card)}</div>`);
  }
  bindPicker(cases,show);
  show(state.receiptId);
}
