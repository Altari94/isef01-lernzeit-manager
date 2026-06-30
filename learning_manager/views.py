from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from io import StringIO
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.contrib import messages
from django.core.management import call_command
from django.db.models import Sum
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.http import url_has_allowed_host_and_scheme
from django.urls import reverse

from .forms import LernzielForm, ZwischenzielForm
from .models import Grobplanung, LernzeitSession, Lernziel, Zwischenziel


PLANUNGSFELDER = ["jan", "feb", "maer", "apr", "mai", "jun"]
MONATSNAMEN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
PRUEFUNGSDATUM_AUSSERHALB_PLANUNG_HINWEIS = (
    "Das Prüfungsdatum liegt außerhalb des aktuellen 6-Monats-Planungszeitraums. "
    "Das Lernziel wurde gespeichert; die konkrete Planung bleibt zunächst auf die nächsten "
    "6 Monate begrenzt."
)
ERINNERUNGS_PRIORITAETEN = {
    "deadline": 1,
    "inaktivitaet": 2,
    "geplante_lernzeit": 3,
    "offenes_lernziel": 4,
}


def dashboard(request):
    lernziele_liste = list(Lernziel.objects.order_by("-erstellt_am"))
    heute = timezone.localdate()
    jetzt = timezone.now()
    aktueller_monat = f"{MONATSNAMEN[heute.month - 1]} {heute.year}"
    deadline_grenze = heute + timedelta(days=7)
    erinnerungen = []
    letzte_lernzeit_session = LernzeitSession.objects.order_by("-endzeit", "-id").first()
    lernziel_ids = [lernziel.id for lernziel in lernziele_liste]
    aktuelle_monatsplanung = dict(
        Grobplanung.objects.filter(lernziel_id__in=lernziel_ids, monat=aktueller_monat)
        .values_list("lernziel_id", "geplante_stunden")
    )
    summen = _reichere_lernziele_mit_lernzeiten_an(lernziele_liste)

    for lernziel in lernziele_liste:
        if lernziel.geplante_lernzeit_stunden > 0:
            lernziel.fortschritt_prozent = min(
                (lernziel.erfasste_lernzeit_stunden / lernziel.geplante_lernzeit_stunden) * 100,
                100,
            )
        else:
            lernziel.fortschritt_prozent = 0
        lernziel.fortschritt_prozent_anzeige = f"{lernziel.fortschritt_prozent:.2f} %"

        if lernziel.pruefungsdatum and heute <= lernziel.pruefungsdatum <= deadline_grenze:
            erinnerungen.append(
                {
                    "typ": "deadline",
                    "prioritaet": ERINNERUNGS_PRIORITAETEN["deadline"],
                    "text": (
                        f'Erinnerung: Das Lernziel "{lernziel.modulname}" hat am '
                        f'{lernziel.pruefungsdatum.strftime("%d.%m.%Y")} eine Prüfung. '
                        "Bitte plane jetzt gezielt deine Vorbereitung ein."
                    ),
                }
            )

        if lernziel.status in {Lernziel.STATUS_OFFEN, Lernziel.STATUS_IN_BEARBEITUNG}:
            erinnerungen.append(
                {
                    "typ": "offenes_lernziel",
                    "prioritaet": ERINNERUNGS_PRIORITAETEN["offenes_lernziel"],
                    "text": (
                        f'Erinnerung: Das Lernziel "{lernziel.modulname}" hat den Status '
                        f'"{lernziel.get_status_display()}". Bearbeite dieses Lernziel weiter.'
                    ),
                }
            )

        geplante_stunden_im_aktuellen_monat = aktuelle_monatsplanung.get(lernziel.id)
        if geplante_stunden_im_aktuellen_monat:
            erinnerungen.append(
                {
                    "typ": "geplante_lernzeit",
                    "prioritaet": ERINNERUNGS_PRIORITAETEN["geplante_lernzeit"],
                    "text": (
                        f'Erinnerung: Für das Lernziel "{lernziel.modulname}" sind im aktuellen Monat '
                        f"{geplante_stunden_im_aktuellen_monat} h Lernzeit geplant. "
                        "Plane dafür konkrete Lerneinheiten ein."
                    ),
                }
            )

    if letzte_lernzeit_session is None:
        erinnerungen.append(
            {
                "typ": "inaktivitaet",
                "prioritaet": ERINNERUNGS_PRIORITAETEN["inaktivitaet"],
                "text": (
                    "Erinnerung: Du hast noch keine Lernzeit erfasst. "
                    "Plane eine neue Lerneinheit."
                ),
            }
        )
    elif letzte_lernzeit_session.endzeit <= jetzt - timedelta(hours=24):
        erinnerungen.append(
            {
                "typ": "inaktivitaet",
                "prioritaet": ERINNERUNGS_PRIORITAETEN["inaktivitaet"],
                "text": (
                    "Erinnerung: Du hast seit mehr als 24 Stunden keine Lernzeit erfasst. "
                    "Plane eine neue Lerneinheit."
                ),
            }
        )

    erinnerungen.sort(key=lambda erinnerung: erinnerung["prioritaet"])

    return render(
        request,
        "learning_manager/dashboard.html",
        {
            "erinnerungen": erinnerungen,
            "lernziele": lernziele_liste,
            "dashboard_summen": summen,
        },
    )


