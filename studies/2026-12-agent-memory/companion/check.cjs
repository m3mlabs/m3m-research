// Smoke tests for the single-file explorer. Run against exported data, never user profiles.
const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");

async function verify() {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.TEST_BROWSER });
  try {
    const page = await browser.newPage({ viewport: { width: 1320, height: 950 }, offline: true });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (req) => {
      if (!req.url().startsWith("file:")) errors.push(req.url());
    });
    page.setDefaultTimeout(4000);
    const open = pathToFileURL(resolve(process.argv[2] || "output/evidence.html"));
    await page.goto(open.href);
    assert.deepEqual(errors, []);
    async function width(w) {
      await page.setViewportSize({ width: w, height: 950 });
      const [doc, view] = await page.evaluate(() => [document.body.scrollWidth, window.innerWidth]);
      assert(doc <= view + 1, "Overflow " + doc + " vs " + view);
      const fits = await page
        .locator("#publicJob details[open]")
        .evaluateAll((nodes) =>
          nodes.every((d) => d.offsetWidth > 180 && d.scrollHeight <= d.offsetHeight + 2),
        );
      assert(fits, "An open repair diagnosis overlaps the following panel at " + w + "px.");
    }
    const shot = async (name) => {
      if (!process.env.TEST_SHOTS) return;
      await page.screenshot({ path: resolve(process.env.TEST_SHOTS, name + ".png"), fullPage: true });
    };
    assert.equal(await page.locator("[data-open=A2] .job-total").innerText(), "0 → 55 of 64");
    assert.equal(await page.locator("[data-open=C] .wins").innerText(), "0 won · 16 lost");
    assert.equal(await page.locator("[data-open=strong] .wins").innerText(), "7 won · 7 lost");
    assert(!/NaN|undefined|null/.test(await page.locator("main").innerText()));
    await shot("overview");
    for (const w of [961, 881, 860, 661, 560, 390, 320]) {
      await width(w);
      if (w === 390) await shot("overview-mobile");
    }
    await width(1320);
    for (const k of await page
      .locator("[data-open]")
      .evaluateAll((nodes) => nodes.map((n) => n.dataset.open))) {
      await page.locator('[data-open="' + k + '"]').click();
      await width(390);
      assert.deepEqual(errors, [], "Opening " + k + " raised " + errors.join(" / "));
      assert.equal(await page.locator("h1:focus").count(), 1, k + " did not focus the heading");
      assert.doesNotMatch(page.url(), /#overview/);
      if (k === "reviews") assert.match(page.url(), /#patch\/bb45f5081a\//);
      if (k === "reports") assert.match(page.url(), /#outside\/1655\//);
      if (k === "decision") assert.match(page.url(), /#decision\/v000\//);
      if (k === "dates") assert.match(page.url(), /#dates\/d003\//);
      if (k === "release" || k === "merge") assert(page.url().includes("#handoffs/"+k+"/"));
      if (k === "A2") {
        await page.reload();
        assert.equal(await page.locator("#pick").inputValue(), "r032");
      }
      await page.locator("[data-view=guide]").click();
      await width(1320);
    }
    await page.locator("[data-view=effects]").click();
    const estimates=page.locator("details[data-estimate]");
    assert.equal(await estimates.count(),40);
    assert.equal(new Set(await estimates.evaluateAll(nodes=>nodes.map(v=>v.dataset.estimate))).size,40);
    const findEffect = (id)=>page.locator('[data-estimate="'+id+'"]');
    const tag = (id)=>findEffect(id).locator(".effect-tag").innerText();
    assert.equal(await tag("A1"),"Within ±10");
    assert.equal(await tag("A2"),"At least +10");
    assert.equal(await tag("C"),"Can reach −10");
    await findEffect("A2").locator("summary").focus();
    await page.keyboard.press("Enter");
    assert.match(await findEffect("A2").innerText(), /98.33% study interval/);
    await page.selectOption("#eff-family","individual");
    assert.equal(await tag("C"),"At most −10");
    assert.equal(await findEffect("A2").getAttribute("open"),"");
    const coverage={rules:7,writers:4,repairs:8,threads:5,evidence:10,choice:3,source:3};
    for (const [key,n] of Object.entries(coverage)) {
      await page.selectOption("#eff-filter",key);
      assert.equal(await estimates.count(),n);
      await estimates.first().locator("summary").click();
      assert.doesNotMatch(await page.locator("main").innerText(), /NaN|undefined|null/);
      await width(320);
      await width(1320);
    }
    await page.selectOption("#eff-filter","writers");
    await page.selectOption("#eff-size","5");
    await page.reload();
    assert.equal(await page.locator("#eff-size").inputValue(),"5");
    assert.equal(await page.locator("#eff-family").inputValue(),"individual");
    assert.equal(await estimates.count(),4);
    await findEffect("files").locator("summary").click();
    assert.equal(await tag("files"),"At least +5");
    await shot("estimate-index");
    await page.selectOption("#eff-family","joint");
    assert.equal(await tag("files"),"Can reach +5");
    await page.selectOption("#eff-filter","all");
    for (const w of [1081,1001,961,881,851,780,661,480,390,320]) {
      await width(w);
      if(w===390) await shot("estimate-small");
    }
    await width(1320);
    await page.locator("[data-view=native]").click();
    assert.equal(await page.locator("[data-plot]").count(), 7);
    for (const q of ["A1", "A2", "H1", "H2", "B", "C", "S"]) {
      await page.locator('[data-plot="' + q + '"]').click();
      assert.equal(await page.locator(".reading tbody tr").count(), 6);
      await page.locator(".tile").last().click();
      await page.locator('[data-step="1"]').click();
      for (const value of await page.locator("#filter option").evaluateAll((o) => o.map((x) => x.value))) {
        await page.selectOption("#filter", value);
        assert.equal(await page.locator('.tile[aria-pressed="true"]').count(), 1);
      }
      await width(375);
      await width(1320);
    }
    await page.locator('[data-plot="A2"]').click();
    await page.selectOption("#filter", "changedReturn");
    assert.equal(await page.locator(".tile").count(), 12);
    await page.selectOption("#filter", "changedAgain");
    assert.equal(await page.locator(".tile").count(), 13);
    await page.selectOption("#pick", "r186");
    await page.locator("#again summary").click();
    assert.match(await page.locator("#again").innerText(), /blocked the export/);
    await page.locator("[data-again=C]").click();
    assert.equal(await page.locator("#pick").inputValue(), "r186");
    assert.equal(await page.locator("#again[open]").count(), 1);
    await width(320);
    await page.locator("[data-again=A2]").click();
    await width(1320);
    await page.selectOption("#pick", "r032");
    assert.match(await page.locator("#jobname").innerText(), /Granite/);
    await shot("releases");
    await page.locator("#steps summary").click();
    await page.selectOption("#whichRule", "5");
    assert.match(await page.locator("#ledger").innerText(), /October via hook on a call with search/);
    assert.match(await page.locator("#ledger").innerText(), /m3m status/);
    await width(320);
    await width(1320);
    await shot("returns");
    await page.locator("#steps summary").click();
    await width(390);
    await shot("phone");
    await width(1320);
    await page.locator('[data-plot="A1"]').click();
    await page.selectOption("#filter", "newNotes");
    await page.selectOption("#pick", "r002");
    await page.locator("#proposals summary").click();
    const proposal = page.locator("#proposals");
    assert.match(await proposal.innerText(), /rate · Partial/);
    assert.match(await proposal.innerText(), /Rate uses P\/O\/S/);
    assert.match(await proposal.innerText(), /F6357-83\.txt/);
    await width(320);
    await width(1320);
    await page.locator('[data-plot="B"]').click();
    await page.selectOption("#filter", "oldNotes");
    await page.selectOption("#pick", "r180");
    await page.locator("#proposals summary").click();
    assert.match(await proposal.innerText(), /escalate · Obsolete/);
    assert.match(await proposal.innerText(), /J7156-60/);
    assert.match(await proposal.innerText(), /Correct code/);
    assert.match(await proposal.innerText(), /m3m link at step/);
    await page.selectOption("#filter", "all");
    await page.selectOption("#pick", "r068");
    await page.locator("#proposals summary").click();
    assert.match(await proposal.innerText(), /m3m link --replaces at step/);
    await page.selectOption("#pick", "r028");
    await page.locator("#proposals summary").click();
    assert.match(await proposal.innerText(), /m3m update --help/);
    await width(375);
    await width(1320);
    await page.locator('[data-view="writing"]').click();
    await page.locator('[data-handoff="status"]').click();
    assert.equal(await page.locator("#pick option").count(),192);
    assert.equal(await page.locator("#packet pre mark").count(),2);
    for (const model of ["qwen","opus"]) {
      await page.selectOption("#judgeModel",model);
      for(const truth of ["delayed","resolved"]) {
        await page.selectOption("#judge",truth);
        await page.selectOption("#judgeCase","all");
        await page.selectOption("#pick","v000");
        await page.reload();
        assert.equal(await page.locator("#judgeModel").inputValue(),model);
        assert.equal(await page.locator("#judge").inputValue(),truth);
        assert.match(await page.locator("#packet").innerText(),/Verity/);
        for (const v of await page.locator("#judgeCase option").evaluateAll(nodes=>nodes.map(n=>n.value))) {
          await page.selectOption("#judgeCase",v);
          assert(!/NaN|undefined|null/.test(await page.locator("main").innerText()));
        }
        await page.selectOption("#judgeCase","all");
        await page.locator("#packet details summary").last().click();
        await width(320);
        await width(1320);
      }
    }
    await shot("status");
    await page.locator('[data-handoff="dates"]').click();
    assert.equal(await page.locator("#pick option").count(),512);
    assert.equal(await page.locator("#dateTotals").innerText(),"270 → 399 of 512");
    assert.match(await page.locator("#packet").innerText(),/Redleaf/);
    await page.locator("#dateCosts summary").click();
    assert.match(await page.locator("#dateWorth").innerText(),/\+129 passes and \+14/);
    await page.selectOption("#datedContrast","keep");
    assert.match(await page.locator("#dateWorth").innerText(),/1\.26/);
    await page.locator("#penalty").focus();
    await page.keyboard.press("End");
    assert.match(await page.locator("#dateWorth").innerText(),/-19\.7 points/);
    await page.selectOption("#datedContrast","obsolete");
    assert.equal(await page.locator("#dateTotals").innerText(),"2 → 9 of 512");
    await page.selectOption("#datedFilter","into");
    assert((await page.locator("#pick option").count())>=7);
    assert.match(await page.locator("#packet").innerText(),/Exactly outdated/);
    const saved=await page.locator("#pick").inputValue();
    await page.reload();
    assert.equal(await page.locator("#pick").inputValue(),saved);
    assert.equal(await page.locator("#datedFilter").inputValue(),"into");
    for (const order of ["document_first","summary_first","all"]) {
      await page.selectOption("#datedOrder",order);
      for (const key of ["obsolete","drop","keep","current","stale_success","fix"]) {
        await page.selectOption("#datedContrast",key);
        assert.equal(await page.locator("#pick option").count(),order==="all"?512:256);
        await page.locator("[data-step='1']").click();
        assert.doesNotMatch(await page.locator("main").innerText(),/NaN|undefined|null/);
      }
    }
    await page.selectOption("#datedFilter","scaled");
    assert.equal(await page.locator("#pick option").count(),95);
    await page.selectOption("#pick","d003");
    assert.match(await page.locator("#packet").innerText(),/63 of 72 inputs/);
    assert.match(await page.locator("#packet").innerText(),/multiplied by 15/);
    await page.selectOption("#datedFilter","all");
    await page.selectOption("#pick","d000");
    await page.locator("#packet details summary").first().click();
    await shot("dates");
    for(const w of [820,610,390,320,1320]) await width(w);
    await page.locator('[data-handoff="receipts"]').click();
    assert.equal(await page.locator("#pick option").count(),640);
    assert.equal(await page.locator("#receiptTable tbody tr").count(),9);
    const displays=await page.locator("#receiptTest option").evaluateAll(xs=>xs.map(x=>x.value));
    assert.equal(displays.length,11);
    for (const order of ["document_first","summary_first","all"]) {
      await page.selectOption("#receiptOrder",order);
      for(const k of displays) {
        await page.selectOption("#receiptTest",k);
        assert.equal(await page.locator("#pick option").count(),order==="all"?640:320);
        assert.equal(await page.locator("#receiptTable tbody .active-route").count(),2);
        await page.locator('[data-step="-1"]').click();
        assert.equal(await page.locator("#receiptJob details").count(),4);
        assert.doesNotMatch(await page.locator("main").innerText(),/NaN|undefined|null/);
      }
    }
    await page.selectOption("#receiptTest","preservation");
    await page.selectOption("#receiptSubset","gain");
    const changeCase=page.url();
    await page.reload();
    assert.equal(page.url(),changeCase);
    assert.equal(await page.locator("#receiptSubset").inputValue(),"gain");
    await page.locator("#receiptJob details summary").last().click();
    await shot("receipts");
    for(const w of [1010,760,395,320,1320]) await width(w);
    await page.locator('[data-handoff="units"]').click();
    assert.equal(await page.locator("#pick option").count(),192);
    assert.equal(await page.locator("#pick").inputValue(),"z003");
    assert.match(await page.locator("#unitJob").innerText(),/Test 5/);
    for(const v of ["all","document_first","summary_first"]) {
      await page.selectOption("#unitOrder",v);
      for(const q of ["zero_mem","plain_mem","zero_plain","plain_index","index_mem"]) {
        await page.selectOption("#unitTest",q);
        for(const s of ["count","amount","mean"]) {
          await page.selectOption("#unitMode",s);
          assert.equal(await page.locator("#pick option").count(),v==="all"?192:96);
          assert.equal(await page.locator("#unitTable .active-route").count(),2);
          assert.equal(await page.locator("#unitJob .audit").count(),2);
          assert.doesNotMatch(await page.locator("main").innerText(),/NaN|undefined|null/);
        }
      }
    }
    await page.selectOption("#unitFilter",{index:1});
    const unitUrl=page.url();
    await page.reload();
    assert.equal(page.url(),unitUrl);
    await page.locator("#unitJob details summary").first().click();
    await shot("units");
    for (const w of [815,620,390,320,1320]) await width(w);
    if(await page.locator('[data-handoff="queue"]').count()){
      await page.locator('[data-handoff="queue"]').click();
      await shot("charge");
      for(const k of ["capture","wording","upkeep"]){
        await page.selectOption("#queueTest",k);
        for(const t of ["partial","complete"]){
          await page.selectOption("#queueWorld",t);
          assert.equal(await page.locator("#queueTable .active-route").count(),2);
          for(const f of ["all","both","blind","uniform","all"]) {
            await page.selectOption("#queueFilter",f);
            assert.doesNotMatch(await page.locator("main").innerText(),/NaN|undefined|null/);
          }
          assert.equal(await page.locator("#queueId option").count(),640);
          await page.selectOption("#queueId","h639");
          assert.equal(await page.locator("#queueJob tbody tr").count(),k==="upkeep"?5:4);
        }
      }
      const queueUrl=page.url();
      await page.reload();
      assert.equal(queueUrl,page.url());
      assert.equal(await page.locator("#queueId").inputValue(),"h639");
      await shot("queue");
      for (const w of [885,640,375,320,1320]) await width(w);
      await page.selectOption("#queueTest","learning");
      assert.equal(await page.locator("#queueWorld").inputValue(),"equal");
      assert.equal(await page.locator("#curve tbody tr").count(),4);
      for(const t of ["complete","partial","equal"]){
        await page.selectOption("#queueWorld",t);
        assert.doesNotMatch(await page.locator("main").innerText(),/NaN|undefined|null/);
      }
      const testUrl=page.url();
      await page.reload();
      assert.equal(testUrl,page.url());
      await shot("bandit");
      for(const w of [375,320,1320])await width(w);
      await page.selectOption("#queueTest","upkeep");
    }
    await page.locator('[data-handoff="writer"]').click();
    for (const key of ["responsible", "named", "release", "merge"]) {
      await page.locator('[data-plot="' + key + '"]').click();
      assert.equal(await page.locator(".reading tbody tr").count(), 6);
      for (const value of await page
        .locator("#writerFilter option")
        .evaluateAll((o) => o.map((e) => e.value))) {
        await page.selectOption("#writerFilter", value);
        if ((await page.locator("#pick option").count()) > 1) await page.locator('[data-step="-1"]').click();
        assert.equal(await page.locator(".ledger>div").count(), 3);
        assert(!/NaN|undefined|null/.test(await page.locator("main").innerText()));
      }
      await page.selectOption("#writerFilter", "upkeep");
      if (key === "release" || key === "merge") {
        await page.locator("#steps summary").click();
        for (let f = 0; f < 6; f++) {
          await page.selectOption("#readerField", String(f));
          assert.equal(await page.locator("#ledger li.cutoff").count(), 2);
          assert.equal(await page.locator("#ledger [data-example]").count(), 2);
          assert(!/NaN|undefined|null/.test(await page.locator("#ledger").innerText()));
        }
        await width(320);
        await width(1320);
        await shot(key + "-trace");
        if (key === "release") {
          await page.selectOption("#writerFilter", "all");
          await page.selectOption("#pick", "r187");
          await page.locator("#steps summary").click();
          const r = page.locator("#ledger .audit > div").last();
          assert.match(await r.locator(".example").innerText(), /Expected 120 · Returned 30/);
          assert.match(await r.locator(".markers").innerText(), /F6551-177/);
          assert.match(await r.locator(".markers").innerText(), /first edit, program, final reply/);
          await width(320);
          await width(1320);
          await shot("identifier");
          await page.locator("#tryEdits summary").click();
          assert.match(await page.locator("#editProof").innerText(), /Repository passed/);
          for (const name of ["one","two","both","july","original"]) {
            await page.selectOption("#editChoice", name);
            const seen = await page.locator("#editProof").innerText();
            assert.equal(seen.includes("72 / 72"), name === "both");
            assert.equal(seen.includes("Repository passed"), true);
          }
          await page.selectOption("#editChoice","both");
          assert.match(await page.locator("#editProof pre").last().innerText(), /\* 4/);
          await width(320);
          await width(1320);
          await shot("edited");
          await page.selectOption("#writerFilter", "declined");
          assert.equal(await page.locator("#pick option").count(),11);
          await page.selectOption("#pick", "r092");
          await page.locator("#otherAccount summary").click();
          assert.match(await page.locator("#otherAccount").innerText(), /J2431-42 · Mersey/);
          await width(320);
          await width(1320);
          await page.locator("#steps summary").click();
        }
        await page.locator("#steps summary").click();
      }
      await page.locator(".ledger details summary").first().click();
      await width(320);
      await width(1320);
    }
    await page.selectOption("#writerFilter", "present");
    assert.equal(await page.locator("#mergeTable tbody tr").count(), 2);
    await page.locator(".writer-file summary").first().click();
    await width(320);
    await width(1320);
    await page.locator("#friction summary").click();
    assert.match(await page.locator("#friction").innerText(), /87.5%/);
    await width(375);
    await width(1320);
    await page.locator('[data-plot="responsible"]').click();
    await page.selectOption("#writerFilter", "refused");
    assert.equal(await page.locator("#pick option").count(), 10);
    await page.selectOption("#pick", "r080");
    await page.locator(".writer-calls summary").first().click();
    assert.match(await page.locator(".writer-calls").first().innerText(), /Permission denied/);
    await shot("handoffs");
    await page.locator("#friction summary").click();
    await page.locator("#readWidth summary").click();
    for (const a of ["routine", "responsible", "named"]) {
      await page.selectOption("#widthArm", a);
      for (const s of ["upkeep", "capture", "all"]) {
        await page.selectOption("#widthState", s);
        assert.equal(await page.locator("#widthResults tbody tr").count(), 7);
        assert(!/NaN|undefined|null/.test(await page.locator("#widthResults").innerText()));
      }
    }
    assert.match(await page.locator("#widthResults").innerText(), /153/);
    await shot("width");
    await width(320);
    await width(1320);
    await page.locator("#readWidth summary").click();
    await page.locator('[data-plot="named"]').click();
    await page.selectOption("#pick", "r129");
    await page.locator(".probe-card summary").last().click();
    assert.equal(await page.locator(".probe-card").last().locator(".probe-step").count(), 7);
    await width(320);
    await width(1320);
    await page.locator("#signalChoice summary").click();
    for (const group of ["all", "capture", "upkeep"]) {
      await page.selectOption("#signalGroup", group);
      for (const choice of await page
        .locator("#signalRule option")
        .evaluateAll((nodes) => nodes.map((e) => e.value))) {
        await page.selectOption("#signalRule", choice);
        assert.equal(await page.locator("#signalTable tbody tr").count(), 13);
        assert.match(await page.locator("#signalExample").innerText(), /By joint outcome/);
        assert(!/NaN|undefined|null/.test(await page.locator("#signalChoice").innerText()));
      }
    }
    await page.locator('[data-signal="cheaper"]').click();
    assert.equal(await page.locator("#signalRule").inputValue(), "cheaper");
    await width(320);
    await width(1320);
    if (process.env.TEST_SHOTS)
      await page.locator("#signalChoice").screenshot({ path: resolve(process.env.TEST_SHOTS, "scores.png") });
    await page.selectOption("#signalCase", { index: 1 });
    const selectedSignal = await page.locator("#signalCase").inputValue();
    await page.locator("#signalOpen").click();
    assert.equal(await page.locator("#pick").inputValue(), selectedSignal);
    assert.equal(await page.locator('[data-plot="release"]').getAttribute("aria-pressed"), "true");
    await page.locator('[data-view="public"]').click();
    for (const x of ["field", "strong", "local", "direct", "triage", "ticket", "unmarked"]) {
      await page.locator('[data-source="' + x + '"]').click();
      await page.locator("[data-plot]").last().click();
      await page.fill("#search", "absent query");
      assert.equal(await page.locator(".empty").count(), 1);
      await page.fill("#search", "");
      await page.locator('[data-step="-1"]').click();
      await page.locator("#publicJob summary").last().click();
      if (["local", "strong", "direct"].includes(x)) {
        await page.locator("#publicJob summary").first().click();
        assert((await page.locator(".handoff").innerText()).length > 0);
      }
      for (const value of await page
        .locator("#categories option")
        .evaluateAll((o) => o.map((e) => e.value))) {
        await page.selectOption("#categories", value);
        if (await page.locator(".empty").count()) continue;
        for (const item of await page.locator("#publicJob details summary").all())
          if (!(await item.evaluate((s) => s.parentElement.open))) await item.click();
        await width(320);
        // Some issue text explicitly refers to undefined variables or NaN.
        const rendered = (await page.locator("main").innerText())
          .replaceAll("references undefined `v1`", "")
          .replaceAll("an extra undefined branch", "")
          .replaceAll("a NaN imaginary part", "");
        assert.doesNotMatch(rendered, /NaN|undefined/);
        await width(1320);
      }
      if (x === "strong") {
        if (await page.locator("#repeatPanel").count()) {
          await page.locator("#repeatPanel summary").click();
          for (const group of ["visible", "transfer"]) {
            await page.selectOption("#repeatGroup", group);
            for (const sample of ["0", "1", "2", "all"]) {
              await page.selectOption("#repeatSample", sample);
              assert.equal(await page.locator("#repeatBody tbody tr").count(), 4);
              assert.equal(await page.locator("#repeatExample option").count(), 107);
              assert(!/NaN|undefined|null/.test(await page.locator("#repeatBody").innerText()));
            }
          }
          await width(320);
          await width(1320);
          await page.selectOption("#repeatExample", { index: 3 });
          const target = await page.locator("#repeatExample").inputValue();
          await page.locator("#repeatOpen").click();
          assert.equal(await page.locator("#pick").inputValue(), target);
          assert.equal(await page.locator(".repeat-details[open] tbody tr").count(), 4);
          await shot("repeats");
          await page.locator("#repeatPanel summary").click();
          if (await page.locator("#draws").count()) {
            await page.locator("#draws summary").click();
            for(const field of ["patch","double","resolved"]) {
              await page.selectOption("#drawMetric",field);
              assert.equal(await page.locator("#drawJob option").count(),107);
              await page.selectOption("#drawJob",{index:105});
              assert.equal(await page.locator("#drawExample tbody tr").count(),3);
              assert(!/NaN|undefined|null/.test(await page.locator("#draws").innerText()));
              await width(320);
              await width(1320);
            }
            const example="pydata__xarray-4248";
            await page.selectOption("#drawJob",example);
            await page.locator("#drawOpen").click();
            assert.equal(await page.locator("#pick").inputValue(),example);
            assert.match(await page.locator(".repeat-details[open] [data-case-review]").innerText(),/custom inline hook/);
            await width(320);
            await width(1320);
            await shot("variation");
            await page.locator("#draws summary").click();
          } else assert(await page.evaluate(() => JSON.parse(document.getElementById("dataset").textContent).preview));
        }
        await page.selectOption("#categories", "change");
        await page.fill("#search", "26955");
        await page.locator(".diagnostic summary").click();
        assert.match(await page.locator(".diagnostic").innerText(), /negative order/);
        assert.match(page.url(), /#repairs\/strong\/.*sympy-26955/);
        await page.reload();
        assert.equal(await page.locator("#pick").inputValue(), "sympy__sympy-26955");
        await page.locator(".diagnostic summary").click();
      }
      if (x === "field") {
        await page.selectOption("#categories", "surface");
        await page.locator("#publicJob summary").first().click();
        assert.match(await page.locator(".dense").innerText(), /Full text/);
        await shot("trace");
      }
      if (x === "unmarked") {
        assert.equal(await page.locator("[data-plot]").count(),5);
        await page.selectOption("#categories","three");
        assert.equal(await page.locator("#pick option").count(),3);
        for(const [category,n] of [["need",32],["carry-test",20],["narrow",13],["gap-test",12]]){
          await page.selectOption("#categories",category);
          assert.equal(await page.locator("#pick option").count(),n);
        }
        for(const id of ["ticketRequirement","ticketDiscover"]){
          await page.locator("#"+id+" summary").click();
          assert.equal(await page.locator("#"+id+" tbody tr").count(),4);
          assert.doesNotMatch(await page.locator("#"+id).innerText(),/NaN|undefined/);
        }
        await page.locator("#sampleTests summary").click();
        for(const [key,n] of [["request",36],["uncited",29],["later",17],["kept",20],["narrow",13],["indirect",12],["all",114],["gap",32]]){
          await page.selectOption("#whenKnown",key);
          for(const policy of ["twice","first"]){
            await page.selectOption("#scoreKnown",policy);
            assert.match(await page.locator("#testEffect").innerText(),new RegExp(n+" issues"));
            assert.doesNotMatch(await page.locator("#testEffect").innerText(),/NaN|undefined|null/);
          }
        }
        await width(320);
        await width(1320);
        await shot("requirements");
        await page.selectOption("#categories","added");
        assert.equal(await page.locator("#pick option").count(),14);
        await page.selectOption("#categories","tested");
        assert.equal(await page.locator("#pick option").count(),24);
        assert.equal(await page.locator("#ticketSupport tbody tr").count(),4);
        assert.equal(await page.locator("#ticketCompare tbody tr").count(),4);
        await page.locator('[data-plot="linked_vs_available"]').click();
        await page.reload();
        assert.equal(await page.locator('[data-plot="linked_vs_available"]').getAttribute("aria-pressed"),"true");
        await page.locator("#absence summary").click();
        for (const scoring of ["resolved","double"]) {
          await page.selectOption("#whenScore",scoring);
          for (const assign of ["affected","all"]) {
            await page.selectOption("#whenMemo",assign);
            for (const n of [0,19,40,85,114]) {
              await page.locator("#lostCount").fill(String(n));
              const answer = await page.locator("#lostEffect").innerText();
              assert(answer.includes(n + " discussions"));
              assert.doesNotMatch(answer,/NaN|undefined|null/);
              assert.equal(await page.locator("#lossPlot circle").count(),2);
              if (!n && assign==="affected") assert.doesNotMatch(answer,/[+−-][1-9]/);
            }
          }
        }
        await page.locator("#lostCount").fill("40");
        await page.locator("#carry summary").click();
        for (const n of ["0","19","27","40","55","114"]) {
          await page.selectOption("#carryAge",n);
          for(const rate of ["raw","flat_cache","fast_cache","low_output","high_output","reference"]) {
            await page.selectOption("#carryRate",rate);
            await page.selectOption("#carryGrade",rate==="raw"?"twice":"first");
            assert.equal(await page.locator("#carryResult tbody tr").count(),4);
            assert.doesNotMatch(await page.locator("#carryResult").innerText(),/NaN|undefined|null/);
          }
        }
        await width(320);
        await width(1320);
        await shot("transfer");
      }
      if (x === "ticket") {
        await page.selectOption("#categories", "tested");
        assert.equal(await page.locator("#ticketSupport tbody tr").count(), 3);
        assert.equal(await page.locator("#ticketCompare tbody tr").count(), 3);
        await page.locator("#ticketPaths summary").click();
        await page.locator("#ticketSupport summary").click();
        await shot("ticket");
        await width(320);
        await width(1320);
      }
      if (x === "triage") {
        await page.locator('[data-plot="summary_vs_archive"]').click();
        await page.selectOption("#categories", "old-pass");
        assert.equal(await page.locator("#pick option").count(), 12);
        await page.selectOption("#pick", "sympy__sympy-26955");
        await page.locator(".at-opening summary").click();
        assert.match(await page.locator(".at-opening").innerText(), /38 original checks/);
        await shot("unmodified");
        await page.selectOption("#categories", "old-fail");
        assert.equal(await page.locator("#pick option").count(), 3);
        await page.selectOption("#categories", "old-reference");
        assert.equal(await page.locator("#pick option").count(), 14);
        await page.selectOption("#pick", "mpmath__mpmath-903");
        await page.locator(".at-opening summary").click();
        assert.match(await page.locator(".at-opening").innerText(), /accepted change itself/);
        assert.equal(await page.locator(".at-opening tbody tr").count(), 3);
        await width(320);
        await width(1320);
        await page.selectOption("#categories", "copy");
        await page.fill("#search", "3455");
        assert.equal(await page.locator("#pick").inputValue(), "hypothesisworks__hypothesis-3455");
        for (const key of [".choice-test", ".issue-split", ".changed-copy"])
          await page.locator(key + " summary").click();
        assert.match(await page.locator(".changed-copy").innerText(), /Discard earlier failures/);
        assert.equal(await page.locator(".choice-test tbody tr").count(), 4);
        await shot("triage");
        await width(320);
        await page.fill("#search", "2970");
        await page.locator(".changed-copy summary").click();
        assert.match(await page.locator(".changed-copy").innerText(), /NameError/);
        await page.fill("#search", "");
        await page.selectOption("#categories", "partial");
        await page.selectOption("#pick", "pydata__xarray-3228");
        await page.locator(".choice-test summary").click();
        assert.match(await page.locator(".choice-test").innerText(), /test_dataarray.py:1722/);
        await page.selectOption("#categories", "follow");
        assert.equal(await page.locator("#pick option").count(), 24);
        await page.selectOption("#pick", "pydata__xarray-4750");
        await page.locator(".later-tests summary").click();
        assert.equal(await page.locator(".later-tests tbody tr").count(), 4);
        assert.match(await page.locator(".later-tests").innerText(), /display cap/);
        await page.locator(".revisions>summary").click();
        await page.locator(".rev-locations summary").click();
        assert.match(await page.locator(".rev-locations a").first().getAttribute("href"), /\.py#L\d+-L\d+/);
        const scrub = page.locator(".rev-range");
        assert.match(await page.locator(".rev-focus").innerText(), /Adapted/);
        await scrub.press("Home");
        assert.equal(await scrub.inputValue(), "0");
        await page.locator('[data-revision="1"]').click();
        assert.equal(await scrub.inputValue(), "1");
        await scrub.press("End");
        assert.equal(await scrub.inputValue(), await scrub.getAttribute("max"));
        assert.equal(await page.locator('[data-revision="1"]').isDisabled(), true);
        await width(320);
        await width(375);
        await page.selectOption("#categories", "departure");
        await page.selectOption("#pick", "sympy__sympy-25071");
        await page.locator(".revisions>summary").click();
        await width(1320);
        if (process.env.TEST_SHOTS)
          await page
            .locator(".revisions")
            .screenshot({ path: resolve(process.env.TEST_SHOTS, "revisions.png") });
        await page.locator(".revisions>summary").click();
        await width(375);
        await page.locator(".later-tests summary").click();
        assert.equal(await page.locator(".later-tests tbody tr").count(), 34);
        await page.selectOption("#showLater", "moved");
        assert.equal(await page.locator(".later-tests tbody tr:visible").count(), 30);
        await shot("followup");
        await width(1320);
        await page.selectOption("#categories", "follow");
        await page.selectOption("#pick", "sympy__sympy-20775");
        await page.locator(".revisions>summary").click();
        assert.match(await page.locator(".rev-locations").innerText(), /import SymPy/);
        await page.locator(".later-tests summary").click();
        await page.selectOption("#showLater", "stayed");
        assert.equal(await page.locator(".later-tests tbody tr:visible").count(), 5);
        await page.selectOption("#showLater", "missed");
        assert.equal(await page.locator(".later-tests tbody tr:visible").count(), 7);
        await shot("reversals");
        await page.locator(".find-test>summary").click();
        assert.equal(await page.locator(".route-key option").count(), 12);
        assert.equal(await page.locator(".route-result tbody tr").count(), 14);
        assert.match(await page.locator(".route-result").innerText(), /exact in catalog/);
        assert.match(await page.locator(".route-result").innerText(), /escaped the later tests/);
        await page.selectOption(".route-key", "21994");
        assert.match(await page.locator(".route-result").innerText(), /survived the rollback/);
        await width(320);
        await page.selectOption(".route-key", "21241");
        await width(1320);
        if (process.env.TEST_SHOTS)
          await page
            .locator(".find-test")
            .screenshot({ path: resolve(process.env.TEST_SHOTS, "test-routes.png") });
        await page.selectOption("#categories", "added");
        assert.equal(await page.locator("#pick option").count(), 14);
        await page.selectOption("#categories", "conflict");
        assert.equal(await page.locator("#pick option").count(), 4);
        await page.selectOption("#pick", "python-attrs__attrs-806");
        await page.locator(".precedents summary").click();
        assert.match(await page.locator(".precedents").innerText(), /Incompatible/);
        await width(320);
        await page.selectOption("#categories", "follow");
        await page.selectOption("#pick", "hypothesisworks__hypothesis-2889");
        await page.locator(".revisions>summary").click();
        assert.match(await page.locator(".rev-locations").innerText(), /restored all 79 passes/);
        assert.equal(await page.locator(".rev-range").inputValue(), "1079");
        await page.selectOption(".rev-jumps", "1158");
        assert.match(await page.locator(".rev-focus").innerText(), /recovery/);
        await width(320);
        await page.locator(".precedents summary").click();
        assert.match(await page.locator(".precedents").innerText(), /self-referential strategy/);
        assert.equal(await page.locator(".precedents tbody tr").count(), 4);
        await width(1320);
        await shot("precedents");
      }
      await width(375);
      await width(1320);
      if (x === "strong") await shot("public");
    }
    await page.locator('[data-view="calendar"]').click();
    if (await page.locator("#fullSurvey").count()) {
      await page.locator("#fullSurvey summary").click();
      for (const [scope, series] of [
        ["additional", [[41,38],[25,35],[35,53]]],
        ["all", [[113,118],[83,117],[104,171]]],
      ]) {
        await page.selectOption("#scope",scope);
        for(const [i,depth] of ["regional_budget","cap1","cap3"].entries()) {
          await page.selectOption("#depth",depth);
          assert.deepEqual((await page.locator("#surveyCount b").allInnerTexts()).map(Number),series[i]);
        }
      }
      await page.selectOption("#objective","revision");
      assert.deepEqual((await page.locator("#surveyCount b").allInnerTexts()).map(Number),[26,35]);
      for (const [name,total] of [["all",3966],["dispute",157],["direct",145]]) {
        await page.selectOption("#subset",name);
        assert.equal(await page.locator("#surveyCase option").count(), total);
      }
      await page.selectOption("#opinion","preserve");
      await page.fill("#findPair","dataclasses-jsonschema #135 #110");
      assert.equal(await page.locator("#surveyCase option").count(),1);
      assert.match(await page.locator("#surveyReading").innerText(), /revise/);
      assert.equal(await page.locator("#surveyReading a").count(),4);
      await width(320);
      await width(1320);
      await shot("survey");
      await page.fill("#findPair","this-cannot-match");
      assert(await page.locator("#surveyCase").isDisabled());
      assert.equal(await page.locator("#surveyReading").innerText(),"");
      await page.locator("#fullSurvey summary").click();
    }
    const funnel = async (nums) => {
      assert.deepEqual((await page.locator(".chain b").allInnerTexts()).map(Number), nums);
    };
    await funnel([347, 6, 1, 0]);
    await page.selectOption("#delivery", "file");
    await funnel([347, 6, 1, 1]);
    await page.selectOption("#predicate", "matched");
    assert.match(await page.locator("#timeline").innerText(), /recursive/i);
    await page.selectOption("#admission", "expanded");
    await funnel([347, 24, 3, 3]);
    await page.selectOption("#delivery", "lookup");
    await funnel([347, 24, 3, 2]);
    await page.selectOption("#predicate", "matched");
    await page.selectOption("#pick", "devexpress__devextreme-react-59~devexpress__devextreme-react-222");
    assert.match(await page.locator("#timeline").innerText(), /follow-up only/);
    await page.reload();
    assert.equal(await page.locator("#delivery").inputValue(), "lookup");
    assert.equal(await page.locator("#admission").inputValue(), "expanded");
    await funnel([347, 24, 3, 2]);
    await shot("lookup");
    await width(320);
    await width(1320);
    await page.locator('[data-mode="revise"]').click();
    await funnel([64, 2, 0, 0]);
    await page.selectOption("#delivery", "file");
    await page.selectOption("#predicate", "returned");
    assert.equal(await page.locator("#pick option").count(), 2);
    await page.selectOption("#delivery", "read");
    await page.selectOption("#admission", "original");
    await funnel([64, 0, 0, 0]);
    await page.locator("#nominationReview summary").click();
    for (const [key, n] of [
      ["none", 81],
      ["same", 10],
      ["single", 13],
      ["different", 7],
      ["calendar", 16],
    ]) {
      await page.selectOption("#nominationGroup", key);
      assert.equal(await page.locator("#nominationJob option").count(), n);
      const text = await page.locator("#nominationDetail").innerText();
      assert(!/undefined|NaN|null/.test(text));
      assert.equal(Boolean(await page.locator("[data-nominate]").count()), !["single", "none"].includes(key));
      await width(320);
      await width(1320);
    }
    await shot("nominations");
    const item = await page.locator("#nominationJob").inputValue();
    await page.locator("[data-nominate]").first().click();
    assert((await page.locator("#pick").inputValue()).endsWith("~" + item));
    for (const mode of ["preserve", "revise"]) {
      await page.locator('[data-mode="' + mode + '"]').click();
      assert.equal(await page.locator("#pick option").count(), mode === "preserve" ? 347 : 64);
      if (await page.locator("#issueSearch").count()) {
        await page.locator("#issueSearch summary").click();
        for (const group of ["all","file"]) {
          await page.selectOption("#evidenceType",group);
          const info = page.locator("#requestTally");
          assert.equal(await info.locator("tbody tr").count(),4);
          assert(!/undefined|NaN|null/.test(await info.innerText()));
          await width(320);
          await width(1320);
        }
        await page.locator("#requestLines summary").click();
        assert.equal(await page.locator(".ranked-paths a").count(),3);
        assert.match(await page.locator(".ranked-paths a").first().getAttribute("href"), /\/blob\/[0-9a-f]{40}\/.+#L\d+-L\d+$/);
        await width(320);
        await width(1320);
        await shot("issue-routes");
        await page.locator("#requestLines summary").click();
        await page.locator("#issueSearch summary").click();
      } else assert(await page.evaluate(() => JSON.parse(document.getElementById("dataset").textContent).preview));
      if (await page.locator("#locationStudy").count()) {
        await page.locator("#locationStudy summary").click();
        for (const sample of ["all", "sensitive", "miss"]) {
          await page.selectOption("#locationSample", sample);
          const table = page.locator("#locationTally");
          assert.equal(await table.locator("tbody tr").count(), 12);
          assert(!/undefined|NaN|null/.test(await table.innerText()));
          if (sample === "all")
            assert.equal(
              Number(await table.locator("tbody tr").nth(10).locator("td").nth(1).innerText()),
              mode === "preserve" ? 195 : 52,
            );
          if (sample === "miss") assert.match(await table.innerText(), /Search alone brought back 0 pairs/);
          await width(320);
          await width(1320);
        }
        await page.selectOption("#locationSample", "all");
        await shot("forced-location");
        await page.locator("#locationStudy summary").click();
        if (mode === "preserve") {
          for (const [key, count] of [["fitted-gain", 10], ["fitted-loss", 19]]) {
            await page.selectOption("#predicate", key);
            assert.equal(await page.locator("#pick option").count(), count);
            await page.locator(".site-list summary").click();
            assert.match(await page.locator("#fitted").innerText(), /comparisons from/);
            await width(320);
            await width(1320);
          }
        }
      } else
        assert(await page.evaluate(() => JSON.parse(document.getElementById("dataset").textContent).preview));
      await page.selectOption("#predicate", "quarter");
      assert.equal(await page.locator("#pick option").count(), mode === "preserve" ? 230 : 33);
      for (const [key, n, m] of [
        ["indifferent", 50, 16],
        ["unreachable", 152, 12],
        ["other-route", 74, 6],
        ["depends", 145, 36],
      ]) {
        await page.selectOption("#predicate", key);
        assert.equal(await page.locator("#pick option").count(), mode === "preserve" ? n : m);
      }
      await page.locator(".site-list summary").click();
      assert.match(
        await page.locator(".site-list a").first().getAttribute("href"),
        /blob\/[0-9a-f]{40}\/.*#L\d+-L\d+/,
      );
      assert(await page.locator(".site-list tbody tr.active-route").count());
      assert(await page.locator(".site-list tbody tr:not(.active-route)").count());
      await shot("locations");
      await width(320);
      await width(1320);
      await page.selectOption("#predicate", "year");
      assert.equal(await page.locator("#pick option").count(), mode === "preserve" ? 99 : 14);
      if (mode === "preserve") {
        await page.selectOption("#pick", "pydata__xarray-3173~pydata__xarray-8797");
        assert.match(await page.locator("#timeline").innerText(), /52 newer eligible releases/);
      }
      await page.selectOption("#predicate", "beyond");
      assert.equal(await page.locator("#pick option").count(), mode === "preserve" ? 254 : 11);
      if (mode === "preserve") {
        await page.selectOption("#pick", "serverless__serverless-2910~serverless__serverless-2940");
        await page.locator(".cite-distance summary").click();
        assert.match(await page.locator(".cite-distance").innerText(), /schedule\.md:38/);
        assert.match(await page.locator(".cite-distance").innerText(), /index\.js:34-54/);
        assert.match(
          await page.locator(".cite-distance a").first().getAttribute("href"),
          /blob\/ed591ffd.*#L34-L54/,
        );
        await shot("distance");
        await width(320);
        await width(1320);
      }
      for (const key of await page.locator("#predicate option").evaluateAll((o) => o.map((x) => x.value))) {
        await page.selectOption("#predicate", key);
        if ((await page.locator("#pick option").count()) > 1) await page.locator('[data-step="1"]').click();
        assert.equal(await page.locator("#timeline .ledger>div").count(), 3);
        for (const more of await page.locator("#timeline summary").all()) await more.click();
        assert(!/NaN|undefined/.test(await page.locator("main").innerText()));
        await width(320);
        await width(1320);
      }
      await page.selectOption("#predicate", "all");
      await page.selectOption("#repo", { index: 1 });
      const key = await page.locator("#pick").inputValue();
      assert.match(page.url(), /#history\//);
      await page.reload();
      assert.equal(await page.locator("#pick").inputValue(), key);
      await width(390);
      await width(790);
      await width(1110);
    }
    await shot("calendar");
    await width(1320);
    await page.locator('[data-history="authors"]').click();
    await page.locator("#authorContext summary").click();
    assert.equal(await page.locator("#authorContext tbody tr").count(),2);
    await page.locator("#filing summary").click();
    for(const n of ["1","10","5"]) {
      await page.selectOption("#filingJobs",n);
      for (const kind of ["revise","preserve"]) {
        await page.selectOption("#filingTask",kind);
        assert.equal(await page.locator("#filingResults tbody tr").count(),4);
      }
    }
    assert.deepEqual((await page.locator("#filingResults tbody tr:first-child td").allInnerTexts()).slice(1,4),["112","87","91.8 (86–98)"]);
    await page.locator("#filing summary").click();
    await width(320);
    await width(1320);
    for(const task of ["revise","preserve"]) {
      await page.selectOption("#writeTask",task);
      await page.selectOption("#writerGroup","all");
      assert.equal(await page.locator("#writerItem option").count(),task==="preserve"?447:73);
      for(const loc of ["first","chosen"]) {
        await page.selectOption("#probeLocation",loc);
        for(const method of ["edit","issue"]) {
          await page.selectOption("#probeMethod",method);
          for(const channel of ["read","full","lookup"]) {
            await page.selectOption("#probeChannel",channel);
            await page.locator("#whereAuthor summary").click();
            assert.equal(await page.locator("#whereAuthor tbody tr").count(),2);
            assert.equal(await page.locator("#authorPipeline tbody tr").count(),7);
            const cells=await page.locator("#authorPipeline tbody tr td:last-child").allInnerTexts();
            const jobs=cells.map(Number);
            assert(jobs.every((n,i)=>Number.isInteger(n) && n>=0 && (!i || jobs[i-1]>=n)));
            assert.doesNotMatch(await page.locator("#summary").innerText(),/NaN|undefined|null/);
          }
        }
      }
      for (const f of await page.locator("#writerGroup option").evaluateAll(nodes=>nodes.map(n=>n.value))) {
        await page.selectOption("#writerGroup",f);
        await page.selectOption("#writerItem",{index:0});
        await width(320);
        await width(1320);
        assert.doesNotMatch(await page.locator("#decisionDetail").innerText(),/Opus · undefined|Qwen4 · undefined|NaN days/);
      }
    }
    await page.locator("#openingLines summary").click();
    assert.match(await page.locator("#openingLines").innerText(),/29 also returned/);
    await page.selectOption("#writerGroup","bothEnds");
    assert.equal(await page.locator("#writerItem option").count(),29);
    await page.selectOption("#writerGroup","extra");
    assert.equal(await page.locator("#writerItem option").count(),11);
    await page.selectOption("#writerItem",{label:"intel/rohd #184 → #535"});
    assert.match(await page.locator("#openingSource").innerText(),/logic_value.dart:1702/);
    assert.match(await page.locator("#decisionDetail").innerText(),/2 notes and 119 words/);
    await page.locator("#allAuthorNotes summary").click();
    assert.equal(await page.locator("#allAuthorNotes p.handoff").count(),2);
    assert.match(await page.locator("#allAuthorNotes").innerText(),/Generated SystemVerilog/);
    assert.match(await page.locator("#allAuthorNotes").innerText(),/Binary strings of 64 bits/);
    assert.match(await page.locator("#decisionDetail").innerText(),/Isolated check · broken/);
    assert.equal(await page.locator('[aria-label="Distant window check"] tbody tr').count(),2);
    await width(320);
    await width(1320);
    await shot("releaseWriter");
    const kWriter=await page.locator("#writerItem").inputValue();
    await page.reload();
    assert.equal(await page.locator("#writerItem").inputValue(),kWriter);
    await page.locator('[data-history="cited"]').click();
    assert.equal(await page.locator("#pick option").count(),50);
    assert.equal(await page.locator("#pick").inputValue(),"595");
    assert.match(await page.locator("#citeCase").innerText(),/phoenixframework/);
    assert.match(await page.locator("#citeCase").innerText(),/4,798/);
    await shot("citations");
    for (const [k,n] of [["missing",22],["old",104],["changed",8],["elsewhere",118],
                          ["all",768],["wrong",247],["reversal",87],["decisions",384],["point",50]]) {
      await page.selectOption("#citeGroup",k);
      assert.equal(await page.locator("#pick option").count(),n);
      await page.locator('[data-step="1"]').click();
      await width(320);
      await width(1320);
    }
    for (const k of await page.locator("#citeRank option").evaluateAll(nodes=>nodes.map(n=>n.value))) {
      await page.selectOption("#citeRank",k);
      assert(!/NaN|undefined|null/.test(await page.locator("main").innerText()));
      assert.equal(await page.locator("#citeCase .active-route").count(),1);
    }
    await page.selectOption("#citeRank","fusion");
    await page.selectOption("#citeLimit","20");
    assert.equal(await page.locator(".citationScores b").nth(1).innerText(),"35 / 50");
    for (const [key, title] of [["744","Moto"],["482","Vyper"],["611","Django"],["595","Phoenix"]]) {
      await page.locator('[data-find="'+key+'"]').click();
      await page.reload();
      assert.equal(await page.locator("#pick").inputValue(),key);
      assert.equal(await page.locator("#citeLimit").inputValue(),"20");
      assert.equal(await page.locator("#citeRank").inputValue(),"fusion");
      assert.match(await page.locator("#citeCase").innerText(),new RegExp(title,"i"));
      assert.equal(await page.locator("#citeCase a").count(),2);
      await width(375);
      await width(980);
    }
    await width(1320);
    await page.locator('[data-history="reviews"]').click();
    const patchScore=async i=>page.locator("#patchScores b").nth(i).innerText();
    assert.equal(await page.locator("#pick option").count(),739);
    assert.equal(await patchScore(0),"281 / 739");
    assert.equal(await patchScore(1),"307 / 739");
    assert.equal(await patchScore(2),"+50 / −24");
    assert.match(await page.locator("#patchCase").innerText(),/Contradicts/);
    await shot("review-choices");
    for (const [outcome,n] of [["gain",50],["loss",24],["same",665],["all",739]]) {
      await page.locator('[data-patch-outcome="'+outcome+'"]').click();
      assert.equal(await page.locator("#pick option").count(),n);
      await page.locator('[data-step="1"]').click();
      const hash=page.url();
      await page.reload();
      assert.equal(page.url(),hash);
      await width(390);
      await width(1010);
    }
    for (const slug of await page.locator("#patchTest option").evaluateAll(xs=>xs.map(x=>x.value))){
      await page.selectOption("#patchTest",slug);
      assert(!/NaN|undefined/.test(await page.locator("main").innerText()));
      if(slug==="direct") assert.equal(await patchScore(1),"47 / 111");
      if(slug==="open") assert.equal(await patchScore(0),"47 / 111");
      await width(320);
      await width(1320);
    }
    await page.selectOption("#patchYear","both");
    for (const [name,total,survived,registered] of [["forwardany_text",77,76,102],["forwardwhole",77,38,102],["enrichedany_text",547,506,838],["enrichedwhole",547,309,838],["enrichedhere",547,307,838]]) {
      await page.selectOption("#patchTest",name);
      assert.equal(await patchScore(0),total+" / 986");
      assert.equal(await patchScore(1),survived+" / 986");
      assert.equal(await patchScore(3),String(registered));
    }
    for (const [name,git,alternative] of [["limited",658,619],["oracle",666,699],["ten",708,679],["tenKnown",708,739],["tenWays",708,714]]) {
      await page.selectOption("#patchTest",name);
      assert.equal(await patchScore(0),git+" / 986");
      assert.equal(await patchScore(1),alternative+" / 986");
      await page.locator('[data-patch-outcome="gain"]').click();
      const hash=page.url();
      await page.reload();
      assert.equal(page.url(),hash);
      assert.equal(await page.locator('#patchCase [aria-label="Positions after expanding the list"] td').count(),4);
      await width(360);
      await width(1320);
    }
    await page.selectOption("#patchGroup","point");
    assert.equal(await patchScore(1),"157 / 197");
    await page.selectOption("#patchYear","past");
    await page.selectOption("#patchTest","patch");
    await page.selectOption("#patchGroup","apart");
    assert.equal(await patchScore(0),"4 / 154");
    assert.equal(await patchScore(1),"43 / 154");
    await page.selectOption("#patchYear","recent");
    assert.equal(await patchScore(1),"16 / 45");
    for (const btn of await page.locator("[data-example-patch]").evaluateAll(xs=>xs.map(x=>x.dataset.examplePatch))){
      await page.locator('[data-example-patch="'+btn+'"]').click();
      assert.equal(await page.locator("#pick").inputValue(),btn);
      await page.reload();
      assert.equal(await page.locator("#pick").inputValue(),btn);
      assert.equal(await page.locator("#patchCase a").count(),2);
      await width(390);
      if (btn==="7b97ff2b37") await shot("paths-small");
      await width(760);
      await width(1320);
    }
    assert.deepEqual(errors,[]);
    await page.locator('[data-history="reports"]').click();
    const reportHead=page.locator("#reasonStats b");
    assert.deepEqual(await reportHead.allTextContents(),["37","8","22","30"]);
    assert.equal(await page.locator("#pick option").count(),55);
    await page.locator("#readCompare summary").click();
    for(const scope of ["first","all"]) {
      await page.selectOption("#readScope",scope);
      for(const mode of ["control","first","full","local"]) {
        await page.selectOption("#readMode",mode);
        for(const target of ["combined_exact","combined"]) {
          await page.selectOption("#readLead",target);
          assert.equal(await page.locator("#readScores tbody tr").count(),6);
          assert.doesNotMatch(await page.locator("#readScores").innerText(),/NaN|undefined|null/);
          assert((await page.locator("#readScores").innerText()).includes(scope==="all"?"62 actions":"25 actions"));
        }
        await width(320);
        await width(1320);
      }
    }
    await shot("readRoutes");
    await page.selectOption("#reportGroup","missing");
    assert.equal(await page.locator("#pick option").count(),3);
    await page.selectOption("#pick","1655");
    assert.equal(await page.locator("#reportDetail > .tablewrap tbody tr").count(),6);
    await page.getByText("Follow the ticket linked in the code",{exact:true}).click();
    assert.equal(await page.locator("#reportDetail details[open] a").count(),3);
    await page.getByText("Compare the four search lists",{exact:true}).click();
    assert.equal(await page.locator("#reportDetail details[open] tbody tr").count(),6);
    await page.locator("#readDetail summary").click();
    assert.equal(await page.locator("#readDetail tbody tr").count(),12);
    await width(320);
    await width(1320);
    await shot("outside");
    await page.reload();
    assert.equal(await page.locator("#reportGroup").inputValue(),"missing");
    for(const w of [1000,790,661,481,390,320,1320]) await width(w);
    await page.locator('[data-report-view="warnings"]').click();
    await page.selectOption("#reportGroup","all");
    const stats=page.locator("#warningStats b");
    assert.deepEqual(await stats.allTextContents(),["66","6","2","32"]);
    for(const [key,n] of Object.entries({file:"1,653",fresh:"15",drift:"284",trigger:"24",near:"35",literal:"18",days30:"94",repeat_words:"160",shown:"66"})){
      await page.selectOption("#watchPolicy",key);
      assert.equal(await stats.first().innerText(),n);
      await width(320);
      assert.doesNotMatch(await page.locator("main").innerText(),/NaN|undefined|null/);
    }
    await page.locator('[data-trail="465"]').click();
    assert.match(await page.locator("#reportDetail").innerText(),/Move and confirm/);
    await width(390);
    await shot("helm-queue");
    await page.reload();
    assert.equal(await page.locator("#pick").inputValue(),"465");
    await width(1320);
    await shot("helm-queue-wide");
    await page.locator('[data-report-view="trace"]').click();
    for(const id of await page.locator("#pick option").evaluateAll(xs=>xs.map(o=>o.value))){
      await page.selectOption("#pick",id);
      const story=await page.locator("#reportDetail").innerText();
      // Two SUSHI judgments discuss the null value by name.
      const expectedNulls=["729","1546"].includes(id)?1:0;
      assert.equal((story.match(/\bnull\b/g)||[]).length,expectedNulls);
      assert.doesNotMatch(story,/NaN|undefined/);
    }
    assert.deepEqual(errors,[]);
    await page.locator('[data-history="benchmark"]').click();
    await width(1320);
    await page.locator('[data-view="cost"]').click();
    await page.selectOption("#scenario", "flat_cache");
    await page.focus("#loss");
    await page.keyboard.press("End");
    await page.focus("#fraction");
    await page.keyboard.press("End");
    assert.equal(await page.locator("#prop").innerText(), "100%");
    assert.equal(await page.locator("#price").innerText(), "200,000");
    await page.keyboard.press("Home");
    for (let i = 0; i < 10; i++) await page.keyboard.press("ArrowRight");
    assert.match(page.url(), /#reader-cost\/10\/200000\/flat_cache$/);
    await page.reload();
    assert.equal(await page.locator("#fraction").inputValue(), "10");
    assert.equal(await page.locator("#loss").inputValue(), "200000");
    assert.equal(await page.locator("#scenario").inputValue(), "flat_cache");
    await shot("cost");
    await width(375);
    await width(1320);
    const net = async () =>
      Number((await page.locator("#riskBudget .amount").innerText()).replaceAll(",", ""));
    await page.locator('[data-cost="revision"]').click();
    assert.equal(await page.locator('[data-move="12"]').innerText(), "24");
    assert.match(await page.locator("#riskBudget").innerText(), /0 correct releases out of 32/);
    const hit = await net();
    assert.equal(hit, -100931);
    await page.focus("#error");
    await page.keyboard.press("Home");
    assert.equal((await net()) - hit, 150000);
    await page.keyboard.press("End");
    await page.locator('[data-move="12"]').click();
    assert.match(await page.locator("#riskCase").innerText(), /Failed repository tests/);
    assert.match(await page.locator("#riskCase").innerText(), /Passed repository tests/);
    await shot("risks");
    await width(320);
    await width(1320);
    await page.selectOption("#releaseSample", "refresh");
    assert.match(await page.locator("#riskBudget").innerText(), /0 to 26 of 32/);
    await page.selectOption("#gate", "Q");
    assert.match(await page.locator("#riskBudget").innerText(), /0 to 18 of 32/);
    await page.selectOption("#gate", "QW");
    assert.match(await page.locator("#riskBudget").innerText(), /0 to 5 of 32/);
    await page.reload();
    assert.equal(await page.locator("#gate").inputValue(), "QW");
    assert.equal(await page.locator("#releaseSample").inputValue(), "refresh");
    const history = await page.locator('[data-risk-id][aria-pressed="true"]').getAttribute("data-risk-id");
    await page.locator('[data-cross="B"]').click();
    assert.equal(await page.locator("#pick").inputValue(), history);
    await page.locator('[data-view="cost"]').click();
    await page.locator('[data-cost="joint"]').click();
    const expectations = (await page.evaluate(
      () => JSON.parse(document.getElementById("dataset").textContent).preview,
    ))
      ? null
      : JSON.parse(readFileSync(resolve(__dirname, "../paper/continuity-costs.json"), "utf8"));
    for (const key of ["capture", "upkeep", "all"]) {
      await page.selectOption("#releaseSample", key);
      for (const hold of ["QW", "Q", "none"]) {
        await page.selectOption("#gate", hold);
        assert(Number.isFinite(await net()));
        if (expectations)
          assert(Math.abs((await net()) - expectations[hold][key].margin_200000.mean) <= 0.500001);
        await width(320);
        await width(1320);
        assert(!/NaN|undefined|null/.test(await page.locator("main").innerText()));
      }
    }
    await shot("joint");
    await page.locator('[data-cross="release"]').first().click();
    assert.match(page.url(), /#handoffs\/release\/r/);
    await page.locator('[data-view="cost"]').click();
    await page.locator('[data-cost="threads"]').click();
    const prices = JSON.parse(readFileSync(resolve(__dirname, "../paper/triage-cost.json"), "utf8"));
    for (const [tag, values] of Object.entries(prices)) {
      const localized = ["shorter", "longer"].includes(tag);
      await page.selectOption("#issueLength", localized ? tag : "all");
      await page.selectOption("#issueRate", localized ? "reference" : tag);
      for (const [count, entry] of Object.entries(values.source.cost_saved)) {
        await page.locator("#issueN").fill(count);
        const text = (id) =>
          page
            .locator(id)
            .innerText()
            .then((x) => x.replaceAll(",", "").replaceAll("−", "-"));
        const pair = (await text("#issueBounds")).split(" to ").map(Number);
        assert(Math.abs(Number(await text("#issueNet")) - entry.mean) <= 0.500001);
        assert(Math.abs(pair[0] - entry.lower) <= 0.500001 && Math.abs(pair[1] - entry.upper) <= 0.500001);
      }
      await width(320);
      await width(1320);
    }
    await page.locator("#issueN").fill("8");
    await page.reload();
    assert.equal(await page.locator("#issueN").inputValue(), "8");
    assert.equal(await page.locator("#issueLength").inputValue(), "shorter");
    await page.selectOption("#issueLength", "all");
    const bars = await page
      .locator("#issueBalance .bars i")
      .evaluateAll((bars) => bars.map((b) => b.offsetWidth));
    assert(bars.length === 2 && bars.every((w) => w > 50) && bars[0] > bars[1]);
    await shot("cost-issue");
    if (await page.locator('[data-cost="review"]').count()){
      await page.locator('[data-cost="review"]').click();
      assert.equal(await page.locator("#reviewStart").inputValue(),"retire");
      assert.equal(await page.locator("#reviewChoice").inputValue(),"renew");
      const seePrice=async()=>{
        const a=await page.locator("#reviewQuote .amount").innerText();
        const b=await page.locator("#priceTable .active-route td").nth(3).innerText();
        assert.equal(a,b);
        assert(!/NaN|undefined|null|Infinity/.test(await page.locator("main").innerText()));
      };
      await seePrice();
      await shot("review-prices");
      await width(375);
      await shot("review-prices-small");
      await width(760);
      await width(1320);
      for(const [key,count] of [["capture",7],["leave",9],["retire",8]]){
        await page.selectOption("#reviewStart",key);
        const options=await page.locator("#reviewChoice option").evaluateAll(xs=>xs.map(x=>x.value));
        assert.equal(options.length,count);
        for(const policy of options){
          await page.selectOption("#reviewChoice",policy);
          await seePrice();
        }
      }
      await page.selectOption("#reviewChoice","standard");
      await page.selectOption("#reviewValue","200000");
      for(const charge of [0,1,5]){
        await page.selectOption("#reviewPenalty",String(charge));
        for(const q of [0,5,25,50,100]){
          await page.selectOption("#reviewExpiry",String(q));
          await seePrice();
        }
      }
      const seen=await page.locator("#reviewQuote .amount").innerText();
      await page.reload();
      assert.equal(await page.locator("#reviewQuote .amount").innerText(),seen);
      assert.equal(await page.locator("#reviewExpiry").inputValue(),"100");
      assert.equal(await page.locator("#reviewChoice").inputValue(),"standard");
    }
    await page.locator('[data-cost="reader"]').click();
    assert.equal(await page.locator("#prop").innerText(), "0%");
    assert(!/NaN|undefined|null/.test(await page.locator("main").innerText()));
    assert.deepEqual(errors, []);
    console.log("All comparisons, keyboard, mobile layout and offline controls passed");
  } finally {
    await browser.close();
  }
}
verify().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
