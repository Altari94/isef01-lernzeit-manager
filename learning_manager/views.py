"""
Views für die Lernziel-Komponente.

Enthält die Verarbeitung von UC01: Lernziele festlegen.
"""

from django.shortcuts import render, redirect
from django.contrib import messages
from .models import Lernziel


def lernziele(request):
    """
    Zeigt die Lernziele-Seite und verarbeitet das Erstellen neuer Lernziele.

    Akzeptanzkriterien:
    - AK.01.1: Ein Lernziel gilt als angelegt, wenn Modulname und Workload erfasst wurden.
    - AK.01.2: Ein Lernziel gilt als vollständig beschrieben, wenn zusätzlich ein
               Prüfungsdatum und ein Zieltyp hinterlegt sind.
    - AK.01.3: Nach dem Speichern ist das Lernziel in der Lernzielübersicht sichtbar.
    - AK.01.5: Ein Lernziel ohne notwendige Mindestangaben wird nicht als Lernziel gespeichert.
    """

    if request.method == "POST":
        modulname = (request.POST.get("modulname") or "").strip()
        workload_str = (request.POST.get("workload") or "").strip()
        zieltyp = (request.POST.get("zieltyp") or "").strip()
        pruefungsdatum = (request.POST.get("pruefungsdatum") or "").strip()
        notizen = (request.POST.get("notizen") or "").strip()

        errors = []

        # AK.01.5: Ein Lernziel ohne notwendige Mindestangaben wird nicht gespeichert.
        # AK.01.1: Mindestens Modulname und Workload erforderlich.
        if not modulname:
            errors.append("AK.01.1: Modulname ist erforderlich (Mindestangabe).")

        if not workload_str:
            errors.append("AK.01.1: Workload ist erforderlich (Mindestangabe).")
        else:
            try:
                workload = int(workload_str)
                if workload <= 0:
                    errors.append("AK.01.1: Workload muss eine positive Zahl sein.")
            except ValueError:
                errors.append("AK.01.1: Workload muss eine ganze Zahl sein.")
                workload = None

        # Vorbereitung für Vollständigkeitsprüfung
        ist_vollstaendig = (
            not errors
            and bool(modulname)
            and workload is not None
            and bool(zieltyp)
            and bool(pruefungsdatum)
        )

        if not errors:
            try:
                lernziel = Lernziel(
                    modulname=modulname,
                    workload=workload,
                    zieltyp=zieltyp if zieltyp else "",
                    pruefungsdatum=pruefungsdatum if pruefungsdatum else None,
                    notizen=notizen
                )
                lernziel.save()

                # AK.01.3: Bestätigung und Sichtbarmachung
                status_msg = "vollständig" if lernziel.ist_vollstaendig() else "angelegt (unvollständig)"
                messages.success(
                    request,
                    f"Lernziel '{lernziel.modulname}' erfolgreich {status_msg}. "
                    f"(AK.01.3: Sichtbar in der Übersicht)"
                )
                return redirect("lernziele")
            except Exception as e:
                errors.append(f"Fehler beim Speichern: {str(e)}")

        if errors:
            for error in errors:
                messages.error(request, error)

    # AK.01.3: Lernzielübersicht anzeigen
    lernziele_list = Lernziel.objects.all()

    context = {
        "lernziele": lernziele_list,
    }

    return render(request, "learning_manager/lernziele.html", context)

