from django import forms

from .models import SavedSearch


class SaveSearchForm(forms.ModelForm):
    class Meta:
        model = SavedSearch
        fields = ["name", "shared"]
