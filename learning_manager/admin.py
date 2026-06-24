from django.contrib import admin
from .models import Grobplanung, LernzeitSession, Lernziel, Zwischenziel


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


@admin.register(Zwischenziel)
class ZwischenzielAdmin(admin.ModelAdmin):
    list_display = (
        "beschreibung",
        "lernziel",
        "zieldatum",
        "kalenderwoche",
        "geplante_stunden",
        "status",
        "erstellt_am",
        "aktualisiert_am",
    )


@admin.register(LernzeitSession)
class LernzeitSessionAdmin(admin.ModelAdmin):
    list_display = (
        "lernziel",
        "startzeit",
        "endzeit",
        "dauer_sekunden",
        "erstellt_am",
    )
