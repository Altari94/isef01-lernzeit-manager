from django.test import TestCase
from django.urls import reverse

from .forms import LernzielForm
from .models import Lernziel


class LernzielFormTests(TestCase):
    def test_modulname_is_required(self):
        form = LernzielForm(data={
            "modulname": "",
            "workload": 120,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("modulname", form.errors)

    def test_workload_is_required(self):
        form = LernzielForm(data={
            "modulname": "Softwaretechnik",
            "workload": "",
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("workload", form.errors)

    def test_workload_must_be_greater_than_zero(self):
        form = LernzielForm(data={
            "modulname": "Softwaretechnik",
            "workload": 0,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertFalse(form.is_valid())
        self.assertIn("workload", form.errors)
        self.assertIn("Der Workload muss größer als 0 sein.", form.errors["workload"])

    def test_zieltyp_remains_optional(self):
        form = LernzielForm(data={
            "modulname": "Softwaretechnik",
            "workload": 120,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertTrue(form.is_valid())

    def test_pruefungsdatum_remains_optional(self):
        form = LernzielForm(data={
            "modulname": "Softwaretechnik",
            "workload": 120,
            "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
            "pruefungsdatum": "",
        })

        self.assertTrue(form.is_valid())


class LernzielViewTests(TestCase):
    def test_invalid_lernziel_is_not_saved(self):
        response = self.client.post(reverse("lernziele"), data={
            "modulname": "Softwaretechnik",
            "workload": 0,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Lernziel.objects.count(), 0)
        self.assertContains(response, "Der Workload muss größer als 0 sein.")

    def test_field_errors_are_rendered_on_the_page(self):
        response = self.client.post(reverse("lernziele"), data={
            "modulname": "",
            "workload": "",
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bitte gib einen Modulnamen ein.")
        self.assertContains(response, "Bitte gib den Workload an.")

    def test_valid_lernziel_is_saved(self):
        response = self.client.post(reverse("lernziele"), data={
            "modulname": "Softwaretechnik",
            "workload": 120,
            "zieltyp": "",
            "pruefungsdatum": "",
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Lernziel.objects.count(), 1)


class PlanungViewTests(TestCase):
    def test_planung_loads_existing_lernziele(self):
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, lernziel.modulname)

    def test_planung_selects_requested_lernziel(self):
        Lernziel.objects.create(modulname="Datenbanken", workload=90)
        lernziel = Lernziel.objects.create(modulname="Softwaretechnik", workload=120)

        response = self.client.get(reverse("planung"), {"lernziel": lernziel.id})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ausgewaehltes_lernziel"], lernziel)
        self.assertContains(response, f'value="{lernziel.id}" selected', html=False)

    def test_planung_defaults_to_first_available_lernziel(self):
        Lernziel.objects.create(modulname="Softwaretechnik", workload=120)
        neueres_lernziel = Lernziel.objects.create(modulname="Projektmanagement", workload=80)

        response = self.client.get(reverse("planung"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["ausgewaehltes_lernziel"], neueres_lernziel)
