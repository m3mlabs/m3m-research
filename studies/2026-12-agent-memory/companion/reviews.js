// Each row is one developer citation. The comparison changes what counts as a hit.
const reviewYears = {past:"2021 to 2025",recent:"Available 2026",both:"Both periods"};
const tookPoint = r => r.fate==="S" || r.fate==="Q";
const reviewGroups = {
  every:["All engineering references",()=>true],
  point:["Earlier point taken up",tookPoint],
  preserved:["Earlier point sustained",r=>r.fate==="S"],
  qualified:["Earlier point qualified",r=>r.fate==="Q"],
  missed:["Outside Git’s first five",r=>!r.git],
  same:["At least one shared path",r=>r.shared>0],
  apart:["No file path in common",r=>!r.shared],
  old:["At least a year apart",r=>r.days>=365],
  other:["Outside Django",r=>r.project!=="django/django"],
  reason:["Explicit earlier reason",r=>r.origin==="R"],
  offered:["Chosen for filing",r=>r.offered],
  reachable:["Source within five",r=>r.git],
};
const reviewTests = {
  note: ["Short note vs excerpt","Short excerpt","Saved note",
    "Which change did Qwen4 pick first? Both versions have the same subject and path list, then up to 96 tokens. An unavailable citation counts as a miss.",
    r=>r.scores.excerpt.rank===1, r=>r.scores.note.rank===1],
  both:["Add a note to its source","Longer source","Source and note",
    "The longer display gives the reviewer the entire input the writer saw. The second display appends the writer’s note. A hit requires choosing the cited change first.",
    r=>r.scores.source.rank===1,r=>r.scores.both.rank===1],
  words:["Match words in the notes","Words in excerpts","Words in notes",
    "Could shared words alone find the cited change first? A word from the incoming patch contributes one vote split between all the candidates in which it appears. Ties follow Git order.",
    r=>r.scores.excerpt.words===1,r=>r.scores.note.words===1],
  direct:["Choose and recover the point","Excerpt with point","Note with point",
    "Only references that sustained or qualified an earlier statement count here. We require both a correct first choice and direct support for that statement in the chosen display. The statement was selected from the earlier message, favoring the excerpt.",
    r=>r.scores.excerpt.rank===1 && r.support?.excerpt.mark==="D",
    r=>r.scores.note.rank===1 && r.support?.note.mark==="D"],
  open:["Follow the saved note","Note alone","Open source as well",
    "Among the statements sustained or qualified later, keep the reader’s first choice with the note. Would also opening its longer source make the statement available? This extra read is a projection.",
    r=>r.scores.note.rank===1 && r.support?.note.mark==="D",
    r=>r.scores.note.rank===1 && [r.support?.note.mark,r.support?.source.mark].includes("D")],
  patch:["Patch search vs combined","Combined Git","Patch text alone",
    "Did the cited source make the first five? Combined Git uses path history, nearby line attribution, messages and patch text. A single strong patch match can lose out to changes present on several lists.",
    r=>r.git,r=>r.patch],
  reserve:["Reserve a patch match","Combined Git","One place reserved",
    "Count hits within five. Replace the fifth result if one of the top five patch matches has no path in common and is missing from the combined list. This diagnostic followed inspection of the misses.",
    r=>r.git,r=>r.reserve_patch],
  addresses:["Expand where you look","Extra links at filing","Extra files at review",
    "Suppose we had filed every source. Compare attaching the pointer to five additional files with reading five additional files at review. The alternatives use historical co-edits and assume perfect persistence along each continuous path.",
    r=>r.five,r=>r.read],
  selective:["Expand only if filed","Extra links at filing","Extra files at review",
    "The same file comparison with one extra requirement. Our fixed scoring rule had to select the earlier change before the later demand arrived. Both scores still assume the pointer survived ordinary edits.",
    r=>r.five_rank,r=>r.read_rank],
};
if (db.reviews.late) reviewTests.late = ["When to summarize","At integration","At review",
  "Both displays use a 96-token note. The later writer also sees the patch being reviewed and needs a fresh note for every candidate on each review. A hit means first choice. An unavailable citation stays a miss.",
  r=>r.scores.note.rank===1,r=>r.scores.late?.rank===1];
