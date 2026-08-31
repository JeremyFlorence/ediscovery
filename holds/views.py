from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.generic import CreateView, DetailView, ListView, UpdateView, View

from audit.services import record
from matters.access import MatterAccessMixin
from .forms import AcknowledgeForm, AddCustodiansForm, LegalHoldForm
from .models import HoldNotice, LegalHold


class HoldListView(MatterAccessMixin, ListView):
    template_name = "holds/hold_list.html"
    context_object_name = "holds"

    def get_queryset(self):
        return self.matter.legal_holds.prefetch_related("notices")


class HoldCreateView(MatterAccessMixin, CreateView):
    form_class = LegalHoldForm
    template_name = "holds/hold_form.html"
    require_manage = True

    def form_valid(self, form):
        form.instance.matter = self.matter
        response = super().form_valid(form)
        record(self.request, "hold.create", self.object)
        messages.success(self.request, "Legal hold created as a draft.")
        return response

    def get_success_url(self):
        return reverse("holds:detail", args=[self.matter.pk, self.object.pk])


class HoldUpdateView(MatterAccessMixin, UpdateView):
    form_class = LegalHoldForm
    template_name = "holds/hold_form.html"
    require_manage = True

    def get_queryset(self):
        return self.matter.legal_holds.all()

    def get_success_url(self):
        return reverse("holds:detail", args=[self.matter.pk, self.object.pk])


class HoldDetailView(MatterAccessMixin, DetailView):
    template_name = "holds/hold_detail.html"
    context_object_name = "hold"

    def get_queryset(self):
        return self.matter.legal_holds.all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["notices"] = self.object.notices.select_related("custodian")
        ctx["add_form"] = AddCustodiansForm(hold=self.object)
        return ctx


class HoldAddCustodiansView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        hold = get_object_or_404(self.matter.legal_holds, pk=pk)
        form = AddCustodiansForm(request.POST, hold=hold)
        if form.is_valid():
            created = 0
            for custodian in form.cleaned_data["custodians"]:
                _, made = HoldNotice.objects.get_or_create(legal_hold=hold, custodian=custodian)
                created += int(made)
            record(request, "hold.add_custodians", hold, {"count": created})
            messages.success(request, f"Added {created} custodian(s) to the hold.")
        else:
            messages.error(request, "Select at least one custodian.")
        return redirect("holds:detail", matter_pk, pk)


class HoldActivateView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        hold = get_object_or_404(self.matter.legal_holds, pk=pk)
        hold.activate(request.user)
        now = timezone.now()
        # "Send" notices (in this build, mark them sent; email delivery is a hook point).
        for notice in hold.notices.filter(sent_at__isnull=True):
            notice.sent_at = now
            notice.save(update_fields=["sent_at"])
        record(request, "hold.activate", hold, {"notices": hold.notices.count()})
        messages.success(request, "Hold activated and notices issued to custodians.")
        return redirect("holds:detail", matter_pk, pk)


class HoldReleaseView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk):
        hold = get_object_or_404(self.matter.legal_holds, pk=pk)
        hold.release()
        hold.notices.update(status=HoldNotice.Status.RELEASED)
        record(request, "hold.release", hold)
        messages.success(request, "Hold released.")
        return redirect("holds:detail", matter_pk, pk)


class NoticeRemindView(MatterAccessMixin, View):
    require_manage = True

    def post(self, request, matter_pk, pk, notice_pk):
        notice = get_object_or_404(HoldNotice, pk=notice_pk, legal_hold__matter=self.matter)
        notice.reminder_count += 1
        notice.last_reminder_at = timezone.now()
        notice.save(update_fields=["reminder_count", "last_reminder_at"])
        record(request, "hold.remind", notice.legal_hold, {"custodian": notice.custodian.name})
        messages.success(request, f"Reminder logged for {notice.custodian.name}.")
        return redirect("holds:detail", matter_pk, pk)


class AcknowledgeView(View):
    """Public: a custodian acknowledges a hold via the tokenised link."""

    template_name = "holds/acknowledge.html"

    def get_notice(self, token):
        return get_object_or_404(
            HoldNotice.objects.select_related("legal_hold", "custodian", "legal_hold__matter"), token=token
        )

    def get(self, request, token):
        notice = self.get_notice(token)
        return render(request, self.template_name, {"notice": notice, "form": AcknowledgeForm()})

    def post(self, request, token):
        notice = self.get_notice(token)
        form = AcknowledgeForm(request.POST)
        if form.is_valid():
            notice.acknowledge(form.cleaned_data["full_name"])
            record(None, "hold.acknowledge", notice.legal_hold, {"custodian": notice.custodian.name})
            messages.success(request, "Thank you. Your acknowledgement has been recorded.")
            return redirect("holds_public:acknowledge", token=token)
        return render(request, self.template_name, {"notice": notice, "form": form})
