from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from learning_manager.demo_data import DEMO_LERNZIELE, MONATSNAMEN, clear_application_data
from learning_manager.models import Grobplanung, LernzeitSession, Lernziel, Zwischenziel


class Command(BaseCommand):
    help = (
        "Erzeugt reproduzierbare lokale Demo-Daten fuer UC01 bis UC08. "
        "Der Command setzt vorher alle vorhandenen Anwendungsdaten zurueck."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Loescht zuerst bestehende Demo-Daten und erzeugt sie anschliessend neu.",
        )

    def handle(self, *args, **options):
        heute = timezone.localdate()
        monatslabels = self._monatslabels(heute.replace(day=1), 6)

        with transaction.atomic():
            geloeschte_anzahl = clear_application_data()
            if options["reset"]:
                self.stdout.write(f"Anwendungsdaten geloescht: {geloeschte_anzahl}")

            for eintrag in DEMO_LERNZIELE:
                lernziel = Lernziel.objects.create(
                    modulname=eintrag["modulname"],
                    workload=eintrag["workload"],
                    zieltyp=eintrag["zieltyp"],
                    pruefungsdatum=(
                        heute + timedelta(days=eintrag["pruefungsdatum_offset"])
                        if eintrag["pruefungsdatum_offset"] is not None
                        else None
                    ),
                    planungsbeginn=heute.replace(day=1),
                    status=eintrag["status"],
                )

                if "grobplanung_eintraege" in eintrag:
                    for planungseintrag in eintrag["grobplanung_eintraege"]:
                        Grobplanung.objects.create(
                            lernziel=lernziel,
                            monat=monatslabels[planungseintrag["monats_offset"]],
                            geplante_stunden=planungseintrag["stunden"],
                        )
                else:
                    for index, stunden in enumerate(eintrag["grobplanung"]):
                        Grobplanung.objects.create(
                            lernziel=lernziel,
                            monat=monatslabels[index],
                            geplante_stunden=stunden,
                        )

                for zwischenziel_daten in eintrag["zwischenziele"]:
                    zieldatum = heute + timedelta(days=zwischenziel_daten["tage_offset"])
                    Zwischenziel.objects.create(
                        lernziel=lernziel,
                        beschreibung=zwischenziel_daten["beschreibung"],
                        zieldatum=zieldatum,
                        geplante_stunden=zwischenziel_daten["stunden"],
                        status=zwischenziel_daten["status"],
                        kalenderwoche=zieldatum.isocalendar().week,
                    )

                for session_daten in eintrag["sessions"]:
                    startzeit = self._make_aware_datetime(
                        heute + timedelta(days=session_daten["tage_offset"]),
                        session_daten["startstunde"],
                    )
                    endzeit = startzeit + timedelta(minutes=session_daten["dauer_minuten"])
                    LernzeitSession.objects.create(
                        lernziel=lernziel,
                        startzeit=startzeit,
                        endzeit=endzeit,
                        dauer_sekunden=session_daten["dauer_minuten"] * 60,
                    )

        self.stdout.write(self.style.SUCCESS("Demo-Daten erfolgreich erzeugt."))
        self.stdout.write(f"Anwendungsdaten geloescht: {geloeschte_anzahl}")
        self.stdout.write(f"Lernziele: {Lernziel.objects.count()}")
        self.stdout.write(f"Grobplanungen: {Grobplanung.objects.count()}")
        self.stdout.write(f"Zwischenziele: {Zwischenziel.objects.count()}")
        self.stdout.write(f"Lernzeit-Sessions: {LernzeitSession.objects.count()}")

    def _monatslabels(self, startdatum, anzahl):
        labels = []
        jahr = startdatum.year
        monat = startdatum.month

        for _ in range(anzahl):
            labels.append(f"{MONATSNAMEN[monat - 1]} {jahr}")
            monat += 1
            if monat > 12:
                monat = 1
                jahr += 1

        return labels

    def _make_aware_datetime(self, datum, stunde):
        naiv = datetime.combine(datum, time(hour=stunde, minute=0))
        return timezone.make_aware(naiv, timezone.get_current_timezone())
