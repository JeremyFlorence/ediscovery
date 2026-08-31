from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from audit.services import record
from .forms import FirmUserChangeForm, FirmUserCreationForm

User = get_user_model()


class FirmAdminRequired(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_firm_admin


class UserListView(FirmAdminRequired, ListView):
    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "users"


class UserCreateView(FirmAdminRequired, CreateView):
    model = User
    form_class = FirmUserCreationForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.request, "user.create", self.object, {"role": self.object.role})
        messages.success(self.request, f"Created user {self.object.username}.")
        return response


class UserUpdateView(FirmAdminRequired, UpdateView):
    model = User
    form_class = FirmUserChangeForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        record(self.request, "user.update", self.object, {"changed": list(form.changed_data)})
        messages.success(self.request, f"Updated user {self.object.username}.")
        return response


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    model = User
    fields = ("first_name", "last_name", "email", "title", "bar_number")
    template_name = "accounts/profile.html"
    success_url = reverse_lazy("accounts:profile")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "Profile updated.")
        return super().form_valid(form)
