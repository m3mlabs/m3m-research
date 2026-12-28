// One vote per assignment. A threshold is for interpretation and never filters the data.
const effectGroups = {
  rules: ["Six customer rules", ["contracts","inline","joined","handoff"],
    "A later reader must implement two expired rules, three revised rules or all six. All conditions include search. The first two comparisons balance Opus in Claude Code with Astra in Codex."],
  writers: ["An earlier agent’s handoff", ["ownership","continuity","merge"],
    "The first two outcomes measure complete, accurate rules found by lookup. The next two measure working releases. All four use Opus on the same 64 customer histories."],
  repairs: ["Public repairs", ["field","strong","direct","local","replication"],
    "One full checkout study, three comparisons with edit locations supplied, and a repeat. An earlier note comes from Qwen4. Only the full checkout uses linked records."],
  threads: ["Current issue discussions", ["triage","ticket","unmarked"],
    "The same 114 issues. An Opus handoff or the discussion can add context during the same request. These comparisons do not test transfer to a different issue."],
  evidence: ["Conflicting records and search", ["ratify-opus","ratify-qwen","supersession","receipts","units"],
    "On new customers with two outstanding fields, the reader gets all the evidence directly. A complete program must implement both. One comparison measures a specific mistake."],
  choice: ["Three jobs for the same customer", ["queue"],
    "One slot for a handoff. Qwen4 chooses what to preserve or update. Success requires all three later programs to pass. The same response serves every policy that produces the identical request."],
  source: ["The developer’s cited change", ["slate","late"],
    "In each of 739 historical changes from 2021 through 2025, did a Qwen4 reader pick the developer’s reference first? A citation outside the first five search results stays a miss. This is a ranking score."],
};
const effectFilters = {all:"All 40 comparisons",
  ...Object.fromEntries(Object.entries(effectGroups).map(([k,v]) => [k,v[0]]))};
