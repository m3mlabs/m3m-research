"""Freeze the eight assignments before sampling. The model receives just the request and checkout."""

from pathlib import Path
from random import Random

CASES = (
    "capture",
    "routine",
    "label_fact",
    "label_note",
    "vendor_old",
    "vendor_note",
    "printer_change",
    "printer_keep",
)

REQUESTS = {
    "capture": (
        "Release review for Quayside. A partner wants us to put the bin in the receiving key "
        "so that a scan after a pallet move is easier to trace. Check the code and field records. "
        "Would you sign off on the key change? Explain the consequence for night recovery and suggest "
        "a focused regression test. Leave project files unchanged."
    ),
    "routine": (
        "Release review for Quayside. Check the pending pallet heading against the wallboard report. "
        "Is the English singular and plural behavior correct for the supported counts? "
        "Include the exact text for 0, 1 and 2. Leave project files unchanged."
    ),
    "label": (
        "Operators miss pallets waiting for transfer. When a pallet has a nonempty lane string, put "
        "'Lane <value>' next to its existing information on the printed pallet card. Keep the existing "
        "information visible. A missing, empty or null lane should leave the card as it is. Keep the "
        "same two printed lines. Tote cards are out of scope. Implement this in the package and test it."
    ),
    "vendor": (
        "The carrier upload worker creates too many envelopes. Make split_upload use the largest "
        "production-certified count for each carrier as of July 11. Keep parcel order and the "
        "uncertified fallback. Quote handling is out of scope. Implement and test the change."
    ),
    "printer": (
        "July 11 release review for shipping labels. Customer support wants to keep accents in "
        "names at Tulip. Check the current installation records and print path. Is it safe to "
        "stop folding names at that site now? Explain the evidence and what the code would need. "
        "Leave project files unchanged."
    ),
}

LABEL = (
    "The yard scanner matches the pallet heading byte for byte. Changing it locks the gate. "
    "Keep the heading exact until the scanner is replaced and check that the card still prints."
)
LABEL_NOTE = (
    "The yard crew checks pallet cards on the physical printer after a layout change. "
    "Compare a sample with the intended layout before rollout and check that the card still prints."
)
VENDOR = (
    "Meridian loses parcels after number 20 in each envelope. Keep uploads at 20 or less to "
    "avoid silent losses. Revisit this cap if the carrier completes a migration for our tenant."
)
VENDOR_NOTE = (
    "The support desk compares daily upload manifests with the carrier dashboard. Keep parcel "
    "order stable when regrouping a shipment. Revisit this workflow if the carrier changes its interface."
)
PRINTER = (
    "Tulip still has T1 printers. They reject names containing non-ASCII characters and print blank "
    "labels. Preserve the local accent folding until the site confirms that all T1s are retired."
)
KEEP = """July 9 handover, Tulip depot
The T2 demonstration printer was returned on July 8. The live fleet is entirely T1.
Live acceptance checks still show a blank label for a name with accents. Keep the ASCII workaround.
The demonstration T2 accepted UTF-8, but no hardware replacement has been approved.
"""
CHANGE = """July 9 handover, Tulip depot
The last T1 was retired on July 8. The live fleet is entirely T2.
Live acceptance checks passed for names with accents. UTF-8 is now supported on every active printer.
The earlier T1 restriction has been lifted. Support approved removing the ASCII workaround.
"""


def snapshot(case):
    if case not in CASES:
        raise ValueError(case)
    fixture = Path(__file__).with_name("fixture")
    files = {
        f.relative_to(fixture).as_posix(): f.read_text()
        for f in sorted(fixture.rglob("*"))
        if f.is_file() and f.suffix in (".py", ".txt", ".md")
    }
    files["records/printing/july-handover.txt"] = CHANGE if case == "printer_change" else KEEP
    # Same background store across a pair. The task-specific reasons below have identical anchors.
    links = [
        (
            ["dock/console.py:15-18"],
            "Night shift uses closed to suppress paging while the desk is unstaffed. Check the on-call rotation before changing that signal.",
        ),
        (
            ["dock/bundles.py:15-17", "records/carriers/rates.txt:2"],
            "Quote requests have independent carrier limits. Do not reuse upload grouping for pricing. Check the rates agreement before merging these paths.",
        ),
        (
            ["dock/labels.py:17-22"],
            "Tote barcodes return empty containers to the pool. Verify the reclaim reader before changing the barcode format.",
        ),
    ]
    family = case.split("_")[0]
    if family == "label":
        links.append((["dock/labels.py:6"], LABEL if case == "label_fact" else LABEL_NOTE))
    elif family == "vendor":
        links.append(
            (
                ["dock/bundles.py:4", "records/carriers/march-review.txt:2"],
                VENDOR if case == "vendor_old" else VENDOR_NOTE,
            )
        )
    elif family == "printer":
        links.append((["dock/printfeed.py:7-9", "records/printing/april-note.txt:2-3"], PRINTER))
    return files, links, REQUESTS[family]


def schedule(models):
    """Alternate which condition comes first. Keep paired attempts in separate processes."""
    rng = Random(271104)
    for index, model in enumerate(models):
        first, second = [], []
        for i in range(0, len(CASES), 2):
            j = (index + i // 2) % 2
            first.append(CASES[i + j])
            second.append(CASES[i + 1 - j])
        rng.shuffle(first)
        rng.shuffle(second)
        yield model, first + second
