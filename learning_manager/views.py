from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import LernzielForm
from .models import Grobplanung, Lernziel


PLANUNGSMONATE = [
    ("jan", "Jan"),
    ("feb", "Feb"),
    ("maer", "Mär"),
    ("apr", "Apr"),
    ("mai", "Mai"),
    ("jun", "Jun"),
]


def lernziele(request):
    """
    UC01: Lernziele festlegen.

    Verarbeitet neue Lernziele und stellt gespeicherte Lernziele
    für die Lernzielübersicht bereit.
    """
    if request.method == "POST":
        form = LernzielForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("lernziele")
    else:
        form = LernzielForm()

    lernziele_liste = Lernziel.objects.order_by("-erstellt_am")

    return render(
        request,
        "learning_manager/lernziele.html",
        {
            "form": form,
            "lernziele": lernziele_liste,
        },
    )


def planung(request):
    lernziele_liste = list(Lernziel.objects.order_by("-erstellt_am"))
    ausgewaehltes_lernziel = None
    ausgewaehlte_id = request.GET.get("lernziel")

    if request.method == "POST":
        ausgewaehlte_id = request.POST.get("lernziel_id")

        try:
            ausgewaehltes_lernziel = Lernziel.objects.get(pk=int(ausgewaehlte_id))
        except (Lernziel.DoesNotExist, TypeError, ValueError):
            ausgewaehltes_lernziel = None

        if ausgewaehltes_lernziel:
            for feldname, monatsname in PLANUNGSMONATE:
                stundenwert = request.POST.get(feldname)
                if stundenwert == "":
                    continue

                Grobplanung.objects.update_or_create(
                    lernziel=ausgewaehltes_lernziel,
                    monat=monatsname,
                    defaults={"geplante_stunden": int(stundenwert)},
                )

            return redirect(f"{reverse('planung')}?lernziel={ausgewaehltes_lernziel.id}&gespeichert=1")

    if lernziele_liste:
        if ausgewaehlte_id:
            try:
                ausgewaehltes_lernziel = next(
                    lernziel for lernziel in lernziele_liste
                    if lernziel.pk == int(ausgewaehlte_id)
                )
            except (StopIteration, ValueError):
                ausgewaehltes_lernziel = lernziele_liste[0]
        else:
            ausgewaehltes_lernziel = lernziele_liste[0]

    monatswerte = {feldname: "" for feldname, _ in PLANUNGSMONATE}
    if ausgewaehltes_lernziel:
        gespeicherte_grobplanungen = {
            eintrag.monat: eintrag.geplante_stunden
            for eintrag in ausgewaehltes_lernziel.grobplanungen.all()
        }
        for feldname, monatsname in PLANUNGSMONATE:
            if monatsname in gespeicherte_grobplanungen:
                monatswerte[feldname] = gespeicherte_grobplanungen[monatsname]

    return render(
        request,
        "learning_manager/planung.html",
        {
            "lernziele": lernziele_liste,
            "ausgewaehltes_lernziel": ausgewaehltes_lernziel,
            "monatswerte": monatswerte,
            "grobplanung_gespeichert": request.GET.get("gespeichert") == "1",
        },
    )
