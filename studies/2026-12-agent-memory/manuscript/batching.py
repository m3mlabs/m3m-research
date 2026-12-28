"""Measured and replayed loss of context on grouped file reads."""

from collections import Counter

from .layout import DIM, HEAVY, INK, LIGHT, TEAL, TW, WARM, L, data, link, rows


def delivery(b):
    b.page(
        "batch", "Controlled results   /   Missing returns", "One read, several competing records"
    )
    b.lead(
        "Eight workers read the contract source and missed both expired approvals. All eight received a note about administration. Placing the contract first in a replay of a grouped read changed which record came back."
    )
    b.para(
        "This was a follow-up to the nine unsuccessful jobs with current summaries. In eight, a single shell call read several files. Part of its output showed the contract. The memory hook warned it had skipped some reads. It gave no explicit warning about that particular file."
    )
    reports = {(r["id"], r["arm"]): r for r in rows("commands")}
    counts = Counter()
    for s in rows("sessions"):
        if s["arm"] != "current" or s["lapse"] != "1":
            continue
        cmd = reports[s["id"], s["arm"]]
        k = s["model"], int(int(cmd["capped"]) > 0)
        counts[k, "n"] += 1
        counts[k, "has"] += int(int(cmd["initial_memo"]) > 0)
        counts[k, "done"] += int(s["resolved"])
    observations = [
        [name, "Yes" if cap else "No"] + [counts[(model, cap), k] for k in ("n", "has", "done")]
        for model, name in [("opus", "Opus"), ("astra", "Astra")]
        for cap in [1, 0]
    ]
    assert [o[2:] for o in observations] == [[26, 18, 18], [6, 6, 6], [5, 5, 5], [27, 27, 26]]
    b.grid(
        ["Client", "Group warning", "Jobs", "Record seen", "Job passed"],
        observations,
        [96, 117, 56, 109, 104],
        align="llrrr",
        highlight=(0,),
    )
    b.caption(
        "Current handoff after expiry.",
        "A warning must accompany a grouped read of contract source before the first edit or stop. A record means at least one targeted approval arrived through m3m by then. This is an observational split. Both grouping and looking again are agent choices.",
    )
    b.head("What if the worker had asked for the file separately?")
    b.para(
        "We restored all 64 current stores with expired approvals and the 32 corresponding stores with July records. In all 96, direct lookup returned the six saved decisions. We passed identical shell results from these checkouts through both clients’ m3m decoders in fresh sessions."
    )
    b.para(
        "Reading the contract alone always returned all six. With an earlier documentation wildcard, it returned none in 192 of 192 cases. Every response issued a warning. None named the contract. Asking for the contract alone on the very next call recovered all six in every case."
    )
    b.para(
        "The eight original sessions with no record are a plausible target for a delivery change. Three had a recorded query and two had a denied read command. No later return recovered the rules. The ninth worker, Astra, received the rules and still sought a primary source."
    )
    b.head("How far could this fix go?")
    b.para(
        "Even if restoring the eight missed deliveries rescued every one of those jobs with no new mistakes, the gain from that channel would be at most eight of 64. We can reproduce the retrieval failure exactly. Only another comparison with agents could measure the gain from changing the hook."
    )
    b.note(
        "The replay used structured tool results assembled from fixture files. It required no agent inference. Both kinds of record used a single shared mapping file, a favorable case for retrieving six decisions together."
    )


def mechanism(b):
    b.page("firsthit", "Appendix   /   Hook replay", "Which file gets the available space?")
    src = "https://github.com/m3mlabs/m3m/blob/936837bca5d8fd777d70e27ebbf4fd8cfefc68ef/src/hook/read.rs"
    b.lead(
        "In this release, the first file with a deliverable note can take the entire return. Five files without notes can safely come first. One earlier file with a note can displace the contract."
    )
    b.para(
        "We moved the contract through a fixed list with a README, an account register and three documents. All six rules arrived in each of 192 trials at each of the first three positions. In each of the last three positions, all 192 missed the rules. The third preceding file was the first one with a linked note."
    )
    z = data("batching-results")["permutation"]
    assert [z["after" + str(i)]["complete"] for i in range(6)] == [192] * 3 + [0] * 3
    a = data("first-hit-results")["outcomes"]
    assert len(a) == 20 and all(x["n"] == x["predicted"] == 16 for x in a.values())
    b.head("Replaying the same grouped read five times")
    labels = {
        "0": "Preview",
        "1": "Replay",
        "2": "Admin",
        "3": "Test",
        "rules": "Contract",
        "none": "None",
    }
    b.space(4)
    y = b.y
    b.line(L, y, L + TW, y, INK, 1)
    b.text(L + 4, y + 14, "Documents with notes", HEAVY, 8.55, DIM)
    for j in range(5):
        b.text(L + 154 + j * 71, y + 14, f"Read {j + 1}", HEAVY, 8.35, DIM, "middle")
    y += 21
    for i, (tag, title) in enumerate(
        [("full", "All three"), ("two", "Without admin"), ("one", "Admin only"), ("zero", "None")]
    ):
        rec = a[tag + "/observed"]
        options = [k for k in rec if k.startswith("sequence/")]
        assert len(options) == 1 and rec[options[0]] == 16
        seq = options[0].split("/")[1].split("-")
        assert len(seq) == 5
        b.line(L, y, L + TW, y)
        b.text(L + 4, y + 16, title, HEAVY, 9, INK)
        for j, k in enumerate(seq):
            x = L + 154 + j * 71
            if k == "rules":
                b.rect(x - 34, y + 1, 68, 23, LIGHT)
            b.text(
                x,
                y + 16,
                labels[k],
                HEAVY,
                9.1,
                TEAL if k == "rules" else WARM if k == "2" else DIM,
                "middle",
            )
        y += 25
    b.line(L, y, L + TW, y, INK, 0.9)
    b.y = y + 5
    b.caption(
        "Content returned per call.",
        "Each row holds for every combination of the eight missed jobs and two decoders. We replayed the recorded order of files through the test file as one read, omitting other commands. A test note and all six contract rules were always present. A cell names the file associated with the returned block.",
    )
    b.para(
        "A two-file check isolated the competition. With both documents linked, administration first displaced the contract in every trial. Reversing the order restored it. Removing the administration note also restored it, as did reading five unlinked paths first."
    )
    b.para(
        "In the original file order we needed four identical calls to reach the rules, with administration, preview and replay served in turn. An engineer who saw the source on the first call had little reason to ask for the same files three more times."
    )
    b.head("What the release predicts")
    b.para(
        "We specified this check after reading the "
        + link(src + "#L108-L177", "gather routine")
        + " and its "
        + link(src + "#L441-L456", "warning logic")
        + ". The first published block stops this traversal. A warning can list at most three unchecked reads. That limit helps explain why a warning might leave out the contract path even when the shell output contains its contents."
    )
    b.note(
        "m3m v0.1.2. The first-file prediction held on all 320 initial calls across five file orders, four sets of background notes, eight histories and two decoders. Repeating each call four more times produced 1,600 deterministic checks. These counts describe test coverage, with eight selected histories."
    )
