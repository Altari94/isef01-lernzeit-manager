from datetime import date, datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from django.test import TestCase
from django.urls import reverse

from .models import Grobplanung, LernzeitSession, Lernziel, Zwischenziel


def detailplanung_beschreibungen_aus_context(response):
    beschreibungen = []
    for karte in response.context["detailplanung_karten"]:
        beschreibungen.extend(
            zwischenziel.beschreibung for zwischenziel in karte["zwischenziele"]
        )
    return beschreibungen


class UC01RegressionTests(TestCase):
    def test_lernziele_page_loads_successfully(self):
        response = self.client.get(reverse("lernziele"))

        self.assertEqual(response.status_code, 200)

    def test_uc01_form_contains_expected_fields(self):
        response = self.client.get(reverse("lernziele"))

        self.assertContains(response, 'name="modulname"', html=False)
        self.assertContains(response, 'name="workload"', html=False)
        self.assertContains(response, 'name="zieltyp"', html=False)
        self.assertContains(response, 'name="pruefungsdatum"', html=False)

    def test_valid_lernziel_can_be_saved_via_form(self):
        response = self.client.post(reverse("lernziele"), data={
            "modulname": "Softwaretechnik",
            "workload": 120,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Lernziel.objects.count(), 1)
        self.assertEqual(Lernziel.objects.get().modulname, "Softwaretechnik")

    def test_missing_modulname_is_rejected(self):
        response = self.client.post(reverse("lernziele"), data={
            "modulname": "",
            "workload": 120,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Lernziel.objects.count(), 0)
        self.assertContains(response, "Bitte gib einen Modulnamen ein.")

    def test_invalid_workload_is_rejected(self):
        response = self.client.post(reverse("lernziele"), data={
            "modulname": "Softwaretechnik",
            "workload": 0,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Lernziel.objects.count(), 0)
        self.assertContains(response, "Der Workload muss größer als 0 sein.")

    def test_standardstatus_offen_wird_in_lernzieluebersicht_angezeigt(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("lernziele"))

        self.assertContains(response, 'class="status-badge status-offen"', html=False)
        self.assertContains(response, 'data-status="offen"', html=False)
        self.assertContains(response, "Offen")

    def test_alle_definierten_statuswerte_werden_korrekt_dargestellt(self):
        statuswerte = [
            (Lernziel.STATUS_OFFEN, "Offen"),
            (Lernziel.STATUS_IN_BEARBEITUNG, "In Bearbeitung"),
            (Lernziel.STATUS_ERREICHT, "Erreicht"),
            (Lernziel.STATUS_ABGESCHLOSSEN, "Abgeschlossen"),
        ]

        for index, (status, _) in enumerate(statuswerte, start=1):
            Lernziel.objects.create(
                modulname=f"Modul {index}",
                workload=120,
                status=status,
            )

        response = self.client.get(reverse("lernziele"))

        for status, label in statuswerte:
            self.assertContains(response, f'data-status="{status}"', html=False)
            self.assertContains(response, f'status-{status}', html=False)
            self.assertContains(response, label)

    def test_statusformular_enthaelt_aktuellen_status_vorausgewaehlt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )

        response = self.client.get(reverse("lernziele"))

        self.assertContains(response, f'name="lernziel_id" value="{lernziel.id}"', html=False)
        self.assertContains(
            response,
            f'<option value="{Lernziel.STATUS_IN_BEARBEITUNG}" selected>In Bearbeitung</option>',
            html=False,
        )

    def test_status_kann_von_offen_auf_in_bearbeitung_geaendert_werden(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("lernziele"), data={
            "formular_typ": "status",
            "lernziel_id": lernziel.id,
            "status": Lernziel.STATUS_IN_BEARBEITUNG,
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?status_gespeichert=1")
        lernziel.refresh_from_db()
        self.assertEqual(lernziel.status, Lernziel.STATUS_IN_BEARBEITUNG)

    def test_status_kann_auf_erreicht_geaendert_werden(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        self.client.post(reverse("lernziele"), data={
            "formular_typ": "status",
            "lernziel_id": lernziel.id,
            "status": Lernziel.STATUS_ERREICHT,
        })

        lernziel.refresh_from_db()
        self.assertEqual(lernziel.status, Lernziel.STATUS_ERREICHT)

    def test_status_kann_auf_abgeschlossen_geaendert_werden(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        self.client.post(reverse("lernziele"), data={
            "formular_typ": "status",
            "lernziel_id": lernziel.id,
            "status": Lernziel.STATUS_ABGESCHLOSSEN,
        })

        lernziel.refresh_from_db()
        self.assertEqual(lernziel.status, Lernziel.STATUS_ABGESCHLOSSEN)

    def test_status_bleibt_nach_reload_erhalten_und_badge_wird_aktualisiert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_ERREICHT,
        )

        response = self.client.get(reverse("lernziele"))

        self.assertContains(response, 'data-status="erreicht"', html=False)
        self.assertContains(response, 'class="status-badge status-erreicht"', html=False)
        self.assertContains(
            response,
            f'<option value="{Lernziel.STATUS_ERREICHT}" selected>Erreicht</option>',
            html=False,
        )

    def test_erfolgsmeldung_erscheint_nach_statusaenderung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        self.client.post(reverse("lernziele"), data={
            "formular_typ": "status",
            "lernziel_id": lernziel.id,
            "status": Lernziel.STATUS_IN_BEARBEITUNG,
        })

        response = self.client.get(reverse("lernziele"), {"status_gespeichert": "1"})

        self.assertContains(response, "Lernzielstatus wurde gespeichert.")

    def test_ungueltiger_lernzielstatus_wird_abgewiesen_und_bestehender_status_bleibt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_ERREICHT,
        )

        response = self.client.post(reverse("lernziele"), data={
            "formular_typ": "status",
            "lernziel_id": lernziel.id,
            "status": "ungueltig",
        })

        self.assertRedirects(response, reverse("lernziele"))
        lernziel.refresh_from_db()
        self.assertEqual(lernziel.status, Lernziel.STATUS_ERREICHT)


class AP01DashboardRegressionTests(TestCase):
    def test_dashboard_is_reachable(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)

    def test_dashboard_uses_correct_template(self):
        response = self.client.get(reverse("dashboard"))

        self.assertTemplateUsed(response, "learning_manager/dashboard.html")
        self.assertTemplateUsed(response, "learning_manager/base.html")

    def test_dashboard_loads_existing_lernziele(self):
        aelteres_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        neueres_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)

        response = self.client.get(reverse("dashboard"))

        self.assertQuerySetEqual(
            response.context["lernziele"],
            [neueres_lernziel, aelteres_lernziel],
            transform=lambda lernziel: lernziel,
        )

    def test_dashboard_shows_all_existing_lernziele(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, erstes_lernziel.modulname)
        self.assertContains(response, zweites_lernziel.modulname)

    def test_dashboard_can_be_reached_via_navigation(self):
        response = self.client.get(reverse("lernziele"))

        self.assertContains(
            response,
            f'href="{reverse("dashboard")}"',
            html=False,
        )

    def test_dashboard_shows_placeholder_values_without_calculations(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_ERREICHT,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Geplante Lernzeit: 0 h")
        self.assertContains(response, "Erfasste Lernzeit: 0.00 h")
        self.assertContains(response, "0.00 %")
        self.assertContains(response, "Erreicht")

    def test_dashboard_uses_mockup_sections_with_placeholder_content(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Lernzeit diese Woche")
        self.assertContains(response, "Aktive Lernziele")
        self.assertContains(response, "Ø Zielerreichung")
        self.assertContains(response, "Naechste Pruefung")
        self.assertContains(response, "Fortschritt je Modul")
        self.assertContains(response, "Aktuelle Lernziele")
        self.assertContains(response, "Heutige Lernsitzungen")


class AP02LernzeitRegressionTests(TestCase):
    def test_lernzeit_session_wird_korrekt_einem_lernziel_zugeordnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        session = LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        self.assertEqual(session.lernziel, lernziel)
        self.assertEqual(lernziel.lernzeit_sessions.count(), 1)

    def test_mehrere_lernzeit_sessions_eines_lernziels_werden_korrekt_aufsummiert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 30, tzinfo=timezone.utc),
            dauer_sekunden=1800,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))
        lernziel_aus_context = response.context["lernziele"][0]

        self.assertEqual(lernziel_aus_context.erfasste_lernzeit_sekunden, 5400)
        self.assertEqual(lernziel_aus_context.erfasste_lernzeit_stunden, 1.5)
        self.assertEqual(lernziel_aus_context.erfasste_lernzeit_stunden_anzeige, "1.50 h")

    def test_lernziele_ohne_lernzeit_session_zeigen_null_stunden(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Erfasste Lernzeit: 0.00 h")

    def test_berechnete_lernzeit_erscheint_im_dashboard(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Erfasste Lernzeit: 2.00 h")

    def test_andere_lernziele_werden_nicht_in_die_berechnung_einbezogen(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        LernzeitSession.objects.create(
            lernziel=erstes_lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=zweites_lernziel,
            startzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 14, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("dashboard"))
        lernziele_aus_context = {lernziel.modulname: lernziel for lernziel in response.context["lernziele"]}

        self.assertEqual(
            lernziele_aus_context["Softwaretechnik"].erfasste_lernzeit_stunden_anzeige,
            "1.00 h",
        )
        self.assertEqual(
            lernziele_aus_context["Datenbanken"].erfasste_lernzeit_stunden_anzeige,
            "2.00 h",
        )


class AP03GeplanteLernzeitRegressionTests(TestCase):
    def test_geplante_lernstunden_werden_je_lernziel_korrekt_aufsummiert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=20)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=15)

        response = self.client.get(reverse("dashboard"))
        lernziel_aus_context = response.context["lernziele"][0]

        self.assertEqual(lernziel_aus_context.geplante_lernzeit_stunden, 35)
        self.assertEqual(lernziel_aus_context.geplante_lernzeit_stunden_anzeige, "35 h")

    def test_mehrere_monate_der_grobplanung_werden_korrekt_beruecksichtigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=12)
        Grobplanung.objects.create(lernziel=lernziel, monat="Maer 2026", geplante_stunden=18)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["lernziele"][0].geplante_lernzeit_stunden, 40)

    def test_lernziele_ohne_grobplanung_zeigen_null_stunden(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Geplante Lernzeit: 0 h")

    def test_geplante_lernzeit_wird_im_dashboard_korrekt_angezeigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=24)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Geplante Lernzeit: 24 h")

    def test_geplante_stunden_verschiedener_lernziele_werden_nicht_vermischt(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Jan 2026", geplante_stunden=20)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Feb 2026", geplante_stunden=5)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat="Jan 2026", geplante_stunden=14)

        response = self.client.get(reverse("dashboard"))
        lernziele_aus_context = {lernziel.modulname: lernziel for lernziel in response.context["lernziele"]}

        self.assertEqual(
            lernziele_aus_context["Softwaretechnik"].geplante_lernzeit_stunden_anzeige,
            "25 h",
        )
        self.assertEqual(
            lernziele_aus_context["Datenbanken"].geplante_lernzeit_stunden_anzeige,
            "14 h",
        )


