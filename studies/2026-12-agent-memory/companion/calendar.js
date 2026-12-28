// Choose a location conditional on the decision to save. Keep author behavior separate.
const policies = {
  plain: "SAVE",
  plain_mean: "SAVE · rotate",
  site: "SAVE Site",
  site_mean: "SAVE Site · rotate",
  display: "First displayed",
  first: "First in file order",
  widest: "Longest span",
  other_all: "Fitted · all returns",
  other_preserve: "Fitted · keep",
  other_paths: "Fitted · keep without Qwen4",
};
function compareLocations(population) {
  if (!population[0].grid.picks) return;
  el("summary").insertAdjacentHTML(
    "beforeend",
    `<details id="locationStudy" class="signal-view">
    <summary>What if the writer had to choose one location?</summary>
    <p class="caption">We supplied the start of a save command to Qwen4 on 867 earlier releases. We followed the digit it preferred, even when it would have skipped the record. In the rotation check each option took every position once. We averaged its conditional probabilities across positions.</p>
    <div class="later-filter"><label for="locationSample">Include</label>
      <select id="locationSample"><option value="all">All pairs</option><option value="sensitive">Only some locations work</option><option value="miss">Outside five search results</option></select>
    </div>
    <div id="locationTally" aria-live="polite"></div>
    <p class="caption">The fitted rankings learn from older comparisons at other GitHub owners. The first uses all pairs where some locations worked and others did not. The second uses only decisions worth keeping. The third also excludes Qwen4 scores. No ranking updated the language model. Open a pair below to check what training data existed on its date.</p>
    <p class="caption">The location test stores one pointer per option and tries a line lookup around later edits. Each count is an opportunity to see the earlier release. A pointer does not explain the decision. Nothing here requires that the writer volunteered a note.</p>
  </details>`,
  );
  function show() {
    const k = el("locationSample").value;
    const sample = population.filter(
      (r) =>
        k === "all" ||
        (k === "miss" ? r.rank > 5 : r.grid.hits.length && r.grid.hits.length < r.grid.order.length),
    );
    const search = (r) => r.rank <= 5;
    const n = (rows, key) => new Set(rows.map((r) => r[key])).size;
    function line(name, test, highlight = false) {
      const q = sample.filter((r) => test(r.grid));
      return `<tr class="${highlight ? "active" : ""}"><td>${name}</td><td>${q.length}</td><td>${n(q, "job")}</td><td>${n(q, "earlier")}</td>
       <td>${q.filter((r) => !search(r)).length}</td><td>${sample.filter((r) => search(r) || test(r.grid)).length}</td></tr>`;
    }
    const random = sample.reduce((v, r) => v + r.grid.hits.length / r.grid.order.length, 0);
    const mismatch = sample.filter(
      (r) => Boolean(r.grid.returns.deployed) !== r.grid.hits.includes(r.grid.picks.plain),
    ).length;
    const total = (key) => sample.filter((r) => r.grid.returns[key]).length;
    into(
      "locationTally",
      `<p class="explain">${sample.length} pairs across ${n(sample, "job")} jobs. Search alone brought back ${sample.filter(search).length} pairs. A uniform draw of one location per release would return ${random.toFixed(1)} on average.</p>
      <div class="tablewrap" role="region" aria-label="Pairs reached by a location policy" tabindex="0"><table>
      <thead><tr><th>Location</th><th>Pairs</th><th>Jobs</th><th>Releases</th><th>New pairs</th><th>Union</th></tr></thead><tbody>
       ${join(Object.entries(policies), ([key, name]) => line(name, (g) => g.hits.includes(g.picks[key]), key === "plain"))}
       ${line("Any location", (g) => g.hits.length)}
       ${line("Multiple links", (g) => g.returns.regional)}
      </tbody></table></div>
      <p class="caption">New pairs were missing from the five discussion results. Union counts pairs on either route. Any location counts a hit anywhere on the menu. Multiple links uses the earlier store with one pointer attached to several locations.</p>
      <p class="explain">With one pointer at the original SAVE choice in a separate store, short reads returned ${total("hook")} pairs, line lookup ${total("deployed")} and whole-file lookup ${total("file")}. The line result differed from the location test on ${mismatch} pairs.</p>`,
    );
  }
  change("locationSample", show);
  show();
}

