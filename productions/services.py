"""Assemble productions and assign Bates numbers."""

from __future__ import annotations

from django.db import transaction

from review.models import Privilege, Responsiveness
from .models import Production, ProductionDocument


def eligible_documents(matter):
    """Responsive, non-privileged, not already produced in a locked/produced set."""
    return (
        matter.documents.select_related("review")
        .filter(review__responsiveness=Responsiveness.RESPONSIVE)
        .exclude(review__privilege=Privilege.PRIVILEGED)
        .order_by("control_number")
    )


@transaction.atomic
def build_production(production: Production, documents) -> int:
    """(Re)build the Bates-numbered item list for a draft production."""
    if not production.is_editable:
        raise ValueError("Production is locked and cannot be rebuilt.")

    production.items.all().delete()
    counter = production.bates_start
    seq = 0
    for doc in documents:
        pages = doc.page_count or 1
        begin = production.format_bates(counter)
        end = production.format_bates(counter + pages - 1)
        redacted = getattr(getattr(doc, "review", None), "privilege", None) == Privilege.PARTIAL
        ProductionDocument.objects.create(
            production=production,
            document=doc,
            sequence=seq,
            bates_begin=begin,
            bates_end=end,
            pages=pages,
            redacted=redacted,
        )
        counter += pages
        seq += 1
    return seq


def production_load_file(production: Production) -> str:
    """A simple DAT/CSV-style load file describing the production."""
    lines = ["CONTROL_NUMBER\tBATES_BEGIN\tBATES_END\tPAGES\tCUSTODIAN\tDATE\tTITLE\tREDACTED"]
    for item in production.items.select_related("document", "document__custodian"):
        d = item.document
        lines.append(
            "\t".join(
                [
                    d.control_number,
                    item.bates_begin,
                    item.bates_end,
                    str(item.pages),
                    d.custodian.name if d.custodian else "",
                    d.doc_date.isoformat() if d.doc_date else "",
                    (d.title or d.original_filename).replace("\t", " "),
                    "Y" if item.redacted else "N",
                ]
            )
        )
    return "\n".join(lines) + "\n"
