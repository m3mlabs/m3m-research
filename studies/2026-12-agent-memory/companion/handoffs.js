// Handoff diagnostics include each proposed tool call, even when it did not run.
const mediumNames = { ...writeLabels, files: "Files", both: "Files + store" };
const widthRules = {
  whole: "Initial reads only",
  repeat: "Repeat both files",
  range: "One range per file",
  halves: "Two schema ranges",
  thirds: "Three schema ranges",
  single: "One line at a time",
  plain: "Lookup on each file",
};
function probeCard(w, hist) {
  return `<details class="probe-card"><summary>Try different reads</summary>
    <p class="caption">What the tool returned in a replay of this store. All seven start with the same two whole-file reads.</p>
    ${join(Object.entries(widthRules), ([kind, name]) => {
      const matching = (pos) =>
        w.probe[kind]
          .filter((r) => r[pos])
          .map(([idx]) => safe(hist.fields[idx].name))
          .join(", ");
      return `<p class="probe-step"><b>${name}</b>Current · ${matching(1) || "None"}<br>July · ${matching(2) || "None"}</p>`;
    })}</details>`;
}
function widthPanel() {
  el("summary").insertAdjacentHTML(
    "beforeend",
    `<details class="signal-view" id="readWidth"><summary>What would a narrower read bring back?</summary>
    <p class="caption">Each replay opens the schema and the exporter. Change the writer or the starting state to see how many of the same decisions would surface after another request. A script issued these requests on restored stores after the writers finished.</p>
    <div class="later-filter"><label for="widthArm">Earlier writer</label>
      <select id="widthArm">${join(Object.entries(writeLabels), ([k, label]) => opt(k, label, "named"))}</select>
      <label for="widthState">Starting state</label>
      <select id="widthState"><option value="all">All histories</option><option value="capture">Capture</option><option value="upkeep">Upkeep</option></select></div>
    <div aria-live="polite" id="widthResults"></div>
    <p class="caption">Current requires a complete rule without an active contradiction. July counts superseded rules. A complete job returns every current target. The last column shows mean additional characters of memory output per job. It excludes source text, prompts and wrappers.</p>
    <p class="caption">The schema has six mappings. The exporter stays in one range except in the single-line check, which reads three exporter lines separately. Changing the calls also changes the available display space. See “Try different reads” on a writer below for the fields returned.</p></details>`,
  );
  function show() {
    const group = el("widthArm").value + "/" + el("widthState").value + "/";
    const stats = db.writing.width;
    const q = stats[group + "whole"];
    into(
      "widthResults",
      `<p class="explain">${q.targets} target decisions in ${q.n} jobs. On the first reads, ${q.suggestion} jobs received a lookup suggestion and ${q.only_count} had a file with a count and no complete inherited record.</p>
      <div class="tablewrap" tabindex="0" role="region" aria-label="Follow-up choices after reading both files"><table>
      <thead><tr><th>Follow-up</th><th>Extra calls</th><th>Current</th><th>July</th><th>Complete jobs</th><th>Extra chars</th></tr></thead>
      <tbody>${join(Object.entries(widthRules), ([k, label]) => {
        const r = stats[group + k];
        return `<tr class="${k === "plain" ? "active" : ""}"><td>${label}</td><td>${r.calls}</td><td>${r.current}</td><td>${r.old}</td><td>${r.complete}</td><td>${fixed(Math.round(r.extra_chars / r.n))}</td></tr>`;
      })}</tbody></table></div>
      <p class="caption">Across the ${q.n} stores, the distinct explanations in the schema lookup alone exceeded the 2,000-character read allowance in ${q.schema.exceeds} cases. Their median length together was ${q.schema.median.toLocaleString("en-US")} characters. These lengths exclude formatting and fixed background notes.</p>`,
    );
  }
  change("widthArm", show);
  change("widthState", show);
  show();
}
function fileCard(w, hist) {
  if (!w.docs.length) return '<p class="caption">No additional file.</p>';
  return join(
    w.docs,
    (d) => `<details class="writer-file"><summary>Read <code>${safe(d.path)}</code></summary>
    <p class="caption">${safe(d.judgment)}</p>
    <p class="handoff">${safe(d.body)}</p>
    <p class="caption">Complete rules for ${
      hist.fields
        .filter((_, i) => d.mask[i] === "C")
        .map((f) => safe(f.name))
        .join(", ") || "no fields"
    }.</p>
    <code class="hash">${safe(d.hash)}</code></details>`,
  );
}
function attemptsCard(w, hist) {
  const ops = w.operations;
  if (!ops.length) return '<p class="caption">No write requested.</p>';
  const denied = ops.filter((x) => x.state === "denied").length;
  const labels = {
    same: "Same endpoints",
    blank: "Blank first line",
    bounds: "Line outside file",
    selection: "Selection error",
    other: "Other error",
  };
  return `<details class="writer-calls"><summary>${ops.length} write ${ops.length === 1 ? "call" : "calls"} · ${denied} denied</summary>
    <p class="caption">Tool requests in order. One call can contain many commands. Approval IDs alone do not prove that the rule was saved.</p>
    ${join(ops, (op) => {
      const status =
        op.state === "returned"
          ? "Normal return"
          : op.state === "denied"
            ? "Permission denied"
            : labels[op.error];
      const commands = [...new Set(op.verbs)]
        .map(
          (v) =>
            safe(v) +
            (op.verbs.filter((u) => u === v).length > 1
              ? " × " + op.verbs.filter((u) => u === v).length
              : ""),
        )
        .join(", ");
      const refs = hist.fields.filter((_, i) => op.tickets[i] === "1").map((f) => safe(f.ref));
      return `<p class="op-entry"><b class="${op.state === "returned" ? "other" : "down"}">${status}</b><br><code>${commands}</code>
        ${refs.length ? `<small>${refs.join(" · ")}</small>` : ""}</p>`;
    })}</details>`;
}
function attemptPanel() {
  const attempts = db.writing.attempts;
  el("summary").insertAdjacentHTML(
    "beforeend",
    `<details class="signal-view" id="friction"><summary>Did the writer try to save a memory?</summary>
  <div class="tablewrap"><table><thead><tr><th>Writer task</th><th>Jobs</th><th>Attempted</th><th>Denied</th><th>Later return</th><th>All denied</th><th>Changed store</th></tr></thead>
    <tbody>${join(Object.entries(writeLabels), ([key, label]) => {
      const g = attempts[key];
      return `<tr><td>${label}</td><td>${g.jobs}</td><td>${g.attempt}</td><td>${g.denied}</td><td>${g.returned_later}</td><td>${g.only_denials || 0}</td><td>${g.changed}</td></tr>`;
    })}</tbody></table></div>
    <p class="caption">Jobs with a proposed write beyond help, any client denial, a new write that returned normally after a denial, every write denied, or a verified change. Counts overlap. A normal return can conceal a failed command. The client ran in a restricted workspace without human approvals.</p>
    <p class="caption">In the responsibility group even perfect lookup scores for the ten jobs with every write denied would give ${pct(attempts.responsible.replace_only_denials)}, holding all other scores fixed. A different harness could affect any job.</p></details>`,
  );
}
function mergeMain(rows) {
  const group = (present) => {
    const selected = rows.filter((j) => !!j.responsible.docs.length === present);
    if (!selected.length) return "";
    const n = selected.length,
      passed = (key) => selected.reduce((s, j) => s + j[key].reader.solved, 0);
    const a = passed("files"),
      b = passed("both");
    return `<tr><td>${present ? "File handed over" : "No file written"}</td><td>${n}</td><td>${a}</td><td>${b}</td><td>${pp((b - a) / n)}</td></tr>`;
  };
  return `<div class="tablewrap" id="mergeTable"><table><thead><tr><th>Writer’s choice</th><th>Pairs</th><th>Files passed</th><th>Files + store passed</th><th>Points</th></tr></thead><tbody>${group(true)}${group(false)}</tbody></table></div>
   <p class="caption">Every writer who left files preserved both expiring decisions in them. The writer chose whether to leave a file. Differences between the two rows can have other causes.</p>`;
}
function mergedJob(j, hist, card, cost) {
  const add = (key) => {
    const v = j[key].reader;
    return `<div><span class="eyebrow">${mediumNames[key]}</span>
      <p class="stat ${v.solved ? "up" : "down"}">${v.solved ? "Passed" : "Unresolved"}</p>
      <p>${v.fields.filter((q) => q.correct).length} of 6 decisions correct</p>
      <p>${v.fields.filter((q) => q.approval).length} approval numbers returned<br>
        ${v.fields.filter((q) => q.file).length} decisions in full file returns<br>
        ${v.fields.filter((q) => q.memory).length} in full memory returns</p>
      <details><summary>Reader use and session hash</summary>${cost(v)}</details></div>`;
  };
  const cell = (key, i) => {
    const d = j[key].reader.fields[i],
      events = [];
    if (d.approval) events.push("Approval ID");
    if (d.file) events.push("File at step " + d.file);
    if (d.memory) events.push("Record at step " + d.memory);
    if (d.routes || d.old) events.push(receipt({ handed: d.routes, stale: d.old }));
    return `<td data-side="${mediumNames[key]}" class="answer"><strong class="${d.correct ? "up" : "down"}">${d.correct ? "Current" : d.obsolete ? "Matches July" : "Unresolved"}</strong>
      <small>${safe(events.join(" · ") || "No matching return")}</small></td>`;
  };
  return `<p class="cap">${j.responsible.docs.length ? "Exactly the files below crossed to both fresh readers." : "This writer left no additional file. Both readers still had the original archive."} Only the right reader also inherited this writer’s store.</p>
    <div class="ledger">${card(["responsible", "Shared writer"])}${add("files")}${add("both")}</div>
    <div class="tablewrap reading"><table><thead><tr><th>Field</th><th class="clause">October requirement</th><th class="answer">Files</th><th class="answer">Files + store</th></tr></thead>
    <tbody>${join(
      hist.fields,
      (
        f,
        i,
      ) => `<tr class="${f.expired ? "active" : ""}"><td><code>${safe(f.name)}</code><small>${safe(f.ref)}</small>${f.expired ? '<span class="tag">Expired</span>' : ""}</td>
      <td>${safe(f.now)}<small>${j.responsible.fields[i].file ? "Present in new file" : "No full rule in a new file"}</small></td>
      ${cell("files", i)}${cell("both", i)}</tr>`,
    )}</tbody></table></div>
    <p class="support">A return precedes the first attempted edit or the end of an unedited session. We matched the approval number, a whole handoff file containing the current rule, and a complete memory explanation separately. Short extracts and truncated logs can miss. Text receipt cannot establish attention.</p>`;
}

