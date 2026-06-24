from datetime import date

from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import LernzielForm
from .models import Grobplanung, Lernziel


PLANUNGSFELDER = ["jan", "feb", "maer", "apr", "mai", "jun"]
MONATSNAMEN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]


def verschiebe_monat(jahr, monat, delta):
    gesamtmonate = jahr * 12 + (monat - 1) + delta
    neues_jahr = gesamtmonate // 12
    neuer_monat = gesamtmonate % 12 + 1
    return neues_jahr, neuer_monat


def ermittle_planungsmonate(lernziel):
    if lernziel and lernziel.pruefungsdatum:
        zieljahr = lernziel.pruefungsdatum.year
        zielmonat = lernziel.pruefungsdatum.month
        startjahr, startmonat = verschiebe_monat(zieljahr, zielmonat, -5)
    else:
        startdatum = lernziel.planungsbeginn if lernziel and lernziel.planungsbeginn else date.today()
        startjahr = startdatum.year
        startmonat = startdatum.month

    monate = []
    jahr = startjahr
    monat = startmonat

    for feldname in PLANUNGSFELDER:
        monate.append(
            {
                "feldname": feldname,
                "anzeige": MONATSNAMEN[monat - 1],
                "speicherwert": f"{MONATSNAMEN[monat - 1]} {jahr}",
            }
        )
        monat += 1
        if monat > 12:
            monat = 1
            jahr += 1

    return monate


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
    verplante_stunden = 0
    workload = None
    planungsstatus = None
    planungsmonate = ermittle_planungsmonate(None)

    if request.method == "POST":
        ausgewaehlte_id = request.POST.get("lernziel_id")

        try:
            ausgewaehltes_lernziel = Lernziel.objects.get(pk=int(ausgewaehlte_id))
        except (Lernziel.DoesNotExist, TypeError, ValueError):
            ausgewaehltes_lernziel = None

        if ausgewaehltes_lernziel:
            planungsmonate = ermittle_planungsmonate(ausgewaehltes_lernziel)
            for monatseintrag in planungsmonate:
                stundenwert = request.POST.get(monatseintrag["feldname"])
                if stundenwert == "":
                    stundenwert = 0

                Grobplanung.objects.update_or_create(
                    lernziel=ausgewaehltes_lernziel,
                    monat=monatseintrag["speicherwert"],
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

    monatswerte = {feldname: 0 for feldname in PLANUNGSFELDER}
    monatskarten = []
    if ausgewaehltes_lernziel:
        planungsmonate = ermittle_planungsmonate(ausgewaehltes_lernziel)
        workload = ausgewaehltes_lernziel.workload
        gespeicherte_grobplanungen = {
            eintrag.monat: eintrag.geplante_stunden
            for eintrag in ausgewaehltes_lernziel.grobplanungen.all()
        }
        for monatseintrag in planungsmonate:
            feldname = monatseintrag["feldname"]
            speicherwert = monatseintrag["speicherwert"]
            if speicherwert in gespeicherte_grobplanungen:
                monatswerte[feldname] = gespeicherte_grobplanungen[speicherwert]
            verplante_stunden += int(monatswerte[feldname])

        if verplante_stunden == workload:
            planungsstatus = "vollständig"
        elif verplante_stunden < workload:
            planungsstatus = "offen"
        else:
            planungsstatus = "überplant"

    monatskarten = [
        {
            "feldname": monatseintrag["feldname"],
            "monatsname": monatseintrag["anzeige"],
            "wert": monatswerte[monatseintrag["feldname"]],
        }
        for monatseintrag in planungsmonate
    ]

    return render(
        request,
        "learning_manager/planung.html",
        {
            "lernziele": lernziele_liste,
            "ausgewaehltes_lernziel": ausgewaehltes_lernziel,
            "monatskarten": monatskarten,
            "grobplanung_gespeichert": request.GET.get("gespeichert") == "1",
            "verplante_stunden": verplante_stunden,
            "workload": workload,
            "planungsstatus": planungsstatus,
        },
    )
