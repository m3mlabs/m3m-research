// Separate samples. History starts with benchmark work. Citations starts with Git.
function historyPage() {
  if (state.cited === "reports") reportsPage();
  else if (state.cited === "authors") releaseAuthorPage();
  else if (state.cited === "reviews") reviewsPage();
  else if (state.cited) citationPage();
  else calendar();
  el("summary").insertAdjacentHTML("afterbegin", `<div class="tabs historyType">
    <button data-history="benchmark" aria-pressed="${!state.cited}">Benchmark assignments</button>
    <button data-history="authors" aria-pressed="${state.cited==="authors"}">Opus at integration</button>
    <button data-history="cited" aria-pressed="${state.cited===true}">Original 768 readings</button>
    <button data-history="reviews" aria-pressed="${state.cited==="reviews"}">986 engineering references</button>
    <button data-history="reports" aria-pressed="${state.cited==="reports"}">55 outside decisions</button>
    </div>`);
  click("[data-history]", (btn) => {
    state.cited = ["reviews","reports","authors"].includes(btn.dataset.history) ? btn.dataset.history : btn.dataset.history === "cited";
    historyPage();
    document.querySelector('[data-history][aria-pressed="true"]').focus({preventScroll:true});
  });
}

const engineering = (r) => ["F","C","K"].includes(r.category);
const hasPoint = (r) => ["Q","S"].includes(r.fate_code);
const citedGroups = {
  point: ["Specific claim", (r) => engineering(r) && hasPoint(r)],
  missing: ["Missing from both readings", (r) => engineering(r) && r.ordinary === 0],
  changed: ["Qualified a claim", (r) => engineering(r) && r.fate_code === "Q"],
  decisions: ["All engineering connections",engineering],
  old: ["A year or older", (r) => engineering(r) && r.days >= 365],
  elsewhere: ["Outside Django", (r) => engineering(r) && r.project !== "django/django"],
  reversal: ["Explicit reversals", (r) => r.category === "B"],
  wrong: ["Wrong matches", (r) => r.category === "X"],
  all: ["All sampled candidates", () => true],
};
const citedRanks = {
  history: "Recent file history",
  nearby: "Line attribution",
  text: "Message search",
  fusion: "Combined Git",
  priority: "Combined Git + m3m",
  patch: "Patch search",
  four: "Git with patches",
  four_up: "Git with patches + m3m",
  first: "One from each list first",
  first_up: "One from each + m3m",
  fresh: "Fresh m3m returns only",
};

