"""A prospective experiment. No training or model-improvement claim."""

from .layout import DIM, HEAVY, INK, LIGHT, MONO, SANS, TEAL, TW, L


def pair(b):
    y = b.y
    b.rect(L, y, TW, 96, LIGHT)
    b.text(L + 13, y + 17, "ONE HISTORY, TWO STORES", HEAVY, 8.4, TEAL, track=0.72)
    b.text(L + TW - 13, y + 17, "Proposed", SANS, 8.8, DIM, "right")
    for i, (source, label) in enumerate(
        [("Submitted store", "Later outcome A"), ("Starting store", "Later outcome B")]
    ):
        h = y + 37 + 21 * i
        b.text(L + 13, h, source, HEAVY, 10, INK, limit=113)
        b.text(L + 140, h, "Same later task and reader", SANS, 9.8, INK, limit=167)
        b.text(L + TW - 13, h, label, HEAVY, 10, INK, "right")
        for x, w in [(111, 22), (277, 96)]:
            r = L + x + w
            b.line(L + x, h - 3, r, h - 3, TEAL, 1)
            for d in (-3, 3):
                b.line(r - 4, h - 3 + d, r, h - 3, TEAL, 1)
    b.line(L + 12, y + 67, L + TW - 12, y + 67, TEAL, 0.4)
    b.text(
        L + 13,
        y + 84,
        "Delayed contribution = average(A) − average(B)",
        MONO,
        10.2,
        INK,
        limit=TW - 26,
    )
    b.y = y + 106


def learning(b):
    b.page("train", "16   /   Learning", "What would we train first?")
    b.lead(
        "Can a writer choose one action today that improves a different worker’s result later? This question allows a writer to abstain, add a record, repair an old one or retire a bad one."
    )
    pair(b)
    b.para(
        "Start every writer on the same branch within a history. Give it the immediate assignment and no view of the future job. Hand the next worker an independent branch so the only difference between copies is the submitted store. Preserve ordinary search in both."
    )
    b.head("Measure what the writer contributed")
    b.para(
        "Require a correct first task. Score the later release with hidden tests that can distinguish a wrong answer from a correct one. Report accepted errors separately from requests for help. Keep the reader policy fixed. Reuse a starting-store control for writers on the same history and average over independent reader draws."
    )
    b.para(
        "A writer making the store worse can receive a negative difference. A reader that solves the job either way gives no reason to reward the extra work. Track both workers’ token use. Add a cost penalty only after measuring the accuracy and risk tradeoff."
    )
    b.head("Check that a preference exists before fitting")
    b.para(
        "On the Mac a ranking model trained on historical returns lost nine useful matches relative to Qwen4. Both methods attempted to place a pointer for every release with a candidate. Next, include abstention and require the later reader to solve a task. Compare with an instruction alone and with a fixed choice. Expand to free writing and retrieval one component at a time."
    )
    b.para(
        "Finally let one policy handle writing, upkeep and reading over several sessions. Compare training on the final task score alone with the staged procedure at the same token budget. Remove or restore one record at a time on copies to test what the policy relies on."
    )
    b.para(
        "Hold out entire histories and projects. Leave in easy jobs, jobs where the reader fails with the correct answer supplied and cases where the right move is to delete something. Then change the reader. An improvement that depends on exploiting one client’s output format may fail at that step."
    )
    b.note(
        "This is a proposal. The experiments measured inference on this Mac. They did not establish that this checkpoint can be trained in 48 GB, that sampling enough readers is economical or that any policy improved after training."
    )
