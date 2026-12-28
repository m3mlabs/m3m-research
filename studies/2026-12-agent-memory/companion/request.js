const searchStarts = [
  ["edit", "Later edits"],
  ["issue", "Issue · top three"],
  ["first", "Issue · first hit"],
  ["matched", "Issue · matched count"],
];
function searchTable(label, entries) {
  return `<div class="tablewrap" tabindex="0" role="region" aria-label="${label}">
    <table><thead><tr><th>Start near</th><th>Cited code</th><th>History</th>
      <th>Read hook</th><th>Lookup</th><th>Extra</th></tr></thead>
    <tbody>${entries}</tbody></table></div>`;
}
function compareRequests(population) {
  if (!population[0].request) return;
  el("summary").insertAdjacentHTML("beforeend", `<details id="issueSearch" class="signal-view">
      <summary>Would a search work without knowing where to edit?</summary>
      <p class="explain">We used the dated issue to search the current code with BM25. We selected the highest scoring 21-line blocks in three different files. We then read those blocks with up to eight links for each earlier release. This uses the same stored pointers in every row.</p>
      <div class="later-filter"><label for="evidenceType">Include</label>
        <select id="evidenceType"><option value="file">Evidence cited in code</option>
        <option value="all">All reviewed decisions in this tab</option></select>
      </div>
      <div id="requestTally" aria-live="polite"></div>
      <p class="caption">The original reads start near the later edits. Matched count gives the issue search the same number of reads on each job. History counts the earlier change among five discussion hits, earlier citations, Git attribution or the five latest changes to each read file. Extra counts a pointer returned by the hook or the regional lookup where both cited lines and history missed. Without a code citation we count history only.</p>
      <p class="caption">An earlier change is a lead to inspect. It can omit the reason or have been superseded. These 411 pairs across both tabs came from the earlier review. The separate comparison below includes leads first found through the issue.</p>
    </details>`);
  function tally() {
    const group = population.filter((r) => el("evidenceType").value === "all" || r.distance);
    const n = new Set(group.map((v) => v.job)).size;
    const table = join(searchStarts, ([name,label]) => {
      const xs = group.map((e) => e.request[name]);
      const sum = (k) => xs.reduce((v,d) => v+d[k], 0);
      const extra = xs.filter((d) => d.either && !d.history && !d.any_line).length;
      return `<tr><td>${label}</td><td>${sum("any_line")}</td><td>${sum("history")}</td>
        <td>${sum("read")}</td><td>${sum("lookup")}</td><td>${extra}</td></tr>`;
    });
    into("requestTally", `<p class="caption">${group.length} pairs on ${n} jobs. Cited code counts pairs with at least one cited line in the reads. Columns overlap.</p>`+
      searchTable("Leads under four ways to start reading", table));
  }
  change("evidenceType",tally);
  tally();
  if (db.retrieval) fullSurvey();
}
function requestLines(r, link, yes) {
  if(!r.request) return "";
  const table = join(searchStarts, ([key, label]) => {
    const d = r.request[key];
    const hits = d.cited_lines ? d.returned_lines + " of " + d.cited_lines : "—";
    const routes = [
      ["discussions","Discussion or citation"],["blame","Blame"],["recent","File log"]
    ].filter(([k]) => d[k]).map(([,l]) => l).join(", ");
    return `<tr><td>${label}</td><td>${hits}</td><td>${yes(d.history)}<small>${routes}</small></td>
       <td>${yes(d.read)}</td><td>${yes(d.lookup)}</td>
       <td>${yes(d.either && !d.any_line && !d.history)}</td></tr>`;
  });
  const files = join(r.query.cells, ([path, first,last]) => {
    const file=path.split("/").map(encodeURIComponent).join("/");
    const url=`https://github.com/${r.project}/blob/${r.query.rev}/${file}#L${first}-L${last}`;
    return `<li>${link(url, path + " · " + first + "–" + last)}</li>`;
  });
  return `<details id="requestLines"><summary>Start with the issue and no edit locations</summary>
    <p class="caption">The ${link(r.issue,"issue")} matched ${fixed(r.query.files)} files on the opening revision. We read the three leading results below. These links open public snapshots.</p>
    <ol class="ranked-paths">${files}</ol>
    ${searchTable("Where the earlier change appeared on this job",table)}
    <p class="caption">History combines discussion, citation and Git results. Read hook and Lookup track one earlier change, including outdated links. Extra means a pointer appeared when neither history nor the cited code returned a lead. The other controls above this case affect the Qwen4 notes only.</p></details>`;
}
