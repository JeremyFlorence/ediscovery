from django.contrib import messages
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, DetailView, ListView, View

from audit.services import record
from documents.models import Document
from documents.services import reindex
from matters.access import MatterAccessMixin
from .forms import AssignmentForm, DocumentReviewForm, TagForm
from .models import DocumentReview, DocumentTag, ReviewAssignment, Responsiveness, Tag
from .services import apply_bulk_action, save_review


class ReviewDashboardView(MatterAccessMixin, DetailView):
    template_name = "review/dashboard.html"
    context_object_name = "matter"

    def get_object(self, queryset=None):
        return self.matter

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        docs = self.matter.documents.all()
        ctx["by_responsiveness"] = docs.values("review__responsiveness").annotate(n=Count("id"))
        ctx["by_privilege"] = docs.values("review__privilege").annotate(n=Count("id"))
        ctx["assignments"] = self.matter.assignments.select_related("assignee").annotate(
            doc_count=Count("documents")
        )
        ctx["tags"] = self.matter.tags.annotate(n=Count("document_links"))
        ctx["total"] = docs.count()
        ctx["reviewed"] = docs.filter(review__isnull=False).exclude(
            review__responsiveness=Responsiveness.UNREVIEWED
        ).count()
        ctx["review_pct"] = round(ctx["reviewed"] / ctx["total"] * 100) if ctx["total"] else 0
        ctx["my_queue"] = (
            Document.objects.filter(
                assignments__assignee=self.request.user, assignments__matter=self.matter
            )
            .filter(Q(review__isnull=True) | Q(review__responsiveness=Responsiveness.UNREVIEWED))
            .distinct()[:1]
        )
        return ctx


class DocumentReviewUpdateView(MatterAccessMixin, View):
    require_review = True
    matter_url_kwarg = "matter_pk"

    def post(self, request, matter_pk, pk):
        document = get_object_or_404(Document, pk=pk, matter=self.matter)
        form = DocumentReviewForm(request.POST, instance=getattr(document, "review", None))
        if not form.is_valid():
            messages.error(request, "Could not save review: " + form.errors.as_text())
            return redirect(document.get_absolute_url())
        review = save_review(document, form.cleaned_data, request.user)
        record(request, "review.code", document, {
            "responsiveness": review.responsiveness,
            "privilege": review.privilege,
            "confidentiality": review.confidentiality,
        })
        messages.success(request, f"Coded {document.control_number}.")
        nxt = request.POST.get("next")
        if nxt == "next_doc":
            following = (
                Document.objects.filter(matter=self.matter, control_number__gt=document.control_number)
                .order_by("control_number")
                .first()
            )
            if following:
                return redirect(following.get_absolute_url())
        return redirect(request.POST.get("return_to") or document.get_absolute_url())


class BulkActionView(MatterAccessMixin, View):
    require_review = True

    def post(self, request, matter_pk):
        action = request.POST.get("action", "")
        value = request.POST.get("value", "")
        ids = request.POST.getlist("document_ids") or request.POST.get("document_ids", "").split(",")
        ids = [i for i in ids if str(i).strip().isdigit()]
        if not ids:
            messages.error(request, "No documents selected.")
            return redirect(request.META.get("HTTP_REFERER", reverse("search:matter_search", args=[matter_pk])))
        try:
            n = apply_bulk_action(self.matter, action, value, ids, request.user)
        except (ValueError, Tag.DoesNotExist, ReviewAssignment.DoesNotExist) as exc:
            messages.error(request, str(exc))
            return redirect(request.META.get("HTTP_REFERER", "/"))
        for doc in Document.objects.filter(matter=self.matter, pk__in=ids):
            reindex(doc)
        record(request, "review.bulk", self.matter, {"action": action, "value": value, "count": n})
        messages.success(request, f"Applied “{action}” to {n} document(s).")
        return redirect(request.META.get("HTTP_REFERER", reverse("search:matter_search", args=[matter_pk])))


# --- Tags ---------------------------------------------------------------

class TagListView(MatterAccessMixin, ListView):
    template_name = "review/tag_list.html"
    context_object_name = "tags"

    def get_queryset(self):
        return self.matter.tags.annotate(n=Count("document_links"))


class TagCreateView(MatterAccessMixin, CreateView):
    form_class = TagForm
    template_name = "review/tag_form.html"
    require_review = True

    def form_valid(self, form):
        form.instance.matter = self.matter
        response = super().form_valid(form)
        record(self.request, "tag.create", self.object)
        return response

    def get_success_url(self):
        return reverse("review:tag_list", args=[self.matter.pk])


class TagDeleteView(MatterAccessMixin, DeleteView):
    template_name = "review/tag_confirm_delete.html"
    require_manage = True

    def get_queryset(self):
        return self.matter.tags.all()

    def get_success_url(self):
        return reverse("review:tag_list", args=[self.matter.pk])


# --- Assignments ------------------------------------------------------

class AssignmentListView(MatterAccessMixin, ListView):
    template_name = "review/assignment_list.html"
    context_object_name = "assignments"

    def get_queryset(self):
        return self.matter.assignments.select_related("assignee").annotate(doc_count=Count("documents"))


class AssignmentCreateView(MatterAccessMixin, CreateView):
    form_class = AssignmentForm
    template_name = "review/assignment_form.html"
    require_manage = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["matter"] = self.matter
        return kwargs

    def form_valid(self, form):
        form.instance.matter = self.matter
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, "assignment.create", self.object)
        return response

    def get_success_url(self):
        return reverse("review:assignment_detail", args=[self.matter.pk, self.object.pk])


class AssignmentDetailView(MatterAccessMixin, DetailView):
    template_name = "review/assignment_detail.html"
    context_object_name = "assignment"

    def get_queryset(self):
        return self.matter.assignments.select_related("assignee")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["documents"] = self.object.documents.select_related("review", "custodian").order_by(
            "control_number"
        )
        ctx["progress"] = self.object.progress
        return ctx


class AssignmentCompleteView(MatterAccessMixin, View):
    def post(self, request, matter_pk, pk):
        assignment = get_object_or_404(self.matter.assignments, pk=pk)
        assignment.status = ReviewAssignment.Status.COMPLETE
        assignment.save(update_fields=["status"])
        messages.success(request, "Assignment marked complete.")
        return redirect("review:assignment_detail", self.matter.pk, pk)
