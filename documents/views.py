from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import DetailView, FormView, ListView

from audit.services import record
from matters.access import MatterAccessMixin
from .forms import UploadForm
from .models import Document, DocumentUpload
from .services import ingest_batch


class DocumentAccessMixin(LoginRequiredMixin):
    def get_document(self):
        doc = get_object_or_404(
            Document.objects.select_related("matter", "custodian", "review"), pk=self.kwargs["pk"]
        )
        if not doc.matter.user_can_access(self.request.user):
            raise PermissionDenied("You do not have access to this document's matter.")
        return doc


class UploadView(MatterAccessMixin, FormView):
    template_name = "documents/upload.html"
    form_class = UploadForm
    require_review = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["matter"] = self.matter
        return kwargs

    def form_valid(self, form):
        files = form.cleaned_data["files"]
        upload = ingest_batch(
            matter=self.matter,
            files=files,
            uploaded_by=self.request.user,
            custodian=form.cleaned_data.get("custodian"),
            note=form.cleaned_data.get("note", ""),
        )
        record(self.request, "document.upload", self.matter, {
            "upload_id": upload.pk,
            "received": upload.received_count,
            "ingested": upload.ingested_count,
            "duplicates": upload.duplicate_count,
        })
        messages.success(
            self.request,
            f"Ingested {upload.ingested_count} document(s); "
            f"{upload.duplicate_count} duplicate(s) skipped.",
        )
        return redirect("search:matter_search", self.matter.pk)


class UploadHistoryView(MatterAccessMixin, ListView):
    template_name = "documents/upload_history.html"
    context_object_name = "uploads"

    def get_queryset(self):
        return self.matter.uploads.select_related("custodian", "uploaded_by")


class DocumentDetailView(DocumentAccessMixin, DetailView):
    template_name = "documents/detail.html"
    context_object_name = "document"

    def get_object(self, queryset=None):
        return self.get_document()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        doc = self.object
        ctx["matter"] = doc.matter
        ctx["can_review_matter"] = doc.matter.user_can_review(self.request.user)
        ctx["attachments"] = doc.attachments.all()
        ctx["tags"] = doc.tag_links.select_related("tag")
        if ctx["can_review_matter"]:
            from review.forms import DocumentReviewForm

            ctx["review_form"] = DocumentReviewForm(instance=getattr(doc, "review", None))
            ctx["matter_tags"] = doc.matter.tags.all()
        ctx["text_preview"] = (doc.extracted_text or "")[:20000]
        siblings = list(
            Document.objects.filter(matter=doc.matter)
            .order_by("control_number")
            .values_list("pk", "control_number")
        )
        ids = [s[0] for s in siblings]
        if doc.pk in ids:
            i = ids.index(doc.pk)
            ctx["prev_doc"] = ids[i - 1] if i > 0 else None
            ctx["next_doc"] = ids[i + 1] if i < len(ids) - 1 else None
        return ctx


class DocumentDownloadView(DocumentAccessMixin, DetailView):
    def get(self, request, *args, **kwargs):
        doc = self.get_document()
        record(request, "document.download", doc)
        try:
            response = FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.original_filename)
        except FileNotFoundError:
            raise Http404("Underlying file is missing from storage.")
        return response


class DocumentTextView(DocumentAccessMixin, DetailView):
    def get(self, request, *args, **kwargs):
        doc = self.get_document()
        return HttpResponse(doc.extracted_text or "(no extracted text)", content_type="text/plain; charset=utf-8")
