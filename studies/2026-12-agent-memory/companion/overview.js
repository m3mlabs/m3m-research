// The opening view uses whole jobs. Each drill-down retains its own planned endpoint.
function guide() {
  remember("overview");
  intro(
    "Search and memory across sessions",
    "What should a coding agent remember?",
    "We gave fresh workers the same task and changed what one inherited. Would a saved decision help when the source was searchable, when it disappeared or when a newer decision superseded it?",
  );
  const controls = (key) => {
    const pairs = db.native[key].pairs;
    const delta = pairs.map(({base, test}) => test.solved - base.solved);
    return {
      n: pairs.length,
      comparator: mean(pairs.map((r) => r.base.solved)),
      treatment: mean(pairs.map((r) => r.test.solved)),
      gained: delta.filter((x) => x > 0).length,
      lost: delta.filter((x) => x < 0).length,
    };
  };
  const routes = {
    effects: {view: "effects", endpoint: "all", family: "joint", margin: 10},
    A1: {view: "native", q: "A1", key: "r002"},
    A2: {view: "native", q: "A2", key: "r032"},
    B: {view: "native", q: "B", key: "r180"},
    C: {view: "native", q: "C", key: "r085"},
    release: {view: "writing", writer: "release", history: "", handoff: "writer"},
    merge: {view: "writing", writer: "merge", history: "", handoff: "writer"},
    decision: {view:"writing", handoff:"status", reader:"qwen", vcase:"v000", rating:"all", truth:"resolved"},
    dates: {view:"writing", handoff:"dates", dateCase:"d003", order:"all", timeline:"fix", subset:"all"},
    reviews: {view:"calendar", cited:"reviews", patchID:"bb45f5081a", population:"past", relation:"every", rankPair:"note", rankSubset:"all"},
    reports: {view:"calendar", cited:"reports", reportID:"1655", decisionSubset:"all", watchPolicy:"shown", reportMode:"trace"},
    joint: {view:"cost",cost:"joint",cohort:"all",caution:""},
    field: {view: "public", field: "field", comparison: "inherited_vs_reset"},
    strong: {view: "public", field: "strong", comparison: "summary_vs_archive"},
    triage: {view: "public", field: "triage", comparison: "summary_vs_archive"},
    ticket: {view: "public", field: "ticket", comparison: "summary_vs_archive"},
    revision: {view: "cost", cost: "revision", cohort: "stale", caution: ""},
    history: {view: "calendar", cited: false},
    cited: {view: "calendar", cited: true, audience: "point", reference: "595", method: "four", cap: "5"},
    reader: {view: "cost", cost: "reader"},
  };
  const result = (key) => {
    const {view, comparison} = routes[key];
    if (view === "native") return controls(key);
    if (view === "writing") return db.writing.stats[key];
    return db.public[key].stats[comparison];
  };
  function row(key, label, left, right) {
    const {n, comparator, treatment, gained, lost} = result(key);
    if (!n) return "";
    const count = (p) => Math.round(p * n);
    const groups = [
      [count(comparator) - lost, "twice"],
      [gained, "gain"],
      [lost, "loss"],
      [n - count(comparator) - gained, "blank"],
    ];
    const swatch = join(groups, ([v, shade]) => v ? `<i class="${shade}" style="width:${(100*v)/n}%"></i>` : "");
    return `<button class="outcome" data-open="${key}">
      <span><strong>${label}</strong><small>${left} → ${right}</small></span>
      <span class="job-total">${count(comparator)} → ${count(treatment)} <small>of ${n}</small></span>
      <span class="changes" aria-hidden="true">${swatch}</span>
      <span class="wins">${gained} won · ${lost} lost</span>
      <span aria-hidden="true">↗</span>
    </button>`;
  }
  const marker = (id, text) => `<span><i class="${id}"></i>${text}</span>`;
  const prompt = (destination, name, message) =>
    `<button class="question" data-open="${destination}"><strong>${name} <span aria-hidden="true">→</span></strong>${message}</button>`;
  into("summary", `<div class="overview">
    <div class="legend">
      <b>Whole jobs passed</b>
      ${marker("twice","Both")}
      ${marker("gain","Only second")}
      ${marker("loss","Only first")}
      ${marker("blank","Neither")}
    </div>
    <p class="caption">Each bar covers all pairs in one row. Open a row for individual cases or <button class="all-estimates" data-open="effects">compare all 40 estimates</button> with their uncertainty intervals.</p>
    <h2>Customer decisions</h2>
    <p class="explain">We generated 192 release histories and split them evenly between Astra in Codex and Opus in Claude Code. Ordinary search stayed available. Each job required six correct conversions.</p>
    ${row("A1","All approvals searchable","Archive","Add current records")}
    ${row("A2","Two approvals expired","Archive","Add current records")}
    ${row("B","Three rules revised","Old records","Current records")}
    ${row("C","The same words after expiry","Code comments","Linked records")}
    ${row("release","A previous agent writes the record","Routine task","Ask for an m3m handoff")}
    ${row("merge","Writer’s files cross the branch","Files","Add the same writer’s store")}
    <p class="caption">The last three comparisons use Opus and the same expiry histories. The final row includes 49 writers who left files and 15 who did not. Open it to separate the two groups.</p>
    <h2>Public Python repairs</h2>
    <p class="explain">We checked Opus edits against historical tests. In the first row workers searched full checkouts. In the next two they received fixed code windows and search results.</p>
    ${row("field","Earlier fixes in the checkout","Search","Add release pointers")}
    ${row("strong","An earlier commit","Base","Add a Qwen4 note")}
    ${row("triage","The current issue discussion","Base","Add an Opus note")}
    <p class="caption">Supplying the full discussion also gave 85 passes on 114 jobs, exchanging six wins each with the note. We then put the same discussions on disk where every worker could search them.</p>
    ${row("ticket","The discussion is searchable","Search","Add the linked note")}
    <p class="caption">The last two comparisons use the same 114 issues. The checkout also changed which tools and code the worker could use. The difference between these studies cannot isolate the effect of search.</p>
  </div>`);
  into("detail", `<div class="head"><h2>What do the pass counts miss?</h2></div>
    <div class="questions">
      ${prompt("revision","Hidden release errors","Two policies solved none of 32 jobs. The original tests accepted 5 errors with the archive alone and 29 with obsolete records.")}
      ${prompt("history","What survives in code","Trace an earlier decision into a later job. Compare what a file read and an explicit lookup would have returned.")}
      ${prompt("cited","A choice returns after ten years","See what a Phoenix developer cited and how a reviewer could have found it. Compare search methods on 768 historical changes.")}
      ${prompt("reader","The cost of a handoff","Vary the fraction of jobs with expired approvals and the price of an unresolved request. Both assumptions are yours.")}
      ${prompt("decision","Acting on a confirmed record","The writer supplied the correct rule. Does changing its status make a reader more willing to implement it?")}
      ${prompt("joint","The cost across two shifts","Count tokens for writing and reading. Vary the consequences of a wrong release or a delay.")}
      ${prompt("reviews","When the work crosses files","Trace 986 engineering references. See when a writer could have anticipated the next file and whether the reader chose the right change.")}
      ${prompt("dates","When a record gets old","Check which decision the reader followed when the dates on the record and in the ordinary archive disagreed.")}
      ${prompt("reports","When someone records a decision","Follow 55 choices from other conversations. Remove a report, search for it again or test how often an edit would call for review.")}
    </div>
    <p class="caption">The controlled expiry rate was chosen for the study. No field loss rate was measured. An AI assistant conducted the research and qualitative assessments for m3m. The working paper awaits independent review.</p>`);
  click("[data-open]", (button) => {
    Object.assign(state, {
      match: "all", category: "all", search: "", group: "all", id: "",
    }, routes[button.dataset.open]);
    render();
    const heading = document.querySelector("h1");
    heading.tabIndex = -1;
    heading.focus({preventScroll:true});
    window.scrollTo(0, 0);
  });
}