if (db.reviews.replay) {
  for (const [key,label] of [["forward","Forward"],["enriched","All targets"]]) {
    for(const [rule,where] of [["any_text","One unchanged"],["whole","All unchanged"],["here","All in place"]]) {
      const check=rule==="any_text"?"at least one unchanged passage":rule==="whole"?"all passages unchanged, allowing moves":"all passages unchanged at the recorded paths";
      reviewTests[key+rule]=[label+" · "+where,"Every return",where,
        (key==="forward"?"The forward filing rule":"Filing every known target in hindsight")+
        " determined the offers. Keep a returned citation only if the old record has "+check+". Text can change while the rule holds. A rule can expire without an edit.",
        r=>r.lookup[key].all_hit,r=>r.lookup[key].all_hit && r.lookup[key].passages[rule]];
    }
  }
  reviewTests.filed=["Add actual lookup to Git","Combined Git","Git or lookup",
    "Keep all five Git results. Also take all distinct m3m returns from the changed production files and up to five related files. Only changes selected by the original filing rule could be registered. The additional candidates have a reading cost.",
    r=>r.git, r=>r.lookup.forward.git_either];
  reviewTests.promote=["Keep five with a pointer","Combined Git","One place for a link",
    "If m3m returned an extra pointer from any checked file, give the fifth place to the newest such pointer. A gain and a loss both matter when the review list cannot grow.",
    r=>r.git,r=>r.lookup.forward.git_promote];
  reviewTests.addFiles=["Look up further files","Edited files","Add related files",
    "Check what m3m lookup returned after filing by the forward rule. Use the old files touched by the later patch, then include up to five related files. Count any return of the known citation, even with a broken anchor.",
    r=>r.lookup.forward.primary_hit,r=>r.lookup.forward.all_hit];
  reviewTests.enriched=["Know in advance what to file","Forward selection","Every target offered",
    "Compare actual m3m lookup returns over all checked files. The second history also offers every source that future developers cite. This uses hindsight. Even then a release may have no eligible code to link.",
    r=>r.lookup.forward.all_hit,r=>r.lookup.enriched.all_hit];
  for (const [method,title,arm,match,key] of [
    ["limited","Match extra places","forward",true,"all_prioritized"],
    ["oracle","Match with hindsight","enriched",true,"all_prioritized"],
    ["ten","Ten with forward filing","forward",false,"all_prioritized"],
    ["tenKnown","Ten with hindsight","enriched",false,"all_prioritized"],
    ["tenWays","Ten from four searches","forward",false,"pool"],
  ]) {
    const size=r=>match?Math.min(5,r.lookup[arm].git_new):5;
    const hit=(r,k)=>!!r.git||(r.lookup[arm].places[k]>0 && r.lookup[arm].places[k]<=size(r));
    const pool=key==="pool";
    const description=(match?
      "Keep the first five. Add as many places as lookup can fill on this review, up to five. ":
      "Keep the first five Git results and add five more. ")+
      (pool?"Compare going deeper in Git with taking each rank from the patch, message, path and line lists in turn. ":
      "Compare going deeper in Git with promoting extra pointers that also appear within twenty, then the remaining pointers in recency order. ")+
      (arm==="enriched"?"Filing used knowledge of future citations. ":"")+
      (match?"The number of extra places can be zero.":"Fill any remaining places from Git.");
    reviewTests[method]=[title,"Deeper Git",pool?"Four lists":arm==="enriched"?"Targets offered":"Forward pointers",description,
      r=>hit(r,"git"),r=>hit(r,key),{size,arm}];
  }
}