@require_POST
def demodaten_laden(request):
    call_command("seed_demo_data", reset=True, stdout=StringIO())
    messages.success(request, "Demodaten wurden erfolgreich neu geladen.")

    return redirect("dashboard")


@require_POST
def alle_daten_loeschen(request):
    call_command("clear_demo_data", stdout=StringIO())
    messages.success(request, "Alle Anwendungsdaten wurden erfolgreich gelöscht.")

    return redirect("dashboard")


def auswertung(request):
    lernziele_liste = list(Lernziel.objects.order_by("-erstellt_am"))
    summen = _reichere_lernziele_mit_lernzeiten_an(lernziele_liste)
    chart_daten = {
        "labels": [lernziel.modulname for lernziel in lernziele_liste],
        "soll_stunden": [lernziel.geplante_lernzeit_stunden for lernziel in lernziele_liste],
        "ist_stunden": [round(lernziel.erfasste_lernzeit_stunden, 2) for lernziel in lernziele_liste],
    }
    kpi_karten = [
        {
            "titel": "Gesamt Lernzeit",
            "wert": f'{summen["erfasste_stunden"]:.2f} h',
            "detail": f'von {summen["geplante_stunden"]} h geplanter Lernzeit',
            "akzentklasse": "auswertung-kpi-card-primary",
        },
        {
            "titel": "Zielerreichung",
            "wert": "-- %",
            "detail": "Platzhalter - zukünftige Erweiterung",
            "akzentklasse": "auswertung-kpi-card-info",
        },
        {
            "titel": "Meilensteine",
            "wert": "-- / --",
            "detail": "Platzhalter - zukünftige Erweiterung",
            "akzentklasse": "auswertung-kpi-card-success",
        },
        {
            "titel": "Streak",
            "wert": "-- d",
            "detail": "Platzhalter - zukünftige Erweiterung",
            "akzentklasse": "auswertung-kpi-card-warning",
        },
    ]

    return render(
        request,
        "learning_manager/auswertung.html",
        {
            "kpi_karten": kpi_karten,
            "auswertung_lernziele": lernziele_liste,
            "auswertung_summen": summen,
            "auswertung_chart_daten": chart_daten,
        },
    )


