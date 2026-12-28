function precedents(t, link) {
  const p = t.precedents;
  if (!p) return "";
  const score = (grade, both) => {
    const word = { D: "Direct", P: "Partial", I: "Incompatible", N: "None" }[grade];
    return `<b class="${grade === "D" ? "up" : grade === "I" ? "down" : ""}">${word}</b>${both ? " · competing advice" : ""}`;
  };
  const primary = [
    ["request", "Issue request"],
    ["discussion", "Full discussion"],
    ["handoff", "Handoff"],
  ];
  const side = join(
    primary,
    ([id, label]) =>
      `<div><span class="eyebrow">${label}</span>${score(p[id], p.competing.includes(id[0]))}</div>`,
  );
  const groups = [
    ["checkout", "Opening checkout"],
    ["discussions", "Earlier discussions"],
    ["messages", "Commit messages"],
    ["additions", "Earlier additions"],
  ];
  const table = join(groups, ([id, n]) => {
    const r = p.older[id].request;
    const cell = (x) =>
      `<td>${score(x.label, x.competing)}${x.position ? " · " + x.position : ""}<small>${safe(x.why)}</small></td>`;
    return `<tr><td>${n}<small>${fixed(r.documents)} documents<br>${fixed(r.windows)} windows</small></td>${cell(r)}${cell(p.older[id].informed)}</tr>`;
  });
  const d = p.older.discussions;
  const rank = (x) => (x.rank ? "#" + fixed(x.rank) : "no match");
  const extra = p.url
    ? `In a separate check, ${link(p.url, "a supporting comment")} ranked ${rank(d.request)} with the request and ${rank(d.informed)} with the answer, against earlier discussions.`
    : "";
  return `<details class="precedents"><summary>Where else could a worker find this answer?</summary>
 <div class="three-sources">${side}</div>
 <p class="handoff">${safe(p.reason)}</p>
 <p class="caption">Direct evidence specifies the behavior the program checks. A proposal can qualify even if disputed. A partial result offers a clue. The decision above can be broader than the test.</p>
 <h3>Searching without the current discussion</h3>
 <p class="caption">We inspected one passage from each of the two highest ranked documents per query. Each cell gives the strongest evidence and its rank. The second query uses the proposed answer and test. ${extra}</p>
 <div class="tablewrap" role="region" tabindex="0" aria-label="Eight historical searches"><table><thead><tr><th>Source</th><th>With the request</th><th>With the answer</th></tr></thead><tbody>${table}</tbody></table></div>
 <p class="caption">We searched overlapping text windows with BM25 and rated them after the first issue study. This audit covers the full checkout, its Git history and the archived discussions. It describes what a search could find. An agent might use different tools or have a more limited view.</p></details>`;
}

function openingTests(t, panel, labels) {
  const old = t.opening[panel];
  const context = !old.n
    ? "None of the selected test files existed at the opening."
    : old.reference === "detected"
      ? "The maintainer’s accepted change itself caused at least one of these tests to fail. This case falls outside the main comparison."
      : old.reference === "unclear"
        ? "The historical change ran cleanly but preserved " +
          old.overlap +
          " of " +
          old.n +
          " passing tests. Four became skips."
        : "The opening and the accepted change passed the same " + old.n + " original checks twice.";
  const labelsByResult = {
    pass: "Pass",
    detected: "Fail",
    absent: "No edit",
    no_file: "No test file",
    unclear: "Unclear",
  };
  const data = join(["archive", "summary", "source"], (key) => {
    const v = old.results[key];
    const tally = (n) => (old.n && n !== null ? fixed(n) : "—");
    return `<tr><td>${labels[key]}</td><td>${tally(v.passing)}</td><td>${tally(v.failed)}</td><td>${safe(labelsByResult[v.status] || v.status)}</td><td>${v.success ? '<b class="up">Pass</b>' : '<b class="down">Fail</b>'}</td></tr>`;
  });
  return `<details class="at-opening"><summary>Could the earlier tests distinguish the repairs?</summary>
    <p class="explain">${context}</p>
    <div class="tablewrap" tabindex="0" role="region" aria-label="Test results at the issue opening"><table>
    <thead><tr><th>Input</th><th>Preserved</th><th>Broke</th><th>Earlier tests</th><th>Later grader</th></tr></thead><tbody>${data}</tbody>
    </table></div>
    <p class="caption">We used the same files as the later grader, keeping their earlier assertions. Counts require the same result twice on a previously passing test. A skip or missing result may keep the counts from adding up. These runs happened after submission.</p></details>`;
}

