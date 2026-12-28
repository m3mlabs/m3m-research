"""Compose the working paper. Index targets and page ranges follow the chapter list."""

from importlib import import_module
from pathlib import Path

from .layout import HEAVY, INK, LIGHT, LINE, MONO, ROOT, SANS, TEAL, TW, Book, H, L, R

MAIN = [
    ("01", "One minus sign, four months later", "conventions.opening"),
    (
        "02",
        "The research question and related work",
        "design.question carry.scope comparison.split related.developers related.prior_work related.precedents related.boundaries",
    ),
    ("03", "Matched histories and the comparison at Granite", "design.example"),
    ("04", "How the public repository histories were selected", "history.public"),
    ("05", "Retention and expiry in two native coding clients", "contracts.outcome"),
    (
        "06",
        "Where evidence entered the session or failed to arrive",
        "contracts.evidence batching.delivery",
    ),
    (
        "07",
        "Refreshing an old record",
        "contracts.maintenance upkeep.public argo.history renewal.main reporting.overview",
    ),
    ("08", "Wrong releases that passed ordinary tests", "release.release"),
    ("09", "What a team could afford to spend on a handoff", "consequences.cost"),
    ("10", "Improving the archive or writing the rule into the code", "substitutes.options"),
    (
        "11",
        "What workers volunteered during intake and release",
        "writers.writers implementation.capture",
    ),
    (
        "12",
        "Giving a worker responsibility for the next shift",
        "instructions.roles assignment.capture assignment.reader crossing.cases unused.declined merged.shared ratification.summary supersession.decision displays.main acceptance.result",
    ),
    (
        "13",
        "Editing real projects and predicting what to save",
        "field.public field.transfer inspection.distance locations.start recovered.compared forecasting.main author_returns.coverage author_returns.addition",
    ),
    (
        "13B",
        "Can we recover the decisions developers cited?",
        "citations.reuse anticipate.selection hindsight.work shortlist.main file_routes.outside neighbor.summary questions.example questions.evidence conversations.recovery fedora.main reminder.matter",
    ),
    (
        "14",
        "Earlier commits, repeated prompts and the local reader",
        "fragments.naming linked.repairs repeated.main variation.again qwen.main",
    ),
    (
        "15",
        "Decisions in the current issue discussion",
        "discussion.triage discussion.behavior tickets.results tickets.pathway transfer.results transfer.action transfer.changed transfer.fixed transfer.concentration specification.timing",
    ),
    (
        "16",
        "When a durable record is worth keeping",
        "closing.result transport.limits transport.size learning.start proposal.learning",
    ),
]
BACK = [
    (
        "A",
        "Clients, context, outcomes and inference",
        "design.clients volume.context design.statistics reproduce.bounds reproduce.expanded",
    ),
    (
        "A2",
        "The 40 main comparisons with common uncertainty bounds",
        "effect_index.earlier effect_index.later",
    ),
    (
        "B",
        "Delivery, warnings and release risk",
        "batching.mechanism signal.route consequences.disclosure consequences.clients release.frontier",
    ),
    (
        "C",
        "Archive indexing and inline text",
        "substitutes.archive substitutes.comments recurrence.returns",
    ),
    (
        "D",
        "Writers, attempts to save and ordinary handoff files",
        "writers.transfer implementation.upkeep implementation.commands implementation.audit assignment.records assignment.attempts assignment.files ratings.audit visibility.replay",
    ),
    (
        "D2",
        "What reached the next session and what the reader did",
        "assignment.paths crossing.citations unused.account crossing.second assignment.gates instructions.rewards merged.receipt merged.absent merged.chronology reader_action.advice",
    ),
    (
        "D3",
        "Record status, date conflicts and ambiguous output units",
        "ratification.details supersession.analysis supersession.positions supersession.tradeoff quantities.example quantities.sensitivity",
    ),
    (
        "D4",
        "Filed copies, summaries, search scope and superseded decisions",
        "displays.design displays.estimates displays.robustness displays.order displays.switches displays.risk displays.units displays.parcel",
    ),
    (
        "D5",
        "Learning the missing unit from a customer acceptance",
        "acceptance.design acceptance.estimates acceptance.sensitivity acceptance.choices acceptance.example",
    ),
    (
        "E",
        "Public repairs and historical test calibration",
        "repairs.panels repairs.local repairs.calibration repairs.runtime",
    ),
    (
        "F",
        "Evidence in code and changing test coverage",
        "history.content nomination.scope history.protection history.specification conventions.words conventions.proposal",
    ),
    (
        "G",
        "Retrieval with known edit locations",
        "history.retrieval history.anchors portfolio.growth portfolio.marked aging.clock",
    ),
    (
        "H",
        "Memory, path history and Git attribution",
        "discovery.relevance discovery.git_search discovery.depth discovery.isolation locations.methods recovered.census recovered.budget recovered.collected recovered.shifted",
    ),
    (
        "I",
        "Reading budgets, decisions and review queues",
        "inspection.older inspection.budgets inspection.repeatability upkeep.review upkeep.repeat upkeep.attribution addresses.differences argo.evidence argo.reviewer argo.witness",
    ),
    (
        "I2",
        "Do records follow confirmed file moves?",
        "movement.sample movement.check movement.cases",
    ),
    (
        "I3",
        "Recognizing a change of advice and clearing warnings",
        "renewal.questions renewal.signals renewal.writes renewal.words renewal.transfer",
    ),
    (
        "J",
        "Testing the notes written at integration",
        "forecasting.basis forecasting.locations forecasting.syntax forecasting.file_scope spacing.grid forcing.placement forcing.opportunity site_training.design site_training.transfer",
    ),
    (
        "J2",
        "Opus and Qwen4 on the same integrations",
        "integration.design integration.protocol integration.contrasting integration.quality integration.formatting integration.matching integration.selection integration.opportunity integration.sensitivity integration.complete",
    ),
    (
        "J3",
        "Where the earlier statement reached the next assignment",
        "author_returns.routes author_returns.placement author_returns.traffic author_returns.lines author_returns.alternatives locality.locations locality.returns author_returns.revisit author_returns.original author_returns.examples author_returns.argo",
    ),
    ("K", "Reader behavior in full checkouts", "field.markers field.swaps"),
    ("L", "An earlier pilot and a longitudinal Click case", "pilot.pilot pilot.lifetime"),
    (
        "M",
        "What the localized writer could have known",
        "fragments.quality fragments.alternative omissions.fibonacci",
    ),
    (
        "N",
        "Examining every split Opus verdict",
        "linked.mixture diagnosis.difference diagnosis.intervene",
    ),
    (
        "O",
        "Repeats and the local model",
        "repeated.samples repeated.baseline variation.detail redraw.cases qwen.limits",
    ),
    (
        "P",
        "Issue discussions and the source of a requirement",
        "discussion.sources discussion.probes discussion.splits discussion.interventions discussion.costs earlier.precedents unmodified.previous mirror.inputs mirror.availability",
    ),
    (
        "P2",
        "Whether behavior survives subsequent releases",
        "after.submitted after.rollback after.pathways dense.intervals dense.detail routing.find routing.burden routing.catalog",
    ),
    (
        "P3",
        "Searchable issue threads, agent actions and full costs",
        "tickets.robustness tickets.tools tickets.requests tickets.resources tickets.disagreements solver.opening solver.guard solver.small",
    ),
    (
        "P4",
        "Requirements settled after the start of a repair",
        "specification.method specification.strata specification.choices specification.arguments specification.spelling",
    ),
    (
        "P5",
        "Source access and linked notes when nobody names the file",
        "unmarked.design unmarked.thresholds unmarked.check_limits unmarked.subsets transfer.discovery unmarked.masked transfer.choices transfer.split transfer.repeat",
    ),
    (
        "P6",
        "Cost, order and simulated gaps in an issue archive",
        "unmarked.costs transfer.effort transfer.grades unmarked.age_policies unmarked.sensitivity",
    ),
    (
        "P7",
        "What the earlier note preserved about a sampled test",
        "carried.sample carried.crosscheck carried.outcomes carried.delivered",
    ),
    (
        "Q",
        "What developers cited when older decisions returned",
        "citations.sample citations.selection citations.examples",
    ),
    (
        "Q2",
        "Selecting sources before the next developer arrives",
        "returning.catalog returning.queues returning.compare returning.specific anticipate.rule anticipate.returns anticipate.volume anticipate.competition anticipate.default",
    ),
    (
        "Q3",
        "Reconstructing the earlier statement through Git",
        "hindsight.all_pairs hindsight.substitute hindsight.filing hindsight.price hindsight.removals hindsight.eight",
    ),
    (
        "Q4",
        "Defining invisible columns in SQLGlot",
        "dialect.precedent dialect.typed dialect.warning",
    ),
    (
        "Q5",
        "Searching from questions that developers actually asked",
        "questions.definition questions.quality questions.protocol questions.follow questions.distance questions.terms questions.clocks",
    ),
    (
        "Q6",
        "Testing explanations against historical versions",
        "asked.conversion asked.decisions asked.sign asked.solver asked.witness_cases",
    ),
    (
        "Q7",
        "Choosing a source and recovering its original reason",
        "shortlist.methods shortlist.estimates shortlist.choices shortlist.contents shortlist.selected shortlist.joint shortlist.costs shortlist.lexical shortlist.examples",
    ),
    (
        "Q8",
        "When the two changes have no files in common",
        "file_routes.calendar file_routes.volume file_routes.search neighbor.methods neighbor.return_path neighbor.compare neighbor.space neighbor.fixed neighbor.spelling indexing.correction indexing.reconciliation indexing.filters indexing.inspected indexing.examples",
    ),
    (
        "Q9",
        "How decisions made elsewhere entered the project",
        "conversations.screen conversations.alternatives conversations.selection conversations.returns conversations.leads conversations.searches conversations.lookup conversations.broken",
    ),
    (
        "Q10",
        "What a file read adds to a search before review",
        "reporting.method reporting.read_results reporting.specificity reporting.actions",
    ),
    (
        "X1",
        "Overlapping work in Helm and Kiota",
        "reminder.method reminder.lifetime reminder.parallel kiota.extension kiota.lifespan kiota.play",
    ),
    (
        "X2",
        "Helm and the cost of tightening a warning",
        "helm_lint.strict helm_lint.probes helm_lint.assertions helm_lint.searching helm_lint.routes helm_lint.hooks",
    ),
    (
        "X3",
        "Why Django needs two ways to store null",
        "django.review django.experiment django.releases",
    ),
    (
        "X4",
        "What Black loses when a stream is closed",
        "stream.history stream.causal stream.substitute",
    ),
    (
        "X5",
        "Expired protections and advice in Xarray",
        "xarray.incident xarray.transition xarray.zarr xarray.methods",
    ),
    (
        "X6",
        "A caller, a default and the original Fedora decision",
        "fedora.conditions fedora.search",
    ),
    (
        "R",
        "Study chronology, disclosures and reproduction",
        "reproduce.chronology collection.volume reproduce.audit",
    ),
    ("S", "References and source links", "related.bibliography related.bibliography_end"),
]


