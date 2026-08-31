from __future__ import annotations

from django.utils import timezone

from documents.models import Document
from .models import (
    Confidentiality,
    DocumentReview,
    DocumentTag,
    Privilege,
    Responsiveness,
    ReviewAssignment,
    Tag,
)


def save_review(document: Document, form_data: dict, user) -> DocumentReview:
    review, _ = DocumentReview.objects.get_or_create(document=document)
    for field in ["responsiveness", "privilege", "privilege_basis", "confidentiality", "key_document", "notes"]:
        if field in form_data:
            setattr(review, field, form_data[field])
    review.reviewed_by = user
    review.reviewed_at = timezone.now()
    review.save()
    return review


def apply_bulk_action(matter, action: str, value: str, document_ids: list[int], user) -> int:
    docs = Document.objects.filter(matter=matter, pk__in=document_ids)
    count = 0

    if action in {"responsiveness", "privilege", "confidentiality"}:
        valid = {
            "responsiveness": Responsiveness.values,
            "privilege": Privilege.values,
            "confidentiality": Confidentiality.values,
        }[action]
        if value not in valid:
            raise ValueError(f"Invalid {action} value: {value}")
        for doc in docs:
            review, _ = DocumentReview.objects.get_or_create(document=doc)
            setattr(review, action, value)
            review.reviewed_by = user
            review.reviewed_at = timezone.now()
            review.save()
            count += 1

    elif action == "key":
        for doc in docs:
            review, _ = DocumentReview.objects.get_or_create(document=doc)
            review.key_document = value in ("1", "true", "on", "yes")
            review.save()
            count += 1

    elif action in {"add_tag", "remove_tag"}:
        tag = Tag.objects.get(pk=value, matter=matter)
        for doc in docs:
            if action == "add_tag":
                _, created = DocumentTag.objects.get_or_create(
                    document=doc, tag=tag, defaults={"applied_by": user}
                )
                count += int(created)
            else:
                count += DocumentTag.objects.filter(document=doc, tag=tag).delete()[0]

    elif action == "assign":
        assignment = ReviewAssignment.objects.get(pk=value, matter=matter)
        assignment.documents.add(*docs)
        count = docs.count()

    else:
        raise ValueError(f"Unknown action: {action}")

    return count
