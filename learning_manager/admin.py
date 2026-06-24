from django.contrib import admin
from .models import Grobplanung, Lernziel


@admin.register(Lernziel)
class LernzielAdmin(admin.ModelAdmin):
    list_display = (
        "modulname",
        "workload",
        "zieltyp",
        "pruefungsdatum",
        "status",
        "vollstaendig",
        "erstellt_am",
        "planungsbeginn",
        "planungsende",
    )


@admin.register(Grobplanung)
class GrobplanungAdmin(admin.ModelAdmin):
    list_display = (
        "lernziel",
        "monat",
        "geplante_stunden",
        "erstellt_am",
        "aktualisiert_am",
    )
