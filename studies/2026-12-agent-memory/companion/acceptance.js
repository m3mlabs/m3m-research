// A shared control generation earns at most half credit across the two receivers.
const unitTests={
  zero_mem:"Zero to informative example",
  plain_mem:"Add a linked example",
  zero_plain:"Remove the zero example",
  plain_index:"Add a worklog example",
  index_mem:"Move worklog example to m3m"
};
const unitModes={mean:"Both receivers",count:"Block count",amount:"Rounded amount"};
const unitLabels={
  plain:"No example",zero:"Zero in m3m",mem:"Example in m3m",index:"Example in worklog"
};

function unitPage(){
  const {unitTest:key,unitMode:world,unitOrder:order}=state;
  const {jobs,groups,routes}=db.acceptance;
  const group=groups[order];
  const [a,b]=key.split("_");
  const choices=[a,b];
  const selected=jobs.filter(j=>order==="all"||j.display===order);
  const e=group.pairs[key][world].estimate;
  const score=(j,k)=>{
    const code=j.cells[k];
    return world==="mean"?(+code[0]+ +code[1])/2:+code[world==="count"?0:1];
  };
  const difference=j=>score(j,b)-score(j,a);
  const rate=k=>(selected.reduce((v,j)=>v+score(j,k),0)*100/selected.length).toFixed(1)+"%";
  const pair=Object.entries(group.joint);
  intro("Accepted values · Qwen4","What can a single example tell us?",
    "The worklog tells the reader how to round. One customer wants the number of blocks. Another wants their value in the original unit. A past acceptance reveals which customer this is, unless the accepted input and output are both zero.");
  const question=(k,label,options,x)=>`<label>${label}<select id="${k}">${chooseValue(options,x)}</select></label>`;
  into("summary",`<div class="publicControls">
    ${question("unitTest","Compare",unitTests,key)}
    ${question("unitMode","Score",unitModes,world)}
    ${question("unitOrder","Order",orderNames,order)}</div>
    <div class="date-lead"><div><span class="eyebrow">Full pass rate</span>
      <h2 id="unitRate">${rate(a)} → ${rate(b)}</h2>
      <p>${unitLabels[a]} → ${unitLabels[b]}</p></div>
      <div><span class="eyebrow">${key==="zero_mem"&&order==="all"&&world==="mean"?"Primary":"Descriptive"} comparison</span>
        <h2 class="${tone(e.mean)}">${pp(e.mean)} points</h2><p>95% paired interval · ${interval(e)}</p></div>
      <p class="explain">${e.n} matched histories. ${e.gained} improved, ${e.lost} regressed and ${e.tied} tied.
      ${world==="mean"?"Both receivers have equal weight within each history.":"Scoring only the "+unitModes[world].toLowerCase()+" receiver."}</p>
    </div>
    <div tabindex="0" role="region" aria-label="How often both receivers got working code" class="tablewrap">
    <table class="date-table" id="unitTable"><thead><tr><th>Display</th><th>Both passed</th>
      <th>Count only</th><th>Amount only</th><th>Neither</th><th>Selected score</th></tr></thead>
      <tbody>${join(pair,([k,r])=>`<tr class="${choices.includes(k)?"active-route":""}">
        <td>${unitLabels[k]}</td>${join(["11","10","01","00"],d=>`<td>${r.cells[d]||0}</td>`)}
        <td>${rate(k)}</td></tr>`)}</tbody></table>
    </div><p class="caption">Histories by outcome. Each program must pass 72 tests twice. With no example or an all-zero example, both installations give the same request, so the same program is checked against both. A nonzero example changes only the accepted output between installations. The two generated programs can then both pass.</p>`);
  const filters={
    all:["All histories",()=>true],
    gain:["Higher score",j=>difference(j)>0],
    loss:["Lower score",j=>difference(j)<0],
    tie:["Same score",j=>!difference(j)],
    both:["Both passed after change",j=>j.cells[b]==="11"],
    same:["Identical second result on probe",j=>{
      const [x,y]=routes[b].map(p=>j.outcomes[p].wire);
      return x&&y&&JSON.stringify(x)===JSON.stringify(y);
    }],
    failed:["Neither passed after change",j=>j.cells[b]==="00"]
  };
  const parts=Object.entries(filters).map(([k,[title,f]])=>[k,title,selected.filter(f)]).filter(x=>x[2].length);
  if(!parts.some(x=>x[0]===state.unitFilter)) state.unitFilter="all";
  const cases=parts.find(x=>x[0]===state.unitFilter)[2];
  if(!cases.some(j=>j.id===state.unitId)) state.unitId=cases[0].id;
  into("detail",`<div class="publicControls"><h2>Change one accepted value</h2><label>Outcome<select id="unitFilter">
      ${join(parts,([k,name,g])=>opt(k,name+" · "+g.length,state.unitFilter))}</select></label></div>
      ${picker(cases,state.unitId,j=>j.id+" · "+j.account+" / "+j.domain)}
      <div class="reader date-study" id="unitJob"></div>`);
  for (const name of ["unitTest","unitMode","unitOrder","unitFilter"]) change(name,v=>{
    state[name]=v;
    if(name!=="unitFilter") state.unitFilter="all";
    handoffPage();el(name).focus({preventScroll:true});
  });
  function show(id) {
    state.unitId=id;
    remember("units",id,key,world,order,state.unitFilter);
    const item=cases.find(j=>j.id===id);
    const pretty=x=>safe(JSON.stringify(x,null,2));
    function card(k,i){
      const arm=routes[k][i],answer=item.outcomes[arm];
      const w=i?"amount":"count";
      const accepted=k==="zero"?item.examples.zero:k==="plain"?"No example supplied.":item.examples[w];
      const label=answer.passed[i]?"Pass":answer.wire?"Wrong values":programState[answer.result];
      const record=k==="mem"||k==="zero"?item.linked[k==="mem"?w:"zero"]:null;
      return `<div>
        <span class="eyebrow">${unitModes[w]} · ${answer.tokens[0]} in · ${answer.tokens[1]} out</span>
        <h3 class="${answer.passed[i]?"up":answer.result==="hold"?"other":"down"}">${label}</h3>
        <p>${safe(accepted)}</p>
        ${record?`<details><summary>Linked evidence</summary><pre>${safe(record)}</pre></details>`:""}
        <p>Expected</p><pre>${pretty(item.target[i])}</pre>
        <p>Observed</p>${answer.wire?`<pre>${pretty(answer.wire)}</pre>`:"<p>No stable, well-typed answer.</p>"}
      </div>`;
    }
    into("unitJob",`<div class="band"><h3>${safe(item.account)} · ${safe(item.domain)}</h3>
       <span>${orderNames[item.display]}</span></div>
       <p>Test ${item.probe} · <code>${safe(item.source)}</code> = ${item.observed[item.source]}.
       Round ${item.direction} in blocks of ${item.block}. Both installations require the other field to be identical.
       The verdict above each output covers <b>all 72 tests</b>.</p>
       <details><summary>Both decisions and this test input</summary>
       <pre>${safe(item.rules.join("\n"))}</pre><pre>${pretty(item.observed)}</pre></details>
       ${join(choices,k=>`<h3>${unitLabels[k]} · ${routes[k][0]===routes[k][1]?"one shared program":"two programs"}</h3>
          <div class="audit">${card(k,0)}${card(k,1)}</div>`)}`);
  }
  bindPicker(cases,show);show(state.unitId);
}
