"""Construct received lines for late uploads from a depot."""


def restore(upload):
    return {
        "key": (upload["warehouse"], upload["consignment"], upload["position"]),
        "units": upload["quantity"],
        "bin": upload["location"],
        "source": "night",
    }


def missing_lines(uploads, received):
    additions = []
    for upload in uploads:
        line = restore(upload)
        if line["key"] not in received:
            received.add(line["key"])
            additions.append(line)
    return additions
