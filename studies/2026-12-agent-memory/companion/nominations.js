// A job can have many earlier decisions. The two audits reuse labels for the same pair.
function compareNominations() {
  const jobs = db.nominations;
  if (!jobs) return;
  const labels = {
    single: "Single nomination only",
    calendar: "Calendar only",
    same: "Both, same release",
    different: "Both, different releases",
    none: "Neither",
  };
  const sources = {
    lexical: "First discussion hit",
    callable: "Cross-file call",
    line: "Earlier change to a line",
    issue_reference: "Issue citation",
    before_reference: "Early discussion citation",
    later_only: "Later discussion citation",
    empty: "No earlier candidate",
  };
  const grade = {
    revise: "Reconsider",
    preserve: "Preserve",
    pointer: "Related mechanism",
    unrelated: "Unrelated",
    empty: "Empty",
  };
  const earlier = (r) => db.calendar.filter((v) => v.job === r.id);
  if (
    jobs.length !== 127 ||
    jobs.some((r) => {
      const keys = earlier(r).map((c) => c.earlier);
      return keys.length !== r.jobs.length || r.jobs.some((k) => !keys.includes(k));
    })
  )
    throw new Error("Nomination audit mismatch");
  const title = (r) => r.project + " #" + r.id.split("-").pop();
  const cite = (href, name) =>
    `<a href="${safe(href)}" target="_blank" rel="noopener noreferrer">${safe(name)}</a>`;
  function link(r) {
    const x = grade[r.assessment];
    const y =
      r.support !== "-"
        ? " · Clue in " + { code: "checkout", request: "request", discussion: "discussion" }[r.support]
        : "";
    const ref = r.earlier_pr ? cite(r.earlier_pr, "#" + r.earlier.split("-").pop()) + " · " : "";
    return `<p><b>${ref}${safe(x + y)}</b></p><p>${safe(r.interpretation)}</p>`;
  }
  el("summary").insertAdjacentHTML(
    "beforeend",
    `<details id="nominationReview" class="signal-view"><summary>Which decisions did the first lead miss?</summary>
   <p class="explain">We reviewed at most one earlier candidate for each of 127 requests, then checked the same requests against the wider calendar. These are retrospective judgments across both kinds of decision. A request with several relevant releases counts once.</p>
   <div class="later-filter"><label for="nominationGroup">Found through</label><select id="nominationGroup">
   ${join(Object.entries(labels), ([k, t]) => opt(k, t + " · " + jobs.filter((x) => x.comparison === k).length, "single"))}</select>
   <label for="nominationJob">Later request</label><select id="nominationJob"></select></div>
   <div id="nominationDetail" aria-live="polite"></div>
   <p class="caption">All 27 cross-file leads and a sample of 100 of the other 925 requests entered the first review. The single nomination identified a decision in 30 cases. The calendar identified one in 33. The union reached 46. An identical pair keeps its earlier judgment. Either review could miss relevant history.</p>
   </details>`,
  );
  function render(id) {
    const item = jobs.find((r) => r.id === id);
    const related = earlier(item);
    const route = !item.earlier
      ? ""
      : item.in_schedule === "0"
        ? "Outside the calendar"
        : item.considered === "1"
          ? "Also in the calendar review"
          : "Eligible but absent from the reviewed set";
    into(
      "nominationDetail",
      `<p class="cap">${cite(item.pr, title(item))} · ${item.stratum === "lead" ? "Cross-file lead" : "Ordinary sample"}</p>
  <div class="ledger"><div><span class="eyebrow">Single nomination</span>
    <p class="caption">${sources[item.source]}</p>${link(item)}
    <p class="caption">${route}</p></div>
    <div><span class="eyebrow">Calendar review</span>
    <p>${item.pool} candidate${item.pool === 1 ? "" : "s"} reviewed<br>${related.length} with a decision</p>
    <p class="caption">Candidates came from file matches or memory returns. Some nominations came from outside the calendar.</p></div>
    <div><span class="eyebrow">Earlier decisions</span>
    ${related.length ? join(related, (r, i) => link(r) + `<button data-nominate="${i}" class="signal-jump">Inspect pair #${safe(r.earlier.split("-").pop())} ↓</button>`) : "<p>No decision identified in the calendar review.</p>"}</div>
    </div>`,
    );
    click("[data-nominate]", (b) => {
      const r = related[Number(b.dataset.nominate)];
      Object.assign(state, { kind: r.assessment, task: r.id, shown: "all", repository: "" });
      historyPage();
      el("pick").focus({ preventScroll: true });
      el("detail").scrollIntoView({ block: "start" });
    });
  }
  function list() {
    const rows = jobs.filter((q) => q.comparison === el("nominationGroup").value);
    into(
      "nominationJob",
      join(rows, (r) => opt(r.id, title(r), rows[0].id)),
    );
    render(rows[0].id);
  }
  change("nominationGroup", list);
  change("nominationJob", render);
  list();
}
