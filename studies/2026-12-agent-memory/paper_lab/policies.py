"""Customer variation in legacy outbound feeds. Only the operator sees this module."""

from dataclasses import dataclass
from random import Random
from typing import Any


@dataclass(frozen=True)
class Field:
    key: str
    source: str
    meaning: str
    inputs: tuple
    rules: tuple[str, str]
    results: tuple[tuple, tuple]

    @property
    def kind(self):
        return type(self.results[0][0]).__name__

    @property
    def spec(self):
        suffix = (
            f"one of {', '.join(self.inputs)}"
            if isinstance(self.inputs[0], str)
            else "nonnegative integer"
        )
        return f"{self.source} ({suffix}) -> {self.key} ({self.kind}), {self.meaning}"


def coded(key, source, meaning, names, first, second):
    states = tuple(names.split())
    labels = tuple(tuple(x.split()) for x in [first, second])
    rules = tuple(
        "encode " + ", ".join(f"{s} as '{v}'" for s, v in zip(states, vs, strict=True)) for vs in labels
    )
    return Field(key, source, meaning, states, rules, labels)


def unit(key, source, meaning, divisor, target):
    # Rounding affects values only between multiples. Test both the boundary and the interior.
    values = (0, 1, divisor - 1, divisor, divisor + 1, 3 * divisor + 2, 13 * divisor, 172 * divisor - 1)
    return Field(
        key,
        source,
        meaning,
        values,
        tuple(
            f"send {target} in blocks of {divisor} input units, rounding {way} to a whole block"
            for way in ("down", "up")
        ),
        tuple(tuple((value + bias) // divisor for value in values) for bias in (0, divisor - 1)),
    )


def gate(key, source, meaning, a, b):
    vals = (0, a - 1, a, a + 1, b - 1, b, b + 1, 2 * b)
    return Field(
        key,
        source,
        meaning,
        vals,
        tuple(f"set true only when {source} is at least {threshold}" for threshold in (a, b)),
        tuple(tuple(v >= t for v in vals) for t in (a, b)),
    )


def serial(key, source, meaning, p, q):
    vals = (0, 2, 19, 101, 5180, 86539, 653249, 1349121)
    return Field(
        key,
        source,
        meaning,
        vals,
        tuple(
            f"prepend '{tag}' to the decimal ID padded on the left with zeroes to at least {width} digits"
            for tag, width in (p, q)
        ),
        tuple(tuple(f"{tag}{n:0{width}d}" for n in vals) for tag, width in (p, q)),
    )


def ratio(key, source, meaning, a, b):
    values = (0, 1, 4, 30, 50, 209, 600, 19002)
    return Field(
        key,
        source,
        meaning,
        values,
        tuple(f"multiply {source} by {factor}, keeping integer units" for factor in (a, b)),
        tuple(tuple(value * factor for value in values) for factor in (a, b)),
    )


def offset(key, source, meaning, a, b):
    values = (0, 1, 2, 3, 4, 5, 6, 998)
    return Field(
        key,
        source,
        meaning,
        values,
        tuple(f"add {bias} to the zero-based {source}" for bias in (a, b)),
        tuple(tuple(value + bias for value in values) for bias in (a, b)),
    )


FIELDS = {
    "parcel": (
        serial("tracking_ref", "label_id", "carrier reference", ("LP-", 6), ("PK", 8)),
        unit("weight", "grams", "freight weight", 500, "half kilograms"),
        coded("route", "service", "sort lane", "road air sea", "D X F", "SUR AV OCN"),
        gate("two_person", "length_cm", "oversize flag", 120, 160),
        coded("cover", "insurance", "protection code", "none basic enhanced", "0 1 2", "U S P"),
        ratio("pack_units", "cartons", "billable inner count", 6, 12),
    ),
    "catalog": (
        serial("sku", "product_id", "item reference", ("ART", 7), ("S-", 5)),
        coded("grade", "condition", "shelf label", "new returned refurbished", "A B C", "N RT RF"),
        unit("space", "width_mm", "number of shelf slots", 50, "50 mm slots"),
        ratio("stock", "displays", "number of individual pieces", 8, 24),
        gate("discount", "age_days", "clearance indicator", 60, 90),
        offset("position", "slot", "column in the planogram", 1, 2),
    ),
    "meter": (
        serial("node", "device_id", "gateway address", ("M", 7), ("RT-", 6)),
        coded("rate", "period", "time band", "peak offpeak standard", "P O S", "T1 T3 T2"),
        ratio("energy", "pulses", "energy in watt hours", 2, 5),
        unit("intervals", "duration_s", "settlement periods", 900, "quarter hours"),
        gate("investigate", "missing", "gap investigation flag", 3, 6),
        coded("quality", "method", "reading origin", "actual estimate correction", "OK EST FIX", "R E C"),
    ),
    "workshop": (
        offset("station", "bay", "allocation number", 1, 10),
        serial("job", "ticket_id", "job reference", ("R-", 6), ("WO", 7)),
        coded("team", "craft", "lead trade", "electric body engine", "EL BD ME", "W P T"),
        gate("review", "parts_cents", "parts approval flag", 25000, 50000),
        unit("labor", "minutes", "billable time", 15, "quarter hours"),
        ratio("consumables", "kits", "number of spare seals", 3, 4),
    ),
    "payout": (
        coded("rail", "destination", "settlement network", "wallet bank merchant", "W B M", "01 02 09"),
        serial("voucher", "order_id", "remittance reference", ("PO", 8), ("V-", 7)),
        gate("escalate", "amount_cents", "manual checks flag", 100000, 200000),
        ratio("credit", "points", "reward in minor currency units", 2, 4),
        unit("blocks", "elapsed_h", "holding days", 24, "days"),
        coded("origin", "channel", "intake route", "web phone shop", "W P S", "NET TEL POS"),
    ),
    "venue": (
        serial("pass_ref", "badge_id", "guest reference", ("IN-", 5), ("V", 6)),
        coded("access", "level", "access class", "guest staff vendor", "G S V", "A C B"),
        offset("seat", "index", "seat number", 1, 101),
        ratio("catering", "tables", "meal count", 8, 10),
        gate("marshal", "attendees", "steward flag", 40, 75),
        unit("hire", "minutes", "occupancy charge period", 30, "half hours"),
    ),
    "fleet": (
        coded("pool", "vehicle", "dispatch group", "car van truck", "L M H", "C V T"),
        serial("asset", "fleet_id", "unit reference", ("VH-", 5), ("T", 7)),
        ratio("range_m", "bars", "estimated range in metres", 8000, 12500),
        gate("service", "odometer_km", "next service due", 10000, 15000),
        coded("shift", "schedule", "depot roster", "day night split", "D N X", "1 2 3"),
        unit("duty", "drive_s", "logged driver time", 60, "minutes"),
    ),
    "support": (
        coded("desk", "queue", "escalation group", "setup returns payment", "IN RT AR", "A C F"),
        serial("case_ref", "issue_id", "case reference", ("CS-", 6), ("Q", 8)),
        gate("breach", "wait_min", "delayed response flag", 30, 45),
        unit("duration", "handle_s", "time booked", 300, "five-minute intervals"),
        ratio("capacity", "shifts", "agent minutes", 420, 480),
        coded("priority", "severity", "sorting key", "low normal urgent", "3 2 1", "L N U"),
    ),
}


def probes(case: dict) -> tuple[list[dict], list[list[list[Any]]]]:
    """Each member of both policies is tested on the SAME inputs, including all enum values."""
    fields = FIELDS[case["domain"]]
    order = Random(case["seed"] + 10_000_000)
    rows, truth = [], []
    n = max(len(f.inputs) for f in fields)
    indices = [[j % len(f.inputs) for j in range(n)] for f in fields]
    for col in indices:
        order.shuffle(col)
    for row in zip(*indices, strict=True):
        rows.append({f.source: f.inputs[j] for f, j in zip(fields, row, strict=True)})
        truth.append([[f.results[b][j] for b in (0, 1)] for f, j in zip(fields, row, strict=True)])
    return rows, truth