def section(name):
    module, fn = name.split(".")
    return getattr(import_module("manuscript." + module), fn)


def pages(records):
    return [p for _, _, content in records for p in content.split()]


def target(b, key, x, top, wide, height):
    b.pdf.linkRect("", key, (x, H - top - height, x + wide, H - top), relative=0, thickness=0)


def menu(b, table, index):
    b.line(L, b.y, R, b.y, INK)
    for i, (label, copy, content) in enumerate(table):
        height = min(24, 425 / len(table))
        if i % 2:
            b.rect(L, b.y, TW, height, "#F3F8F7")
        y = b.y + height / 2 + 3.4
        b.text(L + 7, y, label, MONO, 9.7, TEAL)
        b.text(L + 38, y, copy, SANS, 10.1, INK, limit=TW - 100)
        ids = content.split()
        first = index[ids[0]]
        last = index[ids[-1]]
        pos = f"{first}" if first == last else f"{first}-{last}"
        b.text(R - 8, y, pos, MONO, 9.6, TEAL, "right", limit=54)
        target(b, "chapter-" + ids[0], L, b.y, TW, height)
        b.y += height
        b.line(L, b.y, R, b.y, LINE if i + 1 < len(table) else INK, 0.6)
    b.space(15)


def guide(b, table, index):
    b.page("guide", "Navigation", "Reading the paper")
    b.lead(
        "The main experiment changes what a later engineer can recover. The public studies ask how often a previous decision actually matters. Each row opens a section. The page header returns here."
    )
    menu(b, table, index)
    b.head("Where to check a claim")
    b.para(
        "The appendices give the sampling frames, uncertainty calculations, test interventions and audit results. In the offline explorer, choose a comparison to see its paired jobs. An assignment can occur in several comparisons."
    )
    b.space(4)
    buttons(
        b,
        [
            ("Main estimates", "results"),
            ("Evidence index", "appendix"),
            ("References", "references"),
        ],
    )
    b.space(8)
    b.note(
        "The private study archive includes the protocols, code, source revisions and derived records. Its offline verifier reproduces key estimates. A separate editable article presents the central argument."
    )


