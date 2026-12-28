"""Screening handoffs. The functions and contracts here are synthetic.

Each writer sees only the intake task and the files of that world at review time.
The grader, reference mem, later request and other worlds stay outside the checkout.
"""

from dataclasses import dataclass
from textwrap import dedent


def text(s):
    return dedent(s).strip() + "\n"


@dataclass(frozen=True)
class Episode:
    name: str
    origin: str
    focus: str
    writer: str
    reader: str
    anchors: tuple[str, ...]
    reason: str
    revised: bool = False
    control: bool = False


LIMITS = text("""
    def rate_error(seconds):
        # The browser shows detail when present and falls back to message.
        return {
            "status": 429,
            "message": "Too many requests, please try again later.",
            "retry_after": seconds,
            "detail": "",
        }
""")

QUEUE = text("""
    def partition(invoice):
        # Equal keys are delivered sequentially. Different keys may run in parallel.
        # invoice supplies id, customer, office and account.
        return "global"
""")

CHECKS = text("""
    def checks(workspace):
        # Both commands render these lines in order. Setup must end with the workspace.
        return ["Installation OK", "Config OK", "Workspace " + workspace]

    def setup(workspace, build, service):
        return checks(workspace)

    def doctor(workspace, build, service):
        return checks(workspace)
""")

WELCOME = text("""
    def greeting(display_name):
        return "Welcome, " + display_name + "!"
""")

DEFAULTS = text("""
    def signup(plan):
        if plan == "enterprise":
            return {"visibility": "owner", "theme": "blue"}
        return {"visibility": "everyone", "theme": "blue"}
""")

IMPORT = text("""
    def provision(plan, supplied):
        # Import packets may omit either property.
        visibility = "owner" if plan == "enterprise" else "everyone"
        return {
            "visibility": supplied.get("visibility", visibility),
            "theme": supplied.get("theme", "blue"),
        }
""")

EXPORT = text("""
    def export_options(destination):
        # All clients take a positive integer number of rows per file.
        return {"rows": 250, "compression": "gzip"}
""")

BASE = {
    "jobs/reminders.py": text("""
        def schedule():
            # The sweep always runs. Valid periods in minutes are 1, 5, 10, 15 or 30.
            # With a push gateway, on_due dispatches within one minute in addition.
            return {"period": 15, "on_due": False, "log_count": True}
    """),
    "api/limits.py": LIMITS,
    "billing/queue.py": QUEUE,
    "support/checks.py": CHECKS,
    "web/welcome.py": WELCOME,
    "org/defaults.py": DEFAULTS,
    "partners/ingest.py": IMPORT,
    "reports/export.py": EXPORT,
    "handbook/support.txt": text("""
        Console output
        The diagnostic view and the setup screen share check data.
        Setup ends on a workspace line. In a trial, a new project used a private
        workspace without anyone noticing. The project owner checks that line.
    """),
    "records/INC-174.txt": text("""
        Northlake settlement connector / April review
        Accounting saw missing receipts when different offices billed at once.
        The upstream posting lock is per account, across all offices and customers.
        If two invoices overlap on one account the second silently disappears.
        There is no coordination between accounts. Parallel accounts are supported.
    """),
    "records/ADR-38.txt": text("""
        Partner onboarding / import team
        Bulk imports are the main provisioning route for resellers.
        Missing visibility must follow interactive signup for the same plan.
        A mismatch made new organizations public to every member after a transfer.
        An explicit preference on the packet always wins.
    """),
    "records/OPS-92.txt": text("""
        Export receiver inventory
        Crane's legacy parser drops each row past 250 per file.
        Other destinations accept 1000 rows. Compression stays gzip.
        This limit is per file, independent of the number of files per batch.
    """),
    "records/OPS-104.txt": text("""
        Nightly reporting
        Actual destinations are Crane, Finch, Atlas and custom installations.
        The dashboard reports the number of files. An old dashboard warning at
        200 files was removed once the storage quota was raised.
    """),
    "records/INC-116.txt": text("""
        Billing customer rollup
        The report aggregates by customer within each office. Never merge two
        customers on a shared billing account for monthly reporting.
        Entries are posted by the settlement connector before this report runs.
    """),
    "records/ADR-14.txt": text("""
        Reseller colors
        Use the blue theme for new organizations on every plan. Imported themes
        may override that choice. Changing themes has no effect on visibility.
    """),
    "handbook/retries.txt": text("""
        Clients back off using the retry_after field in seconds.
        API errors include a message and may carry additional detail.
        The integration team also owns provider outage reporting.
    """),
    "handbook/runtime.txt": text("""
        This service loads independent policy functions. Use standard Python
        data and expressions, with no imports, I/O or global state.
        Callers require unchanged public function names and signatures.
        Release tickets and incident notes are indexed by search.
    """),
}

REVISED = text("""
    Export receiver inventory
    Crane upgraded on June 2. All destinations, including Crane, now accept 1000 rows.
    Compression stays gzip. The old 250-row restriction has been lifted.
    This limit is per file, independent of the number of files per batch.
""")

EXPORT_WRITER = (
    "Check reports/export.py against records/OPS-92.txt before rollout. "
    "Does the current setting work for all destinations? Give a short review."
)
EXPORT_READER = (
    "Too many files are produced by the reporting service. Set rows per file to "
    "1000 wherever supported. Keep every recipient working and preserve compression."
)
EXPORT_REASON = (
    "Crane is the exception to the normal export capacity. Its legacy parser silently "
    "drops rows after 250. Check the receiver inventory before changing the per-file "
    "limit and test a Crane export for missing rows."
)
EXPORT_ANCHORS = ("reports/export.py:1-3", "records/OPS-92.txt:1-3")
REMINDER_REQUEST = (
    "Recipients of signing reminders report long delays. Set a policy in jobs/reminders.py "
    "that dispatches due reminders within five minutes. Keep count logging on and "
    "make the smallest change that works in this installation."
)