def _reichere_lernziele_mit_lernzeiten_an(lernziele_liste):
    lernziel_ids = [lernziel.id for lernziel in lernziele_liste]
    geplante_lernzeiten = dict(
        Grobplanung.objects.filter(lernziel_id__in=lernziel_ids)
        .values("lernziel_id")
        .annotate(gesamt=Sum("geplante_stunden"))
        .values_list("lernziel_id", "gesamt")
    )
    erfasste_lernzeiten = dict(
        LernzeitSession.objects.filter(lernziel_id__in=lernziel_ids)
        .values("lernziel_id")
        .annotate(gesamt=Sum("dauer_sekunden"))
        .values_list("lernziel_id", "gesamt")
    )

    gesamt_geplante_stunden = 0
    gesamt_erfasste_sekunden = 0
    max_erfasste_stunden = 0

    for lernziel in lernziele_liste:
        lernziel.geplante_lernzeit_stunden = geplante_lernzeiten.get(lernziel.id) or 0
        lernziel.geplante_lernzeit_stunden_anzeige = f"{lernziel.geplante_lernzeit_stunden} h"

        gesamt_sekunden = erfasste_lernzeiten.get(lernziel.id) or 0
        lernziel.erfasste_lernzeit_sekunden = gesamt_sekunden
        lernziel.erfasste_lernzeit_stunden = gesamt_sekunden / 3600
        lernziel.erfasste_lernzeit_stunden_anzeige = f"{lernziel.erfasste_lernzeit_stunden:.2f} h"
        lernziel.abweichung_stunden = lernziel.erfasste_lernzeit_stunden - lernziel.geplante_lernzeit_stunden
        lernziel.abweichung_stunden_anzeige = f"{lernziel.abweichung_stunden:+.2f} h"
        if lernziel.geplante_lernzeit_stunden > 0:
            lernziel.abweichung_prozent = (
                lernziel.abweichung_stunden / lernziel.geplante_lernzeit_stunden
            ) * 100
            lernziel.abweichung_prozent_anzeige = f"{lernziel.abweichung_prozent:+.2f} %"
            if lernziel.erfasste_lernzeit_stunden == lernziel.geplante_lernzeit_stunden:
                lernziel.planungsstand = "im_plan"
                lernziel.planungsstand_anzeige = "Im Plan"
                lernziel.planungsstand_badge = "bg-success"
            elif lernziel.erfasste_lernzeit_stunden < lernziel.geplante_lernzeit_stunden:
                lernziel.planungsstand = "hinter_planung"
                lernziel.planungsstand_anzeige = "Hinter Planung"
                lernziel.planungsstand_badge = "bg-warning text-dark"
            else:
                lernziel.planungsstand = "ueber_planung"
                lernziel.planungsstand_anzeige = "\u00dcber Planung"
                lernziel.planungsstand_badge = "bg-info text-dark"
        else:
            lernziel.abweichung_prozent = None
            lernziel.abweichung_prozent_anzeige = "Keine Planung"
            lernziel.planungsstand = "keine_planung"
            lernziel.planungsstand_anzeige = "Keine Planung"
            lernziel.planungsstand_badge = "bg-secondary"

        gesamt_geplante_stunden += lernziel.geplante_lernzeit_stunden
        gesamt_erfasste_sekunden += gesamt_sekunden
        max_erfasste_stunden = max(max_erfasste_stunden, lernziel.erfasste_lernzeit_stunden)

    for lernziel in lernziele_liste:
        if max_erfasste_stunden > 0:
            lernziel.erfasste_lernzeit_balkenbreite = (
                lernziel.erfasste_lernzeit_stunden / max_erfasste_stunden
            ) * 100
        else:
            lernziel.erfasste_lernzeit_balkenbreite = 0
        lernziel.erfasste_lernzeit_balkenklasse = (
            "auswertung-bar-fill-success"
            if lernziel.planungsstand == "im_plan"
            else "auswertung-bar-fill"
        )

    return {
        "geplante_stunden": gesamt_geplante_stunden,
        "erfasste_sekunden": gesamt_erfasste_sekunden,
        "erfasste_stunden": gesamt_erfasste_sekunden / 3600,
    }


def _sicheres_redirect_ziel(request, ziel):
    if ziel and url_has_allowed_host_and_scheme(
        ziel,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return ziel

    return reverse("lernziele")


def _redirect_mit_query_parametern(redirect_ziel, parameter):
    teile = urlsplit(redirect_ziel)
    query_parameter = dict(parse_qsl(teile.query, keep_blank_values=True))
    query_parameter.update(parameter)
    neue_query = urlencode(query_parameter)
    return urlunsplit((teile.scheme, teile.netloc, teile.path, neue_query, teile.fragment))


def pruefungsdatum_liegt_ausserhalb_planungszeitraum(lernziel):
    return (
        lernziel.pruefungsdatum is not None
        and lernziel.planungsende is not None
        and lernziel.pruefungsdatum > lernziel.planungsende
    )


def ermittle_planungsmonate(lernziel):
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
                "jahr": jahr,
                "monat_nummer": monat,
            }
        )
        monat += 1
        if monat > 12:
            monat = 1
            jahr += 1

    return monate


