from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView, View

from matters.access import MatterAccessMixin
from review.models import Responsiveness, Privilege, Confidentiality, Tag
from .models import SavedSearch
from .query import parse_params, search_documents, FILTER_KEYS


class MatterSearchView(MatterAccessMixin, TemplateView):
    template_name = "search/search.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = parse_params(self.request.GET)
        results = search_documents(self.matter, params).prefetch_related("tag_links__tag")

        paginator = Paginator(results, 25)
        page = paginator.get_page(self.request.GET.get("page"))

        querydict = self.request.GET.copy()
        querydict.pop("page", None)

        ctx.update(
            {
                "params": params,
                "page_obj": page,
                "result_count": paginator.count,
                "base_querystring": querydict.urlencode(),
                "custodians": self.matter.custodians.all(),
                "tags": self.matter.tags.all(),
                "responsiveness_choices": Responsiveness.choices,
                "privilege_choices": Privilege.choices,
                "confidentiality_choices": Confidentiality.choices,
                "file_exts": (
                    self.matter.documents.exclude(file_ext="")
                    .values_list("file_ext", flat=True)
                    .distinct()
                    .order_by("file_ext")
                ),
                "saved_searches": self.matter.saved_searches.filter(
                    Q(shared=True) | Q(owner=self.request.user)
                ),
            }
        )
        return ctx


class SaveSearchView(MatterAccessMixin, View):
    def post(self, request, matter_pk):
        name = (request.POST.get("name") or "").strip()
        if not name:
            messages.error(request, "Give the search a name.")
            return redirect(request.META.get("HTTP_REFERER", "/"))
        params = parse_params(request.GET)
        filters = {k: params[k] for k in FILTER_KEYS if k in params}
        SavedSearch.objects.update_or_create(
            matter=self.matter,
            owner=request.user,
            name=name,
            defaults={
                "query": params.get("q", ""),
                "filters": filters,
                "shared": request.POST.get("shared") == "on",
            },
        )
        messages.success(request, f"Saved search “{name}”.")
        from django.urls import reverse

        target = reverse("search:matter_search", args=[self.matter.pk])
        return redirect(f"{target}?{request.GET.urlencode()}")


class RunSavedSearchView(MatterAccessMixin, View):
    def get(self, request, matter_pk, pk):
        saved = get_object_or_404(
            SavedSearch.objects.filter(Q(shared=True) | Q(owner=request.user)),
            pk=pk,
            matter=self.matter,
        )
        from django.urls import reverse

        return redirect(f"{reverse('search:matter_search', args=[self.matter.pk])}?{saved.querystring}")


class DeleteSavedSearchView(MatterAccessMixin, View):
    def post(self, request, matter_pk, pk):
        saved = get_object_or_404(SavedSearch, pk=pk, matter=self.matter, owner=request.user)
        saved.delete()
        messages.success(request, "Saved search deleted.")
        from django.urls import reverse

        return redirect(reverse("search:matter_search", args=[self.matter.pk]))
