"""Text for dock wallboards and handheld status indicators."""


def pending_heading(count):
    noun = "pallet" if count == 1 else "pallets"
    return f"{count} {noun} waiting"


def completion(count, total):
    if total == 0:
        return "No deliveries"
    return f"{count}/{total} delivered"


def signal(delayed, staffed):
    if not staffed:
        return "closed"
    return "attention" if delayed else "ready"