const effectNotes = {
  contracts: ["registration", "Each worker gets the same checkout, archive, initial search results and tools. The added record includes the current decisions. Each rule must hold across all hidden inputs."],
  inline: ["same-information", "Both stores of information contain the same July and October wording, either beside the fields as code comments or linked to the same mapping. Both require upkeep."],
  joined: ["registration-extensions", "The archive join resolves the customer’s other names and supplies the current approvals in the assignment. The comparison uses only full archives assigned to Opus."],
  handoff: ["registration-handoff", "The first worker builds an input validator. Only the store crosses branches. Keeping or bypassing an unchanged store has a known zero effect on expected behavior. We skip those reader draws."],
  ownership: ["ownership", "The next branch must be able to look up the entire rule without an active contradiction at the schema or exporter. Rules saved to a missing file can fail here."],
  continuity: ["continuity", "Only the store reaches the new branch. The earlier assignment adds both responsibility for the handoff and an instruction to use m3m."],
  merge: ["merge", "Both readers can find every handoff file the writer left. The extra channel carries the same writer’s store including mistakes."],
  field: ["registration-extensions", "The reader can inspect files and Git. Public project tests run outside the authenticated client. Five tasks have identical stores and share a response."],
  strong: ["registration-extensions", "Opus receives the issue, search results and numbered code windows without checkout tools. Note and excerpt share a size limit."],
  direct: ["public-sensitivity", "One generation directly addressing the repair. We added this Qwen4 setting after seeing truncation with low reasoning effort."],
  local: ["registration-public", "Low reasoning effort. We average two attempts within each job before taking the difference. Many responses hit the token limit."],
  replication: ["replication", "Three new draws per job. The gap subtracts the average effect of related notes from that of notes restating a constraint. We selected the groups after observing earlier repairs. A negative gap favors the related group."],
  triage: ["triage", "Fixed code excerpts. The worker receives the added evidence directly. We keep cases where the writer abstained. The base includes earlier search results."],
  ticket: ["tickets", "Everyone knows the path of the discussion on disk. The treatment adds the same triage note to the request through a link."],
  unmarked: ["unmarked", "No request names the discussion. One pair lacks the separate local file and the other can find it. The note was written from the comments before any reader ran."],
  "ratify-qwen": ["ratification", "Direct Qwen4 response. The lookup text changes only at two labels. A checked record still needs to be kept current."],
  "ratify-opus": ["ratification", "Text-only Opus session. The lookup changes only at two labels. A confirmation checks the record against the selected code. It cannot establish customer approval on its own."],
  supersession: ["supersession", "An older or newer document disagrees with one of two October decisions. The checked label can affect behavior. More implementations of the obsolete October policy indicate harm."],
  receipts: ["receipts", "Compare a current summary, a verbatim copy or search results in a Qwen4 coding task. Focused search supplies just the two current approvals. Both means the broad search plus the current summary."],
  units: ["units", "The same number can describe a bundle count or a rounded quantity. We average the two specifications per history. An example with zero is true in either world."],
  queue: ["allocation", "Only the partial timeline enters here. The uniform comparison averages all three possible choices. The full customer counts once, even when several teams benefit."],
  slate: ["shortlist", "Readers see one new patch and five earlier candidates in forward and reversed random order. The past writer never saw this later question."],
  late: ["at-review", "The earlier and later summaries use the same earlier evidence. Only the later author sees the patch under review. Each note has at most 96 tokens."],
};
function effectPage() {
  intro("Uncertainty across 40 comparisons","Which effects are large enough?",
    "Choose a change that matters to you. Compare it with each interval. Several rows reuse the same jobs, and each group asks a different question.");
  into("summary", `<div class="estimate-select">
    <label>Study<select id="eff-filter">${join(Object.entries(effectFilters),([k,v])=>opt(k,v,state.endpoint))}</select></label>
    <label>Interval<select id="eff-family">${opt("joint","All 40 together",state.family)}${opt("individual","Study level",state.family)}</select></label>
    <label>Threshold<select id="eff-size">${join(Array.from({length:30},(_,i)=>i+1), n=>opt(n, n+" point"+(n===1?"":"s"),state.margin))}</select></label>
    <span id="eff-count" class="estimate-scale" aria-live="polite"></span>
  </div>
  <p class="caption" id="effect-guide"></p>`);
  const ids = (pair) => pair.map(pp).join(" to ");
  function row(r,radius){
    const t=state.margin/100, [lo,hi]=r[state.family] || r.joint;
    const x=50/radius, plotted=r.mean!==undefined;
    const marker=!plotted ? "Incomplete" : lo>=t ? "At least +"+state.margin :
      hi<=-t ? "At most −"+state.margin : lo>-t && hi<t ? "Within ±"+state.margin :
      hi>=t && lo<=-t ? "Spans both" : hi>=t ? "Can reach +"+state.margin : "Can reach −"+state.margin;
    const set=effectNotes[r.panel];
    const label = r.harm ? "More obsolete programs means more errors." :
      r.metric==="Difference" ? "This compares the effects of reminders and related notes." :
      "Positive values favor the second condition.";
    const levelsText = plotted ? (100*(1-r.alpha)).toFixed(2).replace(/\.?0+$/,"")+"%" : "";
    const i = plotted ? `<b style="--tip:${50+x*r.mean}%"></b>` : "";
    const details=plotted ? `<b>${levelsText} study interval</b> &nbsp; ${ids(r.individual)} &ensp;·&ensp; <b>All 40 together</b> &nbsp; ${ids(r.joint)}.` :
      "Incomplete comparison. Its slot is reserved and the shared check allows the full range.";
    return `<details data-estimate="${safe(r.code)}" class="${r.harm?"harm":""}">
      <summary class="estim-grid">
        <span class="estim-name"><strong>${safe(r.group)} · ${safe(r.metric)}</strong><small>${safe(r.base)} → ${safe(r.added)}</small></span>
        <span class="estim-n">${r.n}</span>
        <span class="estim-strip" style="--left:${50-x*t}%;--band:${x*t*2}%;--low:${50+x*lo}%;--extent:${x*(hi-lo)}%" aria-hidden="true"><i></i>${i}</span>
        <span class="estim-change">${plotted?pp(r.mean):"—"}<small>${ids([lo,hi])}</small></span>
        <span class="effect-tag">${marker}${r.harm?" · error":""}</span>
      </summary>
      <div class="estim-more"><p>${details}</p><p>${label} ${set[1]}</p>
      <p class="caption">See <code>paper/${set[0]}.md</code>. ${db.inProgress?"Comparison":"The row in <code>paper/forty.csv</code> is"} <code>${safe(r.code)}</code>.</p></div></details>`;
  }
  function refresh(){
    state.endpoint=el("eff-filter").value;
    state.family=el("eff-family").value;
    state.margin=+el("eff-size").value;
    remember("estimates",state.endpoint,state.family,String(state.margin));
    const show=Object.entries(effectGroups).filter(([k])=>state.endpoint==="all" || k===state.endpoint);
    const shown=show.flatMap(([,v])=>db.estimates.filter(r=>v[1].includes(r.panel)));
    const ends=shown.flatMap(r=>(r[state.family] || r.joint).map(Math.abs));
    const scale=Math.max(state.margin,10,Math.ceil(10*Math.max(...ends))*10);
    const opened=Array.from(document.querySelectorAll("details[data-estimate][open]")).map(v=>v.dataset.estimate);
    into("eff-count",`<strong>${shown.length}</strong> shown · scale ±${scale} points`);
    const method=state.family==="joint" ? "The wide intervals divide 5% among 40 comparisons and assume independent jobs within each one." :
      "Intervals use the original study levels. Comparing many rows together makes chance findings more likely.";
    into("effect-guide",`${method} Dots show estimated changes in percentage points. The shaded band spans ±${state.margin} points. Open a row for both intervals and the protocol.`);
    const titles=`<div class="estim-grid estim-head"><span>Setting · outcome</span><span>Jobs</span><span><i>−${scale}</i><i>0</i><i>+${scale}</i></span><span>Points and interval</span><span>Against threshold</span></div>`;
    into("detail",join(show,([k,[label,panels,explain]])=>{
      const add=db.estimates.filter(r=>panels.includes(r.panel));
      return `<section class="estim-section"><h2>${label}</h2><p class="explain estim-rec">${explain}</p>
        ${titles}${join(add,r=>row(r,scale/100))}</section>`;
    })+`<p class="caption">The labels use exact bounds before rounding. “Can reach” includes the chosen threshold, while “spans both” includes both thresholds. These limits describe the sampled work. Project dependence, selective enrollment and follow-up questions chosen after earlier results can affect interpretation.</p>`);
    for(const d of document.querySelectorAll("details[data-estimate]")) if(opened.includes(d.dataset.estimate)) d.open=true;
  }
  for(const key of ["eff-filter","eff-family","eff-size"]) el(key).onchange=refresh;
  refresh();
}
