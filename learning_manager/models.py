from django.db import models


class Lernziel(models.Model):
    """
    Zentrales Datenobjekt der Anwendung.

    UC01: Lernziele festlegen.
    Ein Lernziel bildet die Grundlage für Planung, Lernzeiterfassung,
    Meilensteine, Auswertung und Erinnerungen.
    """

    STATUS_OFFEN = "offen"
    STATUS_IN_BEARBEITUNG = "in_bearbeitung"
    STATUS_ERREICHT = "erreicht"
    STATUS_ABGESCHLOSSEN = "abgeschlossen"

    STATUS_CHOICES = [
        (STATUS_OFFEN, "Offen"),
        (STATUS_IN_BEARBEITUNG, "In Bearbeitung"),
        (STATUS_ERREICHT, "Erreicht"),
        (STATUS_ABGESCHLOSSEN, "Abgeschlossen"),
    ]

    ZIELTYP_KLAUSUR = "klausur"
    ZIELTYP_BERICHT = "bericht"
    ZIELTYP_MODUL = "modul"

    ZIELTYP_CHOICES = [
        (ZIELTYP_KLAUSUR, "Klausur bestehen"),
        (ZIELTYP_BERICHT, "Bericht einreichen"),
        (ZIELTYP_MODUL, "Modul abschließen"),
    ]

    modulname = models.CharField(max_length=100)
    workload = models.PositiveIntegerField()

    zieltyp = models.CharField(
        max_length=30,
        choices=ZIELTYP_CHOICES,
        blank=True,
    )

    pruefungsdatum = models.DateField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default=STATUS_OFFEN,
    )

    vollstaendig = models.BooleanField(
        default=False,
    )

    erstellt_am = models.DateTimeField(
        auto_now_add=True,
    )

    def save(self, *args, **kwargs):
        """
        AK.01.2:
        Ein Lernziel gilt als vollständig beschrieben,
        wenn Zieltyp und Prüfungsdatum zusätzlich vorhanden sind.
        """
        self.vollstaendig = bool(self.zieltyp and self.pruefungsdatum)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.modulname