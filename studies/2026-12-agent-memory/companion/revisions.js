// A slider advances one first-parent change at a time, even when the date moves backwards.
function revisionTimeline(t) {
  const x = t.trace;
  if (!x) return "";
  const n = db.revisions[x.repo].length - x.start;
  const events = new Set([0, n - 1]);
  const markers = (a) => a.filter(([i, event]) => !["stable", "landing"].includes(event)).map(([i]) => i);
  for (const q of [x.original, x.adapted].filter(Boolean)) for (const i of markers(q.events)) events.add(i);
  const first = x.original.events.find(([i, v]) => v === "departure")?.[0] ?? 0;
  const highlight = (value, k = 1) => `left:${(100 * value) / n}%;width:${(100 * k) / n}%`;
  const ribbon = (title, test) => {
    const count = test.runs.filter((v) => v[2] === "pass").reduce((s, v) => s + v[1], 0);
    return `<div class="rev-line"><span>${title}</span><div aria-hidden="true">${join(test.runs, ([i, k, s]) => `<i class="${s === "pass" ? "passes" : "breaks"}" style="${highlight(i, k)}"></i>`)}<b></b></div><span>${fixed(count)} pass</span></div>`;
  };
  const activate = (title, steps) =>
    `<div class="rev-line"><span>${title}</span><div aria-hidden="true">${join(steps, (i) => `<i style="${highlight(i)}"></i>`)}<b></b></div><span>${fixed(steps.length)} flagged</span></div>`;
  const qty = (f) => x.gates[f].length;
  return `<details class="revisions"><summary>Trace the check over ${fixed(n)} ${n === 1 ? "revision" : "first-parent revisions"}</summary>
 <p class="caption">Move one revision at a time from the accepted change to the last later opening. Green means the check passed. Red means it failed or could no longer run. The two lower rows mark edits to an original production path and m3m review alerts for this decision.</p>
 <div class="rev-chart">
 ${ribbon("Original check", x.original)}
 ${x.adapted ? ribbon("Adapted check", x.adapted) : ""}
 ${activate("Production path", x.gates.direct)}
 ${activate("m3m review", x.gates.raised)}
 <div class="rev-line rev-steps"><span>Integration</span><input aria-label="First-parent revision" type="range" class="rev-range" min="0" max="${n - 1}" step="1" value="${first}" ${n === 1 ? "disabled" : ""}><span>Last opening</span></div>
 <div class="band"><div class="pick"><button class="step" data-revision="-1" aria-label="One revision earlier">←</button><button class="step" data-revision="1" aria-label="One revision later">→</button>
 <span class="rev-position"></span></div><select class="rev-jumps" aria-label="Jump to a boundary"><option value="">Jump to a boundary</option>
 ${join(
   [...events].sort((a, b) => a - b),
   (i) =>
     `<option value="${i}">${i === 0 ? "Integration" : i === n - 1 ? "Last opening" : "Change at +" + fixed(i)}</option>`,
 )}</select></div>
 <div class="rev-focus" aria-live="polite"></div></div>
 <p class="caption">A registered path changed on ${qty("linked")} ${qty("linked") === 1 ? "step" : "steps"}. Of ${qty("raised")} review ${qty("raised") === 1 ? "alert" : "alerts"}, ${qty("changed")} reported a content change and ${qty("new")} ${qty("new") === 1 ? "was" : "were"} absent from the parent drift list. We held the original registrations fixed. A persistent warning can return repeatedly. No reviewer cleared it here.</p>
 <div class="rev-locations"></div>
 <p class="caption">${x.adapted ? "The adapted check uses an interface updated after inspecting later code. " : ""}A failing check can reflect an interface change, a different runtime or a loss of the behavior. These adjacent revisions are dependent. The order follows ancestry, so commit timestamps can go backwards.</p>
 </details>`;
}

