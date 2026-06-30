from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone as django_timezone

from .demo_data import DEMO_LERNZIELE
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
        self.assertContains(response, 'max="9999-12-31"', html=False)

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

    def test_tc_lz_07_pruefungsdatum_ausserhalb_planungszeitraum_wird_gespeichert_mit_hinweis(self):
        pruefungsdatum = django_timezone.localdate() + timedelta(days=220)

        response = self.client.post(
            reverse("lernziele"),
            data={
                "modulname": "Softwaretechnik",
                "workload": 120,
                "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
                "pruefungsdatum": pruefungsdatum.isoformat(),
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Lernziel.objects.count(), 1)
        lernziel = Lernziel.objects.get()
        self.assertEqual(lernziel.pruefungsdatum, pruefungsdatum)
        self.assertEqual(lernziel.planungsende, lernziel.planungsbeginn + timedelta(days=183))
        self.assertLess(lernziel.planungsende, pruefungsdatum)
        self.assertContains(
            response,
            (
                "Das Prüfungsdatum liegt außerhalb des aktuellen 6-Monats-Planungszeitraums. "
                "Das Lernziel wurde gespeichert; die konkrete Planung bleibt zunächst auf die nächsten "
                "6 Monate begrenzt."
            ),
        )
        self.assertNotContains(response, "form-error", html=False)
        self.assertNotContains(response, 'data-alert-kind="error"', html=False)

    def test_pruefungsdatum_innerhalb_planungszeitraum_zeigt_keinen_hinweis(self):
        pruefungsdatum = django_timezone.localdate() + timedelta(days=30)

        response = self.client.post(
            reverse("lernziele"),
            data={
                "modulname": "Softwaretechnik",
                "workload": 120,
                "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
                "pruefungsdatum": pruefungsdatum.isoformat(),
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Lernziel.objects.count(), 1)
        self.assertNotContains(response, "außerhalb des aktuellen 6-Monats-Planungszeitraums")

    def test_pruefungsdatum_mit_mehr_als_vier_jahresziffern_wird_abgewiesen(self):
        response = self.client.post(
            reverse("lernziele"),
            data={
                "modulname": "Softwaretechnik",
                "workload": 120,
                "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
                "pruefungsdatum": "20266-06-30",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Lernziel.objects.count(), 0)
        self.assertContains(response, "Bitte gib ein gültiges Datum mit vierstelliger Jahreszahl ein.")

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
        self.assertContains(response, 'max="9999-12-31"', html=False)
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

    def test_zieldatum_mit_mehr_als_vier_jahresziffern_wird_beim_anlegen_abgewiesen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "20266-07-10",
            "geplante_stunden": 4,
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertContains(response, "Bitte gib ein gültiges Datum mit vierstelliger Jahreszahl ein.")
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

    def test_zieldatum_mit_mehr_als_vier_jahresziffern_wird_beim_bearbeiten_abgewiesen(self):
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
            "beschreibung": "Kapitel 8 lesen",
            "zieldatum": "20266-07-10",
            "geplante_stunden": 6,
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bitte gib ein gültiges Datum mit vierstelliger Jahreszahl ein.")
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
            f'?lernziel={lernziel.id}&month=6&year=2026&bearbeiten={zwischenziel.id}',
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

    def test_zwischenziel_redirect_behaelt_ausgewaehlten_detailplanungsmonat(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            planungsbeginn=date(2026, 6, 1),
        )

        response = self.client.post(reverse("planung"), data={
            "formular_typ": "zwischenziel",
            "zwischenziel_lernziel_id": lernziel.id,
            "month": "7",
            "year": "2026",
            "beschreibung": "Kapitel 7 lesen",
            "zieldatum": "2026-07-10",
            "geplante_stunden": 4,
        })

        self.assertRedirects(
            response,
            (
                f"{reverse('planung')}?lernziel={lernziel.id}"
                "&zwischenziel_gespeichert=1&month=7&year=2026"
            ),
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

    def test_detailplanung_filtert_zwischenziele_nach_lernziel_und_ausgewaehltem_monat(self):
        lernziel = Lernziel.objects.create(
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
            lernziel=lernziel,
            beschreibung="Juni-Zwischenziel",
            zieldatum=date(2026, 6, 24),
            geplante_stunden=4,
            kalenderwoche=0,
        )
        Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Juli-Zwischenziel",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=4,
            kalenderwoche=0,
        )
        Zwischenziel.objects.create(
            lernziel=anderes_lernziel,
            beschreibung="Fremdes Juli-Zwischenziel",
            zieldatum=date(2026, 7, 10),
            geplante_stunden=3,
            kalenderwoche=0,
        )

        juni_response = self.client.get(
            reverse("planung"),
            {"lernziel": lernziel.id, "month": 6, "year": 2026},
        )
        juli_response = self.client.get(
            reverse("planung"),
            {"lernziel": lernziel.id, "month": 7, "year": 2026},
        )

        self.assertEqual(juni_response.status_code, 200)
        self.assertEqual(juli_response.status_code, 200)
        self.assertEqual(
            detailplanung_beschreibungen_aus_context(juni_response),
            ["Juni-Zwischenziel"],
        )
        self.assertEqual(
            detailplanung_beschreibungen_aus_context(juli_response),
            ["Juli-Zwischenziel"],
        )
        self.assertNotContains(juni_response, "Juli-Zwischenziel")
        self.assertNotContains(juli_response, "Juni-Zwischenziel")
        self.assertNotContains(juli_response, "Fremdes Juli-Zwischenziel")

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


class AP01DashboardRegressionTests(TestCase):
    def test_dashboard_page_loads_successfully(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Dashboard</h1>", html=False)
        self.assertTemplateUsed(response, "learning_manager/dashboard.html")

    def test_root_url_also_renders_dashboard(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Dashboard</h1>", html=False)

    def test_erinnerungsbereich_is_visible_on_dashboard(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'id="erinnerungen-heading"', html=False)
        self.assertContains(response, ">Erinnerungen<", html=False)
        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")

    def test_dashboard_contains_bootstrap_alert_for_reminders(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(
            response,
            'class="alert alert-warning dashboard-reminder mb-0"',
            html=False,
        )
        self.assertContains(response, 'role="alert"', html=False)

    def test_dashboard_contains_demo_function_buttons_with_confirmation(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "⚙ Demo-Funktionen")
        self.assertContains(response, 'action="/dashboard/demodaten-laden/"', html=False)
        self.assertContains(response, 'action="/dashboard/alle-daten-loeschen/"', html=False)
        self.assertContains(response, "Demodaten laden")
        self.assertContains(response, "Alle Daten löschen")
        self.assertContains(response, "return confirm(", count=2, html=False)

    def test_demodaten_laden_deletes_existing_data_and_creates_demo_data(self):
        lernziel = Lernziel.objects.create(modulname="Benutzerdaten", workload=12)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)

        response = self.client.post(reverse("demodaten_laden"), follow=True)

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(Lernziel.objects.count(), len(DEMO_LERNZIELE))
        self.assertFalse(Lernziel.objects.filter(modulname="Benutzerdaten").exists())
        self.assertTrue(Grobplanung.objects.exists())
        self.assertTrue(Zwischenziel.objects.exists())
        self.assertTrue(LernzeitSession.objects.exists())
        self.assertContains(response, "Demodaten wurden erfolgreich neu geladen.")

    def test_alle_daten_loeschen_removes_application_data_without_new_demo_data(self):
        lernziel = Lernziel.objects.create(modulname="Benutzerdaten", workload=12)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        Zwischenziel.objects.create(
            lernziel=lernziel,
            beschreibung="Kapitel lesen",
            zieldatum=django_timezone.localdate(),
            geplante_stunden=2,
            kalenderwoche=1,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=django_timezone.now(),
            endzeit=django_timezone.now() + timedelta(hours=1),
            dauer_sekunden=3600,
        )

        response = self.client.post(reverse("alle_daten_loeschen"), follow=True)

        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(Lernziel.objects.count(), 0)
        self.assertEqual(Grobplanung.objects.count(), 0)
        self.assertEqual(Zwischenziel.objects.count(), 0)
        self.assertEqual(LernzeitSession.objects.count(), 0)
        self.assertContains(response, "Alle Anwendungsdaten wurden erfolgreich gelöscht.")

    def test_pruefungsdatum_innerhalb_von_sieben_tagen_zeigt_erinnerung(self):
        pruefungsdatum = django_timezone.localdate() + timedelta(days=3)
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            pruefungsdatum=pruefungsdatum,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=3, html=False)
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, pruefungsdatum.strftime("%d.%m.%Y"))
        self.assertContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")
        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")

    def test_pruefung_heute_zeigt_deadline_erinnerung(self):
        pruefungsdatum = django_timezone.localdate()
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            pruefungsdatum=pruefungsdatum,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, pruefungsdatum.strftime("%d.%m.%Y"))
        self.assertContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")

    def test_pruefung_morgen_zeigt_deadline_erinnerung(self):
        pruefungsdatum = django_timezone.localdate() + timedelta(days=1)
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            pruefungsdatum=pruefungsdatum,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, pruefungsdatum.strftime("%d.%m.%Y"))
        self.assertContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")

    def test_mehrere_pruefungen_innerhalb_der_frist_werden_alle_angezeigt(self):
        erstes_pruefungsdatum = django_timezone.localdate() + timedelta(days=1)
        zweites_pruefungsdatum = django_timezone.localdate() + timedelta(days=7)
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            pruefungsdatum=erstes_pruefungsdatum,
        )
        Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            pruefungsdatum=zweites_pruefungsdatum,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=5, html=False)
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Datenbanken")
        self.assertContains(response, erstes_pruefungsdatum.strftime("%d.%m.%Y"))
        self.assertContains(response, zweites_pruefungsdatum.strftime("%d.%m.%Y"))
        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")

    def test_pruefungsdatum_ausserhalb_der_frist_zeigt_keine_erinnerung(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=8),
        )

        response = self.client.get(reverse("dashboard"))

        self.assertNotContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")

    def test_lernziel_ohne_pruefungsdatum_zeigt_keine_erinnerung(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Status")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")
        self.assertNotContains(response, "Aktuell liegen keine Erinnerungen vor.")

    def test_lernziel_mit_status_offen_zeigt_erinnerung(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Offen")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")

    def test_lernziel_mit_status_in_bearbeitung_zeigt_erinnerung(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(
            response,
            "In Bearbeitung",
        )
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")

    def test_lernziel_mit_status_erreicht_zeigt_keine_status_erinnerung(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_ERREICHT,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")
        self.assertNotContains(response, "Bearbeite dieses Lernziel weiter.")
        self.assertNotContains(response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")

    def test_lernziel_mit_status_abgeschlossen_zeigt_keine_status_erinnerung(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_ABGESCHLOSSEN,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")
        self.assertNotContains(response, "Bearbeite dieses Lernziel weiter.")
        self.assertNotContains(response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")

    def test_mehrere_offene_lernziele_werden_als_mehrere_erinnerungen_angezeigt(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )
        Lernziel.objects.create(
            modulname="Datenbanken",
            workload=90,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=3, html=False)
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Datenbanken")
        self.assertContains(response, "Offen")
        self.assertContains(response, "In Bearbeitung")
        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")

    def test_deadline_erinnerungen_bleiben_neben_status_erinnerungen_erhalten(self):
        Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=3, html=False)
        self.assertContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")
        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")

    def test_keine_lernzeit_vorhanden_zeigt_inaktivitaets_erinnerung(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")
        self.assertContains(response, "Plane eine neue Lerneinheit.")

    def test_letzte_lernzeit_aelter_als_24_stunden_zeigt_inaktivitaets_erinnerung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        startzeit = django_timezone.now() - timedelta(days=2, hours=1)
        endzeit = startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")
        self.assertContains(response, "Plane eine neue Lerneinheit.")

    def test_letzte_lernzeit_innerhalb_von_24_stunden_zeigt_keine_inaktivitaets_erinnerung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        startzeit = django_timezone.now() - timedelta(hours=2)
        endzeit = startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertNotContains(response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")
        self.assertNotContains(response, "Du hast noch keine Lernzeit erfasst.")

    def test_bei_mehreren_sessions_wird_nur_die_aktuellste_bewertet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        alte_startzeit = django_timezone.now() - timedelta(days=3)
        alte_endzeit = alte_startzeit + timedelta(hours=1)
        neue_startzeit = django_timezone.now() - timedelta(hours=3)
        neue_endzeit = neue_startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=alte_startzeit,
            endzeit=alte_endzeit,
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=neue_startzeit,
            endzeit=neue_endzeit,
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertNotContains(response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")

    def test_inaktivitaet_wird_zusammen_mit_deadline_und_status_erinnerungen_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )
        startzeit = django_timezone.now() - timedelta(days=2)
        endzeit = startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=3, html=False)
        self.assertContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")
        self.assertContains(response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")

    def test_grobplanung_im_aktuellen_monat_zeigt_erinnerung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=12)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "im aktuellen Monat")
        self.assertContains(response, "12 h Lernzeit geplant.")
        self.assertContains(response, "Plane dafür konkrete Lerneinheiten ein.")

    def test_mehrere_lernziele_mit_grobplanung_im_aktuellen_monat_werden_alle_angezeigt(self):
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat=aktueller_monat, geplante_stunden=8)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat=aktueller_monat, geplante_stunden=5)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=5, html=False)
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Datenbanken")
        self.assertContains(response, "8 h Lernzeit geplant.")
        self.assertContains(response, "5 h Lernzeit geplant.")

    def test_keine_grobplanung_im_aktuellen_monat_zeigt_keine_planungs_erinnerung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2030", geplante_stunden=12)

        response = self.client.get(reverse("dashboard"))

        self.assertNotContains(response, "Lernzeit geplant.")
        self.assertNotContains(response, "Plane dafür konkrete Lerneinheiten ein.")

    def test_grobplanung_nur_in_anderen_monaten_zeigt_keine_planungs_erinnerung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        heute = django_timezone.localdate()
        anderer_monat = heute.month + 1
        anderes_jahr = heute.year
        if anderer_monat > 12:
            anderer_monat = 1
            anderes_jahr += 1
        anderer_monatsname = ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][anderer_monat - 1]
        Grobplanung.objects.create(lernziel=lernziel, monat=f"{anderer_monatsname} {anderes_jahr}", geplante_stunden=7)

        response = self.client.get(reverse("dashboard"))

        self.assertNotContains(response, "7 h Lernzeit geplant.")
        self.assertNotContains(response, "Plane dafür konkrete Lerneinheiten ein.")

    def test_planungs_erinnerung_bleibt_neben_deadline_status_und_inaktivitaet_erhalten(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=9)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=4, html=False)
        self.assertContains(response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")
        self.assertContains(response, "Bearbeite dieses Lernziel weiter.")
        self.assertContains(response, "Du hast noch keine Lernzeit erfasst.")
        self.assertContains(response, "9 h Lernzeit geplant.")

    def test_mehrere_erinnerungstypen_werden_gemeinsam_und_priorisiert_angezeigt(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=9)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'data-testid="dashboard-erinnerungen-alert"', count=4, html=False)
        self.assertEqual(
            [erinnerung["typ"] for erinnerung in response.context["erinnerungen"]],
            ["deadline", "inaktivitaet", "geplante_lernzeit", "offenes_lernziel"],
        )

    def test_mehrere_erinnerungen_desselben_typs_bleiben_vollstaendig_erhalten(self):
        erstes_pruefungsdatum = django_timezone.localdate() + timedelta(days=1)
        zweites_pruefungsdatum = django_timezone.localdate() + timedelta(days=3)
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120, pruefungsdatum=erstes_pruefungsdatum)
        Lernziel.objects.create(modulname="Datenbanken", workload=90, pruefungsdatum=zweites_pruefungsdatum)

        response = self.client.get(reverse("dashboard"))

        deadline_erinnerungen = [
            erinnerung for erinnerung in response.context["erinnerungen"] if erinnerung["typ"] == "deadline"
        ]
        self.assertEqual(len(deadline_erinnerungen), 2)
        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Datenbanken")
        self.assertContains(response, erstes_pruefungsdatum.strftime("%d.%m.%Y"))
        self.assertContains(response, zweites_pruefungsdatum.strftime("%d.%m.%Y"))

    def test_reihenfolge_entspricht_definierter_prioritaet(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )
        startzeit = django_timezone.now() - timedelta(days=2)
        endzeit = startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=3600,
        )
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=6)

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(
            [(erinnerung["typ"], erinnerung["prioritaet"]) for erinnerung in response.context["erinnerungen"]],
            [
                ("deadline", 1),
                ("inaktivitaet", 2),
                ("geplante_lernzeit", 3),
                ("offenes_lernziel", 4),
            ],
        )

    def test_bestehende_erinnerungsinhalte_bleiben_unveraendert(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )
        response = self.client.get(reverse("dashboard"))

        texte = [erinnerung["text"] for erinnerung in response.context["erinnerungen"]]
        self.assertIn(
            f'Erinnerung: Das Lernziel "{lernziel.modulname}" hat am {lernziel.pruefungsdatum.strftime("%d.%m.%Y")} eine Prüfung. Bitte plane jetzt gezielt deine Vorbereitung ein.',
            texte,
        )
        self.assertIn(
            f'Erinnerung: Das Lernziel "{lernziel.modulname}" hat den Status "{lernziel.get_status_display()}". Bearbeite dieses Lernziel weiter.',
            texte,
        )
        self.assertIn(
            "Erinnerung: Du hast noch keine Lernzeit erfasst. Plane eine neue Lerneinheit.",
            texte,
        )

    def test_neue_lernzeit_entfernt_inaktivitaets_erinnerung_nach_reload(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        erster_response = self.client.get(reverse("dashboard"))
        self.assertContains(erster_response, "Du hast noch keine Lernzeit erfasst.")

        startzeit = django_timezone.now() - timedelta(hours=2)
        endzeit = startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=3600,
        )

        zweiter_response = self.client.get(reverse("dashboard"))

        self.assertNotContains(zweiter_response, "Du hast noch keine Lernzeit erfasst.")
        self.assertNotContains(zweiter_response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")

    def test_statusaenderung_von_offen_zu_erreicht_entfernt_status_erinnerung_nach_reload(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )

        erster_response = self.client.get(reverse("dashboard"))
        self.assertContains(erster_response, "Bearbeite dieses Lernziel weiter.")

        lernziel.status = Lernziel.STATUS_ERREICHT
        lernziel.save(update_fields=["status"])

        zweiter_response = self.client.get(reverse("dashboard"))

        self.assertNotContains(zweiter_response, "Bearbeite dieses Lernziel weiter.")
        self.assertContains(zweiter_response, "Du hast noch keine Lernzeit erfasst.")

    def test_neue_grobplanung_erzeugt_planungs_erinnerung_nach_reload(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"

        erster_response = self.client.get(reverse("dashboard"))
        self.assertNotContains(erster_response, "Lernzeit geplant.")

        Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=10)

        zweiter_response = self.client.get(reverse("dashboard"))

        self.assertContains(zweiter_response, "10 h Lernzeit geplant.")
        self.assertContains(zweiter_response, "Plane dafür konkrete Lerneinheiten ein.")

    def test_geaenderte_grobplanung_entfernt_planungs_erinnerung_nach_reload(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        grobplanung = Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=10)

        erster_response = self.client.get(reverse("dashboard"))
        self.assertContains(erster_response, "10 h Lernzeit geplant.")

        naechster_monat = heute.month + 1
        naechstes_jahr = heute.year
        if naechster_monat > 12:
            naechster_monat = 1
            naechstes_jahr += 1
        monatsname = ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][naechster_monat - 1]
        grobplanung.monat = f"{monatsname} {naechstes_jahr}"
        grobplanung.save(update_fields=["monat"])

        zweiter_response = self.client.get(reverse("dashboard"))

        self.assertNotContains(zweiter_response, "10 h Lernzeit geplant.")
        self.assertNotContains(zweiter_response, "Plane dafür konkrete Lerneinheiten ein.")

    def test_geaendertes_pruefungsdatum_aktualisiert_deadline_erinnerung_nach_reload(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )

        erster_response = self.client.get(reverse("dashboard"))
        self.assertContains(erster_response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")

        lernziel.pruefungsdatum = django_timezone.localdate() + timedelta(days=14)
        lernziel.save(update_fields=["pruefungsdatum"])

        zweiter_response = self.client.get(reverse("dashboard"))

        self.assertNotContains(zweiter_response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")

    def test_mehrere_aenderungen_gleichzeitig_fuehren_zu_aktuell_priorisierter_erinnerungsliste(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
            pruefungsdatum=django_timezone.localdate() + timedelta(days=2),
        )
        startzeit = django_timezone.now() - timedelta(days=2)
        endzeit = startzeit + timedelta(hours=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=startzeit,
            endzeit=endzeit,
            dauer_sekunden=3600,
        )
        heute = django_timezone.localdate()
        aktueller_monat = f"{['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][heute.month - 1]} {heute.year}"
        Grobplanung.objects.create(lernziel=lernziel, monat=aktueller_monat, geplante_stunden=8)

        erster_response = self.client.get(reverse("dashboard"))
        self.assertEqual(
            [erinnerung["typ"] for erinnerung in erster_response.context["erinnerungen"]],
            ["deadline", "inaktivitaet", "geplante_lernzeit", "offenes_lernziel"],
        )

        lernziel.status = Lernziel.STATUS_ERREICHT
        lernziel.pruefungsdatum = django_timezone.localdate() + timedelta(days=20)
        lernziel.save(update_fields=["status", "pruefungsdatum"])
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=django_timezone.now() - timedelta(hours=2),
            endzeit=django_timezone.now() - timedelta(hours=1),
            dauer_sekunden=3600,
        )
        Grobplanung.objects.filter(lernziel=lernziel, monat=aktueller_monat).update(geplante_stunden=5)

        zweiter_response = self.client.get(reverse("dashboard"))

        self.assertEqual(
            [erinnerung["typ"] for erinnerung in zweiter_response.context["erinnerungen"]],
            ["geplante_lernzeit"],
        )
        self.assertContains(zweiter_response, "5 h Lernzeit geplant.")
        self.assertNotContains(zweiter_response, "Bitte plane jetzt gezielt deine Vorbereitung ein.")
        self.assertNotContains(zweiter_response, "Bearbeite dieses Lernziel weiter.")
        self.assertNotContains(zweiter_response, "Du hast seit mehr als 24 Stunden keine Lernzeit erfasst.")
        self.assertNotContains(zweiter_response, "Du hast noch keine Lernzeit erfasst.")

    def test_dashboard_shows_uc06_sections_and_marks_future_extensions(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Lernzeit diese Woche")
        self.assertContains(response, "Aktive Lernziele")
        self.assertContains(response, "Ø Zielerreichung")
        self.assertContains(response, "Nächste Prüfung")
        self.assertContains(response, "Platzhalter - zukünftige Erweiterung", count=5)
        self.assertContains(response, "Fortschritt je Modul")
        self.assertContains(response, "Aktuelle Lernziele")
        self.assertContains(response, "Heutige Lernsitzungen")
        self.assertNotContains(response, "Noch keine Daten")

    def test_dashboard_shows_calculated_goal_metrics_and_progress(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_IN_BEARBEITUNG,
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Geplante Lernzeit: 8 h")
        self.assertContains(response, "Erfasste Lernzeit: 2.00 h")
        self.assertContains(response, "Fortschritt: 25.00 %")
        self.assertContains(response, 'data-status="in_bearbeitung"', html=False)
        self.assertContains(response, 'class="progress dashboard-progress-bar"', html=False)
        self.assertContains(response, 'style="width: 25.0%;"', html=False)

    def test_dashboard_caps_progress_at_hundred_percent(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=2)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 13, 0, tzinfo=timezone.utc),
            dauer_sekunden=14400,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["lernziele"][0].fortschritt_prozent, 100)
        self.assertContains(response, "100.00 %")

    def test_existing_base_dashboard_features_remain_available(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'href="/dashboard/" class="active"', html=False)
        self.assertContains(response, 'href="/lernziele/"', html=False)
        self.assertContains(response, 'href="/planung/"', html=False)
        self.assertContains(response, 'id="stoppuhr-widget"', html=False)
        self.assertContains(response, ">Softwaretechnik</option>", html=False)
        self.assertContains(response, 'data-testid="dashboard-goal-item"', html=False)
        self.assertContains(response, 'data-testid="dashboard-progress-row"', html=False)


class AP01AuswertungRegressionTests(TestCase):
    def test_auswertung_page_loads_successfully(self):
        response = self.client.get(reverse("auswertung"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Auswertung</h1>", html=False)

    def test_auswertung_uses_expected_template(self):
        response = self.client.get(reverse("auswertung"))

        self.assertTemplateUsed(response, "learning_manager/auswertung.html")

    def test_navigation_contains_auswertung_entry(self):
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'href="/auswertung/"', html=False)
        self.assertContains(response, ">Auswertung<", html=False)

    def test_auswertung_navigation_entry_is_marked_active(self):
        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, 'href="/auswertung/" class="active"', html=False)
        self.assertNotContains(response, 'href="/dashboard/" class="active"', html=False)

    def test_auswertung_shows_all_kpi_placeholder_cards(self):
        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, 'data-testid="auswertung-kpi-card"', count=4, html=False)
        self.assertContains(response, "Gesamt Lernzeit")
        self.assertContains(response, "Zielerreichung")
        self.assertContains(response, "Meilensteine")
        self.assertContains(response, "Streak")
        self.assertContains(response, "Platzhalter", count=5)

    def test_auswertung_contains_soll_ist_und_lernzielbereiche(self):
        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, 'data-testid="auswertung-soll-ist-bereich"', html=False)
        self.assertContains(response, "Soll / Ist-Vergleich")
        self.assertContains(response, 'data-testid="auswertung-meilensteine-bereich"', html=False)
        self.assertContains(response, "Meilensteine")
        self.assertContains(response, 'data-testid="auswertung-meilensteine-platzhalter"', html=False)
        self.assertContains(response, 'data-testid="auswertung-modul-bereich"', html=False)
        self.assertContains(response, "Lernzeit je Lernziel")