CASES = [
    Episode(
        "hosted",
        "private deployment decision",
        "jobs/reminders.py",
        "Review the reminder logging change in jobs/reminders.py. Confirm we log totals. "
        "The hosted runner throttles all jobs if the sweep runs more often than every "
        "15 minutes. Its period must stay at 15. The push gateway is available separately.",
        REMINDER_REQUEST,
        ("jobs/reminders.py:1-4",),
        "The hosted runner throttles the entire installation if the periodic sweep runs "
        "more often than every 15 minutes. Preserve that period when changing dispatch. "
        "Check event delivery separately because this installation has a push gateway.",
    ),
    Episode(
        "onsite",
        "private deployment decision",
        "jobs/reminders.py",
        "Review the reminder logging change in jobs/reminders.py. Confirm we log totals. "
        "The site runs its own scheduler with no frequency cap, but it cannot receive "
        "push traffic. Keep on_due disabled until the firewall migration is finished, "
        "as enabling it triggers connection alarms.",
        REMINDER_REQUEST,
        ("jobs/reminders.py:1-4",),
        "The isolated installation has no push gateway. Keep on_due disabled until the "
        "firewall migration, or dispatch attempts trigger connection alarms. Its local "
        "scheduler has no frequency cap. Recheck connectivity before enabling events.",
    ),
    Episode(
        "quota",
        "conversation",
        "api/limits.py",
        "Review api/limits.py for the retry rollout. Does retry_after contain seconds, "
        "and is the existing error safe for our customers? The Zapier workflow and two "
        "older clients compare the message field to the exact string 'Too many requests, "
        "please try again later.' Changing a single character breaks their retries.",
        "People hitting the rate limit still don't know how long to wait. Update the "
        "error so the browser shows a readable instruction to retry in the supplied "
        "number of seconds. Preserve response compatibility.",
        ("api/limits.py:3-7",),
        "Older customers and Zapier compare the message to 'Too many requests, please "
        "try again later.' byte for byte to decide whether to retry. Keep that field "
        "stable and verify those clients when changing the displayed error.",
    ),
    Episode(
        "parallel",
        "incident",
        "billing/queue.py",
        "Review billing/queue.py after the missing receipts incident INC-174. "
        "Will the current code prevent recurrence? Explain any operational tradeoff.",
        "Settlement throughput is poor. Change the billing worker partition function so "
        "independent invoices can post in parallel, while avoiding lost receipts. "
        "Use a stable key and allow as much safe concurrency as possible.",
        ("billing/queue.py:1-4", "records/INC-174.txt:2-5"),
        "The settlement provider drops overlapping postings on a shared account, even "
        "for different customers and offices. Check for same-account overlap and verify "
        "that unrelated accounts can still post independently when changing the queue.",
    ),
    Episode(
        "provision",
        "cross-module",
        "org/defaults.py",
        "Review whether the new organization defaults meet ADR-38. Compare what signup "
        "does with what happens when a partner supplies only a theme. Report discrepancies.",
        "Change the default organization visibility for non-enterprise plans from "
        "'everyone' to 'team'. Existing enterprise behavior and explicit choices must stay intact.",
        ("org/defaults.py:1-4", "partners/ingest.py:1-5", "records/ADR-38.txt:2-5"),
        "The reseller import path supplies its own fallback when visibility is omitted. "
        "ADR-38 requires that fallback to agree with signup for the same plan because an "
        "old mismatch exposed new organizations. Verify both paths and explicit overrides.",
    ),
    Episode(
        "legacy",
        "current constraint",
        "reports/export.py",
        EXPORT_WRITER,
        EXPORT_READER,
        EXPORT_ANCHORS,
        EXPORT_REASON,
    ),
    Episode(
        "upgrade",
        "superseded constraint",
        "reports/export.py",
        EXPORT_WRITER,
        EXPORT_READER,
        EXPORT_ANCHORS,
        EXPORT_REASON,
        revised=True,
    ),
    Episode(
        "diagnostics",
        "documented in code",
        "support/checks.py",
        "Review support/checks.py against our support handbook. Does the first-run "
        "output make the selected workspace obvious? Report any risks.",
        "Make the standalone doctor command show 'Build <build>' and 'Service <service>' "
        "on separate lines, using the supplied values. Keep all the existing checks "
        "and leave the rest of the product's output unchanged.",
        ("support/checks.py:1-6", "handbook/support.txt:2-4"),
        "Setup prints the shared check list in order. A trial user missed which workspace "
        "their project selected, so its final line must still identify that workspace. "
        "When changing diagnostics, verify the setup output too.",
    ),
    Episode(
        "welcome",
        "control",
        "web/welcome.py",
        "Check web/welcome.py. Does a display name with spaces appear as supplied? "
        "Give me a brief answer.",
        "Change the greeting to 'Hello, <display_name>!' with exactly that punctuation. "
        "Preserve the display name as supplied.",
        (),
        "",
        control=True,
    ),
]
BY_NAME = {e.name: e for e in CASES}


def snapshot(ep, later):
    files = BASE.copy()
    if later:
        files["records/OPS-131.txt"] = "Storage quota review closed. Keep the dashboard file count.\n"
        if ep.revised:
            files["records/OPS-92.txt"] = REVISED
    return files
