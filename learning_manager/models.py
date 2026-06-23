"""
Models für die Lernziel-Komponente.

Enthält die Datendefinition und Geschäftslogik für UC01: Lernziele festlegen.
"""

from datetime import timedelta
from django.db import models
from django.utils import timezone


class Lernziel(models.Model):
    """
    Modell für ein Lernziel.

    Akzeptanzkriterien:
    - AK.01.1: Ein Lernziel gilt als angelegt, wenn Modulname und Workload erfasst wurden.
    - AK.01.2: Ein Lernziel gilt als vollständig beschrieben, wenn zusätzlich ein
               Prüfungsdatum und ein Zieltyp hinterlegt sind.
    - AK.01.4: Das System ordnet dem Lernziel einen Planungszeitraum von max. 6 Monaten zu.
    """

    # AK.01.1: Mindestangaben
    modulname = models.CharField(
        max_length=200,
        help_text="Modulname (von AK.01.1: Mindestangabe)"
    )
    workload = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Workload in Stunden (von AK.01.1: Mindestangabe)"
    )

    # AK.01.2: Zusätzliche Angaben für Vollständigkeit
    zieltyp = models.CharField(
        max_length=100,
        blank=True,
        help_text="Zieltyp (von AK.01.2: erforderlich für Vollständigkeit)"
    )
    pruefungsdatum = models.DateField(
        null=True,
        blank=True,
        help_text="Prüfungsdatum (von AK.01.2: erforderlich für Vollständigkeit)"
    )

    # Optionale Angabe
    notizen = models.TextField(
        blank=True,
        help_text="Optionale Notizen"
    )

    # Metadaten
    erstellt_am = models.DateTimeField(auto_now_add=True)
    aktualisiert_am = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Lernziel"
        verbose_name_plural = "Lernziele"
        ordering = ["-erstellt_am"]

    def __str__(self):
        return f"{self.modulname} (Workload: {self.workload}h)"

    def ist_angelegt(self):
        """
        AK.01.1: Ein Lernziel gilt als angelegt, wenn Modulname und Workload erfasst wurden.
        """
        return bool(self.modulname and self.workload)

    def ist_vollstaendig(self):
        """
        AK.01.2: Ein Lernziel gilt als vollständig beschrieben, wenn zusätzlich
                 ein Prüfungsdatum und ein Zieltyp hinterlegt sind.
        """
        return (
            self.ist_angelegt()
            and bool(self.zieltyp)
            and bool(self.pruefungsdatum)
        )

    def planungszeitraum_ende(self):
        """
        AK.01.4: Das System ordnet dem Lernziel einen Planungszeitraum von max. 6 Monaten zu.

        Berechnet das Ende des Planungszeitraums als 6 Monate nach dem Erstellungsdatum.
        """
        return self.erstellt_am + timedelta(days=180)  # ca. 6 Monate

