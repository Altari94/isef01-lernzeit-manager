from django import forms
from .models import Lernziel


class LernzielForm(forms.ModelForm):
    """
    Formular für UC01: Lernziele festlegen.
    Prüft die Mindestangaben gemäß AK.01.1 und AK.01.5.
    """

    modulname = forms.CharField(
        required=True,
        error_messages={
            "required": "Bitte gib einen Modulnamen ein.",
        },
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "z. B. Softwaretechnik",
        }),
    )

    workload = forms.IntegerField(
        required=True,
        error_messages={
            "required": "Bitte gib den Workload an.",
            "invalid": "Bitte gib eine gültige Zahl ein.",
        },
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "z. B. 120",
        }),
    )

    class Meta:
        model = Lernziel
        fields = [
            "modulname",
            "workload",
            "zieltyp",
            "pruefungsdatum",
        ]

        widgets = {
            "zieltyp": forms.Select(attrs={
                "class": "form-select",
            }),
            "pruefungsdatum": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
            }),
        }

    def clean_workload(self):
        workload = self.cleaned_data.get("workload")

        if workload is not None and workload <= 0:
            raise forms.ValidationError("Der Workload muss größer als 0 sein.")

        return workload