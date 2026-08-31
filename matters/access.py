"""Reusable access-control mixins keyed on a Matter in the URL kwargs."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from .models import Matter


class MatterAccessMixin(LoginRequiredMixin):
    """Loads ``self.matter`` from ``matter_pk`` (or ``pk``) and checks access."""

    matter_url_kwarg = "matter_pk"
    require_manage = False
    require_review = False

    def dispatch(self, request, *args, **kwargs):
        lookup = kwargs.get(self.matter_url_kwarg) or kwargs.get("pk")
        self.matter = get_object_or_404(Matter, pk=lookup)
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        if not self.matter.user_can_access(request.user):
            raise PermissionDenied("You do not have access to this matter.")
        if self.require_manage and not self.matter.user_can_manage(request.user):
            raise PermissionDenied("You cannot manage this matter.")
        if self.require_review and not self.matter.user_can_review(request.user):
            raise PermissionDenied("You have read-only access to this matter.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["matter"] = self.matter
        ctx["matter_access_level"] = self.matter.access_level_for(self.request.user)
        ctx["can_manage_matter"] = self.matter.user_can_manage(self.request.user)
        ctx["can_review_matter"] = self.matter.user_can_review(self.request.user)
        return ctx
