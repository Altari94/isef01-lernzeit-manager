from django import forms
from .models import Lernziel


class LernzielForm(forms.ModelForm):
    """
    Formular für UC01: Lernziele festlegen.
    Verarbeitet die Eingaben für ein neues Lernziel.
    """

    class Meta:
        model = Lernziel
        fields = [
            "modulname",
            "workload",
            "zieltyp",
            "pruefungsdatum",
        ]

        widgets = {
            "modulname": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "z. B. Softwaretechnik",
            }),
            "workload": forms.NumberInput(attrs={
                "class": "form-control",
                "placeholder": "z. B. 120",
            }),
            "zieltyp": forms.Select(attrs={
                "class": "form-select",
            }),
            "pruefungsdatum": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
        }