class AP04FortschrittRegressionTests(TestCase):
    def test_fortschritt_wird_korrekt_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("dashboard"))
        lernziel_aus_context = response.context["lernziele"][0]

        self.assertEqual(lernziel_aus_context.fortschritt_prozent, 25)
        self.assertEqual(lernziel_aus_context.fortschritt_prozent_anzeige, "25.00 %")

    def test_fortschritt_betraegt_null_prozent_wenn_keine_lernzeit_erfasst_wurde(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["lernziele"][0].fortschritt_prozent_anzeige, "0.00 %")

    def test_fortschritt_betraegt_null_prozent_wenn_keine_geplante_lernzeit_vorhanden_ist(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["lernziele"][0].fortschritt_prozent_anzeige, "0.00 %")

    def test_fortschritt_wird_auf_hundert_prozent_begrenzt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=2)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 14, 0, tzinfo=timezone.utc),
            dauer_sekunden=14400,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["lernziele"][0].fortschritt_prozent, 100)
        self.assertEqual(response.context["lernziele"][0].fortschritt_prozent_anzeige, "100.00 %")

    def test_berechneter_prozentwert_wird_im_dashboard_angezeigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "25.00 %")

    def test_verschiedene_lernziele_erhalten_jeweils_ihren_eigenen_fortschrittswert(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Jan 2026", geplante_stunden=8)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat="Jan 2026", geplante_stunden=4)
        LernzeitSession.objects.create(
            lernziel=erstes_lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )
        LernzeitSession.objects.create(
            lernziel=zweites_lernziel,
            startzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 15, 0, tzinfo=timezone.utc),
            dauer_sekunden=10800,
        )

        response = self.client.get(reverse("dashboard"))
        lernziele_aus_context = {lernziel.modulname: lernziel for lernziel in response.context["lernziele"]}

        self.assertEqual(
            lernziele_aus_context["Softwaretechnik"].fortschritt_prozent_anzeige,
            "25.00 %",
        )
        self.assertEqual(
            lernziele_aus_context["Datenbanken"].fortschritt_prozent_anzeige,
            "75.00 %",
        )