class AP02SollIstRegressionTests(TestCase):
    def test_geplante_lernzeit_wird_korrekt_aus_grobplanung_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=14)

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.geplante_lernzeit_stunden, 14)
        self.assertEqual(auswertung_lernziel.geplante_lernzeit_stunden_anzeige, "14 h")

    def test_erfasste_lernzeit_wird_korrekt_aus_lernzeitsessions_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 30, tzinfo=timezone.utc),
            dauer_sekunden=9000,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.erfasste_lernzeit_sekunden, 9000)
        self.assertEqual(auswertung_lernziel.erfasste_lernzeit_stunden, 2.5)
        self.assertEqual(auswertung_lernziel.erfasste_lernzeit_stunden_anzeige, "2.50 h")

    def test_mehrere_grobplanungen_eines_lernziels_werden_korrekt_aufsummiert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=15)

        response = self.client.get(reverse("auswertung"))

        self.assertEqual(response.context["auswertung_lernziele"][0].geplante_lernzeit_stunden, 25)

    def test_mehrere_lernzeitsessions_eines_lernziels_werden_korrekt_aufsummiert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 30, tzinfo=timezone.utc),
            dauer_sekunden=5400,
        )

        response = self.client.get(reverse("auswertung"))

        self.assertEqual(response.context["auswertung_lernziele"][0].erfasste_lernzeit_sekunden, 9000)
        self.assertEqual(response.context["auswertung_lernziele"][0].erfasste_lernzeit_stunden_anzeige, "2.50 h")

    def test_lernziel_ohne_grobplanung_liefert_null_sollstunden(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("auswertung"))

        self.assertEqual(response.context["auswertung_lernziele"][0].geplante_lernzeit_stunden, 0)
        self.assertEqual(response.context["auswertung_lernziele"][0].geplante_lernzeit_stunden_anzeige, "0 h")

    def test_lernziel_ohne_lernzeitsessions_liefert_null_iststunden(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("auswertung"))

        self.assertEqual(response.context["auswertung_lernziele"][0].erfasste_lernzeit_sekunden, 0)
        self.assertEqual(response.context["auswertung_lernziele"][0].erfasste_lernzeit_stunden_anzeige, "0.00 h")

    def test_mehrere_lernziele_bleiben_in_den_summen_sauber_getrennt(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Jan 2026", geplante_stunden=10)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Feb 2026", geplante_stunden=5)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat="Jan 2026", geplante_stunden=7)
        LernzeitSession.objects.create(
            lernziel=erstes_lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=zweites_lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 13, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        lernziele_nach_name = {
            lernziel.modulname: lernziel for lernziel in response.context["auswertung_lernziele"]
        }
        self.assertEqual(lernziele_nach_name["Softwaretechnik"].geplante_lernzeit_stunden, 15)
        self.assertEqual(lernziele_nach_name["Softwaretechnik"].erfasste_lernzeit_stunden_anzeige, "1.00 h")
        self.assertEqual(lernziele_nach_name["Datenbanken"].geplante_lernzeit_stunden, 7)
        self.assertEqual(lernziele_nach_name["Datenbanken"].erfasste_lernzeit_stunden_anzeige, "2.00 h")

    def test_aggregation_vermeidet_doppelte_summen_durch_getrennte_abfragen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=6)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.geplante_lernzeit_stunden, 10)
        self.assertEqual(auswertung_lernziel.erfasste_lernzeit_sekunden, 7200)
        self.assertEqual(auswertung_lernziel.erfasste_lernzeit_stunden_anzeige, "2.00 h")

    def test_soll_und_ist_werte_werden_im_template_angezeigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=18)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 30, tzinfo=timezone.utc),
            dauer_sekunden=9000,
        )

        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, "Softwaretechnik")
        self.assertContains(response, "Soll: 18 h")
        self.assertContains(response, "Ist: 2.50 h")
        self.assertContains(response, 'data-testid="auswertung-modul-row"', html=False)


