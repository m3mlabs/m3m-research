// The nested Triage comparison reuses cases and evidence, never the native verdict.
function ticketGroups(add, test, control) {
  const all = (r) => ["archive","summary","source"].map((k) => r.job[k][0]);
  const linked = (r) => r.job.summary[0];
  const opening = (r) => r.s.thread.opening.ticket;
  add("tested", "Behavior separately tested", (r) => !!linked(r).support);
  add("just-note", "Only the note gave direct support", (r) => linked(r).support?.revised_only);
  add("comment", "Comment returned by search arm", (r) => r.job.archive[0].before.target);
  add("any", "Full note before editing", (r) => linked(r).before.handoff);
  add("none", "Note attached, no full return before edit", (r) =>
    !linked(r).reuse && linked(r).before.handoff === 0);
  add("automatic", "Note via search hook", (r) => linked(r).before.search_hook);
  add("manual", "Note via explicit query", (r) => linked(r).before.manual);
  add("with-discussion", "Note and discussion returned", (r) =>
    linked(r).before.handoff && linked(r).before.thread);
  add("abstain", "Writer abstained", (r) => linked(r).reuse);
  add("split", "Search and linked outcomes differ", (r) => !!r.s.thread.native);
  add("untimed", "At least one unknown edit time", (r) => all(r).some((s) => !s.timing));
  add("both-early", "Different verdicts, both passed old tests", (r) =>
    opening(r).strict && opening(r).pairs[test + "_" + control] === "both_pass");
  add("separate", "Old tests separated the winner", (r) =>
    opening(r).strict && opening(r).pairs[test + "_" + control] === "separated");
}

function transferGroups(add) {
  const sides = [["preserved","absent"], ["linked","available"]];
  const changed = (r, a, b) => r.job[a][0].support?.choice !== r.job[b][0].support?.choice;
  const newEvidence = (r, a, b) => {
    const x = r.job[a][0].support, y = r.job[b][0].support;
    return x?.revised_only && y?.request === 0 && !y.discussion && !y.comment && !y.extra;
  };
  add("tested", "Behavior separately tested", (r) => !!r.job.absent[0].support);
  add("added", "Note fills a gap in the request", (r) => r.job.absent[0].support?.subset === "extra");
  const needed = r => r.s.thread.coverage.timing === "comments";
  add("need", "Sampled test · Comments add a requirement", needed);
  add("carry-test", "Sampled test · Note preserves it", r => needed(r) && r.s.thread.coverage.direct);
  add("narrow", "Sampled test · Preserved under strict reading", r => needed(r) && r.s.thread.coverage.narrow);
  add("gap-test", "Sampled test · Note gives only clues", r => needed(r) && !r.s.thread.coverage.direct);
  add("looked", "Asked for the available discussion", r => r.job.available[0].discover.reads);
  add("clue", "File name appeared before request", r => r.job.available[0].discover.earlier_any);
  add("prior-note", "Complete note before file request", r => r.job.linked[0].discover.earlier_note);
  add("three", "Three examples selected in advance", (r) => [5,12,18].includes(Number(r.s.thread.number)));
  add("abstain", "Writer abstained", (r) => r.job.preserved[0].reuse);
  add("file", "Discussion returned in file-only checkout", (r) => r.job.available[0].before.discussion);
  add("joint", "Received both discussion and note", (r) => {
    const b=r.job.linked[0].before;
    return b.discussion && b.handoff;
  });
  add("untimed", "At least one unknown edit time", (r) => Object.values(r.job).some(([s]) => !s.timing));
  for(const [a,b] of sides) {
    const route = a === "preserved" ? "Without file" : "With file";
    add(a+"-any", route+" · Full note before editing", (r) => r.job[a][0].before.handoff);
    add(a+"-search", route+" · Note via search hook", (r) => r.job[a][0].before.search_hook);
    add(a+"-manual", route+" · Note via explicit call", (r) => r.job[a][0].before.manual);
    add(a+"-new", route+" · New direct support in note", (r) => newEvidence(r,a,b));
    add(a+"-flip", route+" · Behavior changed", (r) => changed(r,a,b));
    add(a+"-split", route+" · Job grade changed", (r) => !!r.s.thread.unmarked?.[a]);
  }
}

