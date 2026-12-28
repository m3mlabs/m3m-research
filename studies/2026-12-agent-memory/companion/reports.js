// Units are distinct reported choices. Later edits can qualify for several readings.
const reportGroups={
  all:["All choices",()=>true],
  reason:["Stated a reason",r=>r.has_reason],
  gap:["Reason not located elsewhere",r=>r.has_reason&&!r.original_why],
  revisit:["Observed again",r=>r.events.length],
  missing:["Revisited without a second reason",r=>r.events.length&&r.has_reason&&!r.original_why],
  landed:["Fully implemented",r=>r.site],
  rejected:["Could not register",r=>r.site&&r.site.status!=="confirmed"],
  amend:["Advice needed revision",r=>r.site?.amend],
  bug:["Implementation departed",r=>r.events.some(e=>e.action==="^")],
};
const watchNames={
  file:"Review every file edit",literal:"Line copy count changes",near:"Within three lines",
  fresh:"New m3m warnings",drift:"Repeat all m3m warnings",days30:"Repeat after 30 days",
  repeat_words:"Repeat on shared words",shown:"Act on every displayed warning",
  trigger:"Show fresh alerts after maintenance",
};
const entryLink=(h,s)=>`<a rel="noreferrer" target="_blank" href="${safe(h)}">${safe(s)} ↗</a>`;
const reportKind=e=>({"!":"Amend advice","?":"Possible change","^":"Code conflict"}[e.action]||
  {C:"Carry forward",B:"Qualify",R:"Reverse"}[e.kind]||"No clear policy change");
const wordCount=(n,item)=>fixed(n)+" "+item+(n===1?"":"s");
const notice=(value,label)=>`<div><b>${fixed(value)}</b><span>${label}</span></div>`;

function readOpportunity(cases) {
  const all=cases.flatMap(r=>r.events);
  if(!all.length) return;
  const subset=cases.filter(r=>r.events.length).map(r=>r.events[0]);
  el("summary").insertAdjacentHTML("beforeend",`<details id="readCompare" class="signal-view">
    <summary>Did an ordinary read return the same statement?</summary>
    <div class="later-filter">
      <label for="readScope">Count</label><select id="readScope">
        <option value="all">Every later action</option><option value="first">First action per choice</option></select>
      <label for="readMode">File access</label><select id="readMode">
        <option value="local">Up to three regions</option><option value="first">First region</option>
        <option value="full">Entire file</option><option value="control">Distant control</option></select>
      <label for="readLead">Top five should find</label><select id="readLead">
        <option value="combined">Same change</option><option value="combined_exact">Same message</option></select>
    </div>
    <div id="readScores" aria-live="polite"></div>
    <p class="caption">On a copy before each edit we simulated Bash reads through both m3m adapters. We also asked for an explicit lookup on the same ranges. Each full return includes the source reference. A suggestion offers a lookup without returning the whole statement. “Extra” counts full returns missing from the first five combined results. Broken means the recorded location failed to resolve.</p>
    <p class="caption">The regions use the actual edit. The control has the width of the first region at the opposite end of the same file, where it fits. We count everyone, including unregistered and retired links. Only eligible probes appear under “Tried”. Nobody chose to read these lines as part of a repair.</p>
    </details>`);
  const run=()=>{
    const rows=el("readScope").value==="all"?all:subset;
    const lead=el("readLead").value;
    const successful=r=>r[lead]>0&&r[lead]<=5;
    const side=(k,name)=>{
      const line=(c,what)=>{
        const flag=r=>r.returns[k][c+"_"+el("readMode").value];
        const tried=rows.filter(r=>flag(r)!=null);
        const yes=tried.filter(r=>flag(r)===1);
        const hint=tried.filter(r=>flag(r)===-1);
        return `<tr><td>${name}</td><td>${what}</td><td>${tried.length}</td>
          <td>${yes.length}</td><td>${c==="lookup"?"—":hint.length}</td>
          <td>${yes.filter(r=>!successful(r)).length}</td>
          <td>${yes.filter(r=>r[k+"_resolution"]==="broken").length}</td></tr>`;
      };
      return line("codex","Codex")+line("claude-code","Claude Code")+line("lookup","Lookup");
    };
    into("readScores",`<p class="explain">The five combined hits reached the selected target for ${rows.filter(successful).length} of ${rows.length} actions.</p>
     <div class="tablewrap" tabindex="0" role="region" aria-label="Full statements returned at later actions">
       <table><thead><tr><th>Store</th><th>Route</th><th>Tried</th><th>Full</th><th>Suggestion</th><th>Extra</th><th>Broken</th></tr></thead>
       <tbody>${side("old","Fixed")}${side("new","Maintained")}</tbody></table></div>`);
  };
  for(const id of ["readScope","readMode","readLead"]) change(id,run);
  run();
}