// A row represents one older release and one subsequent integration.
function calendar() {
  intro(
    "Following a decision",
    "What happened to the earlier rule?",
    "In 411 pairs, an earlier decision mattered to a later change under our retrospective review. Explore the proposed note, its delivery, and what a separate review of the change would have raised.",
  );
  const modes = { preserve: "Preserve the rule", revise: "Reconsider the rule" };
  const expanded = state.admission === "expanded";
  const routes = {
    read: "Short read",
    lookup: "Look up lines",
    file: "Look up whole file",
  };
  const admission = { original: "Original instructions", expanded: "Also accept “Site”" };
  const population = db.calendar
    .filter((r) => r.assessment === state.kind)
    .map((r) => (expanded && r.expanded ? { ...r, ...r.expanded } : r));
  const delivered = (r) => r["chosen_" + state.delivery];
  const verified = (r) => r.strict && delivered(r);
  const unique = (a, key) => new Set(a.map((r) => r[key])).size;
  const tally = (predicate) => population.filter(predicate).length;
  const body = [
    ["Pairs with an earlier decision", population.length],
    ["A note was saved", tally((r) => r.save)],
    ["Supported and states the rule", tally((r) => r.strict)],
    ["Also returned by this route", tally(verified)],
  ];
  const census = Object.keys(modes).map((key) => [
    key,
    modes[key],
    db.calendar.filter((r) => r.assessment === key).length,
  ]);
  into(
    "summary",
    `<div class="tabs">${join(
      census,
      ([code, title, n]) =>
        `<button data-mode="${code}" aria-pressed="${code === state.kind}">${title} · ${n}</button>`,
    )}
    </div>
    <div class="publicControls">
      <label>Save format<select id="admission">${join(Object.entries(admission), ([k, v]) => opt(k, v, state.admission))}</select></label>
      <label>Delivery<select id="delivery">${join(Object.entries(routes), ([k, v]) => opt(k, v, state.delivery))}</select></label>
    </div>
    <div class="chain">${join(
      body,
      ([label, n]) =>
        `<div><b>${n}</b><span>${label}</span><i><u style="width:${(100 * n) / population.length}%"></u></i></div>`,
    )}
    </div><p class="caption">These ${population.length} pairs connect ${unique(population, "earlier")} releases with ${unique(population, "job")} later jobs. This route returned a fully supported rule from Qwen4’s chosen location for <b>${unique(population.filter(verified), "job")} of those jobs</b>. ${expanded ? "This follow-up accepted 20 additional saves from the same replies." : "The original policy accepted nine saves across all releases."} ${state.delivery === "file" ? "Whole-file lookup is a follow-up check." : ""} Reads use later edit locations. ${state.kind === "revise" ? "An accurate account of an earlier decision can be unsafe to follow." : ""} No repair was run from these notes.</p>`,
  );
  compareLocations(population);
  compareRequests(population);
  compareNominations();
  for (const field of ["admission", "delivery"]) {
    change(field, (v) => {
      state[field] = v;
      historyPage();
      el(field).focus();
    });
  }
  click("[data-mode]", (b) => {
    state.kind = b.dataset.mode;
    state.shown = "all";
    state.repository = "";
    state.task = "";
    historyPage();
    document.querySelector('[data-mode="' + state.kind + '"]').focus();
  });
  const projects = [...new Set(population.map((r) => r.project))];
  if (!projects.includes(state.repository)) state.repository = "";
  const portion = population.filter((r) => !state.repository || state.repository === r.project);
  const available = [
    ["all", "All pairs", () => true],
    ["draft", "Note proposed", (r) => r.save],
    ["found", "Issue search returns a cited line", (r) => r.request?.issue.any_line],
    ["trigger", "Issue search brings back a pointer", (r) => r.request?.issue.either],
    ["extra", "Issue search adds a pointer beyond Git and discussions", (r) =>
      r.request?.issue.either && !r.request.issue.history && !r.request.issue.any_line],
    ["strict", "Note supported and complete", (r) => r.strict],
    ["matched", "Supported rule returned by this route", verified],
    ["returned", "Any note returned by this route", delivered],
    ["expanded", "Added by accepting Site", (r) => r.extra],
    ["lookup", "Found by line lookup but missed on read", (r) => r.chosen_lookup && !r.chosen_read],
    ["file", "Found only by whole-file lookup", (r) => r.chosen_file && !r.chosen_lookup && !r.chosen_read],
    ["month", "Under 30 days later", (r) => r.days < 30],
    ["quarter", "At least 90 days later", (r) => r.days >= 90],
    ["year", "At least 365 days later", (r) => r.days >= 365],
    ["since", "At least ten newer releases", (r) => r.newer >= 10],
    ["near", "At least one cited line in the read", (r) => r.distance?.visible],
    ["beyond", "All cited lines outside the reads", (r) => r.distance?.all_out],
    ["away", "All cited lines in other files", (r) => r.distance?.other_files],
    ["carried", "Rule returned, cited lines outside", (r) => r.distance?.all_out && verified(r)],
    [
      "depends",
      "Only some locations would work",
      (r) => r.grid.hits.length > 0 && r.grid.hits.length < r.options.length,
    ],
    ["indifferent", "Every location would work", (r) => r.grid.hits.length === r.options.length],
    ["unreachable", "No location would work", (r) => !r.grid.hits.length],
    ["other-route", "No location works, search finds it", (r) => !r.grid.hits.length && r.rank <= 5],
    ["search-miss", "Some location works, search misses", (r) => r.grid.hits.length && r.rank > 5],
    [
      "conditional",
      "Forced SAVE reached a pair missed by search",
      (r) => r.grid.returns?.deployed && r.rank > 5,
    ],
    ["moved", "Rotating options changed the top location", (r) => r.grid.stable === false],
    ["fitted-gain", "Fitted placement found what SAVE missed",
      (r) => r.grid.training && r.grid.hits.includes(r.grid.picks.other_preserve) && !r.grid.returns.deployed],
    ["fitted-loss", "Fitted placement lost what SAVE found",
      (r) => r.grid.training && !r.grid.hits.includes(r.grid.picks.other_preserve) && r.grid.returns.deployed],
    [
      "changed-hit",
      "Averaging rotations changed the return",
      (r) =>
        r.grid.picks &&
        r.grid.hits.includes(r.grid.picks.plain) !== r.grid.hits.includes(r.grid.picks.plain_mean),
    ],
    ["silent", "Writer left no usable response", (r) => !r.save],
    ["miss", "Outside the first five search hits", (r) => r.rank > 5],
    ["review", "Wide pointer raised at review", (r) => r.raised],
    ["prior", "Wide pointer raised earlier too", (r) => r.raised && r.pending],
    ["none", "No review alert for the pointer", (r) => r.checked && r.saved && !r.raised],
  ]
    .map(([key, t, f]) => [key, t, portion.filter(f)])
    .filter(([, t, x]) => x.length);
  if (!available.some(([k]) => k === state.shown)) state.shown = "all";
  const list = available.find(([k]) => k === state.shown)[2];
  if (!list.some((r) => r.id === state.task)) state.task = list[0].id;
  const short = (id) => "#" + id.split("-").pop();
  const title = (r) => r.project + " · " + short(r.earlier) + " → " + short(r.job);
  into(
    "detail",
    `<div class="head"><h2>Inspect a pair</h2><span class="cap">${list.length} of ${population.length} pairs</span></div>
     <div class="publicControls">
       <label>Project<select id="repo">${opt("", "All projects", state.repository)}${join(projects, (s) => opt(s, s, state.repository))}</select></label>
       <label>Show<select id="predicate">${join(available, ([key, t, x]) => opt(key, t + " (" + x.length + ")", state.shown))}</select></label>
     </div>
     ${picker(list, state.task, title)}<div class="reader" id="timeline"></div>`,
  );
  for (const [id, k] of [
    ["repo", "repository"],
    ["predicate", "shown"],
  ]) {
    change(id, (v) => {
      state[k] = v;
      historyPage();
      el(id).focus();
    });
  }
  function show(id) {
    state.task = id;
    const r = list.find((x) => x.id === id);
    remember("history", r.id, state.admission, state.delivery);
    const a = (href, tag) =>
      `<a href="${safe(href)}" target="_blank" rel="noreferrer noopener">${safe(tag)}</a>`;
    const verdict = (x) => (x ? '<b class="up">Yes</b>' : "No");
    function distance(d) {
      if (!d) return "";
      const address = (p, start, end) => {
        const ref = p.split("/").map(encodeURIComponent).join("/");
        return `https://github.com/${r.project}/blob/${d.revision}/${ref}#L${start}${end ? "-L" + end : ""}`;
      };
      const coords = (x) =>
        a(address(x.path, x.line || x.start, x.end), x.path + ":" + (x.line || x.start + "-" + x.end));
      const extent = (x) =>
        x.band === "inside"
          ? "In the read"
          : x.band === "elsewhere"
            ? "In another file"
            : fixed(x.gap) + " line" + (x.gap === 1 ? "" : "s") + " away";
      return `<details class="cite-distance"><summary>Where the evidence was · ${d.visible} of ${d.citations.length} cited lines in the reads</summary>
        <div class="audit"><section><h3>Scripted local reads</h3>${join(d.reads, (x) => `<p>${coords(x)}</p>`)}</section>
          <section><h3>Evidence at opening</h3>${join(d.citations, (x) => `<p>${coords(x)}<br>${extent(x)}${x.test ? " · Test file" : ""}</p>`)}</section></div>
        <p class="caption">We used the later edit to pick the initial reads. Each link goes to the earlier checkout. Distance counts lines to the nearest read boundary in the same file. The cited lines support the assessor’s judgment. A worker could find equivalent evidence elsewhere.</p></details>`;
    }
    const unavailable = {
      no_site: "No admissible location.",
      skip: "The writer chose to skip this release.",
      capped: "The response reached the token limit.",
      format: "The response did not fit the note format.",
      site: "The writer chose an invalid location.",
      missing: "No model response was collected.",
    };
    const point = r.options[r.selected];
    function sites({ order, hits, sites, commit, picks, stable, training }) {
      const group = population.filter((x) => x.earlier === r.earlier);
      const stamp = (value) => new Date(value * 1000).toISOString().slice(0, 10);
      const cite = (span) => {
        const divide = span.lastIndexOf(":");
        const path = span.slice(0, divide).split("/").map(encodeURIComponent).join("/");
        const loc = span.slice(divide + 1).replace("-", "-L");
        return a(`https://github.com/${r.project}/blob/${commit}/${path}#L${loc}`, span);
      };
      return `<details class="site-list"><summary>Could a different link help? · ${hits.length} of ${sites.length} locations reached this job</summary>
       <p class="explain">For each option, we stored a pointer to the earlier commit and looked up the regions around later edits. This separate test bypasses the choice to save. A pointer carries no rule.</p>
       ${picks ? `<p class="caption">With SAVE supplied, option ${order.indexOf(picks.plain) + 1} won. ${order.length === 1 ? "This was the only location." : stable ? "It won in every position." : "Rotating the menu changed the winner."} The labels below mark the selected locations in the separate tests. Only “Writer’s save” describes an accepted note.</p>` : ""}
       ${training ? `<p class="caption" id="fitted">On ${stamp(training.at)} the fitted “keep” ranking used ${training.n} comparisons from ${training.contributors} other owners. ${training.latest ? "The latest eligible repair landed on " + stamp(training.latest) + "." : "With no training data the first location in file order wins."} It chose option ${order.indexOf(picks.other_preserve) + 1}.</p>` : ""}
       <div class="tablewrap" tabindex="0" role="region" aria-label="Returns by location"><table><thead><tr><th>Menu</th><th>Earlier location in display order</th><th>Here</th><th>Across jobs</th></tr></thead>
         <tbody>${join(order, (j, i) => {
           const rerouted = sites[j] && sites[j] !== r.options[j];
           const stored = !sites[j]
             ? "Could not register"
             : rerouted
               ? "Registered at " + cite(sites[j])
               : "";
           const where = [j === 0 && "First in file order", j === r.selected && "Writer’s save"].filter(
             Boolean,
           );
           if (picks)
             for (const key of ["plain", "plain_mean", "site", "site_mean", "widest", "other_preserve"])
               if (picks[key] === j) where.push(policies[key]);
           return `<tr${hits.includes(j) ? ' class="active-route"' : ""}><td>${i + 1}</td>
            <td>${cite(r.options[j])}${where.length ? "<small>" + where.join(" · ") + "</small>" : ""}${stored ? "<small>" + stored + "</small>" : ""}</td>
            <td>${verdict(hits.includes(j))}</td><td>${group.filter((x) => x.grid.hits.includes(j)).length} / ${group.length}</td></tr>`;
         })}</tbody></table></div>
       <p class="caption">The last column includes every later job in this decision category for the same release. The panel uses explicit line lookup regardless of the delivery control above. Even a matched link might never appear on an ordinary read.</p></details>`;
    }
    const sources = {
      code: "checkout",
      discussion: "discussion",
      request: "request",
      history: "earlier history",
      uncertain: "uncertain source",
    };
    const fidelity = {
      supported: "Supported by the input",
      exceeds: "Goes beyond the evidence",
      wrong: "Contains an error",
    };
    const matches = {
      states: "States the point needed later",
      hints: "Hints at the point needed later",
      other: "Addresses something else",
    };
    const summary = r.save
      ? `${r.extra ? "<p><b>Accepted in the follow-up only.</b> The writer repeated the word Site from the menu.</p>" : ""}<p class="handoff">${r.handoff ? safe(r.handoff) : "The note is withheld from this file."}</p>
      <p><b>${safe(fidelity[r.evidence])}</b> · ${r.placement === "direct" ? "On the relevant code" : safe(r.placement)}</p>
      <p>${safe(r.rationale)}</p><p><b>${safe(matches[r.match])}</b>${r.limit === "na" ? "" : r.limit === "check" ? ". Requests a check." : ". No warning to recheck."}</p><p>${safe(r.why)}</p>
      <details><summary>Writer’s proposed location</summary><p><code>${safe(point)}</code></p>
      <p>First in file order<br><code>${safe(r.options[0])}</code></p>
      <p>The writer saw ${r.options.length} options in shuffled order. If registration failed, one local adjustment was allowed.</p></details>`
      : `<p class="handoff">${safe(unavailable[r.status])}</p>`;
    const reference = `<div class="tablewrap"><table>
      <thead><tr><th>Qwen4 note</th><th>Chosen</th><th>First</th></tr></thead>
      <tbody>${join(
        [
          ["Saved", "saved"],
          ["Short read", "read"],
          ["Line lookup", "lookup"],
          ["File lookup", "file"],
        ],
        ([txt, f]) =>
          `<tr class="${state.delivery === f ? "active-route" : ""}"><td>${txt}</td><td>${verdict(r["chosen_" + f])}</td><td>${verdict(r["first_" + f])}</td></tr>`,
      )}
      </tbody></table></div>`;
    const audit = !r.checked
      ? "The tree check prevented replay."
      : !r.saved
        ? "No wide pointer was stored."
        : r.raised
          ? (r.pending
              ? "The alert already existed at the parent revision."
              : "The alert was absent from the parent’s drift list.") +
            (r.unresolved ? " At least one location could not be resolved." : " All locations resolved.")
          : "The confirmed pointer did not appear in the review.";
    into(
      "timeline",
      `<div class="band"><h3>${safe(title(r))}</h3><span>${r.days < 1 ? "Under a day" : fixed(r.days) + (r.days === 1 ? " day" : " days")} between events</span></div>
       <p class="handoff">${safe(r.interpretation)}</p>
       <p class="explain">The assessor classified the earlier decision as one to <b>${r.assessment === "revise" ? "reconsider" : "preserve"}</b>. A clue was available in the ${sources[r.support]}. The later job had ${r.newer || "no"} newer eligible ${r.newer === 1 ? "release" : "releases"} in the study calendar.</p>
       ${distance(r.distance)}
       ${requestLines(r, a, verdict)}
       ${sites(r.grid)}
       <div class="ledger pathway">
        <div><span class="eyebrow">1 &nbsp; Integrated · ${r.start}</span><h3>What to save</h3>
        <p>${a(r.earlier_issue, "Earlier issue")} &ensp; ${a(r.earlier_pr, "Change " + short(r.earlier))}</p>
        ${summary}</div>
        <div><span class="eyebrow">2 &nbsp; Opened · ${r.next}</span><h3>What resurfaced</h3>
        <p>${a(r.issue, "Later issue")}</p>
        <p>Searching earlier discussions with the new issue ranked this release <b>${fixed(r.rank)}</b>. A check of the same code locations gave the following results.</p>
        ${r.save ? reference : "<p>No note was available for the test.</p>"}
        <p>In a separate store we attached a pointer to as many as eight locations. On read ${verdict(r.read)} · By lookup ${verdict(r.lookup)}</p></div>
        <div><span class="eyebrow">3 &nbsp; Integrated · ${r.end}</span><h3>What to revisit</h3>
        <p>${a(r.pr, "Change " + short(r.job))}</p>
        <p>Review was tested on the wide pointer. ${audit}</p>
        ${
          r.checked && r.saved
            ? `<div class="tablewrap"><table><tbody>${join(
                [
                  ["Original file touched", "files"],
                  ["Listed as proposal", "proposal"],
                  ["Raised if confirmed", "raised"],
                ],
                ([label, key]) => `<tr><td>${label}</td><td>${verdict(r[key])}</td></tr>`,
              )}</tbody></table></div>`
            : ""
        }
        <p>An alert calls for inspection. It does not tell the reviewer whether an earlier claim remains true.</p></div>
       </div>
       <p class="explain">The comments and code in the linked projects are public. The generated note appears here as evidence of model behavior. The repository links open online. The rest of this explorer works offline.</p>`,
    );
  }
  bindPicker(list, show);
  show(state.task);
}