class AP05FortschrittsbalkenRegressionTests(TestCase):
    def test_fuer_jedes_lernziel_wird_ein_fortschrittsbalken_dargestellt(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Jan 2026", geplante_stunden=4)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat="Jan 2026", geplante_stunden=8)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-goal-item"', count=2, html=False)
        self.assertContains(response, 'data-testid="dashboard-progress-row"', count=2, html=False)
        self.assertContains(response, 'class="progress dashboard-progress-bar"', count=2, html=False)

    def test_berechneter_prozentwert_wird_als_text_angezeigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "25.00 %")

    def test_status_badge_wird_angezeigt(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-status="in_bearbeitung"', html=False)
        self.assertContains(response, "In Bearbeitung")

    def test_geplante_lernzeit_bleibt_sichtbar(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=18)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Geplante Lernzeit: 18 h")

    def test_erfasste_lernzeit_bleibt_sichtbar(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 30, tzinfo=timezone.utc),
            dauer_sekunden=5400,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Erfasste Lernzeit: 1.50 h")

    def test_dashboard_rendert_alle_informationen_korrekt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Offen")
        self.assertContains(response, "Geplante Lernzeit: 8 h")
        self.assertContains(response, "Erfasste Lernzeit: 2.00 h")
        self.assertContains(response, "Fortschritt: 25.00 %")
        self.assertContains(response, 'class="progress dashboard-progress-bar"', html=False)


class AP06ZielstatusDashboardRegressionTests(TestCase):
    def test_status_badge_wird_neben_fortschrittsbalken_angezeigt(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-progress-row"', html=False)
        self.assertContains(response, 'class="progress dashboard-progress-bar"', html=False)
        self.assertContains(response, 'data-status="in_bearbeitung"', html=False)
        self.assertContains(response, "In Bearbeitung")

    def test_alle_vier_statuswerte_werden_korrekt_dargestellt(self):
        statuswerte = [
            (Lernziel.STATUS_OFFEN, "Offen"),
            (Lernziel.STATUS_IN_BEARBEITUNG, "In Bearbeitung"),
            (Lernziel.STATUS_ERREICHT, "Erreicht"),
            (Lernziel.STATUS_ABGESCHLOSSEN, "Abgeschlossen"),
        ]

        for index, (status, _) in enumerate(statuswerte, start=1):
            Lernziel.objects.create(
                modulname=f"Modul {index}",
                workload=120,
                status=status,
            )

        response = self.client.get(reverse("dashboard"))

        for status, label in statuswerte:
            self.assertContains(response, f'data-status="{status}"', html=False)
            self.assertContains(response, label)

    def test_vorhandene_statusklassen_werden_verwendet(self):
        statuswerte = [
            Lernziel.STATUS_OFFEN,
            Lernziel.STATUS_IN_BEARBEITUNG,
            Lernziel.STATUS_ERREICHT,
            Lernziel.STATUS_ABGESCHLOSSEN,
        ]

        for index, status in enumerate(statuswerte, start=1):
            Lernziel.objects.create(
                modulname=f"Modul {index}",
                workload=120,
                status=status,
            )

        response = self.client.get(reverse("dashboard"))

        for status in statuswerte:
            self.assertContains(response, f"status-{status}", html=False)

    def test_statusaenderung_wird_nach_reload_im_dashboard_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )

        self.client.post(reverse("lernziele"), data={
            "formular_typ": "status",
            "lernziel_id": lernziel.id,
            "status": Lernziel.STATUS_ERREICHT,
        })
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-status="erreicht"', html=False)
        self.assertContains(response, "Erreicht")

    def test_fortschritt_und_status_werden_gemeinsam_dargestellt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "25.00 %")
        self.assertContains(response, "In Bearbeitung")

    def test_fortschrittsberechnung_bleibt_unveraendert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_ABGESCHLOSSEN,
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["lernziele"][0].fortschritt_prozent_anzeige, "25.00 %")


class AP07DashboardAktualisierungRegressionTests(TestCase):
    def test_neue_lernzeit_veraendert_fortschritt_nach_reload(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)

        erste_response = self.client.get(reverse("dashboard"))
        self.assertEqual(erste_response.context["lernziele"][0].fortschritt_prozent_anzeige, "0.00 %")

        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        zweite_response = self.client.get(reverse("dashboard"))

        self.assertContains(zweite_response, "Erfasste Lernzeit: 1.00 h")
        self.assertEqual(zweite_response.context["lernziele"][0].fortschritt_prozent_anzeige, "25.00 %")

    def test_aenderungen_der_grobplanung_werden_nach_reload_uebernommen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(
            lernziel=lernziel,
            monat="Jan 2026",
            geplante_stunden=4,
        )

        erste_response = self.client.get(reverse("dashboard"))
        self.assertContains(erste_response, "Geplante Lernzeit: 4 h")

        grobplanung.geplante_stunden = 8
        grobplanung.save(update_fields=["geplante_stunden"])
        zweite_response = self.client.get(reverse("dashboard"))

        self.assertContains(zweite_response, "Geplante Lernzeit: 8 h")

    def test_statusaenderungen_werden_nach_reload_uebernommen(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )

        erste_response = self.client.get(reverse("dashboard"))
        self.assertContains(erste_response, 'data-status="offen"', html=False)

        lernziel.status = Lernziel.STATUS_ABGESCHLOSSEN
        lernziel.save(update_fields=["status"])
        zweite_response = self.client.get(reverse("dashboard"))

        self.assertContains(zweite_response, 'data-status="abgeschlossen"', html=False)
        self.assertContains(zweite_response, "Abgeschlossen")

    def test_fortschrittswert_wird_nach_aenderungen_korrekt_neu_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(
            lernziel=lernziel,
            monat="Jan 2026",
            geplante_stunden=8,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        erste_response = self.client.get(reverse("dashboard"))
        self.assertEqual(erste_response.context["lernziele"][0].fortschritt_prozent_anzeige, "25.00 %")

        grobplanung.geplante_stunden = 4
        grobplanung.save(update_fields=["geplante_stunden"])
        zweite_response = self.client.get(reverse("dashboard"))

        self.assertEqual(zweite_response.context["lernziele"][0].fortschritt_prozent_anzeige, "50.00 %")

    def test_mehrere_planungen_und_lernzeiten_werden_ohne_doppelte_aggregation_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=3)
        Grobplanung.objects.create(lernziel=lernziel, monat="Maer 2026", geplante_stunden=3)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 13, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))
        lernziel_aus_context = response.context["lernziele"][0]

        self.assertEqual(lernziel_aus_context.geplante_lernzeit_stunden, 10)
        self.assertEqual(lernziel_aus_context.erfasste_lernzeit_sekunden, 7200)
        self.assertEqual(lernziel_aus_context.erfasste_lernzeit_stunden_anzeige, "2.00 h")
        self.assertEqual(lernziel_aus_context.fortschritt_prozent_anzeige, "20.00 %")

    def test_es_werden_keine_veralteten_dashboard_daten_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )
        grobplanung = Grobplanung.objects.create(
            lernziel=lernziel,
            monat="Jan 2026",
            geplante_stunden=10,
        )

        erste_response = self.client.get(reverse("dashboard"))
        erstes_lernziel = erste_response.context["lernziele"][0]
        self.assertEqual(erstes_lernziel.geplante_lernzeit_stunden_anzeige, "10 h")
        self.assertEqual(erstes_lernziel.erfasste_lernzeit_stunden_anzeige, "0.00 h")
        self.assertEqual(erstes_lernziel.fortschritt_prozent_anzeige, "0.00 %")
        self.assertEqual(erstes_lernziel.status, Lernziel.STATUS_OFFEN)

        grobplanung.geplante_stunden = 4
        grobplanung.save(update_fields=["geplante_stunden"])
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        lernziel.status = Lernziel.STATUS_ERREICHT
        lernziel.save(update_fields=["status"])

        zweite_response = self.client.get(reverse("dashboard"))
        zweites_lernziel = zweite_response.context["lernziele"][0]

        self.assertEqual(zweites_lernziel.geplante_lernzeit_stunden_anzeige, "4 h")
        self.assertEqual(zweites_lernziel.erfasste_lernzeit_stunden_anzeige, "1.00 h")
        self.assertEqual(zweites_lernziel.fortschritt_prozent_anzeige, "25.00 %")
        self.assertEqual(zweites_lernziel.status, Lernziel.STATUS_ERREICHT)
        self.assertContains(zweite_response, 'data-status="erreicht"', html=False)


