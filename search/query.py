"""Builds a Document queryset from search parameters, with a Postgres FTS path
and an icontains fallback for other backends."""

from __future__ import annotations

from django.db import connection
from django.db.models import Q

from documents.models import Document

FILTER_KEYS = [
    "custodian", "responsiveness", "privilege", "confidentiality",
    "tag", "file_ext", "extraction_status", "date_from", "date_to", "key_only",
]


def parse_params(params) -> dict:
    data = {"q": (params.get("q") or "").strip()}
    for key in FILTER_KEYS:
        value = params.get(key)
        if value not in (None, "", []):
            data[key] = value
    return data


def search_documents(matter, params: dict):
    qs = Document.objects.filter(matter=matter).select_related("custodian", "review")

    q = params.get("q")
    if q:
        if connection.vendor == "postgresql":
            from django.contrib.postgres.search import SearchQuery, SearchRank

            search_query = SearchQuery(q, search_type="websearch")
            qs = (
                qs.filter(search_vector=search_query)
                .annotate(rank=SearchRank("search_vector", search_query))
                .order_by("-rank", "control_number")
            )
        else:
            qs = qs.filter(
                Q(extracted_text__icontains=q)
                | Q(title__icontains=q)
                | Q(original_filename__icontains=q)
                | Q(author__icontains=q)
            )

    if params.get("custodian"):
        qs = qs.filter(custodian_id=params["custodian"])
    if params.get("responsiveness"):
        qs = qs.filter(review__responsiveness=params["responsiveness"])
    if params.get("privilege"):
        qs = qs.filter(review__privilege=params["privilege"])
    if params.get("confidentiality"):
        qs = qs.filter(review__confidentiality=params["confidentiality"])
    if params.get("key_only") in ("1", "true", "on"):
        qs = qs.filter(review__key_document=True)
    if params.get("tag"):
        qs = qs.filter(tag_links__tag_id=params["tag"])
    if params.get("file_ext"):
        qs = qs.filter(file_ext=params["file_ext"].lower().lstrip("."))
    if params.get("extraction_status"):
        qs = qs.filter(extraction_status=params["extraction_status"])
    if params.get("date_from"):
        qs = qs.filter(doc_date__gte=params["date_from"])
    if params.get("date_to"):
        qs = qs.filter(doc_date__lte=params["date_to"])

    return qs.distinct()
