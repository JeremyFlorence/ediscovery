from django import forms


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            if not data:
                if self.required:
                    raise forms.ValidationError(self.error_messages["required"], code="required")
                return []
            return [single(d, initial) for d in data]
        return [single(data, initial)]


class UploadForm(forms.Form):
    files = MultipleFileField(label="Files")
    note = forms.CharField(max_length=255, required=False)

    def __init__(self, *args, matter=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["custodian"] = forms.ModelChoiceField(
            queryset=matter.custodians.all() if matter else None,
            required=False,
            help_text="Applied to every file in this load.",
        )
