// A one-time filing decision precedes three separate December reader sessions.
const queuePlan={
  capture:"Writer vs random folder",
  wording:"Identify the folder at risk",
  upkeep:"Writer vs renewal in place",
  learning:"Learn from later outcomes"
};
const queueTimes={partial:"Two approvals lapsed",complete:"Every approval survives"};
const queueFilters={all:"Every customer",both:"Action can change success",blind:"Failures with different risks",uniform:"Success cannot change"};
const batches=["clear","acceptance","onboarding","handoffs"];
const queueActions=stage=>stage==="upkeep"?batches.concat(["existing"]):batches;
const queueLabel=(key,stage="capture")=>({
  existing:"Keep the old pair",clear:stage==="capture"?"Skip":"Retire",acceptance:"Acceptance",
  onboarding:"Onboarding",handoffs:"Handoffs",all:"All three pairs",best:"Best with hindsight",
  uniform:"Random folder",standard:"Standard writer",clarified:"Clarified writer",renew:"Renew the same pair",
})[key];
const qMenu=(k,name,map)=>`<label>${name}<select id="${k}">${chooseValue(map,state[k])}</select></label>`;
function queuePage(){
  const {queueTest:test,queueWorld:world}=state;
  const stage=test==="upkeep"?"upkeep":"capture";
  const learn=test==="learning";
  const {panels,signals,jobs,conditional,bandit}=db.advisor;
  const chart=stage+"_"+world;
  const z=panels[chart];
  const keys=queueActions(stage);
  const labels=k=>queueLabel(k,stage);
  const risk=signals[chart];
  intro("Delayed rewards · Qwen4",learn?"Can a single signal guide the next choice?":"Which rules should a writer keep?",
    learn?"An earlier action gets one point only if all three teams pass later. We used 160 customers to choose a single filing rule. The table checks it on 480 different customers. The model weights stayed fixed.":"The writer sees six current decisions. A reviewer can maintain two in m3m. Three fresh agents each implement their own pair later. Only the handoffs folder can lose approvals. The writer does not see which timeline will occur.");
  const line=`<div class="publicControls">
    ${qMenu("queueTest","Test",queuePlan)}
    ${qMenu("queueWorld",learn?"Test timeline":"Timeline",learn?{equal:"Equal mixture",...queueTimes}:queueTimes)}
    </div>`;
  const reset=k=>change(k,value=>{
    state[k]=value;
    if(k==="queueTest" && value==="learning")state.queueWorld="equal";
    if(state.queueTest!=="learning" && state.queueWorld==="equal")state.queueWorld="partial";
    handoffPage();
    el(k).focus({preventScroll:true});
  });
  if (learn) {
    queueFit(line,bandit,world);
    reset("queueTest");
    reset("queueWorld");
    return;
  }
  const c=z.comparisons[test];
  const v=z.values;
  const e=c.estimate;
  const left=v[c.left].mean;
  const right=v[c.right].mean;
  const detail=stage==="upkeep"?"Start with two July rules. Submitting a new pair replaces both. The writer can also leave the old pair or retire it.":"Start with an empty store. The writer may skip or pick one of the three folders. The reviewer supplies the wording, links and verification.";
  into("summary",line+`<div class="date-lead">
    <div><span class="eyebrow">All three passed</span>
     <h2>${pct(left.ok)} → ${pct(right.ok)}</h2>
     <p>${labels(c.left)} → ${labels(c.right)}</p></div>
    <div><span class="eyebrow">${world==="partial"?"Primary":"Descriptive"} difference</span>
     <h2 class="${tone(e.mean)}">${pp(e.mean)} points</h2>
     <p>${world==="partial"?"98⅓":"95"}% interval · ${interval(e)}</p></div>
    <p class="explain">${detail}</p></div>
    <p class="caption">The standard instructions mention short retention on a desk handoff. Clarification names all three folders and their retention. Each writer chooses by the highest mean probability across two menu orders. Its top choice changed with order on ${conditional[stage+"_standard"].split} standard and ${conditional[stage+"_clarified"].split} clarified decisions.</p>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Later pass and error rates by filing policy">
    <table class="date-table risk-rows" id="queueTable"><thead><tr>
     <th>Policy</th><th>All three</th><th>Acceptance</th><th>Onboarding</th><th>Handoffs</th><th>Any typed error</th><th>Pairs filed</th>
    </tr></thead><tbody>
    ${join([...keys,...(stage==="upkeep"?["renew"]:[]),"uniform","standard","clarified","all"],k=>{
      const s=v[k].mean;
      return `<tr class="${[c.left,c.right].includes(k)?"active-route":""}">
        <td>${labels(k)}</td>${join(["ok","acceptance","onboarding","handoffs","anywrong"],field=>`<td>${pct(s[field])}</td>`)}
        <td>${s.writes.toFixed(2)}</td></tr>`;
    })}</tbody></table></div>
    <p class="caption">Each row uses the same 640 histories. A pass requires all 72 tests twice on that branch. A typed error is a wrong answer in an otherwise usable program. The random policy averages the three filing choices. The last row exceeds the one-pair limit. A lookup returns only the rules on the requested lines.</p>`);
  reset("queueTest");
  reset("queueWorld");
  const chosen=Object.entries(jobs).filter(([,j])=>{
    const ord=keys.map(k=>j.results[world][k]);
    const changes=new Set(ord.map(r=>r[0])).size>1;
    const blind=new Set(ord.filter(r=>!r[0]).map(r=>r[1])).size>1;
    return {all:true,both:changes,blind,uniform:!changes}[state.queueFilter];
  }).sort(([a],[b])=>a.localeCompare(b));
  if(!chosen.some(([id])=>id===state.queueId))state.queueId=chosen[0]?.[0]||"";
  const here=state.queueId;
  const job=jobs[here];
  const block=()=>{
    if(!job)return "<p class='empty'>No history meets this condition.</p>";
    const list=job[stage];
    const order=keys.map(k=>{
      const s=job.results[world][k];
      const methods=Object.entries(list).filter(([,a])=>a===k).map(([method])=>labels(method));
      const badges=methods.length?`<small>${methods.join(" · ")}</small>`:"";
      return `<tr class="${methods.length?"active":""}"><td>${labels(k)}${badges}</td>
       ${join(s.slice(2),x=>`<td>${x?"Pass":"Fail"}</td>`)}
       <td>${s[0]}</td><td>${s[1]?"Yes":"No"}</td></tr>`;
    });
    const message=stage==="upkeep"?`The July pair covers ${labels(job.prior).toLowerCase()}.`:"The store starts empty.";
    return `<p class="caption">${message} Each row shows the results if the earlier worker had chosen that action. Identical reader inputs use the same recorded response across alternatives.</p>
     <div class="tablewrap" role="region" tabindex="0" aria-label="One history under each available choice"><table id="queueJob">
       <thead><tr><th>Action</th><th>Acceptance</th><th>Onboarding</th><th>Handoffs</th><th>Reward</th><th>Typed error</th></tr></thead>
       <tbody>${order.join("")}</tbody></table></div>`;
  };
  into("detail",`<div class="signal-view"><div class="head"><h2>How often could the action matter?</h2></div>
   <p>Changing the action can change full success for <b>${risk.success_varies} of 640</b> customers. In <b>${risk.hidden_pair}</b>, two actions both fail yet only one produces a typed error. On ${risk.hidden_at_floor} of those, every action fails.</p>
   <div class="publicControls">${qMenu("queueFilter","Inspect",queueFilters)}
     ${chosen.length?`<label>Customer · ${chosen.length} matches<select id="queueId">${join(chosen,([k,r])=>opt(k,k+" · "+r.domain,here))}</select></label>`:""}
   </div>${block()}
   <button class="signal-jump" id="toPrices">Estimate the cost of checking a pair →</button></div>`);
  reset("queueFilter");
  if (job) reset("queueId");
  el("toPrices").onclick=()=>{
    state.view="cost";
    state.cost="review";
    state.reviewChoice=c.right;
    state.reviewStart=stage==="capture"?"capture":"retire";
    state.reviewExpiry=world==="partial"?100:0;
    render();
    el("reviewStart").focus();
  };
  remember("queue",test,world,here,state.queueFilter);
}