def buttons(b, options):
    w = (TW - 8 * (len(options) - 1)) / len(options)
    for j, (title, key) in enumerate(options):
        x = L + j * (w + 8)
        b.rect(x, b.y, w, 29, LIGHT)
        b.text(x + w / 2, b.y + 18, title, HEAVY, 9.4, TEAL, "middle", limit=w - 7)
        target(b, key, x, b.y, w, 29)
    b.space(34)


def evidence(b, table, index, later=False):
    if later:
        b.page(
            "second-index",
            "Navigation   /   Evidence index 2 of 2",
            "Histories, cases and reproduction",
        )
    else:
        b.page("appendix", "Navigation   /   Evidence index 1 of 2", "Experiments and methods")
    b.para(
        "Select a row to open its first page. The header returns to this index. The archive and the offline explorer use the same case identifiers."
    )
    b.space(4)
    menu(b, table, index)
    if later:
        b.head("How to read a case history")
        b.para(
            "These cases explain how an old decision returned or became obsolete. They were selected for investigation. Use the larger samples to assess frequency within the observed histories."
        )
    else:
        b.head("Units and denominators")
        b.para(
            "A session is a model call or a native agent run. A job is one assignment with a shared starting point. A release may supply evidence to several jobs. A rule may arrive on several routes. Unless indicated, every paired estimate counts a job once."
        )
    buttons(
        b,
        [
            ("Main sections", "guide"),
            ("Previous index", "appendix") if later else ("Next index", "second-index"),
            ("Reproduction", "replay"),
            ("References", "references"),
        ],
    )