class AP03AbweichungRegressionTests(TestCase):
    def test_abweichung_wird_korrekt_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=10)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.abweichung_stunden, -8)
        self.assertEqual(auswertung_lernziel.abweichung_stunden_anzeige, "-8.00 h")

    def test_prozentuale_abweichung_wird_korrekt_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.abweichung_prozent, -75)
        self.assertEqual(auswertung_lernziel.abweichung_prozent_anzeige, "-75.00 %")

    def test_lernziel_ohne_planung_vermeidet_division_durch_null(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.abweichung_stunden, 1)
        self.assertIsNone(auswertung_lernziel.abweichung_prozent)
        self.assertEqual(auswertung_lernziel.abweichung_prozent_anzeige, "Keine Planung")

    def test_lernziel_ohne_lernzeit_ergibt_korrekte_abweichung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=12)

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.abweichung_stunden, -12)
        self.assertEqual(auswertung_lernziel.abweichung_prozent_anzeige, "-100.00 %")

    def test_genau_im_plan_ergibt_abweichung_von_null(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=2)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.abweichung_stunden, 0)
        self.assertEqual(auswertung_lernziel.abweichung_stunden_anzeige, "+0.00 h")
        self.assertEqual(auswertung_lernziel.abweichung_prozent_anzeige, "+0.00 %")

    def test_mehr_lernzeit_als_geplant_wird_korrekt_berechnet(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 30, tzinfo=timezone.utc),
            dauer_sekunden=9000,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.abweichung_stunden, 1.5)
        self.assertEqual(auswertung_lernziel.abweichung_stunden_anzeige, "+1.50 h")
        self.assertEqual(auswertung_lernziel.abweichung_prozent_anzeige, "+150.00 %")

    def test_mehrere_lernziele_bleiben_bei_abweichungen_sauber_getrennt(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Jan 2026", geplante_stunden=4)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat="Jan 2026", geplante_stunden=10)
        LernzeitSession.objects.create(
            lernziel=erstes_lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=zweites_lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 17, 0, tzinfo=timezone.utc),
            dauer_sekunden=21600,
        )

        response = self.client.get(reverse("auswertung"))

        lernziele_nach_name = {
            lernziel.modulname: lernziel for lernziel in response.context["auswertung_lernziele"]
        }
        self.assertEqual(lernziele_nach_name["Softwaretechnik"].abweichung_stunden_anzeige, "-3.00 h")
        self.assertEqual(lernziele_nach_name["Datenbanken"].abweichung_stunden_anzeige, "-4.00 h")
        self.assertEqual(lernziele_nach_name["Softwaretechnik"].abweichung_prozent_anzeige, "-75.00 %")
        self.assertEqual(lernziele_nach_name["Datenbanken"].abweichung_prozent_anzeige, "-40.00 %")

    def test_absolute_und_prozentuale_abweichung_werden_im_template_angezeigt(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, "Abweichung: -6.00 h")
        self.assertContains(response, "-75.00 %")