// Discussion inspection keeps earlier base attempts separate from the three fresh arms.
function issueTests(t) {
  const who = { ...names("triage"), earlier: "Earlier base" };
  const result = (x) => (Number(x) ? '<b class="up">Pass</b>' : '<b class="down">Fail</b>');
  const status = (s) =>
    s === "other" ? "Unclassified exception" : s === "parse" ? "No applicable edit" : safe(s);
  let html = openingTests(t, "triage", who);
  if (t.choices) {
    const table = join(["earlier", "archive", "source", "summary"], (key) => {
      const row = t.choices[key];
      const sites = t.inspect?.[key];
      return `<tr><td>${who[key]}</td><td>${status(row.trial1)}</td><td>${status(row.check1)}</td><td>${result(row.resolved)}${sites ? `<small>${safe(sites.join(", "))}</small>` : ""}</td></tr>`;
    });
    const diagnosis = {
      7: "All attempts named the missing variable. The exact error string in two tests excluded quotes around the name.",
      42: "The two additions implemented the public option. They either missed the read-only flag or omitted computed fields from the schema.",
    };
    html += `<details class="choice-test"><summary>Did the repair implement the choice?</summary>
      <p class="caption">The narrow program distinguished the starting checkout from the accepted change twice before the model grades were opened. The target test uses the later pull request’s assertions. The earlier base received the same packet as the fresh base in a previous study.</p>
      <div class="tablewrap"><table><thead><tr><th>Input</th><th>Choice program</th><th>Target test</th><th>Whole repair</th></tr></thead>
      <tbody>${table}</tbody></table></div>
      <p class="support wrap-text">Target test · <code>${safe(t.selector)}</code></p>
      ${t.inspect ? `<p class="caption">${diagnosis[t.number]} Locations show the failure sites on an unchanged diagnostic run.</p>` : ""}</details>`;
  }
  if (t.split) {
    html += `<details class="issue-split"><summary>Why did the repairs disagree?</summary>
      <p class="handoff">${safe(t.split)}</p>
      <div class="tablewrap"><table><thead><tr><th>Passing input</th><th>Failing input</th><th>Relation to the point</th></tr></thead>
      <tbody>${join(t.pairs, (r) => `<tr><td>${who[r.winner]}</td><td>${who[r.loser]}</td><td>${safe(r.relation)}</td></tr>`)}</tbody></table></div>
      <p class="caption">Each of the 25 jobs with different verdicts has two split pairs. This assessment used the results. The earlier base is shown for repeatability only.</p></details>`;
  }
  if (t.variations) {
    const action = {
      reject: "Reject a negative order",
      accept: "Allow a negative order",
      keyword: "Pass named arguments",
      positional: "Use positional dispatch",
      type: "Check the input type",
      zero: "Use the imaginary part alone",
      recursive: "Recurse on child relations",
      unchanged: "Leave child relations unchanged",
      inner: "Change the inner function",
      fuzz: "Pass the wrapper as the fuzz target",
      both: "Change both references",
      discard: "Discard earlier failures on skip",
      retain: "Keep earlier failures on skip",
      keyword_only: "Accept the option name only",
      renamed: "Rename the option",
    };
    const trials = t.variations.map((v) => {
      const delta = v.changes.length
        ? join(v.changes, ([k, x, y]) => `<small>${safe(k)} · ${safe(x)} → ${safe(y)}</small>`)
        : "<small>Same historical results</small>";
      return `<tr><td>${who[v.side]}</td><td>${action[v.action]}${delta}</td><td>${status(v.probe) || "No probe"}</td><td>${result(v.original)} → ${result(v.passed)}</td></tr>`;
    });
    const limit =
      t.number === "72"
        ? "Our attempt to name the original function introduced a NameError in four variations. The original helper only received its name. We kept those failures."
        : t.number === "41"
          ? "The change to the base repeats a known variation on the earlier submission."
          : "";
    html += `<details class="changed-copy"><summary>What if we change the submitted code?</summary>
      <p class="caption">We saw the repairs, then froze the changes and tested each copy twice. The two grades agreed. These results cannot explain why a model made its choice. ${limit}</p>
      <div class="tablewrap"><table><thead><tr><th>Input</th><th>Change on a copy</th><th>Choice after</th><th>Whole repair</th></tr></thead><tbody>${trials.join("")}</tbody></table></div></details>`;
  }
  return html;
}