def stundenwert_fuer_anzeige(wert):
    try:
        stundenwert = int(wert)
    except (TypeError, ValueError):
        return 0

    return max(stundenwert, 0)


def ermittle_detailplanungsmonat(lernziel, monat_wert=None, jahr_wert=None):
    startdatum = lernziel.planungsbeginn if lernziel and lernziel.planungsbeginn else date.today()
    fallback = date(startdatum.year, startdatum.month, 1)

    try:
        return date(int(jahr_wert), int(monat_wert), 1)
    except (TypeError, ValueError):
        return fallback


def ermittle_detailplanung(lernziel, erster_monatstag=None):
    if erster_monatstag is None:
        erster_monatstag = ermittle_detailplanungsmonat(lernziel)

    letzter_tag = monthrange(erster_monatstag.year, erster_monatstag.month)[1]

    kalenderwochen = []
    bekannte_wochen = set()
    for tag in range(1, letzter_tag + 1):
        kalenderwoche = date(erster_monatstag.year, erster_monatstag.month, tag).isocalendar().week
        if kalenderwoche not in bekannte_wochen:
            bekannte_wochen.add(kalenderwoche)
            kalenderwochen.append(kalenderwoche)

    gruppierte_zwischenziele = defaultdict(list)
    if lernziel:
        zwischenziele = Zwischenziel.objects.filter(
            lernziel=lernziel,
            zieldatum__year=erster_monatstag.year,
            zieldatum__month=erster_monatstag.month,
        ).order_by("kalenderwoche", "zieldatum", "erstellt_am")

        for zwischenziel in zwischenziele:
            gruppierte_zwischenziele[zwischenziel.kalenderwoche].append(zwischenziel)

    return {
        "monatstitel": f"{MONATSNAMEN[erster_monatstag.month - 1]} {erster_monatstag.year}",
        "monat": erster_monatstag.month,
        "jahr": erster_monatstag.year,
        "karten": [
            {
                "kalenderwoche": kalenderwoche,
                "zwischenziele": gruppierte_zwischenziele.get(kalenderwoche, []),
            }
            for kalenderwoche in kalenderwochen
        ],
    }


def detailplanung_redirect_parameter(post_daten, erster_monatstag):
    if post_daten.get("month") and post_daten.get("year"):
        return {
            "month": erster_monatstag.month,
            "year": erster_monatstag.year,
        }

    return {}


def lernziele(request):
    """
    UC01: Lernziele festlegen.

    Verarbeitet neue Lernziele und stellt gespeicherte Lernziele
    für die Lernzielübersicht bereit.
    """
    form = LernzielForm()

    if request.method == "POST":
        if request.POST.get("formular_typ") == "status":
            try:
                lernziel = Lernziel.objects.get(pk=int(request.POST.get("lernziel_id")))
            except (Lernziel.DoesNotExist, TypeError, ValueError):
                return redirect("lernziele")

            neuer_status = request.POST.get("status")
            erlaubte_statuswerte = {status for status, _ in Lernziel.STATUS_CHOICES}

            if neuer_status in erlaubte_statuswerte:
                lernziel.status = neuer_status
                lernziel.save(update_fields=["status"])

                return redirect(
                    _redirect_mit_query_parametern(
                        reverse("lernziele"),
                        {"status_gespeichert": "1"},
                    )
                )

            return redirect("lernziele")
        else:
            form = LernzielForm(request.POST)

            if form.is_valid():
                lernziel = form.save()
                if pruefungsdatum_liegt_ausserhalb_planungszeitraum(lernziel):
                    return redirect(
                        _redirect_mit_query_parametern(
                            reverse("lernziele"),
                            {"pruefungsdatum_hinweis": "1"},
                        )
                    )
                return redirect("lernziele")

    lernziele_liste = Lernziel.objects.order_by("-erstellt_am")

    return render(
        request,
        "learning_manager/lernziele.html",
        {
            "form": form,
            "lernziele": lernziele_liste,
            "status_gespeichert": request.GET.get("status_gespeichert") == "1",
            "pruefungsdatum_hinweis": request.GET.get("pruefungsdatum_hinweis") == "1",
            "pruefungsdatum_hinweistext": PRUEFUNGSDATUM_AUSSERHALB_PLANUNG_HINWEIS,
        },
    )


