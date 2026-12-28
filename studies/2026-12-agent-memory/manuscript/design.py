"""Mechanism and methods in the main text, plus technical appendices."""

from .layout import MONO, TEAL, TW, L


def question(b):
    b.page("question", "02   /   Research question", "What does an extra record buy?")
    b.lead(
        "A coding agent starts a new session with a request, a checkout and search tools. What changes if a previous worker has also left a short, dated explanation beside the code?"
    )
    b.para(
        "We call that explanation a <i>handoff</i>. In m3m, a writer links it to one or more selections, such as the field names in an interface. A later read or search can trigger a hook that returns the explanation. The agent can also request it directly. An editor can correct it or retire it when the work changes."
    )
    b.head("Three ways a handoff could matter")
    for tag, title, copy in [
        (
            "01",
            "Discovery",
            "An ordinary search could recover the decision. The link could bring it into the session sooner, with fewer tools, or while the agent is searching for something else.",
        ),
        (
            "02",
            "Preservation",
            "An approval existed in a prior session. The current archive has lost it. A permitted summary could carry information that no amount of search in that archive can recover.",
        ),
        (
            "03",
            "Interference",
            "An earlier rule has changed. A plausible, nearby explanation might lead the agent to use an old value even when the current approval is available.",
        ),
    ]:
        y = b.y
        b.text(L + 1, y + 13, tag, MONO, 11, TEAL)
        b.para(f"<b>{title}.</b> {copy}", x=L + 30, w=TW - 30, gap=9)
    b.head("How to tell them apart")
    b.para(
        "We first supplied accurate, current records by construction. That isolates the opportunity even if ordinary agents almost never write. We next withheld updates, then gave earlier agents a chance to do the work themselves. A new agent got either the resulting store or the store that would have existed had the earlier session been skipped."
    )
    b.para(
        "We also followed public software projects across releases. Real issues supply ambiguity, intervening work and tests. Their history seldom lets us prove that a team had no other way to recover a rule. For that question we built matched histories in which we could vary exactly which evidence survived."
    )
    b.head("What the comparisons can establish")
    b.para(
        "Our unit is a later job. We compare the code from independent sessions on copies of that job. Giving one copy a record can change search, verification and the decision to seek help. Those changes are part of its total effect. Simply grouping workers by whether they opened the record would compare different kinds of behavior."
    )
    b.note(
        "The motivating hypothesis was that preservation would matter most where decisions otherwise disappear. Complete archives, superseded rules and automatically generated notes provide opportunities for the data to contradict a general benefit."
    )


def example(b):
    b.page("example", "03   /   Matched histories", "A December release at Granite")
    b.lead(
        "An integration engineer must export a shipping record for a customer. What should go on the wire for two cartons traveling by air? The Python interface supplies the field names and types. Only the customer can choose the codes."
    )
    b.para(
        "In one generated history, approvals sit under three names. The account registry connects Granite with its former desk, Limewood, and its service agreement, SA-20434. The release policy says the latest signed decision governs. A routine search for Granite returns a support ticket and the two current approvals in its own name."
    )
    b.grid(
        ["Rule", "Filed under", "July", "October", "In December"],
        [
            ["Weight unit", "Granite", "500 g, floor", "500 g, floor", "Search hit"],
            ["Insurance codes", "Granite", "U / S / P", "0 / 1 / 2", "Search hit"],
            ["Long parcel", "Limewood", "At least 160 cm", "At least 160 cm", "Find via desk"],
            ["Route codes", "Limewood", "SUR / AV / OCN", "D / X / F", "Find via desk"],
            ["Tracking label", "SA-20434", "LP-, six digits", "LP-, six digits", "Expired"],
            ["Units per carton", "SA-20434", "6", "12", "Expired"],
        ],
        [98, 81, 103, 103, 97],
        align="lllll",
        size=9.0,
        highlight=(1, 3, 5),
    )
    b.caption(
        "Example r032.",
        "The highlighted rules changed. Two cartons by air give 24 units and route X. July would have given 12 and AV. Tracking numbers have at least six digits. Both signed versions of the service agreement fields have dropped out of this archive.",
    )
    b.head("Change the evidence, keep the assignment")
    b.para(
        "In 128 histories all approvals survive. In 64 histories the agreement channel for the customer expires. We keep ordinary search and four background records in every copy. The comparison copy adds six summaries with the current rule, approval identifier, date and a reason to recheck. Each points to its own line in the field mapping."
    )
    b.para(
        "Half the histories also get a third copy that still carries the six July summaries. In every history one rule under each identity changes. This permits a direct test of maintaining an existing record and a separate check of whether that old record is actively harmful."
    )
    b.head("Where is the difficulty?")
    b.para(
        "The arithmetic is elementary. The challenge is to identify the governing decision among 31 accounts and roughly 1,950 dated records. We deliberately make the customer choices arbitrary so that a model cannot reliably infer them from common practice."
    )
    b.note(
        "Granite and its approvals are fictional. This design concentrates six specific dependencies into one short programming task. It gives memory unusually favorable conditions and supplies no estimate of how often they occur in production."
    )


