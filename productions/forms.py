from django import forms

from .models import Production


class ProductionForm(forms.ModelForm):
    class Meta:
        model = Production
        fields = [
            "name", "description", "bates_prefix", "bates_padding",
            "bates_start", "recipient", "confidentiality_note",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def clean_bates_prefix(self):
        return self.cleaned_data["bates_prefix"].strip().upper()
