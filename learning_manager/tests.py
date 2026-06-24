from django.test import TestCase
from django.urls import reverse

from .models import Grobplanung, Lernziel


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
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan", geplante_stunden=10)

        self.client.post(reverse("planung"), data={
            "lernziel_id": lernziel.id,
            "jan": 22,
            "feb": 15,
            "maer": 25,
            "apr": 20,
            "mai": 20,
            "jun": 20,
        })

        self.assertEqual(Grobplanung.objects.filter(lernziel=lernziel, monat="Jan").count(), 1)
        self.assertEqual(
            Grobplanung.objects.get(lernziel=lernziel, monat="Jan").geplante_stunden,
            22,
        )

    def test_saved_grobplanung_values_are_visible_after_reloading_planung_page(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        Grobplanung.objects.create(lernziel=lernziel, monat="Jan", geplante_stunden=20)
        Grobplanung.objects.create(lernziel=lernziel, monat="Feb", geplante_stunden=15)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="20"', html=False)
        self.assertContains(response, 'value="15"', html=False)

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
