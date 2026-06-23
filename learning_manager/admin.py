from django.contrib import admin
from .models import Lernziel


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