class AP04SollIstChartRegressionTests(TestCase):
    def test_auswertungsseite_laedt_mit_chart_weiterhin_erfolgreich(self):
        response = self.client.get(reverse("auswertung"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<h1>Auswertung</h1>", html=False)

    def test_chart_js_wird_nur_auf_auswertungsseite_eingebunden(self):
        response = self.client.get(reverse("auswertung"))
        dashboard_response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "chart.umd.min.js")
        self.assertNotContains(dashboard_response, "chart.umd.min.js")

    def test_diagramm_canvas_ist_vorhanden(self):
        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, 'data-testid="auswertung-chart-canvas"', html=False)
        self.assertContains(response, 'id="auswertung-soll-ist-chart"', html=False)

    def test_alle_lernziele_werden_an_das_diagramm_uebergeben(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Lernziel.objects.create(modulname="Datenbanken", workload=90)

        response = self.client.get(reverse("auswertung"))

        self.assertEqual(
            response.context["auswertung_chart_daten"]["labels"],
            ["Datenbanken", "Softwaretechnik"],
        )

    def test_soll_und_ist_datensaetze_haben_dieselbe_anzahl_an_eintraegen(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Lernziel.objects.create(modulname="Datenbanken", workload=90)

        response = self.client.get(reverse("auswertung"))

        chart_daten = response.context["auswertung_chart_daten"]
        self.assertEqual(len(chart_daten["labels"]), len(chart_daten["soll_stunden"]))
        self.assertEqual(len(chart_daten["labels"]), len(chart_daten["ist_stunden"]))

    def test_reihenfolge_der_lernziele_bleibt_konsistent(self):
        Lernziel.objects.create(modulname="Erstes Modul", workload=60)
        Lernziel.objects.create(modulname="Zweites Modul", workload=70)

        response = self.client.get(reverse("auswertung"))

        self.assertEqual(
            [lernziel.modulname for lernziel in response.context["auswertung_lernziele"]],
            response.context["auswertung_chart_daten"]["labels"],
        )

    def test_nullwerte_werden_korrekt_ans_diagramm_uebergeben(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("auswertung"))

        chart_daten = response.context["auswertung_chart_daten"]
        self.assertEqual(chart_daten["soll_stunden"], [0])
        self.assertEqual(chart_daten["ist_stunden"], [0.0])

    def test_rechte_balken_visualisierung_wird_dynamisch_aus_ist_werten_abgeleitet(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        LernzeitSession.objects.create(
            lernziel=erstes_lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=zweites_lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 13, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        lernziele_nach_name = {
            lernziel.modulname: lernziel for lernziel in response.context["auswertung_lernziele"]
        }
        self.assertEqual(lernziele_nach_name["Softwaretechnik"].erfasste_lernzeit_balkenbreite, 50)
        self.assertEqual(lernziele_nach_name["Datenbanken"].erfasste_lernzeit_balkenbreite, 100)
        self.assertContains(response, 'data-testid="auswertung-modul-bar-fill"', count=2, html=False)

    def test_mehrere_lernziele_werden_korrekt_visualisiert(self):
        erstes_lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        zweites_lernziel = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        Grobplanung.objects.create(lernziel=erstes_lernziel, monat="Jan 2026", geplante_stunden=10)
        Grobplanung.objects.create(lernziel=zweites_lernziel, monat="Jan 2026", geplante_stunden=7)
        LernzeitSession.objects.create(
            lernziel=erstes_lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )
        LernzeitSession.objects.create(
            lernziel=zweites_lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 30, tzinfo=timezone.utc),
            dauer_sekunden=5400,
        )

        response = self.client.get(reverse("auswertung"))

        chart_daten = response.context["auswertung_chart_daten"]
        self.assertEqual(chart_daten["labels"], ["Datenbanken", "Softwaretechnik"])
        self.assertEqual(chart_daten["soll_stunden"], [7, 10])
        self.assertEqual(chart_daten["ist_stunden"], [1.5, 2.0])
        self.assertContains(response, "Soll (Stunden)")
        self.assertContains(response, "Ist (Stunden)")
        self.assertContains(response, "Lernziele")
        self.assertContains(response, "Lernstunden")


class AP05PlanungsstandRegressionTests(TestCase):
    def test_lernziel_im_plan_erhaelt_passende_bewertung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=2)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.planungsstand, "im_plan")
        self.assertEqual(auswertung_lernziel.planungsstand_anzeige, "Im Plan")
        self.assertEqual(auswertung_lernziel.planungsstand_badge, "bg-success")

    def test_lernziel_hinter_der_planung_erhaelt_passende_bewertung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=5)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.planungsstand, "hinter_planung")
        self.assertEqual(auswertung_lernziel.planungsstand_anzeige, "Hinter Planung")
        self.assertEqual(auswertung_lernziel.planungsstand_badge, "bg-warning text-dark")

    def test_lernziel_ueber_der_planung_erhaelt_passende_bewertung(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=1)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.planungsstand, "ueber_planung")
        self.assertEqual(auswertung_lernziel.planungsstand_anzeige, "Über Planung")
        self.assertEqual(auswertung_lernziel.planungsstand_badge, "bg-info text-dark")

    def test_lernziel_ohne_planung_erhaelt_keine_planung_bewertung(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.planungsstand, "keine_planung")
        self.assertEqual(auswertung_lernziel.planungsstand_anzeige, "Keine Planung")
        self.assertEqual(auswertung_lernziel.planungsstand_badge, "bg-secondary")

    def test_mehrere_lernziele_erhalten_unterschiedliche_bewertungen(self):
        im_plan = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        hinter_planung = Lernziel.objects.create(modulname="Datenbanken", workload=90)
        ueber_planung = Lernziel.objects.create(modulname="Projektmanagement", workload=60)
        keine_planung = Lernziel.objects.create(modulname="Wirtschaftsrecht", workload=30)

        Grobplanung.objects.create(lernziel=im_plan, monat="Jan 2026", geplante_stunden=2)
        Grobplanung.objects.create(lernziel=hinter_planung, monat="Jan 2026", geplante_stunden=4)
        Grobplanung.objects.create(lernziel=ueber_planung, monat="Jan 2026", geplante_stunden=1)

        LernzeitSession.objects.create(
            lernziel=im_plan,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )
        LernzeitSession.objects.create(
            lernziel=hinter_planung,
            startzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 13, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )
        LernzeitSession.objects.create(
            lernziel=ueber_planung,
            startzeit=datetime(2026, 6, 24, 14, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 16, 30, tzinfo=timezone.utc),
            dauer_sekunden=9000,
        )

        response = self.client.get(reverse("auswertung"))

        lernziele_nach_name = {
            lernziel.modulname: lernziel for lernziel in response.context["auswertung_lernziele"]
        }
        self.assertEqual(lernziele_nach_name["Softwaretechnik"].planungsstand_anzeige, "Im Plan")
        self.assertEqual(lernziele_nach_name["Datenbanken"].planungsstand_anzeige, "Hinter Planung")
        self.assertEqual(lernziele_nach_name["Projektmanagement"].planungsstand_anzeige, "Über Planung")
        self.assertEqual(lernziele_nach_name["Wirtschaftsrecht"].planungsstand_anzeige, "Keine Planung")

    def test_bewertung_wird_korrekt_im_template_ausgegeben(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=5)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("auswertung"))

        self.assertContains(response, 'data-testid="auswertung-detail-planungsstand"', html=False)
        self.assertContains(response, "Hinter Planung")
        self.assertContains(response, "bg-warning text-dark")

    def test_bestehende_soll_ist_werte_bleiben_unveraendert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=5)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 30, tzinfo=timezone.utc),
            dauer_sekunden=5400,
        )

        response = self.client.get(reverse("auswertung"))

        auswertung_lernziel = response.context["auswertung_lernziele"][0]
        self.assertEqual(auswertung_lernziel.geplante_lernzeit_stunden, 5)
        self.assertEqual(auswertung_lernziel.erfasste_lernzeit_stunden_anzeige, "1.50 h")
        self.assertEqual(auswertung_lernziel.abweichung_stunden_anzeige, "-3.50 h")

    def test_dashboard_bleibt_unveraendert(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "<h1>Dashboard</h1>", html=False)
        self.assertNotContains(response, "Hinter Planung")
        self.assertNotContains(response, "Im Plan")
        self.assertNotContains(response, "Über Planung")