class UC02PlanungRegressionTests(TestCase):
    def test_planung_page_loads_successfully(self):
        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)

    def test_planung_page_contains_lernziel_dropdown(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"))

        self.assertContains(response, 'id="planung-lernziel"', html=False)
        self.assertContains(response, 'name="lernziel"', html=False)

    def test_existing_lernziele_are_shown_in_dropdown(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)

        response = self.client.get(reverse("planung"))

        self.assertContains(response, erstes_lernziel.modulname)
        self.assertContains(response, zweites_lernziel.modulname)

    def test_selection_via_query_parameter_works(self):
        Lernziel.objects.create(modulname="Datenbanken", workload=90)
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ausgewaehltes_lernziel"], lernziel)
        self.assertContains(response, f'value="{lernziel.id}" selected', html=False)

    def test_without_parameter_a_sensible_default_lernziel_is_used(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        neueres_lernziel = Lernziel.objects.create(modulname="Projektmanagement", workload=80)

        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ausgewaehltes_lernziel"], neueres_lernziel)
        self.assertContains(response, neueres_lernziel.modulname)

    def test_post_saves_six_grobplanung_entries_for_selected_lernziel(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": 20,
            "feb": 15,
            "maer": 25,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, f"{reverse('planung')}?lernziel={lernziel.id}&gespeichert=1")
        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel).count(), 6)

    def test_post_updates_existing_grobplanung_entries(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)

        self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": 22,
            "feb": 15,
            "maer": 25,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel, monat="Jan 2026").count(), 1)
        self.assertEqual(
            Grobplanung.objects.get(lernziel=lernziel, monat="Jan 2026").geplante_stunden,
            22,
        )

    def test_saved_grobplanung_values_are_visible_after_reloading_planung_page(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=20)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=15)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="20"', html=False)
        self.assertContains(response, 'value="15"', html=False)
        self.assertEqual(response.context["verplante_stunden"], 35)
        self.assertEqual(response.context["workload"], 120)

    def test_existing_planning_is_loaded_into_month_fields(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=12)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=18)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="monat-jan"', html=False)
        self.assertContains(response, 'value="12"', html=False)
        self.assertContains(response, 'id="monat-feb"', html=False)
        self.assertContains(response, 'value="18"', html=False)

    def test_planung_page_contains_zwischenziel_form_fields(self):
        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="beschreibung"', html=False)
        self.assertContains(response, 'name="zieldatum"', html=False)
        self.assertContains(response, 'type="date"', html=False)
        self.assertContains(response, 'name="geplante_stunden"', html=False)
        self.assertContains(response, 'name="status"', html=False)
        self.assertContains(response, "+ Zwischenziel speichern")

    def test_zwischenziel_form_uses_selected_lernziel_as_hidden_value(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'name="zwischenziel_lernziel_id" value="{lernziel.id}"',
            html=False,
        )
        self.assertContains(response, lernziel.modulname)

    def test_valides_zwischenziel_wird_gespeichert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 4,
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Zwischenziel.objects.count(), 1)
        self.assertEqual(Zwischenziel.objects.get().beschreibung, "Kapitel 7 lesen")

    def test_fehlende_lernziel_id_wird_abgewiesen(self):
        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 4,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Bitte wähle ein gültiges Lernziel aus.")

    def test_ungueltige_lernziel_id_wird_abgewiesen(self):
        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": 999999,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 4,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Bitte wähle ein gültiges Lernziel aus.")

    def test_fehlende_beschreibung_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 4,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Bitte gib eine Beschreibung ein.")
        self.assertEqual(response.context["zwischenziel_form"]["zieldatum"].value(), "2026-07-10")
        self.assertEqual(response.context["zwischenziel_form"]["geplante_stunden"].value(), "4")

    def test_fehlendes_zieldatum_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "",
            "geplante_stunden": 4,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Bitte gib ein Zieldatum ein.")
        self.assertEqual(response.context["zwischenziel_form"]["beschreibung"].value(), "Kapitel 7 lesen")
        self.assertEqual(response.context["zwischenziel_form"]["geplante_stunden"].value(), "4")

    def test_geplante_stunden_null_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 0,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Die geplanten Stunden müssen größer als 0 sein.")
        self.assertEqual(response.context["zwischenziel_form"]["beschreibung"].value(), "Kapitel 7 lesen")
        self.assertEqual(response.context["zwischenziel_form"]["zieldatum"].value(), "2026-07-10")

    def test_negative_geplante_stunden_werden_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": -2,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Die geplanten Stunden müssen größer als 0 sein.")
        self.assertEqual(response.context["zwischenziel_form"]["geplante_stunden"].value(), "-2")

    def test_bestehendes_zwischenziel_kann_geaendert_werden(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": "Kapitel 8 lesen",
            "zieldatum": "2026-06-25",
            "geplante_stunden": 6,
        })

        self.assertEqual(response.status_code, 302)
        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.beschreibung, "Kapitel 8 lesen")

    def test_geaenderte_werte_werden_nach_speichern_dauerhaft_uebernommen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": "Kapitel 8 lesen",
            "zieldatum": "2026-06-25",
            "geplante_stunden": 6,
        })

        aktualisiert = Zwischenziel.objects.get(pk=zwischenziel.id)
        self.assertEqual(aktualisiert.beschreibung, "Kapitel 8 lesen")
        self.assertEqual(aktualisiert.zieldatum, date(2026, 6, 25))
        self.assertEqual(aktualisiert.geplante_stunden, 6)

    def test_beim_bearbeiten_entsteht_kein_duplikat(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": "Kapitel 8 lesen",
            "zieldatum": "2026-06-25",
            "geplante_stunden": 6,
        })

        self.assertEqual(Zwischenziel.objects.count(), 1)

    def test_bei_geaendertem_zieldatum_wird_die_kalenderwoche_neu_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )
        neues_datum = date(2026, 7, 10)

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": "Kapitel 8 lesen",
            "zieldatum": neues_datum.isoformat(),
            "geplante_stunden": 6,
        })

        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.kalenderwoche, neues_datum.isocalendar().week)

    def test_bei_ungueltiger_aenderung_bleiben_alte_daten_unveraendert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": "",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 0,
        })

        self.assertEqual(response.status_code, 200)
        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.beschreibung, "Kapitel 7 lesen")
        self.assertEqual(zwischenziel.zieldatum, date(2026, 6, 24))
        self.assertEqual(zwischenziel.geplante_stunden, 4)

    def test_zwischenziel_bleibt_dem_urspruenglichen_lernziel_zugeordnet(self):
        urspruengliches_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        anderes_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=urspruengliches_lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": urspruengliches_lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": "Kapitel 8 lesen",
            "zieldatum": "2026-06-25",
            "geplante_stunden": 6,
        })

        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.lernziel, urspruengliches_lernziel)
        self.assertNotEqual(zwischenziel.lernziel, anderes_lernziel)

    def test_kw_karten_zeigen_bearbeiten_link_statt_eingebetteter_bearbeitungsfelder(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bearbeiten")
        self.assertContains(
            response,
            f'?lernziel={lernziel.id}&bearbeiten={zwischenziel.id}',
            html=False,
        )
        self.assertNotContains(response, "edit_")

    def test_bearbeiten_nutzt_rechtes_formular_mit_vorbelegten_werten(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(
            reverse("planung"),
            {"lernziel": lernziel.id, "bearbeiten": zwischenziel.id},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Zwischenziel bearbeiten")
        self.assertEqual(response.context["zwischenziel_form"]["beschreibung"].value(), "Kapitel 7 lesen")
        self.assertEqual(response.context["zwischenziel_form"]["zieldatum"].value(), date(2026, 6, 24))
        self.assertEqual(response.context["zwischenziel_form"]["geplante_stunden"].value(), 4)
        self.assertEqual(
            response.context["zwischenziel_form"]["status"].value(),
            Zwischenziel.STATUS_OFFEN,
        )

    def test_zwischenziel_mit_juni_zieldatum_erhaelt_korrekte_iso_kalenderwoche(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zieldatum = date(2026, 6, 24)

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": zieldatum.isoformat(),
            "geplante_stunden": 4,
        })

        zwischenziel = Zwischenziel.objects.get()
        self.assertEqual(zwischenziel.kalenderwoche, zieldatum.isocalendar().week)

    def test_gespeichertes_zwischenziel_ist_dem_ausgewaehlten_lernziel_zugeordnet(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": zweites_lernziel.id,
            "beschreibung": "ER-Modell wiederholen",
            "zieldatum": "2026-07-11",
            "geplante_stunden": 3,
        })

        zwischenziel = Zwischenziel.objects.get()
        self.assertEqual(zwischenziel.lernziel, zweites_lernziel)
        self.assertNotEqual(zwischenziel.lernziel, erstes_lernziel)

    def test_zwischenziel_redirects_to_planung_with_selected_lernziel(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 4,
        })

        self.assertRedirects(
            response,
            f"{reverse('planung')}?lernziel={lernziel.id}&zwischenziel_gespeichert=1",
        )

    def test_success_message_is_shown_after_saving_zwischenziel(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(
            reverse("planung"),
            data={
                "formular_typ": "zwischenziel",
                "zwischenziel_lernziel_id": lernziel.id,
                "beschreibung": "Kapitel 7 lesen",
                "zieldatum": "2026-07-10",
                "geplante_stunden": 4,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Zwischenziel wurde gespeichert.")

    def test_gespeichertes_zwischenziel_erscheint_nach_reload_auf_der_planungsseite(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kapitel 7 lesen")

    def test_zwischenziel_wird_in_der_passenden_kw_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zieldatum = date(2026, 6, 24)
        Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=zieldatum,
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"KW {zieldatum.isocalendar().week}")

    def test_beschreibung_und_geplante_stunden_sind_in_der_detailplanung_sichtbar(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kapitel 7 lesen")
        self.assertContains(response, "4 h geplant")

    def test_standardstatus_offen_wird_fuer_zwischenziel_in_detailplanung_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertContains(response, 'class="status-badge status-offen"', html=False)
        self.assertContains(response, 'data-status="offen"', html=False)
        self.assertContains(response, "Offen")

    def test_alle_statuswerte_werden_fuer_zwischenziele_korrekt_gerendert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        statuswerte = [
            (Zwischenziel.STATUS_OFFEN, "Offen", date(2026, 6, 24)),
            (Zwischenziel.STATUS_IN_BEARBEITUNG, "In Bearbeitung", date(2026, 6, 25)),
            (Zwischenziel.STATUS_ERREICHT, "Erreicht", date(2026, 6, 26)),
            (Zwischenziel.STATUS_ABGESCHLOSSEN, "Abgeschlossen", date(2026, 6, 27)),
        ]

        for index, (status, _, zieldatum) in enumerate(statuswerte, start=1):
            Zwischenziel.objects.create(
                lernziel=lernziel,
                beschreibung=f"Zwischenziel {index}",
                zieldatum=zieldatum,
                geplante_stunden=index,
                kalenderwoche=0,
                status=status,
            )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        for status, label, _ in statuswerte:
            self.assertContains(response, f'data-status="{status}"', html=False)
            self.assertContains(response, f'status-{status}', html=False)
            self.assertContains(response, label)

    def test_badge_struktur_ist_in_detailplanung_vorhanden(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
            status=Zwischenziel.STATUS_ERREICHT,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertContains(response, 'class="detail-card-status"', html=False)
        self.assertContains(
            response,
            f'class="status-badge status-{zwischenziel.status}"',
            html=False,
        )

    def test_bearbeitungsformular_enthaelt_aktuellen_status_vorausgewaehlt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
            status=Zwischenziel.STATUS_IN_BEARBEITUNG,
        )

        response = self.client.get(
            reverse("planung"),
            {"lernziel": lernziel.id, "bearbeiten": zwischenziel.id},
        )

        self.assertContains(response, f'name="zwischenziel_id" value="{zwischenziel.id}"', html=False)
        self.assertEqual(
            response.context["zwischenziel_form"]["status"].value(),
            Zwischenziel.STATUS_IN_BEARBEITUNG,
        )

    def test_zwischenziel_status_kann_im_bearbeitungsformular_auf_in_bearbeitung_geaendert_werden(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": Zwischenziel.STATUS_IN_BEARBEITUNG,
        })

        self.assertRedirects(
            response,
            f"{reverse('planung')}?lernziel={lernziel.id}&zwischenziel_aktualisiert=1",
        )
        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.status, Zwischenziel.STATUS_IN_BEARBEITUNG)

    def test_zwischenziel_status_kann_im_bearbeitungsformular_auf_erreicht_geaendert_werden(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": Zwischenziel.STATUS_ERREICHT,
        })

        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.status, Zwischenziel.STATUS_ERREICHT)

    def test_zwischenziel_status_kann_im_bearbeitungsformular_auf_abgeschlossen_geaendert_werden(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": Zwischenziel.STATUS_ABGESCHLOSSEN,
        })

        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.status, Zwischenziel.STATUS_ABGESCHLOSSEN)

    def test_zwischenziel_status_bleibt_nach_reload_erhalten_und_badge_wird_aktualisiert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
            status=Zwischenziel.STATUS_ERREICHT,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertContains(response, 'data-status="erreicht"', html=False)
        self.assertContains(response, 'class="status-badge status-erreicht"', html=False)
        bearbeitungs_response = self.client.get(
            reverse("planung"),
            {"lernziel": lernziel.id, "bearbeiten": zwischenziel.id},
        )
        self.assertEqual(
            bearbeitungs_response.context["zwischenziel_form"]["status"].value(),
            Zwischenziel.STATUS_ERREICHT,
        )

    def test_erfolgsmeldung_erscheint_nach_statusaenderung_im_bearbeitungsformular(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": Zwischenziel.STATUS_IN_BEARBEITUNG,
        })

        response = self.client.get(
            reverse("planung"),
            {"lernziel": lernziel.id, "zwischenziel_aktualisiert": "1"},
        )

        self.assertContains(response, "Zwischenziel wurde aktualisiert.")

    def test_statusaenderung_im_bearbeitungsformular_erzeugt_keine_duplikate(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": Zwischenziel.STATUS_IN_BEARBEITUNG,
        })

        self.assertEqual(Zwischenziel.objects.count(), 1)

    def test_statusaenderung_im_bearbeitungsformular_behaelt_lernzielzuordnung_bei(self):
        urspruengliches_lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        anderes_lernziel = Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=urspruengliches_lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": urspruengliches_lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": Zwischenziel.STATUS_ABGESCHLOSSEN,
        })

        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.lernziel, urspruengliches_lernziel)
        self.assertNotEqual(zwischenziel.lernziel, anderes_lernziel)

    def test_ungueltiger_status_im_bearbeitungsformular_wird_abgewiesen_und_status_bleibt_unveraendert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
            status=Zwischenziel.STATUS_ERREICHT,
        )

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel_bearbeiten",
            "zwischenziel_lernziel_id": lernziel.id,
            "zwischenziel_id": zwischenziel.id,
            "beschreibung": zwischenziel.beschreibung,
            "zieldatum": zwischenziel.zieldatum.isoformat(),
            "geplante_stunden": zwischenziel.geplante_stunden,
            "status": "ungueltig",
        })

        self.assertEqual(response.status_code, 200)
        zwischenziel.refresh_from_db()
        self.assertEqual(zwischenziel.status, Zwischenziel.STATUS_ERREICHT)

    def test_mehrere_zwischenziele_in_derselben_kw_werden_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        for beschreibung, stunden in [
            ("Kapitel 7 lesen", 4),
            ("Aufgabenblatt lösen", 2),
        ]:
            Zwischenziel.objects.create(
                lernziel=lernziel,
                beschreibung=beschreibung,
                zieldatum=date(2026, 6, 24),
                geplante_stunden=stunden,
                kalenderwoche=0,
            )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kapitel 7 lesen")
        self.assertContains(response, "Aufgabenblatt lösen")
        self.assertContains(response, "4 h geplant")
        self.assertContains(response, "2 h geplant")

    def test_zwischenziele_anderer_lernziele_werden_nicht_angezeigt(self):
        ausgewaehltes_lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        anderes_lernziel = Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=ausgewaehltes_lernziel,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )
        Zwischenziel.objects.create(
            lernziel=anderes_lernziel,
            beschreibung="ER-Modell wiederholen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=3,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": ausgewaehltes_lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kapitel 7 lesen")
        self.assertNotContains(response, "ER-Modell wiederholen")

    def test_zwischenziel_von_lernziel_a_ist_bei_lernziel_a_sichtbar(self):
        lernziel_a = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel_a,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel_a.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kapitel 7 lesen")

    def test_zwischenziel_von_lernziel_b_ist_bei_lernziel_a_nicht_sichtbar(self):
        lernziel_a = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        lernziel_b = Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel_b,
            beschreibung="ER-Modell wiederholen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=3,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel_a.id})

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "ER-Modell wiederholen")

    def test_nach_wechsel_auf_lernziel_b_wird_dessen_zwischenziel_sichtbar(self):
        lernziel_a = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        lernziel_b = Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel_a,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )
        Zwischenziel.objects.create(
            lernziel=lernziel_b,
            beschreibung="ER-Modell wiederholen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=3,
            kalenderwoche=0,
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel_b.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ER-Modell wiederholen")
        self.assertEqual(
            detailplanung_beschreibungen_aus_context(response),
            ["ER-Modell wiederholen"],
        )

    def test_nach_reload_bleibt_detailplanung_dem_gewaehlten_lernziel_zugeordnet(self):
        lernziel_a = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )
        lernziel_b = Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            planungsbeginn=date(2026, 6, 1),
        )
        Zwischenziel.objects.create(
            lernziel=lernziel_a,
            beschreibung="Kapitel 7 lesen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )
        Zwischenziel.objects.create(
            lernziel=lernziel_b,
            beschreibung="ER-Modell wiederholen",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=3,
            kalenderwoche=0,
        )

        erster_response = self.client.get(reverse("planung"), {"lernziel": lernziel_b.id})
        zweiter_response = self.client.get(reverse("planung"), {"lernziel": lernziel_b.id})

        self.assertEqual(erster_response.status_code, 200)
        self.assertEqual(zweiter_response.status_code, 200)
        self.assertContains(zweiter_response, "ER-Modell wiederholen")
        self.assertEqual(
            detailplanung_beschreibungen_aus_context(zweiter_response),
            ["ER-Modell wiederholen"],
        )

    def test_success_message_is_shown_after_saving_grobplanung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(
            reverse("planung"),
            data={
                "lernziel_id": lernziel.id,
                "jan": 20,
                "feb": 15,
                "maer": 25,
                "apr": 20,
                "mai": 20,
                "jun": 20,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grobplanung wurde gespeichert.")

    def test_negative_month_values_are_rejected(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": -5,
            "feb": 15,
            "maer": 20,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel).count(), 0)
        self.assertContains(response, "Bitte gib für alle Monate gültige Stundenwerte ab 0 ein.")
        self.assertContains(response, 'value="-5"', html=False)

    def test_invalid_change_keeps_existing_database_values_unchanged(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)

        response = self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": -5,
            "feb": 15,
            "maer": 20,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel).count(), 1)
        self.assertEqual(
            Grobplanung.objects.get(lernziel=lernziel, monat="Jan 2026").geplante_stunden,
            10,
        )
        self.assertContains(response, 'value="-5"', html=False)

    def test_non_numeric_month_values_are_rejected(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": "abc",
            "feb": 15,
            "maer": 20,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel).count(), 0)
        self.assertContains(response, "Bitte gib für alle Monate gültige Stundenwerte ab 0 ein.")
        self.assertContains(response, 'value="abc"', html=False)

    def test_missing_lernziel_id_is_rejected(self):
        response = self.client.post(reverse("planung"), data={
            "jan": 20,
            "feb": 15,
            "maer": 20,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grobplanung.objects.count(), 0)
        self.assertContains(response, "Bitte wähle ein gültiges Lernziel aus.")

    def test_invalid_lernziel_id_is_rejected(self):
        response = self.client.post(reverse("planung"), data={
            "lernziel_id": 999999,
            "jan": 20,
            "feb": 15,
            "maer": 20,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Grobplanung.objects.count(), 0)
        self.assertContains(response, "Bitte wähle ein gültiges Lernziel aus.")

    def test_lernziel_without_grobplanung_shows_zero_in_all_fields(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="monat-jan"', html=False)
        self.assertContains(response, 'id="monat-feb"', html=False)
        self.assertContains(response, 'id="monat-maer"', html=False)
        self.assertContains(response, 'id="monat-apr"', html=False)
        self.assertContains(response, 'id="monat-mai"', html=False)
        self.assertContains(response, 'id="monat-jun"', html=False)
        self.assertContains(response, 'value="0"', count=6, html=False)
        self.assertEqual(response.context["verplante_stunden"], 0)
        self.assertEqual(response.context["workload"], 120)

    def test_planungsbeginn_is_used_for_month_labels(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 24),
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [karte["monatsname"] for karte in response.context["monatskarten"]],
            ["Jun", "Jul", "Aug", "Sep", "Okt", "Nov"],
        )
        self.assertEqual(
            [karte["jahr"] for karte in response.context["monatskarten"]],
            [2026, 2026, 2026, 2026, 2026, 2026],
        )

    def test_pruefungsdatum_does_not_change_grobplanung_month_labels(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 24),
            pruefungsdatum=date(2027, 6, 24),
        )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [karte["monatsname"] for karte in response.context["monatskarten"]],
            ["Jun", "Jul", "Aug", "Sep", "Okt", "Nov"],
        )
        self.assertEqual(
            [karte["jahr"] for karte in response.context["monatskarten"]],
            [2026, 2026, 2026, 2026, 2026, 2026],
        )

    def test_saved_grobplanung_values_load_and_sum_from_planungszeitraum(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 24),
            pruefungsdatum=date(2027, 6, 24),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jun 2026", geplante_stunden=20)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jul 2026", geplante_stunden=15)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="20"', html=False)
        self.assertContains(response, 'value="15"', html=False)
        self.assertEqual(response.context["verplante_stunden"], 35)
        self.assertEqual(response.context["workload"], 120)

    def test_workload_comparison_shows_120_of_120_hours(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        for monat in ["Jan 2026", "Feb 2026", "Mär 2026", "Apr 2026", "Mai 2026", "Jun 2026"]:
            Grobplanung.objects.create(
                lernziel=lernziel,
                monat=monat,
                geplante_stunden=20,
            )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["verplante_stunden"], 120)
        self.assertEqual(response.context["workload"], 120)
        self.assertContains(response, "vollständig")

    def test_workload_comparison_shows_90_of_120_hours(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        for monat, stunden in [
            ("Jan 2026", 20),
            ("Feb 2026", 20),
            ("Mär 2026", 20),
            ("Apr 2026", 15),
            ("Mai 2026", 10),
            ("Jun 2026", 5),
        ]:
            Grobplanung.objects.create(
                lernziel=lernziel,
                monat=monat,
                geplante_stunden=stunden,
            )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["verplante_stunden"], 90)
        self.assertEqual(response.context["workload"], 120)
        self.assertContains(response, "offen")

    def test_workload_comparison_shows_150_of_120_hours(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        for monat, stunden in [
            ("Jan 2026", 25),
            ("Feb 2026", 25),
            ("Mär 2026", 25),
            ("Apr 2026", 25),
            ("Mai 2026", 25),
            ("Jun 2026", 25),
        ]:
            Grobplanung.objects.create(
                lernziel=lernziel,
                monat=monat,
                geplante_stunden=stunden,
            )

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["verplante_stunden"], 150)
        self.assertEqual(response.context["workload"], 120)
        self.assertContains(response, "überplant")

    def test_changed_month_values_are_updated_after_saving(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=15)

        response = self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": 30,
            "feb": 25,
            "maer": 20,
            "apr": 20,
            "mai": 10,
            "jun": 5,
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Grobplanung.objects.get(lernziel=lernziel, monat="Jan 2026").geplante_stunden,
            30,
        )
        self.assertEqual(
            Grobplanung.objects.get(lernziel=lernziel, monat="Feb 2026").geplante_stunden,
            25,
        )

    def test_without_saving_existing_data_remains_unchanged(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 1, 1),
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Grobplanung.objects.get(lernziel=lernziel, monat="Jan 2026").geplante_stunden,
            10,
        )