function attachRevisions(t, repo, link) {
  attachTestRoutes(t, repo, link);
  const x = t.trace;
  const box = document.querySelector("details.revisions");
  if (!x || !box) return;
  const graph = box.querySelector(".rev-chart");
  const input = box.querySelector(".rev-range");
  const jumps = box.querySelector(".rev-jumps");
  const seq = db.revisions[x.repo].slice(x.start);
  const original = seq[0][0];
  const change = (pr) => link(repo + "/pull/" + pr, "#" + pr);
  const why =
    t.number === "69"
      ? `The project exempted its own regression test from two health checks in ${change(3769)}. Our original program stopped with too many filtered examples on the 79 revisions from ${change(4186)} up to, but excluding, ${change(4250)}. Adding only these exemptions retrospectively restored all 79 passes.`
      : ["17", "40", "67"].includes(t.number)
        ? `Three programs could not import SymPy on the same two revisions. A change to the summation module in ${change(22677)} introduced the interruption. The import was corrected in ${change(23155)}.`
        : "";
  box.querySelector(".rev-locations").innerHTML =
    `${why ? `<p>${why}</p>` : ""}<details><summary>Open the registered lines on the original change (${x.links.length})</summary>${join(
      x.links,
      (v) => {
        const [path, range] = v.split(":");
        return `<p class="caption">${link(repo + "/blob/" + original + "/" + path + "#L" + range.replace("-", "-L"), v)}</p>`;
      },
    )}</details>`;
  const update = (i) => {
    const [rev, time, env] = seq[i];
    input.value = String(i);
    const stamp = new Date(time * 1000).toISOString().slice(0, 10);
    const title = i === 0 ? "Integration" : "+" + fixed(i) + (i === 1 ? " change" : " changes");
    input.setAttribute("aria-valuetext", title + " · " + stamp);
    box.querySelector(".rev-position").textContent = title;
    graph.style.setProperty("--cursor", (100 * (i + 0.5)) / seq.length + "%");
    for (const button of box.querySelectorAll("[data-revision]")) {
      const k = i + Number(button.dataset.revision);
      button.disabled = k < 0 || k >= seq.length;
      button.onclick = () => update(k);
    }
    jumps.value = String(i);
    if (jumps.selectedIndex === -1) jumps.value = "";
    const result = (test, title) => {
      const state = test.runs.find(([at, n]) => i >= at && i < at + n)[2];
      const event = test.events.find(([at, s]) => at === i)?.[1];
      const extra = event ? " · " + safe(event.replaceAll("_", " ")) : "";
      return `${title} <b class="${state === "pass" ? "up" : "down"}">${state === "pass" ? "passed" : safe(state)}</b>${extra}`;
    };
    const gates = [
      ["direct", "Original path changed"],
      ["linked", "Registered path changed"],
      ["raised", "Review alert"],
      ["changed", "Content changed"],
      ["new", "Absent from parent drift list"],
    ]
      .filter(([k]) => x.gates[k].includes(i))
      .map(([k, v]) => v);
    const detail =
      i === 0
        ? x.links.length +
          (x.links.length === 1 ? " registered location on " : " registered locations on ") +
          link(repo + "/tree/" + original, "the accepted revision")
        : gates.length
          ? gates.join(" · ")
          : "No path or review trigger";
    const jobs = t.later.filter((r) => r.base === rev);
    const opened = jobs.length
      ? " · Opening checkout for " + jobs.map((r) => link(repo + "/pull/" + r.pr, "#" + r.pr)).join(", ")
      : "";
    box.querySelector(".rev-focus").innerHTML =
      `<p><b>${stamp}</b> &nbsp; ${link(repo + "/commit/" + rev, rev.slice(0, 11))} · Python ${safe(env)}${opened}</p><p>${result(x.original, "Original")}${x.adapted ? " &nbsp; / &nbsp; " + result(x.adapted, "Adapted") : ""}</p><p>${detail}</p>`;
  };
  input.oninput = () => update(Number(input.value));
  jumps.onchange = () => {
    if (jumps.value !== "") update(Number(jumps.value));
  };
  update(Number(input.value));
}

function routeToTest(t) {
  const copies = t.later?.filter((r) => r.route);
  if (!copies?.length) return "";
  const mark = (r) => (r.gate === "reproduced" ? "escaped" : r.undo === "pass" ? "retained" : "caught");
  const focal = copies.find((r) => mark(r) === "escaped") || copies[0];
  return `<details class="find-test"><summary>Could a reviewer have found the older test?</summary>
    <p class="explain">Select an accepted repair with a deliberate rollback. Review sees one combined edit. A broad search can expose many tests. A team that saved the original test name can go straight to it from the right change.</p>
    <label class="later-filter">Later repair <select class="route-key">${join(copies, (r) => opt(r.pr, "#" + r.pr + " · " + mark(r), focal.pr))}</select></label>
    <div class="route-result" aria-live="polite"></div>
    <p class="caption">Exact attributes the replaced or deleted lines. Catalog restricts those results to the original decisions tracked in this study. Nearby adds ten lines on either side. Combined takes the five leading nearby commits and the latest five changes per file. Review uses confirmed m3m pointers. The last column assumes the team indexed an exact test name per decision.</p>
    <p class="caption">File and function counts use only the tests touched in the returned commits. A check mark means the list included the target, even if the function had several parameters. Only the named historical test was verified in this comparison. These artificial reversals favor approaches that rely on edited locations.</p>
    </details>`;
}

function attachTestRoutes(t, repo, link) {
  const box = document.querySelector(".find-test");
  if (!box) return;
  const keys = box.querySelector(".route-key");
  const names = {
    path: "Production file",
    lines_first: "Git · exact leader",
    lines_five: "Git · five exact",
    lines: "Git · all exact",
    lines_catalog: "Git · exact in catalog",
    context_first: "Git · nearby leader",
    context_five: "Git · five nearby",
    recent: "Git · recent",
    search: "Git · combined",
    m3m: "m3m review",
    lines_five_m3m: "Five exact + review",
    search_m3m: "Combined + review",
    all_git: "All blamed + recent",
    all_git_m3m: "All + review",
  };
  const explain = (n, flag) =>
    `${fixed(n)} ${flag ? '<span class="up" aria-label="includes target">✓</span>' : '<span class="down" aria-label="target absent">–</span>'}`;
  const updateRoute = () => {
    const r = t.later.find((v) => v.pr === keys.value);
    const file = t.selector.split("::")[0];
    const verdict =
      r.undo === "pass"
        ? "The earlier behavior survived the rollback."
        : r.gate === "reproduced"
          ? "The loss escaped the later tests."
          : "The later tests detected a failure.";
    const checked =
      r.altered === "failed"
        ? "The named test passed before the rollback and failed after it."
        : "The named test did not detect a loss.";
    const body = join(Object.entries(names), ([k, name]) => {
      const [changes, files, functions, selectors, found, named, exact] = r.route[k];
      return `<tr><td>${name}</td><td>${changes}</td><td>${explain(files, found)}</td><td>${explain(functions, named)}</td><td>${explain(selectors, exact)}</td></tr>`;
    });
    box.querySelector(".route-result").innerHTML = `<p>${verdict} ${checked}</p>
      <p class="support wrap-text">${link(repo + "/blob/" + r.base + "/" + file, file)}<br><code>${safe(t.selector.slice(file.length + 2))}</code></p>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Test candidates for the altered patch"><table>
      <thead><tr><th>Policy</th><th>Commits</th><th>Test files</th><th>Functions</th><th>Indexed tests</th></tr></thead><tbody>${body}</tbody></table></div>`;
  };
  keys.onchange = updateRoute;
  updateRoute();
}
