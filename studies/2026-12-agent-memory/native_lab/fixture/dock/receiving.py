"""Booking records from the handheld scanner."""


def receive(scan):
    return {
        "key": (scan["depot"], scan["manifest"], scan["line"]),
        "units": scan["count"],
        "bin": scan["bin"],
        "source": "handheld",
    }


def accept(scans, seen):
    accepted = []
    for scan in scans:
        row = receive(scan)
        if row["key"] not in seen:
            seen.add(row["key"])
            accepted.append(row)
    return accepted
