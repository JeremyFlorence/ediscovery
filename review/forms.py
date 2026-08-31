from django import forms

from .models import DocumentReview, ReviewAssignment, Tag


class DocumentReviewForm(forms.ModelForm):
    class Meta:
        model = DocumentReview
        fields = [
            "responsiveness", "privilege", "privilege_basis",
            "confidentiality", "key_document", "notes",
        ]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class TagForm(forms.ModelForm):
    class Meta:
        model = Tag
        fields = ["name", "kind", "color", "description"]
        widgets = {"color": forms.TextInput(attrs={"type": "color"})}


class AssignmentForm(forms.ModelForm):
    class Meta:
        model = ReviewAssignment
        fields = ["name", "assignee", "note"]
        widgets = {"note": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, matter=None, **kwargs):
        super().__init__(*args, **kwargs)
        if matter is not None:
            self.fields["assignee"].queryset = self.fields["assignee"].queryset.filter(
                matter_memberships__matter=matter
            ).distinct()


class BulkActionForm(forms.Form):
    ACTIONS = [
        ("responsiveness", "Set responsiveness"),
        ("privilege", "Set privilege"),
        ("confidentiality", "Set confidentiality"),
        ("key", "Mark as key document"),
        ("add_tag", "Add tag"),
        ("remove_tag", "Remove tag"),
        ("assign", "Add to assignment"),
    ]
    action = forms.ChoiceField(choices=ACTIONS)
    value = forms.CharField(required=False)
    document_ids = forms.CharField(widget=forms.HiddenInput)
