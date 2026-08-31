from django import forms

from .models import LegalHold


class LegalHoldForm(forms.ModelForm):
    class Meta:
        model = LegalHold
        fields = ["name", "scope", "instructions"]
        widgets = {
            "scope": forms.Textarea(attrs={"rows": 4}),
            "instructions": forms.Textarea(attrs={"rows": 4}),
        }


class AddCustodiansForm(forms.Form):
    custodians = forms.ModelMultipleChoiceField(
        queryset=None, widget=forms.CheckboxSelectMultiple, required=True
    )

    def __init__(self, *args, hold=None, **kwargs):
        super().__init__(*args, **kwargs)
        already = hold.notices.values_list("custodian_id", flat=True)
        self.fields["custodians"].queryset = hold.matter.custodians.exclude(id__in=already)


class AcknowledgeForm(forms.Form):
    full_name = forms.CharField(label="Type your full name to acknowledge", max_length=200)
    confirm = forms.BooleanField(
        label="I have read the preservation instructions and will comply."
    )
