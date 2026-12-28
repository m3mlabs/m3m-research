"""Route names to each site's label printer."""

import unicodedata


def name_for_printer(site, customer):
    if site == "tulip":
        base = unicodedata.normalize("NFKD", customer)
        return base.encode("ascii", "ignore").decode()
    return customer


def display_name(customer):
    return customer.strip()
