from django import forms


class SummaryAdoptionForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    expected_content_sha256 = forms.RegexField(
        regex=r'\A[0-9a-f]{64}\Z', widget=forms.HiddenInput,
    )