function hookEntries(c,href) {
  const label=(r,k)=>({1:"Full",0:"No full return","-1":"Suggestion"})[r[k]]||"—";
  const entry=(e,k)=>{
    const values=e.returns[k];
    const lens=(mode)=>join(["codex","claude-code","lookup"],cli=>`<td>${label(values,cli+"_"+mode)}</td>`);
    return `<tr><td>${href(e.rev,e.rev.slice(0,8))}</td><td>${k==="old"?"Fixed":"Maintained"}</td>
    ${lens("local")}${lens("full")}</tr>`;
  };
  return `<details id="readDetail" class="signal-view"><summary>What came back on the same reads?</summary>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Automatic and explicit returns at each edit">
       <table><thead><tr><th>Action</th><th>Store</th><th colspan="3">Regions</th><th colspan="3">Entire file</th></tr>
         <tr><th></th><th></th>${["Regions","File"].map(()=>"<th>Codex</th><th>Claude</th><th>Lookup</th>").join("")}</tr></thead>
         <tbody>${join(c.events,e=>entry(e,"old")+entry(e,"new"))}</tbody></table></div>
    <p class="caption">The first two columns in each group use the output of the m3m read adapter for that client. A dash indicates no active probe. Lookup is an explicit query. We simulated the reads with the same file contents.</p></details>`;
}

function reportsPage(){
  const warnings=state.reportMode==="warnings";
  const source=db.reports.jobs.filter(r=>!warnings||r.site);
  const group=k=>source.filter(reportGroups[k][1]);
  if(!group(state.decisionSubset).length) state.decisionSubset="all";
  const cases=group(state.decisionSubset);
  const policy=state.watchPolicy;
  const visits=cases.flatMap(r=>r.edits);
  const records=visits.filter(e=>e[policy]);
  const count=key=>records.filter(e=>e.action===key).length;
  const flow=["shown","trigger"].includes(policy);
  intro("Public history","Where did the reason survive?",
    "Developers described choices made in another conversation. See what a team could recover elsewhere and when the original advice would need revision.");
  const later=cases.filter(c=>c.events.length);
  const reasons=cases.filter(c=>c.has_reason);
  const why=k=>reasons.filter(r=>r[k]).length;
  const credit=k=>later.filter(c=>c.events[0][k]>0&&c.events[0][k]<=5).length;
  const outside=k=>later.filter(c=>c.events[0][k]&&!(c.events[0].combined>0&&c.events[0].combined<=5)).length;
  const coverage=db.reports.access ? ` Where none of the five led to the change, whole-file lookup returned ${wordCount(outside("old_whole"),"statement")} and a narrower query returned ${outside("old_region")}. These counts use the original store.` : "";
  const summary=warnings ? `
    <div class="chain citationScores" id="warningStats">${notice(records.length,"Reviews")}
    ${notice(count("!"),"Of "+wordCount(visits.filter(e=>e.action==="!").length,"advice change"))}
    ${notice(count("^"),"Of "+wordCount(visits.filter(e=>e.action==="^").length,"code conflict"))}
    ${notice(flow?visits.reduce((n,e)=>n+e.writes,0):0,"Maintenance writes")}</div>
    <p class="explain">Each review concerns one record on one edit, through its first clear amendment. ${flow?"We chose when to act with the whole history in view. Replacing a link also required confirmation.":"The original records stay fixed. A text comparison can watch a line even when m3m declined it."} ${policy==="trigger"?"We hide repeats and retain all actions taken after seeing them.":""} Code conflicts were noticed during the reading. Others may have gone undetected.</p>` :
   `<div class="chain citationScores" id="reasonStats">
     ${notice(reasons.length,"Gave a reason")}${notice(why("change_why"),"Reason in the change")}
     ${notice(why("wide_why"),"With wider search")}${notice(why("original_why"),"With added history")}</div>
     <p class="explain">We withheld each report, searched for the same explanation and added missing pull requests and branch history. We knew the claim. ${later.length?`Then we restored the reports. At the first later action on ${wordCount(later.length,"choice")}, five combined search results led to ${wordCount(credit("combined"),"change")} and displayed ${wordCount(credit("combined_exact"),"original message")}.${coverage}`:"We found no later action in this selection."}</p>`;
  into("summary",`
   <div class="tabs">
    <button data-report-view="trace" aria-pressed="${!warnings}">Reconstruct the choice</button>
    <button data-report-view="warnings" aria-pressed="${warnings}">Review later edits</button>
   </div>
   <div class="publicControls">
     <label>Choices<select id="reportGroup">${join(Object.entries(reportGroups),([k,[v]])=>group(k).length?opt(k,v+" · "+group(k).length,state.decisionSubset):"")}</select></label>
     ${warnings?`<label>Review policy<select id="watchPolicy">${join(Object.entries(watchNames),([k,v])=>opt(k,v,policy))}</select></label>`:""}
   </div>${summary}
   <details><summary>What this replay can tell us</summary>
     <p class="explain">We recovered 55 choices from public reports. Only 37 fully landed. Of those, 33 accepted a one-line registration. We used isolated stores with a single researcher-written record each. We read summaries of 1,928 edits to the original paths and expanded uncertain cases. Some actions elsewhere remained invisible. We count repeats until each decision’s first firm change. We did no new writing after retiring a record.</p>
     <p class="explain">The historical search uses the later patch as the query. It combines Git messages, patch text, file recency and earlier discussions. Each hit can lead to other messages on the same assignment. For a linked statement we queried the whole file or ten lines either side of the first affected line in each of up to three hunks. These are opportunities to see a statement. We cannot tell which contributor relied on it.</p>
   </details>`);
  if(!warnings) readOpportunity(cases);
  if(!cases.some(r=>r.id===state.reportID)) state.reportID=cases[0].id;
  const demos=[["1655","Fedora"],["465","Helm"],["773","Wheel"],["1337","Swift"],["1539","SDK"]];
  into("detail",`<div class="head"><h2>Read the history</h2>
     <div class="tabs">${join(demos,([n,v])=>`<button data-trail="${n}">${v}</button>`)}</div></div>
     ${picker(cases,state.reportID,r=>r.project+" · "+r.day+" · "+r.id)}
     <section class="reader cite-pair" id="reportDetail" aria-label="Selected decision"></section>
     <p class="caption">Dates refer to integrations on the main branch. The source links open public pages online. An AI assessor made the judgments. An unresolved case may have an answer elsewhere.</p>`);
  const redraw=k=>{historyPage();document.querySelector(k).focus({preventScroll:true});};
  change("reportGroup",v=>{state.decisionSubset=v;redraw("#reportGroup");});
  if(warnings) change("watchPolicy",v=>{state.watchPolicy=v;redraw("#watchPolicy");});
  click("[data-report-view]",b=>{state.reportMode=b.dataset.reportView;redraw('[data-report-view][aria-pressed="true"]');});
  click("[data-trail]",b=>{state.reportID=b.dataset.trail;state.decisionSubset="all";redraw("#pick");});
  const show=id=>{
    state.reportID=id;
    remember("outside",id,state.reportMode,state.decisionSubset,policy);
    reportDetail(cases.find(c=>c.id===id),warnings,policy);
  };
  bindPicker(cases,show);
  show(state.reportID);
}

