// Link the selected baseline to its own delayed releases. No outcome-based choice of action.
const reviewStarts = {leave:"Keep stale guidance",retire:"Retire it for free",capture:"Start empty"};
const reviewLabels = {
  renew:"Renew the same folder",clear:"Retire without replacement",standard:"Standard writer",clarified:"Clarified writer",
  uniform:"Random folder",acceptance:"Protect acceptance",onboarding:"Protect onboarding",handoffs:"Protect handoffs",
  all:"Cover all three"
};
const reviewSteps = {
  renew:"Replace both old rules with their current versions at the same lines.",
  clear:"Remove the old pair and make no submission.",
  standard:"Let Qwen4 choose from a menu. The instructions say a desk handoff can disappear.",
  clarified:"Add one sentence naming which folder has short retention.",
  uniform:"Average the results of protecting each of the three folders, with equal weights.",
  acceptance:"Always keep the two rules from acceptance. Both remain searchable.",
  onboarding:"Always keep the two rules from onboarding. Both remain searchable.",
  handoffs:"Keep the two rules in the only folder exposed to expiry.",
  all:"A reference outside the review limit. Pay for three pairs and use field-specific lookups."
};
const expiryRates = {0:"0% · all current",5:"5%",25:"25%",50:"50%",100:"100% · all lapsed"};
const errorCharges = {0:"No extra penalty",1:"One completion",5:"Five completions"};
const setValues = {50000:"50,000 units",200000:"200,000 units"};
function reviewMenu(start) {
  return Object.fromEntries(Object.entries(reviewLabels).filter(([k])=>
    (k!=="clear"||start==="leave") && (k!=="renew"||start!=="capture")));
}
function reviewCost(){
  intro("Three teams · Qwen4","How much can the review cost?",
    "The writer can send one folder to a reviewer. The reviewer copies two current rules to the right lines. Later, three teams write code against the same six approvals. A complete set requires every team to pass.");
  const before=state.reviewStart, options=reviewMenu(before);
  if(!Object.hasOwn(options,state.reviewChoice)) state.reviewChoice=before==="capture"?"handoffs":"renew";
  const stage=before==="capture"?"capture":"upkeep";
  const policy=state.reviewChoice;
  const base=before==="leave"?"existing":"clear";
  const control=(k,name,map)=>`<label class="dial">${name}<select id="${k}">${chooseValue(map,String(state[k]))}</select></label>`;
  into("costModel",`<div class="kitchen"><div class="risk-controls">
    ${control("reviewStart","Compared with",reviewStarts)}
    ${control("reviewChoice","Check policy",options)}
    ${control("reviewExpiry","Customers who lose two approvals",expiryRates)}
    ${control("reviewValue","Value of a complete set",setValues)}
    ${control("reviewPenalty","Extra cost if any team submits a typed error",errorCharges)}
    </div><div class="risk-net"><span class="eyebrow">Remaining budget per customer</span>
       <div id="reviewQuote" aria-live="polite"></div></div></div>`);
  into("detail",`<div id="priceTable" class="signal-view"></div>
    <p class="caption">All 640 customers have results on both timelines. We vary the assumed share of customers whose handoffs folder lost the two October approvals. In that case July’s rules are still searchable. The other two folders always return October. Earlier rewards and the learning test keep their own weights.</p>
    <p class="caption">An input token counts as one unit and an output token as five. We count both menu orders when a model chooses. A fixed rule has no model selection cost. A cost of zero for closing an old record favors retirement. No market price, loss probability or human review fee was measured.</p>`);
  function update(){
    const v=state.reviewValue, penalty=state.reviewPenalty, q=state.reviewExpiry;
    remember("costs","review",before,policy,q,v,penalty);
    const {panels,prices}=db.advisor;
    const money=x=>(x>=.5?"+":"")+fixed(Math.abs(x)<.5?0:x);
    const amount=x=>x===null?"—":money(x);
    const stats=(k,e,field)=>{
      const point=timeline=>panels[stage+"_"+timeline].values[k].mean[field];
      return ((100-e)*point("complete")+e*point("partial"))/100;
    };
    const quote=e=>prices[[before,policy,e,penalty,v].join("/")];
    const [net,lo,hi,unit,low,high,folds]=quote(q);
    const start=k=>stats(base,q,k), changed=k=>stats(policy,q,k);
    const signed=(k,weight)=>money((changed(k)-start(k))*weight);
    const read=x=>x("read_in")+5*x("out");
    const paid=changed("writes");
    const volume=paid===1?"one pair per customer":`${paid.toFixed(2)} pairs per customer on average`;
    const submitted=paid===0?"This action commissions no new pair.":`At ${volume}, the ${net<0?"shortfall":"margin"} is <b>${fixed(Math.abs(unit))}</b> per submitted pair.`;
    into("reviewQuote",`<div class="amount ${tone(net)}">${money(net)}</div>
       <span>fresh input token equivalents</span>
       <div class="tablewrap"><table class="risk-rows"><thead><tr><th>Outcome</th><th>Before</th><th>After</th><th>Value</th></tr></thead>
        <tbody>${join([
          ["All pass",pct(start("ok")),pct(changed("ok")),signed("ok",v)],
          ["Any typed error",pct(start("anywrong")),pct(changed("anywrong")),signed("anywrong",-penalty*v)],
          ["Reader units",fixed(read(start)),fixed(read(changed)),money(read(start)-read(changed))],
          ["Writer units",fixed(start("ask")),fixed(changed("ask")),signed("ask",-1)]
        ],([k,a,b,c])=>`<tr><td>${k}</td><td>${a}</td><td>${b}</td><td>${c}</td></tr>`)}</tbody></table></div>
       <p class="explain"><b>${options[policy]}.</b> ${reviewSteps[policy]} ${submitted}</p>
       <p class="caption">Omitting one of eight domains at a time gives ${money(lo)} to ${money(hi)} units per customer. ${folds?`The ${folds} subsets with submissions give ${amount(low)} to ${amount(high)} per pair.`:""} This range checks sensitivity to the task mix.</p>`);
    into("priceTable",`<div class="head"><h2>What if more approvals disappear?</h2></div>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Budget at five expiry rates"><table class="date-table risk-rows">
       <thead><tr><th>Loss share</th><th>Complete sets <small>Change in points</small></th>
       <th>Any typed error <small>Change in points</small></th><th>Budget per customer</th><th>Budget per pair</th></tr></thead>
       <tbody>${join(Object.keys(expiryRates),e=>{
         const [total,,,each]=quote(e);
         const delta=k=>pp(stats(policy,e,k)-stats(base,e,k));
         return `<tr data-price="${e}" class="${+e===q?"active-route":""}"><td>${e}%</td><td>${delta("ok")}</td><td>${delta("anywrong")}</td><td>${money(total)}</td><td>${amount(each)}</td></tr>`;
       })}</tbody></table></div>
      <p class="caption">The set earns credit only when all three programs pass. An error in any program with the right output types triggers one additional charge, regardless of the other two programs. A negative budget is a shortfall before any review cost.</p>`);
  }
  const reset=k=>change(k,value=>{
    state[k]=value;
    reviewCost();
    el(k).focus({preventScroll:true});
  });
  reset("reviewChoice");
  reset("reviewStart");
  for (const k of ["reviewExpiry","reviewValue","reviewPenalty"]) change(k,v=>{state[k]=Number(v);update();});
  update();
}
