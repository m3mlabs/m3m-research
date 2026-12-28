// Cases are pairs, but the headline counts distinct later openings.
function releaseAuthorPage() {
  const {cases,author,reach}=db.authors;
  const { common, unchanged, sample }=author;
  const visits={issue:"Search from new issue",edit:"Eventual edit locations"};
  const delivery={lookup:"Explicit line lookup",read:"Automatic on reading",full:"Whole-file lookup"};
  const sites={chosen:"Writer’s location",first:"First location in file order"};
  const tasks={preserve:"Preserve an earlier choice",revise:"Revisit an earlier choice"};
  const label = {save:"Valid note",skip:"Abstained",no_site:"No site",missing:"Missing",withheld:"Withheld",
    format:"Invalid format",site:"Invalid site",capped:"Output limit"};
  const task=state.writeTask||"preserve", method=state.probeMethod||"issue";
  const side=state.probeLocation||"chosen", channel=state.probeChannel||"lookup";
  const uncertain=author.observed<author.scheduled;
  const path=(s)=>[s,method,channel].join("_");
  const key=path(side);
  const group=cases.filter(r=>r.task===task);
  const uniq=(list,k="id")=>new Set(list.map(r=>r[k])).size;
  const fit=(r)=>r.strict && r[key];
  const ok=group.filter(fit);
  const transfer=reach[key];
  const roll=(k)=>cases.filter(r=>r.task===k).length;
  const introText = uncertain ?
    `Only ${author.observed} of ${author.scheduled} writers returned. Missing writers left no record in this partial replay.` :
    "The calendar includes 31 changes without a site and 23 withheld packets. They left no record.";
  intro("Decisions across assignments","What did the earlier writer anticipate?",
    "At integration Opus could save one note or skip. Later, the same 952 assignments opened with their historical code. We replayed m3m at searched locations. No agent attempted a repair from these returns.");
  const pick=(id,name,options,v) => `<label for="${id}">${name}</label><select id="${id}">
    ${join(Object.entries(options),([value,word])=>opt(value,word,v))}</select>`;
  const total=(f)=>sample[f] || {};
  const count=total("status").save || 0, good=total("grades").supported || 0;
  const comparison=(desc,x) => `<tr><td>${desc}</td><td>${x.n}</td><td>${x.old}</td><td>${x.new}</td>
    <td>${x.both}</td><td>${x.same_place}</td></tr>`;
  const stages=[
    ["Decision identified",()=>true],["Valid note",r=>r.saved],["All claims supported",r=>r.supported],
    ["Also states this choice",r=>r.strict],["Also registered",r=>r.strict && r[side][0]],
    ["Also returned in full",fit],["Also beyond ordinary leads",r=>fit(r)&&r.incremental]
  ];
  const stage=([name,test])=>{
    const g=group.filter(test);
    return `<tr><td>${name}</td><td>${uniq(g,"earlier")}</td><td>${g.length}</td><td>${uniq(g)}</td></tr>`;
  };
  const pairCount=(g)=>`<b>${uniq(g)} / 952</b> openings · ${g.length} pairs`;
  const route=(loc)=>{
    const g=group.filter(r=>r.strict&&r[path(loc)]);
    const b=group.filter(r=>r.strict&&r[path(loc==="chosen"?"first":"chosen")]);
    const rival=new Set(b.map(r=>r.id));
    return `<tr class="${loc===side?"active":""}"><td>${sites[loc]}</td><td>${uniq(g)}</td>
      <td>${uniq(g.filter(r=>!rival.has(r.id)))}</td><td>${g.length}</td><td>${g.filter(r=>r[loc][2]).length}</td></tr>`;
  };
  const outcome = task==="preserve" ?
    `A fully supported note stated an earlier rule to keep and returned on <strong>${uniq(ok)} of 952 openings</strong>.` :
    `On <strong>${uniq(ok)} of 952 openings</strong> a fully supported note about an earlier rule returned when that rule needed reconsideration. An accurate statement can still need a date or an exception.`;
  const code=ok.filter(r=>r.trace.source==="code");
  const visible=code.filter(r=>r.trace[method].visible);
  const gaps=ok.filter(r=>r.incremental);
  const known=new Set(group.filter(r=>!r.incremental).map(r=>r.id));
  const repeated=r=>r.trace.isolated?.far?.[1] && r.chosen_issue_lookup;
  const local=side==="chosen" && method==="issue" && channel==="lookup";
  const far=local && ok.length ? `Of ${ok.length} qualifying pairs, ${ok.filter(repeated).length} also returned in a nonoverlapping window at the far end of the file.${task==="preserve"?" On all 29, m3m could no longer resolve the original link unambiguously.":""}` : "";
  const routeUse=`<details id="openingLines" class="signal-view"><summary>What was already in view?</summary>
    <p class="explain">Of ${ok.length} qualifying pairs, ${code.length} had support in the opening code. The requested excerpts showed a cited line in ${visible.length} of those. The other evidence came from the request or its discussion.</p>
    <p class="explain">The short historical search missed ${gaps.length} of the qualifying sources across ${uniq(gaps)} jobs. On ${uniq(gaps.filter(r=>!known.has(r.id)))} jobs it had no lead for any known choice in this category. ${far}</p>
    <p class="caption">The excerpts use the locations selected above. Historical search always starts from the issue. Visibility counts only matching lines from the prior assessment. A reader could find other evidence or ignore a returned note.</p></details>`;
  into("summary",`<p class="explain">${introText} The audit linked ${roll("preserve")} pairs about choices to preserve and ${roll("revise")} about choices to revisit. One opening can need several decisions.</p>
    <details id="authorContext" class="signal-view"><summary>Were the two writers equally likely to save?</summary>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Two release writers"><table>
      <thead><tr><th>Eligible releases</th><th>Compared</th><th>Qwen4</th><th>Opus</th><th>Both saved</th><th>Same site</th></tr></thead>
      <tbody>${comparison("Common releases",common)}${comparison("Unchanged inputs",unchanged)}</tbody></table></div>
    <p class="caption">We gave both writers the same instruction and shuffled menu. The second run screened 23 packets and masked details in 713 others. The models also differed in client, tokenization and output allowance. Both were asked about saving. This comparison cannot measure spontaneous behavior.</p>
    <p class="explain">A separate fixed sample covered ${sample.n} integrations. Opus gave ${count} valid notes in that sample. A masked review found all material claims supported in ${good}. The issue pairs below were selected because we had identified a dependency. They answer a different question.</p></details>
    <details id="filing" class="signal-view"><summary>Did the writers pick the right releases?</summary>
      <p class="explain">Give credit for any valid note on a release that later mattered. How often would filing the same number of notes in each project at random cover as many releases? The wording and the return of the note play no part in this test.</p>
      <div class="later-filter">
        ${pick("filingJobs","Next openings",{"1":"One","5":"Five","10":"Ten"},"5")}
        ${pick("filingTask","What had to happen?",tasks,task)}
      </div>
      <div id="filingResults" aria-live="polite"></div>
    </details>
    <div class="later-filter">
      ${pick("writeTask","Later job",tasks,task)}${pick("probeMethod","Location",visits,method)}
      ${pick("probeLocation","Attachment",sites,side)}${pick("probeChannel","Return",delivery,channel)}
    </div>
    <p class="explain" style="margin-top:15px">${outcome} ${method==="edit"?"These locations use hindsight.":"Only the issue determined which locations to inspect."}</p>
    <div class="signal-view" id="authorPipeline">
      <div class="tablewrap" tabindex="0" role="region" aria-label="Cumulative coverage"><table>
        <thead><tr><th>Requirements so far</th><th>Earlier releases</th><th>Pairs</th><th>Later jobs</th></tr></thead>
        <tbody>${join(stages,stage)}</tbody></table></div>
      <p class="caption">Each step keeps only pairs that passed every earlier step. A lead is a reference to the earlier release, even if it gives no reason. Ordinary leads combine discussion search, references, attribution and recent history. One extra pair need not add a whole job. Coverage is limited to decisions identified in the study.</p></div>
    ${routeUse}
    <details id="whereAuthor" class="signal-view"><summary>How much did location matter?</summary>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Two site policies"><table>
      <thead><tr><th>Same text</th><th>Openings</th><th>Only here</th><th>Pairs</th><th>With drift</th></tr></thead>
      <tbody>${route("chosen")}${route("first")}</tbody></table></div>
      <p class="caption">The two portfolios stored identical words on independently replayed histories. A later opening counts once when any note passed the full content and return criteria. Drift concerns change to the linked lines. It cannot tell us whether the rule changed.</p>
      <p class="explain">Across all subjects this route returned ${fixed(transfer.retrieved.pairs)} pairs, including ${fixed(transfer.unassessed.pairs)} with no relevance judgment. If every unassessed return supplied a supported rule to preserve, coverage for preservation could reach ${transfer.if_all} of 952 openings. The known count is ${transfer.known}.</p></details>`);
  const filing = () => {
    const horizon=el("filingJobs").value, type=el("filingTask").value;
    const group = db.authors.budgets.filter(x=>x.target===type&&x.horizon===horizon);
    const pool = db.authors.routes.filter(x=>x.horizon===horizon);
    const lookup=(list,key,who)=>list.find(r=>r.target===key&&r.writer===who);
    const sets=[
      ["All known needs",group,type],
      ["Any file lead",pool.filter(x=>x.route==="union"),"union_"+type],
      ["Line lookup",pool,"lookup_"+type],
      ["Beyond short search",pool,"extra_"+type]
    ];
    const row=([desc,list,key])=>{
      const cell=who=>{
        const r=lookup(list,key,who);
        return `<td>${r.actual}</td><td>${Number(r.random).toFixed(1)} (${r.lower}–${r.upper})</td>`;
      };
      return `<tr><td>${desc}</td><td>${lookup(list,key,"opus").positive}</td>${cell("opus")}${cell("qwen")}</tr>`;
    };
    const o=lookup(group,type,"opus"), q=lookup(group,type,"qwen");
    into("filingResults",`<p class="explain">Of ${o.n} earlier releases with this much follow-up, Opus filed on ${o.saved} and Qwen4 on ${q.saved}. Each count below measures releases with at least one later need. Each draw keeps the writer’s own volume fixed.</p>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Equal filing volume"><table>
        <thead><tr><th>Source of evidence</th><th>Known</th><th>Opus</th><th>Expected (95% range)</th><th>Qwen4</th><th>Expected (95% range)</th></tr></thead>
        <tbody>${join(sets,row)}</tbody></table></div>
      <p class="caption">Ranges cover the central 95% of uniform draws in these projects. For ${o.unknown} releases we have at least one unexamined pair in the first row. The next rows use only leads we inspected at three issue-selected files. Line lookup uses an earlier store of mechanical pointers. The last row removes leads already available in discussion, references, line attribution or recent file history.</p>`);
  };
  filing();
  change("filingJobs",filing);
  change("filingTask",filing);
  for (const attr of ["writeTask","probeMethod","probeLocation","probeChannel"]) {
    change(attr, v=>{
      state[attr]=v;
      historyPage();
      el(attr).focus({preventScroll:true});
    });
  }
  const filters={
    all:["All identified pairs",()=>true],returned:["Supported rule returned",fit],
    extra:["Beyond ordinary leads",r=>fit(r)&&r.incremental],
    absent:["Cited code outside the excerpts",r=>fit(r)&&r.trace.cites.length&&!r.trace[method].visible],
    inView:["Cited code in the excerpts",r=>fit(r)&&r.trace[method].visible],
    bothEnds:["Returned at both ends",r=>local&&fit(r)&&repeated(r)],
    blocked:["Supported rule did not return",r=>r.strict&&!r[key]],
    gained:["Returned only at chosen site",r=>r.strict&&r[path("chosen")]&&!r[path("first")]],
    lost:["Returned only at first site",r=>r.strict&&!r[path("chosen")]&&r[path("first")]],
    weak:["Note fell short",r=>r.saved&&!r.strict],
    skipped:["No valid note",r=>!r.saved],
    other:["Both writers saved",r=>r.qwen==="save"&&r.saved],
    reassess:["Repeated content review",r=>r.again],
    multi:["Several possible sites",r=>r.multiple],
  };
  const choices={};
  for(const [k,[word,fn]] of Object.entries(filters)) {
    const n=group.filter(fn).length;
    if(n) choices[k]=word+" · "+n;
  }
  if(!choices[state.writerGroup]) state.writerGroup="all";
  into("detail",`<div class="head"><div><span class="eyebrow">${tasks[task]} / ${delivery[channel]}</span><h2>Follow a decision</h2></div></div>
    <p class="explain">${pairCount(ok)} returned a supported account on this route. Filters below change the cases only.</p>
    <div class="later-filter" style="margin-bottom:18px">${pick("writerGroup","Show",choices,state.writerGroup)}
      <label for="writerItem">Earlier → later</label><select id="writerItem"></select></div>
    <div id="decisionDetail" class="reader cite-pair" aria-live="polite"></div>`);
  const num=(id)=>"#"+id.split("-").pop();
  const show=(ix)=>{
    state.authorIx=Number(ix);
    const r=cases[ix];
    remember("author",ix,method,channel,side);
    const a=r.author;
    const cite=(s,href)=>`<a target="_blank" rel="noopener noreferrer" href="${safe(href)}">${safe(s)} ↗</a>`;
    const grade=(name,g)=>g?
      `<div><b class="eyebrow">${name}</b><b>${safe([g.grade,g.detail,g.scope].filter(x=>!["-","na"].includes(x)).join(" · "))}</b>
        <p>${safe(g.reason)}</p>${g.refs?`<p>Packet lines &nbsp; <code>${safe(g.refs)}</code></p>`:""}</div>`:"";
    const sitesRow=(loc)=>{
      const [asked,actual]=a.sites[loc];
      const [saved,resolved,drift]=r[loc];
      const changed=actual && actual!==asked;
      const flag=!saved?"Not stored":(resolved?"Resolved":"Outside resolved state")+(drift?" · drift":"");
      return `<tr class="${side===loc?"active":""}"><td>${sites[loc]}</td>
        <td><code>${safe(asked)}</code>${changed?`<small>Retried at ${safe(actual)}</small>`:""}</td>
        <td>${flag}</td>${join(["read","lookup","full"],v=>`<td>${r[[loc,method,v].join("_")]?"Yes":"No"}</td>`)}</tr>`;
    };
    const checked=r.incremental ? "Ordinary leads missed the earlier release." : "Ordinary leads included the earlier release.";
    const tr=r.trace, here=tr[method], solo=tr.isolated;
    const addr=([file,x,y])=>{
      const path=file.split("/").map(encodeURIComponent).join("/");
      return cite(file+":"+x+(y?"–"+y:""),`https://github.com/${r.project}/blob/${tr.base}/${path}#L${x}${y?"-L"+y:""}`);
    };
    const paths=items=>join(items,k=>`<p>${addr(k)}</p>`);
    const source=tr.cites.length ?
      `<p><b>${here.visible} of ${tr.cites.length}</b> cited lines in the excerpts</p>${paths(tr.cites)}` :
      `<p>The earlier assessment cited the ${tr.source==="request"?"request":"issue discussion"}. No opening code line was required.</p>`;
    const farTest=()=>{
      if (!solo || side!=="chosen" || method!=="issue") return "";
      const row=(name,[cell,look,read])=>`<tr><td>${name}</td><td>${addr(cell)}</td><td>${look?"Yes":"No"}</td><td>${read?"Yes":"No"}</td></tr>`;
      const compare=solo.alone ?
        `<div class="tablewrap" tabindex="0" role="region" aria-label="Distant window check">
        <table><thead><tr><th>File region</th><th>Requested lines</th><th>Lookup</th><th>Automatic</th></tr></thead>
        <tbody>${row("Issue",solo.alone)}${row("Far end",solo.far)}</tbody></table></div>
        <p class="caption">The first window reproduced the original result with this record alone. The second had equal width. A return at both ends can reflect a warning that belongs to the whole file.</p>` :
        "<p>The original whole-file probe missed this note. No distance comparison was scheduled.</p>";
      return `<h3>Isolated check · ${safe(solo.state)}${solo.drift?" with drift":""}</h3>${compare}`;
    };
    const traffic=side==="chosen" && method==="issue" ?
      `<p class="caption">This route returned ${tr.traffic[channel][0]} notes and ${fixed(tr.traffic[channel][1])} words of reasons on this job, counting all topics. Searching five revisions per file produced ${tr.search[0]} distinct references. At fifty, it produced ${tr.search[1]}.</p>`:"";
    const pack=db.authors.packets, ids=pack.jobs[r.id][key];
    const returned=ids.length?`<details id="allAuthorNotes" class="signal-view"><summary>All ${ids.length} ${ids.length===1?"note":"notes"} returned on this job</summary>
      <p class="caption">Each earlier release appears once. The order here follows identifiers. A statement can concern another issue, exceed its source or have gone out of date. The study added a release reference when filing.</p>
      ${join(ids,id=>`<div><p><b>${cite(num(id),`https://github.com/${r.project}/pull/${id.split("-").pop()}`)}</b>${id===r.earlier?" · selected decision":""}</p>
        <p class="handoff">${safe(pack.texts[id]||"Wording withheld by the disclosure screen.")}</p></div>`)}</details>`:"";
    const deeper=r.rank ? " Its best rank in Git history for the files found from the issue was "+fixed(r.rank)+"." : " It was outside the file histories checked from the issue.";
    into("decisionDetail",`<h3>${safe(r.project)} &nbsp; ${cite(num(r.earlier),r.earlier_pr)} → ${cite(num(r.id),r.pr)}</h3>
      <p class="caption">${fixed(r.days)} days from integration to opening · ${cite("Earlier issue",r.earlier_issue)} · ${cite("Later issue",r.issue)}</p>
      <p class="explain">${safe(r.interpretation)}</p><p>${checked+deeper}</p>
      <div id="openingSource" class="audit"><div><b class="eyebrow">Earlier assessment</b>${source}</div>
        <div><b class="eyebrow">${visits[method]}</b>${paths(here.windows)||"<p>No passage was selected.</p>"}</div></div>
      ${traffic}${returned}
      <h3 style="margin-top:20px">Opus · ${label[r.status]} &nbsp; / &nbsp; Qwen4 · ${label[r.qwen]}</h3>
      ${a?`<p class="handoff">${safe(a.text||"Wording withheld by the disclosure screen.")}</p>
        <p class="caption">Opus chose item ${a.choice} of ${a.n} in the shuffled menu. One assessor checked support, then compared the note with the earlier rule before examining the returns.</p>
        <div class="audit">${grade("On release day",a.basis)}${grade("For this pair",r.match)}${grade("Repeat reading",r.again)}</div>
        <h3>Full returns · ${visits[method]}</h3><div class="signal-view"><div class="tablewrap" tabindex="0" role="region" aria-label="Where the record returned">
        <table><thead><tr><th>Selection</th><th>On release day</th><th>At next job</th><th>Automatic</th><th>Line</th><th>File</th></tr></thead>
        <tbody>${sitesRow("chosen")}${sitesRow("first")}</tbody></table></div>${farTest()}</div>`:
        "<p>No eligible Opus note was available to register or compare.</p>"}
      <p class="caption">The probe checks that the full note returned when the route was tried. A real worker could consult different files, reach the rule in another way or ignore the return.</p>`);
  };
  const refresh=()=>{
    const list=group.filter(filters[state.writerGroup][1]);
    if(!list.includes(cases[state.authorIx])) state.authorIx=cases.indexOf(list[0]);
    into("writerItem",join(list,r=>opt(cases.indexOf(r),r.project+" "+num(r.earlier)+" → "+num(r.id),state.authorIx)));
    show(state.authorIx);
  };
  change("writerItem",show);
  change("writerGroup",v=>{state.writerGroup=v;refresh();});
  refresh();
}
