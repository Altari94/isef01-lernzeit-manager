from django.core.management.base import BaseCommand
from django.db import transaction

from learning_manager.demo_data import clear_application_data


class Command(BaseCommand):
    help = "Loescht alle Anwendungsdaten der Entwicklungsdatenbank, ohne Demo-Daten neu zu erzeugen."

    def handle(self, *args, **options):
        with transaction.atomic():
            geloeschte_objekte = clear_application_data()

        self.stdout.write(self.style.SUCCESS("Anwendungsdaten erfolgreich geloescht."))
        self.stdout.write(f"Entfernte Objekte: {geloeschte_objekte}")