def clients(b):
    b.page("clients", "Appendix   /   Implementation", "What the agents could actually do")
    b.lead(
        "We ran fresh native sessions through the signed-in clients. A Python driver created the workspaces, varied the evidence, recorded tool returns and graded the result. The clients controlled the interaction loop."
    )
    b.grid(
        ["Configuration", "Astra", "Opus"],
        [
            ["Client", "Codex exec, ephemeral", "Claude Code, restricted"],
            ["Model requested", "gpt-6-astra", "claude-opus-5-5"],
            ["Reasoning effort", "Medium", "Medium"],
            ["Typical file search", "Shell, rg, Git", "Grep, Glob, shell, Git"],
            ["Read and edit", "Shell and apply_patch", "Read, Edit, Write, Bash"],
            ["Memory", "m3m hooks and CLI", "m3m hooks and CLI"],
        ],
        [151, 164, 167],
        align="lll",
    )
    b.caption(
        "Controlled integration jobs.",
        "Both clients can inspect the repository, read the archive, call the real memory tool, edit Python and run public checks. Each comparison stays on a single client within a history. Any cross-client difference includes tool permissions, request framing and the model.",
    )
    b.head("What was held constant")
    b.para(
        "Every release session received the standard instruction to record a reason a future reader would miss, to read delivered records and to use explicit lookup when needed. We supplied the m3m skill and hooks from version 0.1.2. Only the later writer experiment varied responsibility for handoff. We disabled the clients' own persistent memory and used disposable local stores. The hosted m3m service was outside these comparisons."
    )
    b.para(
        "The agent could inspect Git history back to July. A local mirror of approvals and incident records entered the December commit. BM25 ranked the September to November records by account name, domain and the words approved and production. The three leading hits appeared in the initial request. The earlier archive remained on disk."
    )
    b.head("Where the public studies differ")
    b.para(
        "For native public repairs, Claude could use file tools and a limited set of read-only shell queries. We kept project execution out of the authenticated session. A separate restricted tester evaluated submitted changes. In the localized patch studies readers had only a fixed transcript and an edit grammar. They received evidence directly, without a tool loop."
    )
    b.note(
        "There was no model-visible countdown. We retained incomplete answers, provider limits, tool denials and parser failures as separate events. CPU and process limits protect the evaluation runner. Model token caps for the local patcher are reported separately."
    )


def statistics(b):
    b.page("inference", "Appendix   /   Analysis", "How much precision was planned?")
    b.lead(
        "For each job we took the fraction correct with the intervention and subtracted the fraction correct in its comparison copy. We then averaged those paired differences. A positive change favors the intervention named first."
    )
    b.para(
        "The schedule contains 12 blocks. Every block has one independent draw per client and domain. The eight domains concern parcels, catalogs, meters, workshops, payouts, venues, fleets and support. A reproducible shuffle sets the intervention order. Every third block loses the agreement channel. We balance the extra July condition across domains and clients."
    )
    b.grid(
        ["Paired comparison", "Jobs", "Level", "SD", "Target", "Power"],
        [
            ["All retained, current vs archive", 128, "98.33%", "30", "10", "91%"],
            ["Expired fields, current vs archive", 64, "98.33%", "45", "20", "86%"],
            ["Changed fields, current vs July", 96, "98.33%", "40", "15", "89%"],
            ["Inherit upstream work, each test", 64, "97.5%", "45", "20", "89%"],
            ["Earlier change, each patch test", 167, "97.5%", "35", "10", "92%"],
            ["Discussion, each triage test", 114, "97.5%", "35", "10", "78%"],
        ],
        [221, 45, 64, 42, 55, 55],
        size=9.15,
    )
    b.caption(
        "Design assumptions.",
        "SD and target are hypothetical standard deviations of paired differences and target effects in percentage points. Power uses a two-sided noncentral t approximation. The three main contrasts share 5% error probability. The separate two-comparison families each split 5%.",
    )
    b.head("Reading the intervals")
    b.para(
        "We use paired t intervals across jobs in a fixed mix. When all differences coincide, a bound on the probability of departing from that value replaces an interval of zero width. For <i>n</i> identical differences and error level <i>a</i>, we take the <i>n</i>th root of <i>a</i>/2 and subtract it from one. We allow that much probability to move to either extreme. This assumes independent repetition under the same distribution."
    )
    b.para(
        "Sensitivity checks use exact reallocation of the signs of nonzero differences, equal weighting of groups and deletion of each domain or repository. The sign check is exact under exchangeability within pairs. Binary outcomes give the exact paired discordance test. On public projects, shared code and historical dependencies can reduce effective sample size."
    )
    b.para(
        "We fixed ten percentage points as a practical scale for the full-archive question. Only an interval entirely inside that band rules out a larger effect at the stated confidence level. Exploratory breakdowns and supplementary checks use 95% intervals unless otherwise specified."
    )
    b.note(
        "The commitments are dated private Git records. They preceded their respective results. A separate sensitivity analysis addresses 16 named comparisons together. None of these projects is a random sample of software organizations."
    )