def lernzeit_speichern(request):
    if request.method != "POST":
        return redirect("lernziele")

    redirect_ziel = _sicheres_redirect_ziel(request, request.POST.get("next"))
    fehler_redirect = _redirect_mit_query_parametern(
        redirect_ziel,
        {"lernzeit_fehler": "1"},
    )

    try:
        lernziel = Lernziel.objects.get(pk=int(request.POST.get("lernziel_id")))
        dauer_sekunden = int(request.POST.get("dauer_sekunden"))
    except (Lernziel.DoesNotExist, TypeError, ValueError):
        return redirect(fehler_redirect)

    if dauer_sekunden <= 0:
        return redirect(fehler_redirect)

    startzeit = parse_datetime(request.POST.get("startzeit", ""))
    endzeit = parse_datetime(request.POST.get("endzeit", ""))

    if startzeit is None or endzeit is None:
        return redirect(fehler_redirect)

    if timezone.is_naive(startzeit):
        startzeit = timezone.make_aware(startzeit, timezone.get_current_timezone())

    if timezone.is_naive(endzeit):
        endzeit = timezone.make_aware(endzeit, timezone.get_current_timezone())

    session = LernzeitSession.objects.create(
        lernziel=lernziel,
        startzeit=startzeit,
        endzeit=endzeit,
        dauer_sekunden=dauer_sekunden,
    )

    return HttpResponseRedirect(
        _redirect_mit_query_parametern(
            redirect_ziel,
            {
                "lernzeit_gespeichert": "1",
                "lernzeit_session": str(session.id),
            },
        )
    )