class AP06PrototypUmfangRegressionTests(TestCase):
    def test_auswertung_erzeugt_keine_handlungsempfehlungen(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=5)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        response = self.client.get(reverse("auswertung"))

        self.assertFalse(hasattr(response.context["auswertung_lernziele"][0], "handlungsempfehlung"))
        self.assertNotContains(response, "Handlungsempfehlung")
        self.assertNotContains(response, "Plane zusätzliche Lernzeit ein")
        self.assertNotContains(response, "Prüfe, ob du deine Planung anpassen möchtest.")

    def test_es_erfolgt_keine_automatische_aenderung_von_planungsdaten(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=5)

        self.client.get(reverse("auswertung"))

        grobplanung.refresh_from_db()
        self.assertEqual(grobplanung.geplante_stunden, 5)
        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel).count(), 1)

    def test_dashboard_bleibt_unveraendert(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "<h1>Dashboard</h1>", html=False)
        self.assertNotContains(response, "Planung eingehalten. Behalte deinen Lernrhythmus bei.")
        self.assertNotContains(response, "Plane zusätzliche Lernzeit ein")
        self.assertNotContains(response, "Prüfe, ob du deine Planung anpassen möchtest.")


class AP07AutomatischeAktualisierungRegressionTests(TestCase):
    def test_neue_lernzeit_aktualisiert_auswertungswerte_nach_reload(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)

        erster_response = self.client.get(reverse("auswertung"))
        erstes_lernziel = erster_response.context["auswertung_lernziele"][0]
        self.assertEqual(erstes_lernziel.erfasste_lernzeit_stunden_anzeige, "0.00 h")
        self.assertEqual(erstes_lernziel.abweichung_stunden_anzeige, "-4.00 h")
        self.assertEqual(erstes_lernziel.planungsstand_anzeige, "Hinter Planung")

        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=10800,
        )

        zweiter_response = self.client.get(reverse("auswertung"))
        zweites_lernziel = zweiter_response.context["auswertung_lernziele"][0]
        self.assertEqual(zweites_lernziel.erfasste_lernzeit_stunden_anzeige, "3.00 h")
        self.assertEqual(zweites_lernziel.abweichung_stunden_anzeige, "-1.00 h")
        self.assertEqual(zweites_lernziel.abweichung_prozent_anzeige, "-25.00 %")
        self.assertEqual(zweites_lernziel.planungsstand_anzeige, "Hinter Planung")
        self.assertFalse(hasattr(zweites_lernziel, "handlungsempfehlung"))

    def test_geaenderte_grobplanung_aktualisiert_auswertungswerte_nach_reload(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=6)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 12, 0, tzinfo=timezone.utc),
            dauer_sekunden=10800,
        )

        erster_response = self.client.get(reverse("auswertung"))
        erstes_lernziel = erster_response.context["auswertung_lernziele"][0]
        self.assertEqual(erstes_lernziel.geplante_lernzeit_stunden, 6)
        self.assertEqual(erstes_lernziel.abweichung_stunden_anzeige, "-3.00 h")
        self.assertEqual(erstes_lernziel.planungsstand_anzeige, "Hinter Planung")

        grobplanung.geplante_stunden = 3
        grobplanung.save(update_fields=["geplante_stunden"])

        zweiter_response = self.client.get(reverse("auswertung"))
        zweites_lernziel = zweiter_response.context["auswertung_lernziele"][0]
        self.assertEqual(zweites_lernziel.geplante_lernzeit_stunden, 3)
        self.assertEqual(zweites_lernziel.abweichung_stunden_anzeige, "+0.00 h")
        self.assertEqual(zweites_lernziel.abweichung_prozent_anzeige, "+0.00 %")
        self.assertEqual(zweites_lernziel.planungsstand_anzeige, "Im Plan")
        self.assertFalse(hasattr(zweites_lernziel, "handlungsempfehlung"))

    def test_statusaenderung_wird_nach_reload_in_auswertung_uebernommen(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=2)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        erster_response = self.client.get(reverse("auswertung"))
        self.assertContains(erster_response, "Im Plan")

        lernziel.status = Lernziel.STATUS_ABGESCHLOSSEN
        lernziel.save(update_fields=["status"])

        zweiter_response = self.client.get(reverse("auswertung"))
        self.assertContains(zweiter_response, "Im Plan")
        self.assertNotContains(zweiter_response, "Planung eingehalten. Behalte deinen Lernrhythmus bei.")

    def test_chart_daten_werden_nach_reload_automatisch_aktualisiert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        grobplanung = Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)

        erster_response = self.client.get(reverse("auswertung"))
        self.assertEqual(erster_response.context["auswertung_chart_daten"]["soll_stunden"], [4])
        self.assertEqual(erster_response.context["auswertung_chart_daten"]["ist_stunden"], [0.0])

        grobplanung.geplante_stunden = 7
        grobplanung.save(update_fields=["geplante_stunden"])
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 30, tzinfo=timezone.utc),
            dauer_sekunden=5400,
        )

        zweiter_response = self.client.get(reverse("auswertung"))
        self.assertEqual(zweiter_response.context["auswertung_chart_daten"]["soll_stunden"], [7])
        self.assertEqual(zweiter_response.context["auswertung_chart_daten"]["ist_stunden"], [1.5])

    def test_kpi_karten_zeigen_nach_reload_aktuelle_werte(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)

        erster_response = self.client.get(reverse("auswertung"))
        self.assertContains(erster_response, "0.00 h")
        self.assertContains(erster_response, "von 4 h geplanter Lernzeit")

        Grobplanung.objects.create(lernziel=lernziel, monat="Feb 2026", geplante_stunden=3)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        zweiter_response = self.client.get(reverse("auswertung"))
        self.assertContains(zweiter_response, "2.00 h")
        self.assertContains(zweiter_response, "von 7 h geplanter Lernzeit")

    def test_mehrere_gleichzeitige_aenderungen_werden_nach_reload_konsistent_uebernommen(self):
        lernziel = Lernziel.objects.create(
            modulname="Softwaretechnik",
            workload=120,
            status=Lernziel.STATUS_OFFEN,
        )
        grobplanung = Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=8)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 0, tzinfo=timezone.utc),
            dauer_sekunden=3600,
        )

        erster_response = self.client.get(reverse("auswertung"))
        erstes_lernziel = erster_response.context["auswertung_lernziele"][0]
        self.assertEqual(erstes_lernziel.geplante_lernzeit_stunden, 8)
        self.assertEqual(erstes_lernziel.erfasste_lernzeit_stunden_anzeige, "1.00 h")
        self.assertEqual(erstes_lernziel.planungsstand_anzeige, "Hinter Planung")

        grobplanung.geplante_stunden = 2
        grobplanung.save(update_fields=["geplante_stunden"])
        lernziel.status = Lernziel.STATUS_ERREICHT
        lernziel.save(update_fields=["status"])
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 11, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 13, 0, tzinfo=timezone.utc),
            dauer_sekunden=7200,
        )

        zweiter_response = self.client.get(reverse("auswertung"))
        zweites_lernziel = zweiter_response.context["auswertung_lernziele"][0]
        self.assertEqual(zweites_lernziel.geplante_lernzeit_stunden, 2)
        self.assertEqual(zweites_lernziel.erfasste_lernzeit_stunden_anzeige, "3.00 h")
        self.assertEqual(zweites_lernziel.abweichung_stunden_anzeige, "+1.00 h")
        self.assertEqual(zweites_lernziel.abweichung_prozent_anzeige, "+50.00 %")
        self.assertEqual(zweites_lernziel.planungsstand_anzeige, "Über Planung")
        self.assertFalse(hasattr(zweites_lernziel, "handlungsempfehlung"))
        self.assertEqual(zweiter_response.context["auswertung_chart_daten"]["soll_stunden"], [2])
        self.assertEqual(zweiter_response.context["auswertung_chart_daten"]["ist_stunden"], [3.0])
        self.assertContains(zweiter_response, "3.00 h")
        self.assertContains(zweiter_response, "von 2 h geplanter Lernzeit")

    def test_dashboard_bleibt_als_regression_unveraendert(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan 2026", geplante_stunden=4)
        LernzeitSession.objects.create(
            lernziel=lernziel,
            startzeit=datetime(2026, 6, 24, 9, 0, tzinfo=timezone.utc),
            endzeit=datetime(2026, 6, 24, 10, 30, tzinfo=timezone.utc),
            dauer_sekunden=5400,
        )

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "<h1>Dashboard</h1>", html=False)
        self.assertContains(response, "Geplante Lernzeit: 4 h")
        self.assertContains(response, "Erfasste Lernzeit: 1.50 h")
        self.assertContains(response, "Fortschritt: 37.50 %")
        self.assertNotContains(response, "Planung eingehalten. Behalte deinen Lernrhythmus bei.")
        self.assertNotContains(response, "Hinter Planung")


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