function laterChecks(t, repo, link) {
  if (!t.later) return "";
  const items = t.later;
  const label = (s) =>
    safe(
      {
        "": "—",
        pass: "Pass",
        fail: "Negative",
        passed: "Passed",
        failed: "Failed",
        reproduced: "Accepted",
        patch_conflict: "Conflict",
        no_exact_flip: "Rejected",
        regression_or_other_failure: "Rejected",
        not_collected: "No match",
        collection: "Collection error",
        missing_selector: "Missing test",
        disagree: "Inconsistent",
        no_file: "File missing",
        other: "Other exception",
      }[s] ?? s,
    );
  const explanation = {
    17: "In five copies the old change could be removed and the behavior still worked. A second implementation in the limits module also handled the sign. Disabling both made the check fail on every copy.",
    18: "SymPy moved two mechanics modules into its public interface. The older check imports private names.",
    24: "xarray moved control of the display cap from the formatting helper to its caller.",
    56: "Click began passing the group’s return value to a callback. Our earlier check expected None.",
    64: "Hypothesis added a required argument to a private helper for JSON conversion.",
  }[t.number];
  const shown = items.filter((x) => x.before === "pass");
  const count = (f) => shown.reduce((i, x) => i + x[f], 0);
  const context = items.filter((x) => x.undo && x.undo !== "patch_conflict");
  const filters = {
    all: ["All later repairs", () => true],
    near: ["Edited an executed line", (x) => x.overlap === "0"],
    moved: ["Check stopped passing", (x) => x.before !== "pass"],
    reversed: ["Reversal applied", (x) => x.undo && x.undo !== "patch_conflict"],
    stayed: ["Survived a reversal", (x) => x.undo === "pass"],
    missed: ["Loss escaped later tests", (x) => x.gate === "reproduced"],
    caught: ["Loss caught by later tests", (x) => x.gate && x.gate !== "reproduced"],
  };
  const choices = Object.entries(filters)
    .map(([key, [name, fn]]) => {
      const n = items.filter(fn).length;
      return n ? `<option value="${key}">${name} (${n})</option>` : "";
    })
    .join("");
  const row = (r) => {
    const tags = Object.keys(filters)
      .filter((k) => filters[k][1](r))
      .join(" ");
    const trace =
      r.overlap === null
        ? "Unverified"
        : r.overlap === ""
          ? "No file reached"
          : Number(r.overlap) === 0
            ? "On executed line"
            : Number(r.overlap) <= 10
              ? "Within 10 lines"
              : "Elsewhere in file";
    return `<tr data-later="${tags}"><td>${link(repo + "/pull/" + r.pr, "#" + r.pr)}<small>${r.days} days later</small><small>${link(repo + "/tree/" + r.base, r.commits + " commits")}</small></td>
      <td>${label(r.before)} → ${label(r.result)}<small>${r.shared ? "Shared path" : "Distinct paths"} · ${trace}</small></td>
      <td>${r.edit_count ? r.passed + " / " + r.edit_count : "—"}</td>
      <td>${label(r.undo)}<small>Later grade · ${label(r.gate)}</small></td>
      <td>${label(r.control)} → ${label(r.altered)}</td></tr>`;
  };
  return `<details class="later-tests"><summary>What happened in ${items.length} later ${items.length === 1 ? "repair" : "repairs"}?</summary>
    <p class="explain">The unchanged check passed twice at ${shown.length} of ${items.length} later openings. ${count("edit_count") ? `Among these, ${count("passed")} of ${count("edit_count")} distinct submissions that passed their own job also passed the old check twice.` : "There was no eligible passing submission."}</p>
    ${explanation ? `<p class="caption">${explanation} The historical test column uses the project’s own test by its original name. We kept the frozen check as written.</p>` : ""}
    <p class="caption"><b>Actual work.</b> The first arrow compares the opening and the maintainers’ accepted Python changes. Paths compare the earlier and later repairs. The line distance compares the later edit with execution of this check on the opening. A pass requires both trials.</p>
    ${items.length > 1 ? `<label class="later-filter">Show <select id="showLater">${choices}</select></label>` : ""}
    <div class="tablewrap" tabindex="0" role="region" aria-label="Chronological results from later assignments"><table><thead><tr><th>Later job</th><th>Earlier check<br>Opening → repair</th><th>Agent edits<br>Still pass</th><th>Deliberate undo<br>Earlier check</th><th>Historical test<br>Repair → undo</th></tr></thead><tbody>${join(items, row)}</tbody></table></div>
    <p class="caption"><b>Deliberate undo.</b> On copies of accepted repairs, we could reverse the earlier Python change ${context.length} times. A negative result means the check returned false. When it stopped passing, we ran the later task’s own tests twice. The last column follows the older test on those checkouts. A dash marks an inapplicable or unattempted comparison. An artificial reversal is separate from the agent edits.</p></details>`;
}