function reviewsPage() {
  intro("Public history","Which earlier change matters?",
    "Each patch cites earlier work. The later message was hidden from search and the reader. Follow the same case from the files a writer could link to the earlier reason a reader could recover.");
  const task=state.rankPair;
  const [title,before,after,rule,base,test,price]=reviewTests[task];
  const meaning=task==="direct"||task==="open";
  const jobs=db.reviews.jobs.filter(r=>(state.population==="both"||r.period===state.population) && (!meaning||tookPoint(r)));
  const keys=Object.entries(reviewGroups);
  const matches = key=>jobs.filter(reviewGroups[key][1]);
  if (!matches(state.relation).length) state.relation="every";
  const group=matches(state.relation);
  const usable=group.filter(r=>task!=="late"||r.scores.late!==null);
  const count=f=>usable.filter(f).length;
  const label=r=>!!test(r)===!!base(r)?"same":test(r)?"gain":"loss";
  const labels={all:"All cases",gain:"Gains",loss:"Losses",same:"Ties"};
  const cases=k=>usable.filter(r=>k==="all"||label(r)===k);
  if (!cases(state.rankSubset).length) state.rankSubset="all";
  const rows=cases(state.rankSubset);
  const stat=(n,name)=>`<div><b>${fixed(n)} / ${fixed(usable.length)}</b><span>${name}</span>
     <i><u style="width:${100*n/Math.max(1,usable.length)}%"></u></i></div>`;
  const extras=task==="filed"||task==="promote";
  const choosing=["note","both","words","direct","open","late"].includes(task);
  const inspection=["forward","enriched"].find(t=>task.startsWith(t)&&task!==t);
  const rightCount=inspection?count(r=>r.lookup[inspection].saved):price?usable.reduce((n,r)=>n+price.size(r),0):extras?usable.reduce((n,r)=>n+r.lookup.forward.git_new,0):
    choosing?count(r=>r.git):count(r=>r.offered);
  const rightLabel=inspection?"Registered and checked by ID":price?"Extra places per strategy":extras?"Extra pointers returned":choosing?"Cited change within Git’s five":"Selected for filing";
  into("summary",`<div class="publicControls">
    <label>Later change<select id="patchYear">${join(Object.entries(reviewYears),([k,v])=>opt(k,v,state.population))}</select></label>
    <label>Sample<select id="patchGroup">${join(keys,([k,[v]])=>matches(k).length?opt(k,v+" · "+matches(k).length,state.relation):"")}</select></label>
    <label>Comparison<select id="patchTest">${join(Object.entries(reviewTests),([k,[v]])=>opt(k,v,task))}</select></label></div>
    <div class="chain citationScores" id="patchScores" aria-label="${title}">${stat(count(base),before)}${stat(count(test),after)}
      <div><b>+${cases("gain").length} / −${cases("loss").length}</b><span>Gains / losses</span></div>
      <div><b>${fixed(rightCount)}</b><span>${rightLabel}</span></div>
    </div>
    <p class="explain">${rule}${group.length>usable.length?" We lack deferred scores for "+(group.length-usable.length)+" of the "+group.length+" cases here. These scores cover complete comparisons only.":""}</p>
    <details class="site-list"><summary>What the comparisons establish</summary>
     <p class="explain">We assessed one possible week-old reference per citing change. Across 78 pinned histories, 739 engineering references qualified in 2021–2025 and 247 in the available part of 2026. This expands the earlier 768 readings. All methods had the patch, an advantage over a worker starting from the request alone. We do not know which other changes would be useful.</p>
     <p class="explain">Only 197 later messages took up the particular earlier reason or goal we rated. The point comparisons use those 197 and the period you chose. The first-choice tests use Qwen4 digit probabilities averaged over opposite orders. The model had no tools in those tests. The judgments and timing checks use the same projects. No comparison here measures passing repairs.</p>
     <p class="explain">A filing offer means the score based on earlier messages and edits ranked within roughly the top sixteenth of recent work in the project. It need not yield a record. The file projections use ordinary paths of any kind. Actual lookup uses eligible production files and up to eight earlier spans, with one attempt to repair an invalid selection.</p></details>`);
  for (const [name,key] of [["patchYear","population"],["patchGroup","relation"],["patchTest","rankPair"]]) change(name,v=>{
    state[key]=v;
    state.rankSubset="all";
    historyPage();
    el(name).focus({preventScroll:true});
  });
  if (!usable.length) {
    into("detail","<h2>No completed comparison for this selection.</h2>");
    return;
  }
  const demos=[
    ["bb45f5081a","Vyper","direct"],["c9d940f12e","pytest","note"],
    ["7b97ff2b37","scikit-build","addresses"],["2ea807d9f0","Phoenix","reserve"],
  ];
  if (!rows.some(r=>r.id===state.patchID)) state.patchID=rows[0].id;
  const describe=r=>r.project+" · "+r.day+" · "+r.id+" · "+{gain:"Gain",loss:"Loss",same:"Tie"}[label(r)];
  into("detail",`<div class="head"><h2>Read the two changes</h2>
    <div class="tabs">${join(demos,([k,v])=>`<button data-example-patch="${k}">${v}</button>`)}</div></div>
    <div class="tabs patch-filter">${join(Object.entries(labels),([k,v])=>`<button data-patch-outcome="${k}" aria-pressed="${state.rankSubset===k}" ${cases(k).length?"":"disabled"}>${v} · ${cases(k).length}</button>`)}</div>
    ${picker(rows,state.patchID,describe)}
    <section id="patchCase" class="reader cite-pair" aria-label="Selected change"></section>
    <p class="caption">The two links open public commits online. The descriptions and assessments are by one AI assessor. A direct statement can be stale or in conflict with another statement.</p>`);
  click("[data-patch-outcome]",b=>{
    state.rankSubset=b.dataset.patchOutcome;
    historyPage();
    document.querySelector('[data-patch-outcome][aria-pressed="true"]').focus({preventScroll:true});
  });
  click("[data-example-patch]",b=>{
    const [id,,method]=demos.find(d=>d[0]===b.dataset.examplePatch);
    const entry=db.reviews.jobs.find(r=>r.id===id);
    Object.assign(state,{patchID:id,population:entry.period,relation:"every",rankPair:method,rankSubset:"all"});
    historyPage();
    el("pick").focus();
  });
  const show=id=>{
    state.patchID=id;
    remember("patch",id,state.population,state.relation,task,state.rankSubset);
    const r=rows.find(x=>x.id===id);
    showReview(r,task);
  };
  bindPicker(rows,show);
  show(state.patchID);
}