function queueFit(line,policy,period){
  const {fitted,curve,reruns,training,held_out}=policy;
  const k=fitted.choice;
  const names=a=>queueLabel(a);
  const panel=policy.test[k][period];
  const rate=a=>pct(panel.scores[a][1]/panel.scores[a][0]);
  const simulations=Object.values(reruns).reduce((n,x)=>n+x,0);
  into("summary",line+`<div class="date-lead"><div>
    <span class="eyebrow">Rule selected</span><h2>${names(k)}</h2><p>After 160 trials</p></div>
    <div><span class="eyebrow">All passed · held out</span><h2>${rate(k)}</h2><p>${rate("standard")} for the standard writer</p></div>
    <p class="explain">The same rule was selected on ${fixed(reruns[k]||0)} of ${fixed(simulations)} additional balanced draws on the same training customers.</p></div>
    <p class="caption">Each training customer in ${training.join(" and ")} contributes just one observed outcome. Assignment balances four actions across both timelines. The highest estimated reward wins after adding one success and one failure to each action. A rule is shared across all customers.</p>
    <div class="signal-view">
    <div class="head"><h2>What did the policy learn along the way?</h2></div>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Successes and counts at fixed checkpoints"><table class="date-table" id="curve">
    <thead><tr><th>Trials</th>${join(batches,a=>`<th>${names(a)}</th>`)}<th>Leader</th></tr></thead><tbody>
    ${join(["40","80","120","160"],t=>`<tr class="${t==="160"?"active-route":""}"><td>${t}</td>
      ${join(batches,a=>`<td>${curve[t].counts[a][1]} / ${curve[t].counts[a][0]}</td>`)}
       <td>${names(curve[t].choice)}</td></tr>`)}</tbody></table></div>
    <p class="caption">Raw successes and observations, before smoothing. The last row fixes the rule. Seeing every alternative during training would choose ${names(policy.training_reference.choice).toLowerCase()}. All other draws are sensitivity checks on the same assignments.</p>
    </div>`);
  into("detail",`<div class="signal-view"><h2>Test on six other domains</h2>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Held-out estimates"><table><thead>
     <tr><th>Compare the rule with</th><th>Baseline</th><th>Rule</th><th>Points</th><th>95% paired interval</th></tr>
     </thead><tbody>${join(["uniform","standard","handoffs"],a=>{
       const estimate=panel.versus[a].estimate;
       return `<tr><td>${names(a)}</td><td>${rate(a)}</td><td>${rate(k)}</td>
         <td>${pp(estimate.mean)}</td><td>${a===k?"Identical action":interval(estimate)}</td></tr>`;
     })}</tbody></table></div>
    <p class="caption">Held out · ${held_out.join(", ")}. Each domain has 80 customers. In the equal mixture we score both timelines on every customer with equal weight before computing a paired difference. The intervals condition on the fitted rule. A one-step policy can identify a folder to protect. It cannot write a note, verify a claim or choose a different action for an individual case.</p></div>`);
  remember("queue","learning",period);
}