function ticketJob(id, t, job, labels, link, unmarked=false) {
  const order = unmarked ? ["absent","preserved","available","linked"] : ["archive","summary","source"];
  const row = (a) => job[a][0];
  const result = (x) => x ? '<b class="up">Pass</b>' : '<b class="down">Fail</b>';
  const yn = (x) => x == null ? "?" : x ? "Yes" : "No";
  const line = (key) => {
    const s = row(key);
    const b = s.before;
    const events = [
      ["start", "at start"], ["read_hook", "via a tool"], ["search_hook", "via search"],
      ["manual", "via a query"],
    ].filter(([k]) => b[k]).map(([,word]) => word).join(", ");
    const handoff = !["preserved","linked","summary"].includes(key) || s.reuse ? "No note" : yn(b.handoff);
    return `<tr><td>${labels[key]}${s.reuse ? "<small>Base reused</small>" : ""}</td>
      <td>${yn(b.whole_issue)}</td><td>${yn(b.discussion)}</td>
      <td>${yn(b.thread)}</td><td>${handoff}<small>${events}</small></td>
      <td>${s.edited ? "Yes" : "No"}</td></tr>`;
  };
  const log = (key) => {
    const s = row(key);
    if(s.reuse) return "";
    const fmt = ([n, tool, before, event]) =>
      `<tr><td>${n}</td><td>${safe(tool)}</td><td>${yn(before)}</td><td>${safe(event)}</td></tr>`;
    const body = s.steps.length
      ? `<div class="tablewrap" role="region" tabindex="0" aria-label="${labels[key]} tool returns">
         <table><thead><tr><th>Step</th><th>Tool</th><th>Early</th><th>Observed</th></tr></thead>
         <tbody>${join(s.steps, fmt)}</tbody></table></div>`
      : '<p class="caption">No matching event in the log.</p>';
    return `<h3>${labels[key]}</h3>
      <p class="caption">${s.calls} calls · ${s.clipped} clipped returns</p>${body}`;
  };
  const support = (key) => {
    const s = row(key);
    const g = s.support;
    const reasons = [
      ["request", "Request"], ["discussion", "Discussion"], ["comment", "Cited comment"],
      ["extra", "Extra evidence on review"],
    ].filter(([k]) => g[k]).map(([,label]) => label);
    const ordinary = s.timing ? reasons.join(", ") || "No direct return" : "?";
    const checked = g.uncertain ? "Uncertain" : result(g.choice);
    return `<tr><td>${labels[key]}</td><td>${ordinary}${g.clipped ? "<small>Clipped evidence</small>" : ""}</td>
      <td>${yn(g.handoff)}</td><td>${checked}</td><td>${result(g.selector)}</td>
      <td>${result(s.ok)}</td></tr>`;
  };
  const compare = (key) =>
    `<tr><td>${labels[key]}</td><td>${result(db.public.triage.jobs[id][key][0].ok)}</td>
    <td>${result(row(key).ok)}</td></tr>`;
  const choice = row(order[1]).support
    ? `<details id="ticketSupport"><summary>Did the worker get the tested rule?</summary>
       <p class="caption">We scored a document as direct support only if it specified the behavior in the separate program. A proposal can qualify even with competing advice. We checked ordinary returns for other evidence ${unmarked ? "in all four checkouts where the initial match failed." : "in search and linked sessions where the initial match failed. The expanded arm uses the initial match only."}</p>
       <div class="tablewrap" role="region" tabindex="0" aria-label="Direct evidence and implementation"><table>
         <thead><tr><th>Checkout</th><th>Ordinary support</th><th>Note support</th><th>Behavior</th><th>Test</th><th>Job</th></tr></thead>
         <tbody>${join(order, support)}</tbody></table></div>
       <p class="caption">Behavior is the separate program. Test is the individual historical test. Each needs two passes. The complete job also requires the other fixes and regression checks and uses its original verdict.</p></details>`
    : "";
  const reason = (x,question) => x ?
    `<details><summary>${question}</summary>
       <p class="handoff"><b>${labels[x.winner]} passed.</b> ${safe(x.evidence)}</p>
       <p class="caption"><strong>Another explanation.</strong> ${safe(x.alternative)} A single assessor compared the edits after reading the verdicts.</p></details>` : "";
  const split = unmarked ?
    reason(t.unmarked?.preserved,"Why did the repairs differ without the file?") +
    reason(t.unmarked?.linked,"Why did the repairs differ with the file?") :
    reason(t.native,"Why did the linked and search repairs differ?");
  const cross = unmarked ?
    otherCheckouts(id, row, result) :
    `<details id="ticketCompare"><summary>Compare these verdicts with Triage</summary>
      <div class="tablewrap"><table><thead><tr><th>Input</th><th>Packet</th><th>Checkout</th></tr></thead>
      <tbody>${join(order,compare)}</tbody></table></div>
      <p class="caption">The earlier packet supplied edit locations. Its base lacked the separate discussion, and readers had no interactive tools. Differences can reflect several changes at once.</p></details>`;
  return `<h3>What arrived before the first edit?</h3>
    <p class="caption">${unmarked ? "Two of four checkouts" : "Every checkout"} offered a separate discussion with ${t.n} dated ${t.n === 1 ? "comment" : "comments"}. ${link(t.link, "First comment")} · Issue ${safe(t.number)} in this study</p>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Evidence in native sessions">
     <table><thead><tr><th>Checkout</th><th>Request</th><th>Any discussion</th><th>Full thread</th><th>Full note</th><th>Edit attempted</th></tr></thead>
     <tbody>${join(order, line)}</tbody></table></div>
    <p class="caption">The cutoff is the first attempted edit, or submission for a worker who never tried to edit. A question mark means the cutoff was uncertain. A return documents access. It cannot establish that the worker attended to it.</p>
    ${choice}${unmarked ? transferTimeline(t.coverage, row, labels, result, yn) : ""}${split}
    <details id="ticketPaths"><summary>Follow the searches and returns</summary>
      <p class="caption">Step numbers count recorded returns. We show searches, Git history, errors and recognizable evidence. Early uses the same cutoff as the table above. One search can return both ordinary text and a linked note.</p>
      ${join(order, log)}</details>${cross}`;
}