function reportDetail(c,warnings,policy){
  const heading={L:"Fully implemented",W:"Partial",O:"Contrary choice",N:"Inapplicable",U:"Unresolved"}[c.land];
  const site=c.site;
  const href=(rev,label)=>entryLink("https://github.com/"+c.project+"/commit/"+rev,label);
  const head=`<div class="band"><h3>${safe(c.project)} · ${c.day}</h3><span class="eyebrow">Record ${c.id}</span></div>
   <div class="audit"><div><span class="eyebrow">What was reported</span><strong>${safe(c.claim)}</strong>
    <p>${c.has_reason?safe(c.reason):"No separate reason stated."}</p>
    ${entryLink(c.url,c.source==="git"?"Commit message":"Discussion")}</div>
    <div><span class="eyebrow">At integration</span><strong>${heading}</strong>
    <p>${safe(c.assessment)}</p>${href(c.landing,c.landing.slice(0,10))}</div></div>`;
  const what=!c.has_reason?"No reason to check":c.change_why?"Reason in the change":
    c.wide_why?"Reason found by searching":c.original_why?"Reason in the expanded archive":"Reason not located elsewhere";
  const external=c.leads?`<details><summary>Follow the ticket linked in the code</summary>
    <p class="explain">${c.id==="1655"?"The upstream discussion credits the glibc update but leaves the version rule and expected download saving to the project. The link was still in the original file before the first two of six observed changes.":"These reports concerned uploads more generally. The link was present before the one observed action. That change removed both the setting and the reference."}</p>
    ${join(c.leads,t=>`<p class="explain">${entryLink(t.url,t.date)} &nbsp; ${safe(t.text)}</p>`)}
  </details>`:"";
  const other=`<h3>What else did we find?</h3><div class="audit">
   <div><span class="eyebrow">Withhold the report</span><strong>${what}</strong>
   <p>${c.original_choice?"The choice was also recorded elsewhere.":"We did not locate the same choice elsewhere."}
   ${safe(c.detail)}</p></div>
   <div><span class="eyebrow">After integration</span>
   <strong>${c.events.length?wordCount(c.events.length,"observed action"):"No further action identified"}</strong>
   <p>${safe(c.follow)}${c.id==="183"?" In a second reading we left the reason open. The later check for rank only required installation.":""}</p></div></div>${external}`;
  const registration=site?`<p class="explain"><b>${ {confirmed:"Linked on one line",refused:"Registration refused",no_site:"No line available"}[site.status]}</b>
   · ${wordCount(site.visits,"later edit")} to this path · <code>${safe(site.path)}${site.line?":"+site.line:""}</code></p>`:
   "<p class='caption'>We attempted a link only where the entire choice landed.</p>";
  const rank=v=>v>0?fixed(v):"—";
  function searches(){
    if(!c.events.length) return "";
    const lookup=(e,arm)=>{
      if(!db.reports.access) return "";
      const hit=arm=>e[arm+"_region"]?(e[arm+"_resolution"]==="broken"?"Broken":"Resolved"):e[arm+"_whole"]?"File only":"Absent";
      return !site?"Outside study":!e.file?"Other path":!e.registered?"Unlinked":
        arm==="new"&&e.state==="retired"?"Retired":hit(arm);
    };
    return `<h3>With the original message back in the archive</h3>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Access at each later edit"><table>
      <thead><tr><th>Later change</th><th>Days</th><th>Judgment</th><th>Change rank</th><th>Message rank</th>${db.reports.access?"<th>Fixed link</th><th>Maintained link</th>":""}</tr></thead>
      <tbody>${join(c.events,e=>`<tr><td>${href(e.rev,e.rev.slice(0,8))}</td><td>${fixed(e.days)}</td>
        <td>${reportKind(e)}</td><td>${rank(e.combined)}</td><td>${rank(e.combined_exact)}</td>
        ${db.reports.access?"<td>"+lookup(e,"old")+"</td><td>"+lookup(e,"new")+"</td>":""}</tr>`)}</tbody>
    </table></div>
    <p class="caption">Lower ranks are better. A dash means no ranked item. The change can lead to the right discussion even when its top comment is different. ${db.reports.access?"Resolved and Broken both mean a regional lookup returned the statement. A broken location makes it hard to know which lines still apply. File only requires a broader query.":""}</p>
    <details><summary>Compare the four search lists</summary>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Position in each list"><table>
        <thead><tr><th>Change</th><th>Recent file history</th><th>Git messages</th><th>Patch text</th><th>Discussion</th></tr></thead>
        <tbody>${join(c.events,e=>`<tr><td>${safe(e.rev.slice(0,8))}</td><td>${rank(e.paths)}</td><td>${rank(e.git)}</td><td>${rank(e.patch)}</td><td>${c.source==="git"?"Outside list":rank(e.talk)}</td></tr>`)}</tbody>
      </table></div>
      <p class="caption">Git lists rank the original integration. Discussion ranks the exact message. For some reports these are different targets. We merged results by change, keeping each change’s highest ranked discussion hit.</p>
    </details>`;
  }
  function queue(){
    const seen=c.edits.filter(e=>e[policy]).length;
    const focus=c.edits.filter(e=>e.kind||e.fresh||e.op==="replace"||e.op==="confirm");
    const reason=e=>e.why?`<p>${safe(e.why)}</p>`:"";
    const flow=policy==="trigger"||policy==="shown";
    const label=e=>({open:"Leave open",retire:"Retire",replace:"Move and confirm",confirm:"Confirm"}[e.op]||"No write");
    return `<h3>${wordCount(seen,"review")} over ${wordCount(c.edits.length,"observed edit")}</h3>
    <p class="caption">Includes known actions elsewhere. The list below shows decisions, first warnings and maintenance writes, through the first firm amendment. Routine repeats still count above.</p>
    <ol class="notice-trail">${join(focus,e=>`<li data-shown="${e[policy]}">
       <div>${href(e.rev,"Day "+fixed(e.days))}<span>${e.file?"File edit "+e.index:"Other path"}</span></div>
       <div><b>${reportKind(e)}</b> · ${e[policy]?"Review":"No prompt"}
       ${flow?`<span>${label(e)}${e.writes?" · "+e.writes+(e.writes===1?" write":" writes"):""}</span>${reason(e)}`:e.fresh?"<span>New warning</span>":""}</div></li>`)}</ol>
       ${!focus.length?'<p class="explain">No entries met those conditions.</p>':""}`;
  }
  into("reportDetail",head+registration+(warnings?queue()+other:other+searches()+(c.events.length?hookEntries(c,href):"")));
}
