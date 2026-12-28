"""Render the article with the native footnote helper on DOCX_NOTE_HELPERS."""

import argparse
from pathlib import Path

from .django import article as django
from .helm_lint import article as helm_lint
from .journal import Article
from .journal_assignment import assignments, ordinary
from .journal_citations import asking, broad, historical
from .journal_design import design, introduction
from .journal_end import abstract, caveats, interpretation
from .journal_links import additional, beyond
from .journal_main import ORDER
from .journal_results import (
    alternatives,
    core,
    decisions,
    handoff,
    history,
    local,
    public,
    repeats,
    triage,
    upkeep,
)
from .journal_tickets import tickets
from .kiota import article as kiota
from .quantities import article as quantities
from .reminder import article as reminder
from .specification import article as specification
from .stream import article as stream
from .xarray import article as xarray

EXPANDED = (
    abstract,
    introduction,
    design,
    core,
    upkeep,
    alternatives,
    handoff,
    assignments,
    ordinary,
    quantities,
    history,
    historical,
    broad,
    asking,
    reminder,
    helm_lint,
    django,
    stream,
    kiota,
    xarray,
    decisions,
    public,
    repeats,
    local,
    triage,
    additional,
    tickets,
    specification,
    beyond,
    interpretation,
    caveats,
)


def render(path, expanded=False):
    article = Article()
    for section in EXPANDED if expanded else ORDER:
        section(article)
    article.save(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--expanded", action="store_true", help="Include extended case readings")
    extended = parser.parse_args().expanded
    name = "readings.docx" if extended else "article.docx"
    render(Path(__file__).resolve().parents[1] / "output" / name, expanded=extended)
