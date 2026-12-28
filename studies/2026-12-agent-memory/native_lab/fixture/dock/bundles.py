"""Envelope grouping for the carrier push worker."""

LIMITS = {
    "meridian": 20,
    "pioneer": 16,
    "strand": 50,
}


def split_upload(carrier, parcels):
    size = LIMITS.get(carrier, 10)
    return [parcels[i : i + size] for i in range(0, len(parcels), size)]


def quote_batches(carrier, quotes):
    size = 8 if carrier == "strand" else 12
    return [quotes[i : i + size] for i in range(0, len(quotes), size)]
