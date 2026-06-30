import re

from django import forms
from .models import Lernziel, Zwischenziel


VIERSTELLIGES_JAHR_DATUMSMUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VIERSTELLIGES_JAHR_FEHLER = "Bitte gib ein gültiges Datum mit vierstelliger Jahreszahl ein."


class VierstelligesJahrDateField(forms.DateField):
    def clean(self, value):
        if isinstance(value, str) and value not in self.empty_values:
            if not VIERSTELLIGES_JAHR_DATUMSMUSTER.fullmatch(value):
                raise forms.ValidationError(VIERSTELLIGES_JAHR_FEHLER)

        return super().clean(value)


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

    zieltyp = forms.ChoiceField(
        required=False,
        choices=[("", "Bitte wählen (optional)")] + Lernziel.ZIELTYP_CHOICES,
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    pruefungsdatum = VierstelligesJahrDateField(
        required=False,
        widget=forms.DateInput(attrs={
            "class": "form-control",
            "type": "date",
            "max": "9999-12-31",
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

    def clean_workload(self):
        workload = self.cleaned_data.get("workload")

        if workload is not None and workload <= 0:
            raise forms.ValidationError("Der Workload muss größer als 0 sein.")

        return workload


class ZwischenzielForm(forms.ModelForm):
    beschreibung = forms.CharField(
        required=True,
        error_messages={
            "required": "Bitte gib eine Beschreibung ein.",
        },
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "z. B. Kapitel 7 lesen",
        }),
    )

    zieldatum = VierstelligesJahrDateField(
        required=True,
        error_messages={
            "required": "Bitte gib ein Zieldatum ein.",
        },
        widget=forms.DateInput(attrs={
            "class": "form-control",
            "type": "date",
            "max": "9999-12-31",
        }),
    )

    geplante_stunden = forms.IntegerField(
        required=True,
        error_messages={
            "required": "Bitte gib geplante Stunden an.",
            "invalid": "Bitte gib eine gültige Zahl ein.",
        },
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "z. B. 4",
            "min": "0",
            "step": "1",
        }),
    )

    status = forms.ChoiceField(
        required=False,
        choices=Zwischenziel.STATUS_CHOICES,
        initial=Zwischenziel.STATUS_OFFEN,
        widget=forms.Select(attrs={
            "class": "form-select",
        }),
    )

    class Meta:
        model = Zwischenziel
        fields = [
            "beschreibung",
            "zieldatum",
            "geplante_stunden",
            "status",
        ]

    def clean_geplante_stunden(self):
        geplante_stunden = self.cleaned_data.get("geplante_stunden")

        if geplante_stunden is not None and geplante_stunden <= 0:
            raise forms.ValidationError("Die geplanten Stunden müssen größer als 0 sein.")

        return geplante_stunden

    def clean_status(self):
        return self.cleaned_data.get("status") or Zwischenziel.STATUS_OFFEN
