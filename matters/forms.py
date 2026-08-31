from django import forms

from .models import Custodian, Matter, MatterMembership


class MatterForm(forms.ModelForm):
    class Meta:
        model = Matter
        fields = ["number", "name", "client_name", "description", "status", "lead", "date_opened", "date_closed"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "date_opened": forms.DateInput(attrs={"type": "date"}),
            "date_closed": forms.DateInput(attrs={"type": "date"}),
        }


class MatterMembershipForm(forms.ModelForm):
    class Meta:
        model = MatterMembership
        fields = ["user", "access_level"]

    def __init__(self, *args, matter=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.matter = matter
        if matter is not None:
            existing = matter.memberships.values_list("user_id", flat=True)
            self.fields["user"].queryset = self.fields["user"].queryset.exclude(id__in=existing).filter(
                is_active=True
            )

    def clean(self):
        cleaned = super().clean()
        if self.matter and cleaned.get("user"):
            if self.matter.memberships.filter(user=cleaned["user"]).exists():
                raise forms.ValidationError("That user is already on this matter.")
        return cleaned


class CustodianForm(forms.ModelForm):
    class Meta:
        model = Custodian
        fields = ["name", "email", "title", "department", "employment_status", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}