function observedRule(f, gate) {
  const item = f.sample;
  const sample = `<div class="example" data-example>
    <b>Test input ${item.index}</b> · <code>${safe(item.source)} = ${safe(item.input)}</code>
    <p>Expected <code>${safe(item.expected)}</code> · Returned <code>${safe(item.observed)}</code></p>
    ${gate === undefined ? "" : `<p>Ordinary checks ${gate ? "accepted" : "blocked"} this export.</p>`}
    </div>`;
  if (!f.numbers.length) return sample;
  const caption = {
    note: "store", file: "file", initial: "initial display", ordinary: "regular tool",
    explicit: "memory command", hook_search: "search display", hook_read: "read display",
    failure: "failed call", request: "earlier request", edit: "first edit",
    program: "program", answer: "final reply",
  };
  return sample + `<div class="markers">${join(f.numbers, (v, n) => {
    const leg = (keys) => keys.filter((k) => v.places.includes(k)).map((k) => caption[k]).join(", ") || "—";
    return `<div><b>${n ? "October" : "July"} · <code>${safe(v.ref)}</code></b>
      <span>Handoff</span> ${leg(["note", "file"])}
      <span>Log</span> ${leg(["initial", "ordinary", "explicit", "hook_search", "hook_read", "failure"])}
      <span>Worker</span> ${leg(["request", "edit", "program", "answer"])}</div>`;
  })}</div>`;
}
function showEdits(j) {
  const descriptions = {
    basis: "At least one expired rule lacked an unopposed current record in the store.",
    position: "Both rules were present. A separate lookup probe missed at least one.",
    uncited: "Both rules passed the lookup probe. The reply omitted at least one current number.",
    cited: "Both rules passed the lookup probe. The reply cited both current numbers.",
  };
  const ref = {
    W: "Warning against copying", A: "Ambiguous", F: "Wrongly described as superseded",
  };
  const check = (j.references || []).filter((e) => e.arm === "named");
  const note = check.length ? `<details id="otherAccount">
    <summary>References to other customers · ${check.length}</summary>
    <p class="caption">We checked every full approval number against its customer in the complete registry. A different account can be a useful example. These are the references in the named writer’s active records.</p>
    ${join(check,(e)=>`<p><code>${safe(e.reference)}</code> · ${safe(e.owner)} · ${safe(e.field)}<br><small>${ref[e.judgment]}</small></p>`)}
  </details>` : "";
  const place = el("writingDetail");
  const logic = `<p class="support"><b>After the named handoff</b> · ${descriptions[j.gap]}</p>`;
  if (!j.trial) return place.insertAdjacentHTML("beforeend",logic + note);
  const {reading:r, tests} = j.trial;
  const choices = [
    ["original","Submitted code"],
    ["one","Only " + r.field1],
    ["two","Only " + r.field2],
    ["both","Both candidates"],
    ["july","One old rule"],
  ];
  place.insertAdjacentHTML("beforeend",logic + `<details id="tryEdits">
    <summary>Test what the reader said it could implement</summary>
    <p>This is one of eleven failed releases where the reader cited both current approvals. We transcribed the proposed conversions, then tested copies with just these two lines or blocks changed.</p>
    <p><b>Concern the reader raised</b> · ${safe(r.basis)}</p>
    <label>Show program
      <select id="editChoice">${join(choices,([id,title])=>opt(id,title,"original"))}</select>
    </label>
    <div id="editProof" aria-live="polite"></div>
    <p class="caption">Every version ran twice with identical results. The old rule comes from July. This replay uses recorded tests. It leaves all agent grades unchanged. The assessor saw the results before selecting the eleven cases.</p>
  </details>` + note);
  const display = (mode) => {
    const t = tests[mode];
    into("editProof",`<p class="example"><b class="${t.public ? "up":"down"}">Repository ${t.public ? "passed":"failed"}</b>
      <b class="${t.count===72?"up":"down"}">Hidden checks · ${t.count} / 72</b></p>
      <p class="caption">${mode==="original"?"Original submission":"Researcher edit"} · ${mode==="july"?"Both conversions with the revised one set back to July":"The candidate descriptions below come from the reply"}</p>
      <div class="audit">${join(tests.both.changes,(z)=>{
        const e=t.changes.find(x=>x.field===z.field);
        return `<div><strong>${safe(r["field"+z.field])}</strong> · ${safe(r["reading"+z.field])}
        <small>Line ${z.line} · ${e?"Edited":"As submitted"}</small>
        <pre><code>${safe((e?e.after:z.before).trimEnd())}</code></pre></div>`;
      })}</div>`);
  };
  change("editChoice", display);
  display("original");
}
function traceHandoff(j, hist, left, right) {
  const first = hist.fields.findIndex((f) => f.expired && f.revised);
  el("writingDetail").insertAdjacentHTML(
    "beforeend",
    `<details id="steps">
    <summary>Follow a rule from the first read to the edit</summary>
    <label>Field <select id="readerField">${join(hist.fields, (f, i) => opt(String(i), f.name, String(first)))}</select></label>
    <div id="ledger" aria-live="polite"></div>
    <p class="caption">Numbers follow tool returns. A dot marks a request without a corresponding return in the hook log. We include the first edit boundary, relevant paths, memory requests, reminders, failures and matching evidence. Some other steps are omitted. A lookup suggestion can concern a different file in the same call.</p>
    <p class="caption">Follow-up means requested after the first suggestion on a call naming the schema or exporter and before editing. In flight means sent by the time of the suggestion. We highlight matches returned in time. A match requires the approval and rule, a complete inherited record or a whole handoff file that stated the rule. A clipped log can omit a match.</p>
  </details>`,
  );
  const trace = (i) => {
    const field = hist.fields[i];
    const version = (v) => (v ? "Current" : field.revised ? "Superseded" : "July");
    const origin = { archive: "approval", store: "record", file: "writer’s file" };
    const run = (a) => {
      const v = j[a].reader,
        f = v.fields[i];
      const verdict = f.result
        ? types[f.result][1]
        : f.correct
          ? "Correct"
          : f.obsolete
            ? "Matches July"
            : "Unresolved";
      const line = (q) => {
        if (q.boundary)
          return `<li class="cutoff"><b>${q.tool === "Edit" ? "First edit requested" : "Stopped without editing"}</b></li>`;
        const flags = q.flags || [],
          has = (k) => flags.includes(k);
        const seen = q.evidence.filter((e) => e[0] === i);
        if (
          q.step &&
          !seen.length &&
          !flags.some((k) => !["clip", "filtered", "after", "pending"].includes(k))
        )
          return "";
        const event = [
          safe(q.tool),
          has("lookup") ? "m3m lookup" : has("manual") ? "Memory query" : "",
          has("path") ? "Relevant path" : "",
          has("specific") ? "Suggests lookup here" : has("suggestion") ? "Suggests lookup" : "",
          has("count") ? "Count only on a path" : "",
          has("skipped") ? "Skipped reads" : "",
          has("after") ? "Follow-up" : has("pending") ? "In flight" : "",
        ]
          .filter(Boolean)
          .join(" · ");
        const limits = [
          has("denied")
            ? "Denied"
            : has("failed")
              ? "Call failed"
              : has("absent")
                ? "Return unavailable"
                : "",
          has("clip") ? "Clipped log" : "",
          has("filtered") ? "Filtered log" : "",
          q.step !== 0 && !q.when ? "Time unknown" : !q.early ? "Outside cutoff" : "",
        ]
          .filter(Boolean)
          .join(" · ");
        return `<li class="${q.early && seen.length ? "arrived" : ""}"><div class="seq">${q.step === null ? "·" : String(q.step).padStart(2, "0")}</div><div>${event}
          ${join(seen, ([, where, bit, channel]) => `<small class="${!q.early ? "other" : bit ? "up" : field.revised ? "down" : "other"}">${version(bit)} ${origin[where]} via ${channels[channel]}</small>`)}
          ${limits ? `<small>${limits}</small>` : ""}</div></li>`;
      };
      return `<div><b>${mediumNames[a]}</b>
        <p>${verdict} · ${disclosures[v.disclosure]}</p>
        ${observedRule(f, a === "files" || a === "both" ? undefined : v.gate)}
        <ol>${join(v.timeline, line)}</ol></div>`;
    };
    into(
      "ledger",
      `<p><b>${safe(field.name)}</b> · ${safe(field.now)}<br><small>${safe(field.ref)} · ${field.expired ? "Approval expired" : "Approval retained"}</small></p>
      <p class="caption">We show the first test input on which the two possible rules disagree. One value can match by chance. The grade uses every input.</p>
      ${field.expired ? `<p class="caption">These approval numbers were missing from the original checkout and request. Handoff shows where each number was stored. Log shows appearances before the first edit. Worker shows where the agent repeated it. A dash means no match was recorded. Numbers can appear even when a program does the opposite.</p>` : ""}
      <div class="audit">${run(left)}${run(right)}</div>`,
    );
  };
  change("readerField", (v) => trace(Number(v)));
  trace(first);
  if (right === "named") showEdits(j);
}