function citationPage() {
  intro("Recorded decisions", "Could a reviewer find the earlier change?",
    "We hid each later commit message, including its reference. Search had the actual edit and earlier Git history. An m3m store contained pointers to selected past work. A match is a lead to read.");
  const group = db.cited.filter(citedGroups[state.audience][1]);
  const choices = Object.entries(citedGroups).map(([k,[name,test]]) =>
    opt(k, name + " · " + db.cited.filter(test).length, state.audience));
  const limit = +state.cap;
  const hit = (r,k) => r[k] > 0 && r[k] <= limit;
  const seen = (x) => group.filter(x).length;
  const selected = state.method;
  const comparison = {
    four_up:"four", first_up:"first", priority:"fusion", fusion:"history",
  }[selected] || "fusion";
  const gain = (r) => hit(r,selected) && !hit(r,comparison);
  const loss = (r) => hit(r,comparison) && !hit(r,selected);
  const score = (k) => seen((r) => hit(r,k));
  const cost = (k) => group.reduce((a,r)=>a+Math.min(limit,r[k+"_n"]),0);
  const methods = Object.entries(citedRanks);
  const view = (key,label) => `<div><b>${score(key)} / ${group.length}</b><span>${label}</span>
      <i><u style="width:${100 * score(key) / group.length}%"></u></i></div>`;
  const missing = seen((r) => !r.checked);
  const overlap = seen((r) => r.shared_code);
  const counts = [
    [comparison,citedRanks[comparison]], [selected,citedRanks[selected]],
  ];
  into("summary", `<div class="publicControls">
      <label>Cases<select id="citeGroup">${choices.join("")}</select></label>
      <label>Method<select id="citeRank">${join(methods,([k,v])=>opt(k,v,selected))}</select></label>
      <label>Results per change<select id="citeLimit">${join(["1","5","20"],k=>opt(k,k,state.cap))}</select></label>
    </div>
    <div class="chain citationScores">${join(counts,([k,label])=>view(k,label))}
      <div><b>+${seen(gain)} / −${seen(loss)}</b><span>Added / displaced</span></div>
      <div><b>${fixed(cost(comparison))} → ${fixed(cost(selected))}</b><span>Items to read</span></div></div>
    <p class="explain">Both lists included the cited source in ${seen((r)=>hit(r,selected) && hit(r,comparison))} cases. The later change touched a shared production file in ${overlap} of ${group.length} cases. ${missing ? "In " + missing + " we could not run m3m review. We keep them as observed misses for that route." : "Every later review here ran."} Across the study some registrations could not be attempted.</p>
    <details class="site-list"><summary>How we picked the cases and ranked the sources</summary>
       <p class="explain">Across 93,737 mainline changes from 2021 through 2025, 1,430 named a possible source at least a week old. We assessed one reference from each of 768 sampled changes. A number can refer to a different project. We retained those errors. A single assessor classified 384 repairs, revisions or precedents as engineering connections. Of these, 50 explicitly took up one statement extracted from the earlier message.</p>
       <p class="explain">The missing group consists of 22 of those 50 without direct support in the production code window or the first five combined Git messages. This classification stays fixed as you change the list size. The age and outside Django groups use all engineering connections. The remaining groups include separate reversals, false matches or all 768 readings.</p>
       <p class="explain">Combined Git adds reciprocal ranks for recency on touched files, first-parent blame near edited production lines and BM25 search of messages. The fourth list searches old patch text with words from the new patch. One from each list takes the first result per method in that order and fills from the four-way ranking. We added patch methods after seeing the first Git results.</p>
       <p class="explain">The m3m comparison gave every cited source a chance to register a generic pointer at up to eight production locations. It also included other changes picked by hash. Fresh means a review returned a source with no warning already pending. The + m3m options move fresh returns to the front, retaining the selected Git order within groups. Fresh alone uses most recent first. These conditions favor capture. We measured no natural writing rate here.</p></details>`);
  for (const [id,key] of [["citeGroup","audience"],["citeRank","method"],["citeLimit","cap"]]) {
    change(id,(v) => {
      state[key] = v;
      historyPage();
      el(id).focus({preventScroll:true});
    });
  }
  const outcomes = {F:"Repair",C:"Revision",K:"Precedent",B:"Reversal",X:"Wrong match",A:"Administration",P:"Weaker lead",U:"Unclear"};
  const display = (r) => `${r.id} · ${r.project} · ${outcomes[r.category]}${gain(r) ? " · added" : loss(r) ? " · displaced" : ""}`;
  if (!group.some(r=>r.id===state.reference)) state.reference = group[0].id;
  const example = (i, title) => `<button data-find="${i}">${title}</button>`;
  into("detail", `<div class="head"><h2>Follow a citation</h2>
      <div class="tabs">${example(595,"Phoenix")}${example(744,"Moto")}${example(482,"Vyper")}${example(611,"Django")}</div></div>
      ${picker(group,state.reference,display)}
      <section class="reader cite-pair" aria-label="Selected reference" id="citeCase"></section>
      <p class="caption">Project links open online. The assessor saw both messages before the later readings. Recognition could affect the results. The author’s citation cannot tell us whether a coding agent needed the earlier statement.</p>`);
  click("[data-find]", btn=>{
    state.reference=btn.dataset.find;
    state.audience=state.reference==="611"?"reversal":"point";
    historyPage();
    el("pick").focus();
  });
  const side = {R:"Reason or risk",G:"Behavioral goal",E:"Edit description",U:"Unclear"};
  const fate = {S:"Carried forward",Q:"Qualified or withdrawn",L:"Fate unstated",U:"Unclear"};
  const grade = {D:"Direct",P:"Clue",N:"Absent",U:"Unclear",C:"Contrary"};
  function draw(id) {
    state.reference = id;
    remember("citations",id,state.audience,state.method,state.cap);
    const r=group.find(x=>x.id===id);
    const ref=(key,date)=>`<a href="https://github.com/${safe(r.project)}/commit/${r[key]}" target="_blank" rel="noopener noreferrer">${date} · ${r[key].slice(0,9)}</a>`;
    const notes = (label,body) => `<div><strong>${label}</strong><p class="handoff">${safe(body)}</p></div>`;
    const row=(key,label)=>`<tr class="${selected===key?"active-route":""}">
          <td>${label}</td><td>${r[key] || "–"}</td><td>${fixed(r[key+"_n"])}</td>
          <td>${hit(r,key)?"Yes":"No"}</td></tr>`;
    into("citeCase", `<div class="band"><h3>${safe(r.project)} · ${r.id}</h3>
        <span>${fixed(r.days)} days · ${fixed(r.gap)} intervening changes</span></div>
      <div class="audit">
       <div><span class="eyebrow">Earlier</span>${ref("earlier",r.start)}</div>
       <div><span class="eyebrow">Later</span>${ref("later",r.end)}</div>
      </div>
      <p class="handoff"><b>${outcomes[r.category]}.</b> ${safe(r.explanation)}</p>
      ${r.origin_code?`<div class="audit">${notes(side[r.origin_code],r.origin_note)}
         ${r.fate_note ? notes(fate[r.fate_code],r.fate_note) : notes("No claim tested","The earlier reading found no explicit reason or testable goal.")}</div>`:""}
      ${hasPoint(r)?`<div class="audit">
        ${notes("Nearby code · " + grade[r.code_mark],r.code_why)}
        ${notes("Five Git messages · " + grade[r.git_mark],r.git_why)}</div>`:""}
      <h3>Where did the earlier change appear?</h3>
      <p class="caption">The patches share ${r.shared} paths, including ${r.shared_code} in production. ${r.within?"Best recent rank in a file was "+fixed(r.within)+".":""}
        ${r.saved?"The store held the earlier pointer.":r.unknown?"We could not verify its registration.":"No pointer was saved."}
        ${!r.checked?"The tree check prevented this review.":r.pending?"Its warning was already pending.":r.fresh?"The review raised it for the first time relative to the parent.":"There was no fresh warning."}
      </p>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Search rankings"><table>
        <thead><tr><th>Method</th><th>Rank</th><th>Candidates</th><th>Top ${limit}</th></tr></thead>
        <tbody>${join(methods,([k,v])=>row(k,v))}</tbody></table></div>
      <p class="caption">A dash means no observed rank. ${r.rank_limit?"One or more inputs for review or registration were unavailable. ":""}
      ${r.clipped_or_limited?"One reading used shortened text. ":""}
      ${r.shortened?"The query patch was shortened. ":""}${r.source_short?"The source patch was shortened. ":""}
      ${r.prior_short?fixed(r.prior_short)+" earlier patches exceeded the 256 KiB text limit.":""}</p>`);
  }
  bindPicker(group,draw);
  draw(state.reference);
}