class GrobplanungModelRegressionTests(TestCase):
    def test_grobplanung_can_be_assigned_to_a_lernziel(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(
            lernziel=lernziel,
            monat="Jan",
            geplante_stunden=20,
        )

        self.assertEqual(grobplanung.lernziel, lernziel)

    def test_monat_and_geplante_stunden_are_saved(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(
            lernziel=lernziel,
            monat="Feb",
            geplante_stunden=15,
        )

        self.assertEqual(grobplanung.monat, "Feb")
        self.assertEqual(grobplanung.geplante_stunden, 15)

    def test_str_contains_modulname_and_geplante_stunden(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(
            lernziel=lernziel,
            monat="Mär",
            geplante_stunden=25,
        )

        self.assertIn("Softwaretechnik", str(grobplanung))
        self.assertIn("25", str(grobplanung))


class ZwischenzielModelRegressionTests(TestCase):
    def test_zwischenziel_can_be_assigned_to_a_lernziel(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 1 abschließen",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=8,
            kalenderwoche=28,
        )

        self.assertEqual(zwischenziel.lernziel, lernziel)

    def test_str_contains_description_and_calendar_week(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 1 abschließen",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=8,
            kalenderwoche=28,
        )

        self.assertIn("Softwaretechnik", str(zwischenziel))
        self.assertIn("Kapitel 1 abschließen", str(zwischenziel))
        self.assertIn("28", str(zwischenziel))

    def test_kalenderwoche_wird_automatisch_aus_zieldatum_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zieldatum = date(2026, 6, 24)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 1 abschließen",
            zieldatum=zieldatum,
            geplante_stunden=8,
            kalenderwoche=0,
        )

        self.assertEqual(zwischenziel.kalenderwoche, zieldatum.isocalendar().week)

    def test_lernziel_status_wird_gespeichert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )

        self.assertEqual(lernziel.status, Lernziel.STATUS_IN_BEARBEITUNG)

    def test_zwischenziel_status_wird_gespeichert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 1 abschließen",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=8,
            kalenderwoche=28,
            status=Zwischenziel.STATUS_ERREICHT,
        )

        self.assertEqual(zwischenziel.status, Zwischenziel.STATUS_ERREICHT)

    def test_lernziel_status_standardwert_ist_offen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        self.assertEqual(lernziel.status, Lernziel.STATUS_OFFEN)

    def test_zwischenziel_status_standardwert_ist_offen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel 1 abschließen",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=8,
            kalenderwoche=28,
        )

        self.assertEqual(zwischenziel.status, Zwischenziel.STATUS_OFFEN)

    def test_lernziel_status_muss_definiertem_choice_entsprechen(self):
        lernziel = Lernziel(
            modulname="Softwaretechnik",
            workload=120,
            status="ungueltig",
        )

        with self.assertRaises(ValidationError):
            lernziel.full_clean()

    def test_zwischenziel_status_muss_definiertem_choice_entsprechen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zwischenziel = Zwischenziel(
            lernziel=lernziel,
            beschreibung="Kapitel 1 abschließen",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=8,
            kalenderwoche=28,
            status="ungueltig",
        )

        with self.assertRaises(ValidationError):
            zwischenziel.full_clean()