function showReview(r,task) {
  const earlier={R:"Reason or risk",G:"Goal",E:"Edit described",U:"Interpretation unclear"};
  const fate={Q:"Qualified",S:"Sustained",L:"No explicit reuse",U:"Use unclear","-":"No statement tested"};
  const rank = r.order ? fixed(r.order) : "unranked";
  const ref=(day,key)=>`<a href="https://github.com/${safe(r.project)}/commit/${key}" target="_blank" rel="noopener noreferrer">${day} · ${key.slice(0,9)}</a>`;
  const routes=reviewTests[task];
  const outcome=`${routes[1]} ${routes[4](r)?"✓":"×"} &nbsp; ${routes[2]} ${routes[5](r)?"✓":"×"}`;
  const projected=(name,key)=>`<div><span class="eyebrow">${name}</span>
    <strong>${r[key]?"Within reach":"Out of reach"}</strong>
    <p>${!r.offered?"The filing rule skipped this change.":r[key+"_rank"]?"Rank "+fixed(r[key+"_rank"])+" by recency with selective filing.":"Offered, outside the queried files."}</p></div>`;
  const card=`<div class="band"><h3>${safe(r.project)}</h3><span>${fixed(r.days)} days · ${fixed(r.span)} intervening changes</span></div>
    <div class="audit">
    <div><span class="eyebrow">${earlier[r.origin]}</span>${ref(r.start,r.older)}<p class="handoff">${safe(r.earlier)}</p></div>
    <div><span class="eyebrow">${fate[r.fate]}</span>${ref(r.day,r.later)}<p class="handoff">${safe(r.laterPoint||r.link)}</p></div></div>
    <p class="handoff patch-line"><strong>${outcome}</strong> · Original Git rank · ${rank}</p>
    ${r.laterPoint?`<p class="caption">${safe(r.link)}</p>`:""}`;
  const yes=v=>v?"Yes":"No";
  const files=`<h3>Where could a file link reach?</h3>
    <p class="caption">The new change touched ${r.edit} ${r.edit===1?"path":"paths"} and shared ${r.shared} with the earlier change. Ordinary files at those paths when the earlier change landed · ${r.active}. Continuously present until review · ${r.steady}. Patch search alone ${r.patch?"included":"missed"} the citation in five results.</p>
    <div class="patch-locations">${projected("Changed files","base")}${projected("Also link related files","five")}${projected("Read related files","read")}</div>
    <p class="caption">The reach projection assumes every source was filed. Ranks use only prior filing offers, most recent first. Expansions use up to five files with a history of shared edits.</p>`;
  const labels={header:"Subject and paths",excerpt:"Short excerpt",note:"Saved note",source:"Longer source",both:"Source and note",late:"Note written at review"};
  const level={D:"Direct",P:"Partial",N:"No support",C:"Contradicts",U:"Unclear"};
  const details = r.support ? `<div class="audit">${join(["excerpt","note","source","header"],k=>{
      const s=r.support[k];
      return `<div><strong>${labels[k]} · ${level[s.mark]}</strong><p>${safe(s.why)} ${s.conflict?"A competing statement also appears. ":""}${s.risk?"A material distortion was flagged.":""}</p></div>`;
    })}</div>`:"";
  const choices = r.git ? `<div class="tablewrap" tabindex="0" role="region" aria-label="Reader rankings"><table>
    <thead><tr><th>Display</th><th>First order</th><th>Reversed</th><th>Combined</th><th>Words alone</th></tr></thead><tbody>
    ${join(Object.entries(r.scores),([k,s])=>`<tr class="${s?.rank===1?"active-route":""}"><td>${labels[k]}</td>
      ${s?`<td>${s.first}</td><td>${s.reverse}</td><td>${s.rank}</td><td>${s.words}</td>`:'<td colspan="4">Not observed</td>'}</tr>`)}
    </tbody></table></div>
    <p class="caption">Rank of the developer’s citation. Combined uses mean choice probabilities across opposite orders. Words alone uses overlap with the incoming patch. A rank of one earns first-choice credit.</p>${details}`:
    `<p class="caption">Outside the original five. No new reader scored this list. Every first-choice comparison counts a miss here. A reader cannot recover the citation by rearranging these candidates.</p>`;
  const order=`<h3>What would the reader open?</h3>${choices}`;
  let lookup="";
  if(r.lookup) {
    const status=p=>`<p><b>Checked by ID</b> · ${p.kept} unchanged in place, ${p.moved} unchanged after a move, ${p.changed} changed and ${p.failed} unresolved.</p>`;
    const actual=(x,head)=>`<div><span class="eyebrow">${head}</span>
      <strong>${x.all_rank?"Returned · rank "+x.all_rank:!x.opted?"Skipped at filing":!x.saved?"No registration":"No return"}</strong>
      <p>${x.primary_calls} initial lookups and ${x.extra_calls} on related files yielded ${x.all_distinct} distinct records.
      ${x.all_hit?`Found ${x.primary_hit?"on a changed path":"only via an extra path"}. ${x.all_drift} spans marked as changed, ${x.all_broken} moved or unresolved.`:""}
      Saved · ${yes(x.saved)}. Registered on a queried path · ${yes(x.all_registered_here)}.</p>${x.saved?status(x.passages):""}</div>`;
    lookup=`<h3>What did m3m lookup return?</h3>
       <div class="audit">${actual(r.lookup.forward,"Forward filing")}${actual(r.lookup.enriched,"Every target offered")}</div>
       <p class="caption">We replayed production files using the file list at the review date. We also checked each registration by identifier, including those that lookup missed. Knowing the identifier in this separate check never earns a retrieval hit.</p>`;
    const extension=routes[6];
    if(extension) {
      const n=extension.size(r);
      const rank=(k,arm="forward")=>{
        const j=r.lookup[arm].places[k];
        return r.git?r.order:j&&j<=n?j+5:"Outside";
      };
      const filing=extension.arm==="forward"?"Forward pointers":"Targets offered";
      lookup=`<h3>Where does the citation rank?</h3>
       <p class="explain">The first five stay fixed. On this review each list gets ${n} extra ${n===1?"place":"places"}. ${r.git?"The citation already appeared in the first five.":"Outside means the citation did not make the extended list."}</p>
       <div class="tablewrap" role="region" tabindex="0" aria-label="Positions after expanding the list"><table>
       <thead><tr><th>Continue in Git</th><th>Four lists</th><th>Newest pointer</th><th>${filing}</th></tr></thead>
       <tbody><tr><td>${rank("git")}</td><td>${rank("pool")}</td><td>${rank("all_recent",extension.arm)}</td><td>${rank("all_prioritized",extension.arm)}</td></tr></tbody></table></div>
       <p class="caption">The last two columns use the same store. Newest pointer orders the extra records by integration date. The last column gives priority to records in Git’s first twenty. Short lists are filled from Git.</p>`+lookup;
    }
  }
  const reading=["note","both","words","direct","open","late"].includes(task);
  into("patchCase",card+(reading?order+files+lookup:["addresses","selective"].includes(task)?files+lookup+order:lookup+files+order));
}
