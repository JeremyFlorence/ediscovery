from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView, View

from audit.services import record
from .access import MatterAccessMixin
from .forms import CustodianForm, MatterForm, MatterMembershipForm
from .models import Custodian, Matter, MatterMembership


class MatterListView(LoginRequiredMixin, ListView):
    template_name = "matters/matter_list.html"
    context_object_name = "matters"

    def get_queryset(self):
        qs = Matter.objects.accessible_to(self.request.user).select_related("lead").annotate(
            doc_count=Count("documents", distinct=True),
            custodian_count=Count("custodians", distinct=True),
        )
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(number__icontains=q) | Q(client_name__icontains=q)
            )
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = Matter.Status.choices
        ctx["can_create"] = self.request.user.can_manage_matters
        return ctx


class MatterCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = Matter
    form_class = MatterForm
    template_name = "matters/matter_form.html"

    def test_func(self):
        return self.request.user.can_manage_matters

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        # Creator and lead get lead-level access automatically.
        MatterMembership.objects.get_or_create(
            matter=self.object,
            user=self.request.user,
            defaults={"access_level": MatterMembership.AccessLevel.LEAD, "added_by": self.request.user},
        )
        if self.object.lead and self.object.lead != self.request.user:
            MatterMembership.objects.get_or_create(
                matter=self.object,
                user=self.object.lead,
                defaults={"access_level": MatterMembership.AccessLevel.LEAD, "added_by": self.request.user},
            )
        record(self.request, "matter.create", self.object)
        messages.success(self.request, f"Matter {self.object.number} created.")
        return response


class MatterUpdateView(MatterAccessMixin, UpdateView):
    model = Matter
    form_class = MatterForm
    template_name = "matters/matter_form.html"
    require_manage = True

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.request, "matter.update", self.object, {"changed": list(form.changed_data)})
        messages.success(self.request, "Matter updated.")
        return response


class MatterDetailView(MatterAccessMixin, DetailView):
    model = Matter
    template_name = "matters/matter_detail.html"
    context_object_name = "matter"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        matter = self.object
        docs = matter.documents.all()
        total = docs.count()
        reviewed = docs.filter(review__isnull=False).exclude(
            review__responsiveness="unreviewed"
        ).count()
        ctx["stats"] = {
            "documents": total,
            "reviewed": reviewed,
            "review_pct": round(reviewed / total * 100) if total else 0,
            "custodians": matter.custodians.count(),
            "holds": matter.legal_holds.count(),
            "productions": matter.productions.count(),
        }
        ctx["review_breakdown"] = (
            docs.values("review__responsiveness").annotate(n=Count("id")).order_by()
        )
        ctx["recent_documents"] = docs.select_related("custodian", "review").order_by("-uploaded_at")[:8]
        ctx["memberships"] = matter.memberships.select_related("user")
        ctx["recent_activity"] = matter.audit_entries.select_related("actor")[:12]
        return ctx


class MembershipCreateView(MatterAccessMixin, CreateView):
    model = MatterMembership
    form_class = MatterMembershipForm
    template_name = "matters/membership_form.html"
    require_manage = True

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["matter"] = self.matter
        return kwargs

    def form_valid(self, form):
        form.instance.matter = self.matter
        form.instance.added_by = self.request.user
        response = super().form_valid(form)
        record(self.request, "matter.member_add", self.matter,
               {"user": self.object.user.username, "access_level": self.object.access_level})
        messages.success(self.request, f"Added {self.object.user} to the matter.")
        return response

    def get_success_url(self):
        return reverse("matters:detail", args=[self.matter.pk])


class MembershipDeleteView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        membership = get_object_or_404(MatterMembership, pk=pk, matter=self.matter)
        user = membership.user
        membership.delete()
        record(request, "matter.member_remove", self.matter, {"user": user.username})
        messages.success(request, f"Removed {user} from the matter.")
        return redirect("matters:detail", self.matter.pk)


# --- Custodians -----------------------------------------------------------

class CustodianListView(MatterAccessMixin, ListView):
    template_name = "matters/custodian_list.html"
    context_object_name = "custodians"

    def get_queryset(self):
        return self.matter.custodians.annotate(doc_count=Count("documents"))


class CustodianCreateView(MatterAccessMixin, CreateView):
    model = Custodian
    form_class = CustodianForm
    template_name = "matters/custodian_form.html"
    require_manage = True

    def form_valid(self, form):
        form.instance.matter = self.matter
        response = super().form_valid(form)
        record(self.request, "custodian.create", self.object)
        messages.success(self.request, f"Custodian {self.object.name} added.")
        return response

    def get_success_url(self):
        return reverse("matters:custodian_list", args=[self.matter.pk])


class CustodianUpdateView(MatterAccessMixin, UpdateView):
    model = Custodian
    form_class = CustodianForm
    template_name = "matters/custodian_form.html"
    require_manage = True

    def get_queryset(self):
        return Custodian.objects.filter(matter=self.matter)

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.request, "custodian.update", self.object, {"changed": list(form.changed_data)})
        messages.success(self.request, "Custodian updated.")
        return response

    def get_success_url(self):
        return reverse("matters:custodian_list", args=[self.matter.pk])


class CustodianDetailView(MatterAccessMixin, DetailView):
    model = Custodian
    template_name = "matters/custodian_detail.html"
    context_object_name = "custodian"

    def get_queryset(self):
        return Custodian.objects.filter(matter=self.matter)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["documents"] = self.object.documents.select_related("review")[:50]
        ctx["hold_notices"] = self.object.hold_notices.select_related("legal_hold")
        return ctx