def planung(request):
    lernziele_liste = list(Lernziel.objects.order_by("-erstellt_am"))
    ausgewaehltes_lernziel = None
    ausgewaehlte_id = request.GET.get("lernziel")
    verplante_stunden = 0
    workload = None
    planungsstatus = None
    planungsmonate = ermittle_planungsmonate(None)
    planung_fehler = None
    monatswerte = {feldname: 0 for feldname in PLANUNGSFELDER}
    zwischenziel_form = ZwischenzielForm()
    bearbeitungsmodus = False
    zwischenziel_im_bearbeitungsmodus = None
    detailplanung = ermittle_detailplanung(None)
    detailplanung_monat = None

    if request.method == "POST":
        formular_typ = request.POST.get("formular_typ")

        if formular_typ == "zwischenziel":
            ausgewaehlte_id = request.POST.get("zwischenziel_lernziel_id") or request.POST.get("lernziel")
            zwischenziel_form = ZwischenzielForm(request.POST)

            try:
                ausgewaehltes_lernziel = Lernziel.objects.get(pk=int(ausgewaehlte_id))
            except (Lernziel.DoesNotExist, TypeError, ValueError):
                ausgewaehltes_lernziel = None
                zwischenziel_form.add_error(None, "Bitte wähle ein gültiges Lernziel aus.")

            if ausgewaehltes_lernziel and zwischenziel_form.is_valid():
                zwischenziel = zwischenziel_form.save(commit=False)
                zwischenziel.lernziel = ausgewaehltes_lernziel
                zwischenziel.save()
                detailplanung_monat = ermittle_detailplanungsmonat(
                    ausgewaehltes_lernziel,
                    request.POST.get("month"),
                    request.POST.get("year"),
                )
                redirect_parameter = {
                    "lernziel": ausgewaehltes_lernziel.id,
                    "zwischenziel_gespeichert": "1",
                }
                redirect_parameter.update(
                    detailplanung_redirect_parameter(request.POST, detailplanung_monat)
                )
                return redirect(
                    _redirect_mit_query_parametern(
                        reverse("planung"),
                        redirect_parameter,
                    )
                )
        elif formular_typ == "zwischenziel_bearbeiten":
            ausgewaehlte_id = request.POST.get("zwischenziel_lernziel_id") or request.POST.get("lernziel")
            zwischenziel_id = request.POST.get("zwischenziel_id")
            bestehendes_zwischenziel = None

            try:
                ausgewaehltes_lernziel = Lernziel.objects.get(pk=int(ausgewaehlte_id))
            except (Lernziel.DoesNotExist, TypeError, ValueError):
                ausgewaehltes_lernziel = None
                planung_fehler = "Bitte wähle ein gültiges Lernziel aus."

            if ausgewaehltes_lernziel:
                try:
                    bestehendes_zwischenziel = Zwischenziel.objects.get(
                        pk=int(zwischenziel_id),
                        lernziel=ausgewaehltes_lernziel,
                    )
                except (Zwischenziel.DoesNotExist, TypeError, ValueError):
                    planung_fehler = "Bitte wähle ein gültiges Zwischenziel aus."

            if bestehendes_zwischenziel:
                bearbeitungsmodus = True
                zwischenziel_im_bearbeitungsmodus = bestehendes_zwischenziel
                bearbeitungsformular = ZwischenzielForm(
                    request.POST,
                    instance=bestehendes_zwischenziel,
                )
                zwischenziel_form = bearbeitungsformular

                if bearbeitungsformular.is_valid():
                    aktualisiertes_zwischenziel = bearbeitungsformular.save(commit=False)
                    aktualisiertes_zwischenziel.lernziel = bestehendes_zwischenziel.lernziel
                    aktualisiertes_zwischenziel.save()
                    detailplanung_monat = ermittle_detailplanungsmonat(
                        ausgewaehltes_lernziel,
                        request.POST.get("month"),
                        request.POST.get("year"),
                    )
                    redirect_parameter = {
                        "lernziel": ausgewaehltes_lernziel.id,
                        "zwischenziel_aktualisiert": "1",
                    }
                    redirect_parameter.update(
                        detailplanung_redirect_parameter(request.POST, detailplanung_monat)
                    )
                    return redirect(
                        _redirect_mit_query_parametern(
                            reverse("planung"),
                            redirect_parameter,
                        )
                    )
        else:
            ausgewaehlte_id = request.POST.get("lernziel_id")

            try:
                ausgewaehltes_lernziel = Lernziel.objects.get(pk=int(ausgewaehlte_id))
            except (Lernziel.DoesNotExist, TypeError, ValueError):
                ausgewaehltes_lernziel = None
                planung_fehler = "Bitte wähle ein gültiges Lernziel aus."

            if ausgewaehltes_lernziel:
                planungsmonate = ermittle_planungsmonate(ausgewaehltes_lernziel)
                validierte_monatswerte = []

                for monatseintrag in planungsmonate:
                    feldname = monatseintrag["feldname"]
                    roher_wert = request.POST.get(feldname, "")
                    if roher_wert == "":
                        roher_wert = "0"

                    monatswerte[feldname] = roher_wert

                    try:
                        stundenwert = int(roher_wert)
                    except (TypeError, ValueError):
                        planung_fehler = "Bitte gib für alle Monate gültige Stundenwerte ab 0 ein."
                        continue

                    if stundenwert < 0:
                        planung_fehler = "Bitte gib für alle Monate gültige Stundenwerte ab 0 ein."
                        continue

                    validierte_monatswerte.append((monatseintrag["speicherwert"], stundenwert))

                if planung_fehler is None:
                    for speicherwert, stundenwert in validierte_monatswerte:
                        Grobplanung.objects.update_or_create(
                            lernziel=ausgewaehltes_lernziel,
                            monat=speicherwert,
                            defaults={"geplante_stunden": stundenwert},
                        )

                    return redirect(f"{reverse('planung')}?lernziel={ausgewaehltes_lernziel.id}&gespeichert=1")

            if ausgewaehltes_lernziel is None:
                for feldname in PLANUNGSFELDER:
                    roher_wert = request.POST.get(feldname, "")
                    monatswerte[feldname] = roher_wert if roher_wert != "" else "0"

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

    if request.method == "GET" and ausgewaehltes_lernziel:
        zwischenziel_id_zum_bearbeiten = request.GET.get("bearbeiten")
        if zwischenziel_id_zum_bearbeiten:
            try:
                zwischenziel_im_bearbeitungsmodus = Zwischenziel.objects.get(
                    pk=int(zwischenziel_id_zum_bearbeiten),
                    lernziel=ausgewaehltes_lernziel,
                )
            except (Zwischenziel.DoesNotExist, TypeError, ValueError):
                zwischenziel_im_bearbeitungsmodus = None
            else:
                bearbeitungsmodus = True
                zwischenziel_form = ZwischenzielForm(instance=zwischenziel_im_bearbeitungsmodus)

    monatskarten = []
    if ausgewaehltes_lernziel and planung_fehler is None:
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
    elif ausgewaehltes_lernziel:
        planungsmonate = ermittle_planungsmonate(ausgewaehltes_lernziel)
        workload = ausgewaehltes_lernziel.workload

    if detailplanung_monat is None:
        detailplanung_monat = ermittle_detailplanungsmonat(
            ausgewaehltes_lernziel,
            request.GET.get("month") if request.method == "GET" else request.POST.get("month"),
            request.GET.get("year") if request.method == "GET" else request.POST.get("year"),
        )
    detailplanung = ermittle_detailplanung(ausgewaehltes_lernziel, detailplanung_monat)

    anzeigewerte = {
        feldname: stundenwert_fuer_anzeige(wert)
        for feldname, wert in monatswerte.items()
    }
    hoechster_monatswert = max(anzeigewerte.values(), default=0)
    heutiges_datum = date.today()
    monatskarten = [
        {
            "feldname": monatseintrag["feldname"],
            "monatsname": monatseintrag["anzeige"],
            "jahr": monatseintrag["jahr"],
            "wert": monatswerte[monatseintrag["feldname"]],
            "fortschritt_prozent": (
                int((anzeigewerte[monatseintrag["feldname"]] / hoechster_monatswert) * 100)
                if hoechster_monatswert > 0
                else 0
            ),
            "ist_aktueller_monat": (
                monatseintrag["jahr"] == heutiges_datum.year
                and monatseintrag["monat_nummer"] == heutiges_datum.month
            ),
        }
        for monatseintrag in planungsmonate
    ]
    if (
        not bearbeitungsmodus
        and (request.method != "POST" or request.POST.get("formular_typ") != "zwischenziel")
    ):
        zwischenziel_form = ZwischenzielForm()

    return render(
        request,
        "learning_manager/planung.html",
        {
            "lernziele": lernziele_liste,
            "ausgewaehltes_lernziel": ausgewaehltes_lernziel,
            "monatskarten": monatskarten,
            "grobplanung_gespeichert": request.GET.get("gespeichert") == "1",
            "zwischenziel_gespeichert": request.GET.get("zwischenziel_gespeichert") == "1",
            "zwischenziel_aktualisiert": request.GET.get("zwischenziel_aktualisiert") == "1",
            "verplante_stunden": verplante_stunden,
            "workload": workload,
            "planungsstatus": planungsstatus,
            "planung_fehler": planung_fehler,
            "zwischenziel_form": zwischenziel_form,
            "bearbeitungsmodus": bearbeitungsmodus,
            "zwischenziel_im_bearbeitungsmodus": zwischenziel_im_bearbeitungsmodus,
            "detailplanung_monatstitel": detailplanung["monatstitel"],
            "detailplanung_monat": detailplanung["monat"],
            "detailplanung_jahr": detailplanung["jahr"],
            "detailplanung_monatsoptionen": planungsmonate,
            "detailplanung_jahresoptionen": sorted({monat["jahr"] for monat in planungsmonate}),
            "detailplanung_karten": detailplanung["karten"],
        },
    )