class LernzeitSessionModelRegressionTests(TestCase):
    def test_lernzeit_session_can_be_assigned_to_a_lernziel(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        lernzeit_session = LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 45, tzinfo=timezone.utc),
            dauer_sekunden=2700,
        )

        self.assertEqual(lernzeit_session.lernziel, lernziel)

    def test_startzeit_endzeit_and_dauer_sekunden_are_saved(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        startzeit = datetime(2026, 6, 24, 9, 15, tzinfo=timezone.utc)
        endzeit = datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc)

        lernzeit_session = LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=2700,
        )

        self.assertEqual(lernzeit_session.startzeit, startzeit)
        self.assertEqual(lernzeit_session.endzeit, endzeit)
        self.assertEqual(lernzeit_session.dauer_sekunden, 2700)

    def test_str_contains_modulname_and_dauer(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        lernzeit_session = LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 8, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 8, 30, tzinfo=timezone.utc),
            dauer_sekunden=1800,
        )

        self.assertIn("Softwaretechnik", str(lernzeit_session))
        self.assertIn("1800", str(lernzeit_session))


class AP02StoppuhrWidgetRegressionTests(TestCase):
    def assert_stoppuhr_widget_rendered(self, response):
        self.assertContains(response, 'aria-label="Lernzeit-Stoppuhr"', html=False)
        self.assertContains(response, 'id="stoppuhr-widget"', html=False)
        self.assertContains(response, 'data-status="bereit"', html=False)
        self.assertContains(response, 'data-dauer-sekunden="0"', html=False)
        self.assertContains(response, 'id="stoppuhr-lernziel-auswahl"', html=False)
        self.assertContains(response, 'action="/lernzeit-speichern/"', html=False)
        self.assertContains(response, "Lernziel auswählen")
        self.assertContains(response, 'id="stoppuhr-lernziel-id"', html=False)
        self.assertContains(response, 'name="lernziel_id"', html=False)
        self.assertContains(response, 'id="stoppuhr-zeit"', html=False)
        self.assertContains(response, "00:00:00")
        self.assertContains(response, 'id="stoppuhr-status"', html=False)
        self.assertContains(response, ">bereit<", html=False)
        self.assertContains(response, 'id="stoppuhr-start"', html=False)
        self.assertContains(response, 'id="stoppuhr-start" class="stoppuhr-button" disabled', html=False)
        self.assertContains(response, ">Start<", html=False)
        self.assertContains(response, 'id="stoppuhr-pause"', html=False)
        self.assertContains(
            response,
            'id="stoppuhr-pause" class="stoppuhr-button stoppuhr-button-secondary" disabled',
            html=False,
        )
        self.assertContains(response, ">Pause<", html=False)
        self.assertContains(response, 'id="stoppuhr-stopp"', html=False)
        self.assertContains(
            response,
            'id="stoppuhr-stopp" class="stoppuhr-button stoppuhr-button-secondary" disabled',
            html=False,
        )
        self.assertContains(response, ">Stopp<", html=False)
        self.assertContains(response, 'id="stoppuhr-speichern"', html=False)
        self.assertContains(response, 'type="submit"', html=False)
        self.assertContains(response, 'class="stoppuhr-button stoppuhr-button-save"', html=False)
        self.assertContains(response, "disabled", html=False)
        self.assertContains(response, "hidden", html=False)
        self.assertContains(response, "Lernzeit speichern")
        self.assertContains(response, 'id="stoppuhr-startzeit"', html=False)
        self.assertContains(response, 'name="startzeit"', html=False)
        self.assertContains(response, 'id="stoppuhr-endzeit"', html=False)
        self.assertContains(response, 'name="endzeit"', html=False)
        self.assertContains(response, 'id="stoppuhr-dauer-sekunden"', html=False)
        self.assertContains(response, 'name="dauer_sekunden"', html=False)
        self.assertContains(response, 'id="stoppuhr-dauer-sekunden" name="dauer_sekunden" value=""', html=False)
        self.assertContains(response, 'id="stoppuhr-hinweis"', html=False)
        self.assertContains(response, "Bitte zuerst ein Lernziel auswählen.")

    def test_widget_is_visible_on_lernziele_page(self):
        response = self.client.get(reverse("lernziele"))

        self.assertEqual(response.status_code, 200)
        self.assert_stoppuhr_widget_rendered(response)

    def test_widget_is_visible_on_planung_page(self):
        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assert_stoppuhr_widget_rendered(response)

    def test_existing_lernziele_are_visible_in_widget_select(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Lernziel.objects.create(modulname="Datenbanken", workload=90)

        response = self.client.get(reverse("lernziele"))

        self.assertContains(response, '<option value="" selected>Lernziel auswählen</option>', html=False)
        self.assertContains(response, ">Softwaretechnik</option>", html=False)
        self.assertContains(response, ">Datenbanken</option>", html=False)

    def test_no_goals_placeholder_is_visible_when_no_lernziele_exist(self):
        response = self.client.get(reverse("planung"))

        self.assertContains(response, '<option value="" selected>Lernziel auswählen</option>', html=False)
        self.assertContains(response, '<option value="" disabled>Keine Lernziele vorhanden</option>', html=False)

    def test_stoppuhr_javascript_is_loaded(self):
        response = self.client.get(reverse("lernziele"))

        self.assertContains(
            response,
            """<script src="/static/learning_manager/js/stoppuhr-widget.js" defer></script>""",
            html=False,
        )

    def test_stoppuhr_javascript_persists_state_in_session_storage(self):
        script_path = Path(settings.BASE_DIR) / "static" / "learning_manager" / "js" / "stoppuhr-widget.js"
        script_content = script_path.read_text(encoding="utf-8")

        self.assertIn("sessionStorage", script_content)
        self.assertIn("lernzeitManager.stoppuhrState", script_content)


class AP06LernzeitSpeichernRegressionTests(TestCase):
    def test_widget_uses_submit_button_for_real_save_flow(self):
        response = self.client.get(reverse("lernziele"))

        self.assertContains(response, 'id="stoppuhr-speichern"', html=False)
        self.assertContains(response, 'type="submit"', html=False)

    def test_gueltige_lernzeit_session_wird_gespeichert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": 1800,
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T10:30:00Z",
            "next": reverse("lernziele"),
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(LernzeitSession.objects.count(), 1)

    def test_gespeicherte_session_ist_dem_ausgewaehlten_lernziel_zugeordnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": 900,
            "startzeit": "2026-06-24T08:00:00Z",
            "endzeit": "2026-06-24T08:15:00Z",
            "next": reverse("planung"),
        })

        self.assertEqual(LernzeitSession.objects.get().lernziel, lernziel)

    def test_dauer_sekunden_startzeit_und_endzeit_werden_korrekt_gespeichert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": 2700,
            "startzeit": "2026-06-24T12:00:00Z",
            "endzeit": "2026-06-24T12:45:00Z",
            "next": reverse("lernziele"),
        })

        session = LernzeitSession.objects.get()
        self.assertEqual(session.dauer_sekunden, 2700)
        self.assertIsNotNone(session.startzeit)
        self.assertIsNotNone(session.endzeit)

    def test_redirect_nach_erfolgreicher_speicherung_zurueck_auf_aktuelle_seite(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        ruecksprung = f"{reverse('planung')}?lernziel={lernziel.id}"

        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": 600,
            "startzeit": "2026-06-24T14:00:00Z",
            "endzeit": "2026-06-24T14:10:00Z",
            "next": ruecksprung,
        })

        session = LernzeitSession.objects.get()
        self.assertRedirects(response, f"{ruecksprung}&lernzeit_gespeichert=1&lernzeit_session={session.id}")

    def test_erfolgsmeldung_wird_nach_redirect_angezeigt(self):
        response = self.client.get(reverse("lernziele"), {"lernzeit_gespeichert": "1"})

        self.assertContains(response, "Lernzeit wurde gespeichert.")

    def test_letzte_gespeicherte_session_wird_kompakt_angezeigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        session = LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 30, tzinfo=timezone.utc),
            dauer_sekunden=1800,
        )

        response = self.client.get(reverse("lernziele"), {
            "lernzeit_gespeichert": "1",
            "lernzeit_session": str(session.id),
        })

        self.assertContains(response, "Lernzeit wurde gespeichert.")
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "00:30:00")

    def test_fehlende_lernziel_id_wird_abgewiesen(self):
        response = self.client.post(reverse("lernzeit_speichern"), data={
            "dauer_sekunden": 1800,
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T10:30:00Z",
            "next": reverse("lernziele"),
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?lernzeit_fehler=1")
        self.assertEqual(LernzeitSession.objects.count(), 0)

    def test_ungueltige_lernziel_id_wird_abgewiesen(self):
        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": 9999,
            "dauer_sekunden": 1800,
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T10:30:00Z",
            "next": reverse("lernziele"),
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?lernzeit_fehler=1")
        self.assertEqual(LernzeitSession.objects.count(), 0)

    def test_fehlende_dauer_sekunden_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T10:30:00Z",
            "next": reverse("lernziele"),
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?lernzeit_fehler=1")
        self.assertEqual(LernzeitSession.objects.count(), 0)

    def test_dauer_sekunden_null_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": 0,
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T10:00:00Z",
            "next": reverse("lernziele"),
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?lernzeit_fehler=1")
        self.assertEqual(LernzeitSession.objects.count(), 0)

    def test_negative_dauer_sekunden_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": -60,
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T09:59:00Z",
            "next": reverse("lernziele"),
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?lernzeit_fehler=1")
        self.assertEqual(LernzeitSession.objects.count(), 0)

    def test_nicht_numerische_dauer_sekunden_wird_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("lernzeit_speichern"), data={
            "lernziel_id": lernziel.id,
            "dauer_sekunden": "abc",
            "startzeit": "2026-06-24T10:00:00Z",
            "endzeit": "2026-06-24T10:30:00Z",
            "next": reverse("lernziele"),
        })

        self.assertRedirects(response, f"{reverse('lernziele')}?lernzeit_fehler=1")
        self.assertEqual(LernzeitSession.objects.count(), 0)

    def test_fehlermeldung_wird_nach_redirect_angezeigt(self):
        response = self.client.get(reverse("lernziele"), {"lernzeit_fehler": "1"})

        self.assertContains(response, "Lernzeit konnte nicht gespeichert werden.")


class AP04MonatsfelderRegressionTests(TestCase):
    def test_planung_page_contains_all_six_month_input_fields(self):
        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="monat-jan"', html=False)
        self.assertContains(response, 'id="monat-feb"', html=False)
        self.assertContains(response, 'id="monat-maer"', html=False)
        self.assertContains(response, 'id="monat-apr"', html=False)
        self.assertContains(response, 'id="monat-mai"', html=False)
        self.assertContains(response, 'id="monat-jun"', html=False)

    def test_planung_page_contains_grobplanung_speichern_button(self):
        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grobplanung speichern")

    def test_planung_page_contains_month_form_for_posting(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'method="post"', html=False)
        self.assertContains(response, f'name="lernziel_id" value="{lernziel.id}"', html=False)
