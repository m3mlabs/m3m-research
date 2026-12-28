"""Manifest cards printed at the end of a picking wave."""


def pallet_card(row):
    return {
        "heading": f"Pallet {row['pallet']}",
        "detail": row["description"],
        "barcode": row["pallet"],
    }


def printed_lines(row):
    card = pallet_card(row)
    return [card["heading"], card["detail"]]


def tote_card(row):
    return {
        "heading": f"Tote {row['tote']}",
        "detail": row["description"],
        "barcode": row["tote"],
    }
