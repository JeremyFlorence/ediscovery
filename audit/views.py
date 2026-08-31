from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView

from .models import AuditLog


class AuditLogListView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    model = AuditLog
    template_name = "audit/log_list.html"
    context_object_name = "entries"
    paginate_by = 100

    def test_func(self):
        return self.request.user.is_firm_admin

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor", "matter")
        action = self.request.GET.get("action")
        if action:
            qs = qs.filter(action__startswith=action)
        matter = self.request.GET.get("matter")
        if matter:
            qs = qs.filter(matter_id=matter)
        return qs