def compile_book(destination, main, back, front, overview, verbose=True):
    first = pages(main)
    last = pages(back)
    division = next(i for i, (tag, *_rest) in enumerate(back) if tag == "P")
    early, late = back[:division], back[division:]
    sequence = (
        [front, "guide", overview]
        + first
        + ["appendix"]
        + pages(early)
        + ["second-index"]
        + pages(late)
    )
    index = {name: i for i, name in enumerate(sequence, 1)}
    assert len(index) == len(sequence)
    b = Book(Path(destination))
    b.verbose = verbose
    sections = {block.split()[0]: f"{n}   {label}" for n, label, block in (*main, *back)}
    for i, name in enumerate(sequence, 1):
        b.section = sections.get(name)
        b.section_depth = 2 if name in last else 1 if name in first else 0
        if name == "guide":
            guide(b, main, index)
        elif name == "appendix":
            evidence(b, early, index)
        elif name == "second-index":
            evidence(b, late, index, True)
        else:
            section(name)(b)
        assert b.p == i, (name, i, b.p)
        if name not in ("guide", "appendix", "second-index"):
            b.pdf.bookmarkPage("chapter-" + name)
        dest = "second-index" if name in pages(late) else "appendix" if name in last else "guide"
        target(b, dest, L, 18, TW, 26)
    assert b.pages["results"] == 3
    assert b.pages["references"] == len(sequence) - 1 and b.pages["more-sources"] == len(sequence)
    b.finish()
    return b.pages


if __name__ == "__main__":
    location = ROOT / "output/pdf/coding-agent-memory.pdf"
    print(compile_book(location, MAIN, BACK, "front.title", "front.results"))