document.addEventListener("change", (ev) => {
  if (ev.target.id !== "showLater") return;
  const table = ev.target.closest(".later-tests").querySelector(".tablewrap");
  for (const row of table.querySelectorAll("[data-later]"))
    row.hidden = !row.dataset.later.split(" ").includes(ev.target.value);
  table.scrollTop = 0;
  table.scrollLeft = 0;
});

function issueCost() {
  intro(
    "Sensitivity analysis",
    "When does summarizing a thread pay?",
    "A note takes work to write but can take less work to read. Compare one Opus writer and several readers with giving every reader the full discussion. Only the first reading was observed.",
  );
  into(
    "costModel",
    `<div class="kitchen"><div>
    <label class="dial">Readings per issue <output id="uses"></output>
      <input id="issueN" type="range" min="1" max="16" step="1" value="1">
      <small>Apply the same reader difference again for each additional use.</small></label>
    <label class="dial">Earlier discussion
    <select id="issueLength"><option value="all">All 114 issues</option><option value="shorter">Up to 460 tokens · 58</option><option value="longer">Above 460 tokens · 56</option></select>
    <small>Token counts here use the local Qwen tokenizer.</small></label>
    <label class="dial">Token weights<select id="issueRate">${join(Object.keys(prices), (k) => opt(k, prices[k], "reference"))}</select></label>
  </div><div><span class="eyebrow">Saving per issue including the writer</span>
  <div id="issueBalance" aria-live="polite"></div></div></div>`,
  );
  into(
    "detail",
    `<div class="head"><h2>What happened in one reading?</h2></div>
    <div id="issueResults"></div>
    <p class="caption">Each eligible issue pays for its writer, including abstentions. A reader given an empty handoff uses the base response. The projection uses the same number of readings for every issue. It assumes the answers, source and average costs stay stable. A new edit or a need to review the note would change that calculation.</p>
    <p class="caption">The interval uses the paired cost difference for each issue, scaled for the selected number of readings, and a two-sided 95% t interval across issues. No extra readers were sampled. The calculation assigns no monetary value to a passing test. Earlier comments and generated notes may both contain proposed solutions.</p>`,
  );
  const [, , , segment, count, price] = location.hash.slice(1).split("/");
  if (location.hash.startsWith("#costs/threads/")) {
    if (["all", "shorter", "longer"].includes(segment)) el("issueLength").value = segment;
    if (/^\d+$/.test(count) && +count >= 1 && +count <= 16) el("issueN").value = count;
    if (Object.hasOwn(weights, price)) el("issueRate").value = price;
  }
  function update() {
    const n = +el("issueN").value,
      place = el("issueLength").value,
      rate = el("issueRate").value;
    el("uses").value = n;
    remember("costs", "threads", "reuse", place, n, rate);
    const weight = (x) => x.reduce((a, t, i) => a + weights[rate][i] * t, 0);
    const items = Object.entries(db.public.triage.jobs)
      .map(([k, job]) => ({ job, meta: db.sources[k].thread }))
      .filter((r) => place === "all" || (place === "longer") === r.meta.length > 460);
    const per = (k) => mean(items.map(({ job }) => weight(job[k][0].cost)));
    const avg = mean(items.map((r) => weight(r.meta.author)));
    const read = per("source") - per("summary");
    const margin = items.map(
      ({ job, meta }) => n * (weight(job.source[0].cost) - weight(job.summary[0].cost)) - weight(meta.author),
    );
    const net = mean(margin);
    const m = items.length;
    const radius =
      db.threadT[m] * Math.sqrt(margin.reduce((acc, x) => acc + (x - net) ** 2, 0) / (m * (m - 1)));
    const cross =
      read <= 0
        ? "At the observed average, the handoff reader also cost more."
        : `At the observed averages, ${Math.ceil(avg / read)} readings would cover one writer.`;
    const max = Math.max(n * per("source"), avg + n * per("summary"));
    const bar = (label, amount, shade) =>
      `<div>${label}</div><div><i class="${shade}" style="width:${(100 * amount) / max}%"></i></div><span>${fixed(amount)}</span>`;
    into(
      "issueBalance",
      `<div id="issueNet" class="amount ${tone(net)}">${fixed(net)}</div>
      <span>${rate === "raw" ? "tokens" : "input-equivalent tokens"} · 95% interval <b id="issueBounds">${fixed(net - radius)} to ${fixed(net + radius)}</b></span>
      <div class="bars">${bar("Thread", n * per("source"), "shade")}${bar("Write + read", avg + n * per("summary"), "")}</div>
      <p class="explain">${cross} A positive value favors writing a note.</p>`,
    );
    const outcomes = (key) => items.filter((r) => r.job[key][0].ok).length;
    const extra = (key) =>
      items.filter((r) => r.job[key][0].ok && !r.job[key === "summary" ? "source" : "summary"][0].ok).length;
    const line = (label, n, cost) => `<tr><td>${label}</td><td>${n}</td><td>${fixed(cost)}</td></tr>`;
    into(
      "issueResults",
      `<p class="explain">Across ${m} issues, the handoff gained ${extra("summary")} repairs and lost ${extra("source")} relative to the full thread.</p>
      <div class="tablewrap"><table><thead><tr><th>Condition</th><th>Repairs passed</th><th>Mean cost</th></tr></thead>
      <tbody>${line("Base reader", outcomes("archive"), per("archive"))}${line("Full thread", outcomes("source"), per("source"))}${line("Writer only", "—", avg)}${line("Handoff reader", outcomes("summary"), per("summary"))}${line("Writer + handoff reader", outcomes("summary"), avg + per("summary"))}</tbody></table></div>
      <p class="caption">Weights for input, cache reads, cache creation and output are ${weights[rate].join(", ")} respectively. The writer receives the dated discussion and the original ticket. Each reader receives the same ticket, search results and code windows.</p>`,
    );
  }
  for (const k of ["issueN", "issueLength", "issueRate"]) el(k).oninput = update;
  update();
}
