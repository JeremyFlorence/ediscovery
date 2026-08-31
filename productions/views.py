from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, UpdateView, View

from audit.services import record
from matters.access import MatterAccessMixin
from .forms import ProductionForm
from .models import Production
from .services import build_production, eligible_documents, production_load_file


class ProductionListView(MatterAccessMixin, ListView):
    template_name = "productions/production_list.html"
    context_object_name = "productions"

    def get_queryset(self):
        return self.matter.productions.select_related("created_by")


class ProductionCreateView(MatterAccessMixin, CreateView):
    form_class = ProductionForm
    template_name = "productions/production_form.html"
    require_manage = True

    def form_valid(self, form):
        form.instance.matter = self.matter
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        record(self.request, "production.create", self.object)
        messages.success(self.request, "Production created. Add documents to build the Bates range.")
        return response

    def get_success_url(self):
        return reverse("productions:detail", args=[self.matter.pk, self.object.pk])


class ProductionUpdateView(MatterAccessMixin, UpdateView):
    form_class = ProductionForm
    template_name = "productions/production_form.html"
    require_manage = True

    def get_queryset(self):
        return self.matter.productions.filter(status=Production.Status.DRAFT)

    def get_success_url(self):
        return reverse("productions:detail", args=[self.matter.pk, self.object.pk])


class ProductionDetailView(MatterAccessMixin, DetailView):
    template_name = "productions/production_detail.html"
    context_object_name = "production"

    def get_queryset(self):
        return self.matter.productions.all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["items"] = self.object.items.select_related("document", "document__custodian")
        ctx["eligible_count"] = eligible_documents(self.matter).count()
        return ctx


class ProductionBuildView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        production = get_object_or_404(self.matter.productions, pk=pk)
        if not production.is_editable:
            messages.error(request, "This production is locked.")
            return redirect("productions:detail", matter_pk, pk)
        docs = eligible_documents(self.matter)
        count = build_production(production, docs)
        record(request, "production.build", production, {"documents": count})
        messages.success(request, f"Built production with {count} document(s). {production.bates_range}")
        return redirect("productions:detail", matter_pk, pk)


class ProductionLockView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        production = get_object_or_404(self.matter.productions, pk=pk)
        if production.document_count == 0:
            messages.error(request, "Add documents before locking.")
            return redirect("productions:detail", matter_pk, pk)
        production.lock()
        record(request, "production.lock", production)
        messages.success(request, "Production locked. Bates numbers are now fixed.")
        return redirect("productions:detail", matter_pk, pk)


class ProductionProducedView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        production = get_object_or_404(self.matter.productions, pk=pk)
        if production.status == Production.Status.DRAFT:
            messages.error(request, "Lock the production first.")
            return redirect("productions:detail", matter_pk, pk)
        production.mark_produced()
        record(request, "production.produced", production, {"recipient": production.recipient})
        messages.success(request, "Production marked as produced.")
        return redirect("productions:detail", matter_pk, pk)


class ProductionLoadFileView(MatterAccessMixin, View):
    def get(self, request, matter_pk, pk):
        production = get_object_or_404(self.matter.productions, pk=pk)
        record(request, "production.export_loadfile", production)
        content = production_load_file(production)
        response = HttpResponse(content, content_type="text/tab-separated-values")
        response["Content-Disposition"] = f'attachment; filename="{production.bates_prefix}_loadfile.dat"'
        return response
