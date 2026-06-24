from django.db import models

from datetime import timedelta
from django.utils import timezone


class ZielStatus(models.TextChoices):
    OFFEN = "offen", "Offen"
    IN_BEARBEITUNG = "in_bearbeitung", "In Bearbeitung"
    ERREICHT = "erreicht", "Erreicht"
    ABGESCHLOSSEN = "abgeschlossen", "Abgeschlossen"


class Lernziel(models.Model):
    """
    Zentrales Datenobjekt der Anwendung.

    UC01: Lernziele festlegen.
    Ein Lernziel bildet die Grundlage für Planung, Lernzeiterfassung,
    Meilensteine, Auswertung und Erinnerungen.
    """

    STATUS_OFFEN = ZielStatus.OFFEN
    STATUS_IN_BEARBEITUNG = ZielStatus.IN_BEARBEITUNG
    STATUS_ERREICHT = ZielStatus.ERREICHT
    STATUS_ABGESCHLOSSEN = ZielStatus.ABGESCHLOSSEN

    STATUS_CHOICES = ZielStatus.choices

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

    planungsbeginn = models.DateField(
        null=True,
        blank=True,
    )

    planungsende = models.DateField(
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

    class Meta:
        verbose_name = "Lernziel"
        verbose_name_plural = "Lernziele"

    def save(self, *args, **kwargs):
        """
        AK.01.2:
        Ein Lernziel gilt als vollständig beschrieben,
        wenn Zieltyp und Prüfungsdatum zusätzlich vorhanden sind.

        AK.01.4:
        Das System ordnet dem Lernziel einen Planungszeitraum
        von maximal sechs Monaten zu.
        """
        self.vollstaendig = bool(self.zieltyp and self.pruefungsdatum)

        if not self.planungsbeginn:
            self.planungsbeginn = timezone.now().date()

        if self.planungsbeginn and not self.planungsende:
            self.planungsende = self.planungsbeginn + timedelta(days=183)

        super().save(*args, **kwargs)

    def __str__(self):
        return self.modulname


class Grobplanung(models.Model):
    lernziel = models.ForeignKey(
        Lernziel,
        on_delete=models.CASCADE,
        related_name="grobplanungen",
    )
    monat = models.CharField(max_length=20)
    geplante_stunden = models.PositiveIntegerField()
    erstellt_am = models.DateTimeField(auto_now_add=True)
    aktualisiert_am = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Grobplanung"
        verbose_name_plural = "Grobplanungen"

    def __str__(self):
        return f"{self.lernziel.modulname} - {self.monat} ({self.geplante_stunden} h)"


class Zwischenziel(models.Model):
    STATUS_OFFEN = ZielStatus.OFFEN
    STATUS_IN_BEARBEITUNG = ZielStatus.IN_BEARBEITUNG
    STATUS_ERREICHT = ZielStatus.ERREICHT
    STATUS_ABGESCHLOSSEN = ZielStatus.ABGESCHLOSSEN

    STATUS_CHOICES = ZielStatus.choices

    lernziel = models.ForeignKey(
        Lernziel,
        on_delete=models.CASCADE,
        related_name="zwischenziele",
    )
    beschreibung = models.CharField(max_length=255)
    zieldatum = models.DateField()
    geplante_stunden = models.PositiveIntegerField()
    kalenderwoche = models.PositiveIntegerField()
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default=STATUS_OFFEN,
    )
    erstellt_am = models.DateTimeField(auto_now_add=True)
    aktualisiert_am = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Zwischenziel"
        verbose_name_plural = "Zwischenziele"

    def save(self, *args, **kwargs):
        self.kalenderwoche = self.zieldatum.isocalendar().week
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.lernziel.modulname} - {self.beschreibung} "
            f"(KW {self.kalenderwoche}, {self.geplante_stunden} h)"
        )


class LernzeitSession(models.Model):
    lernziel = models.ForeignKey(
        Lernziel,
        on_delete=models.CASCADE,
        related_name="lernzeit_sessions",
    )
    startzeit = models.DateTimeField()
    endzeit = models.DateTimeField()
    dauer_sekunden = models.PositiveIntegerField()
    erstellt_am = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Lernzeit-Session"
        verbose_name_plural = "Lernzeit-Sessions"

    def __str__(self):
        return f"{self.lernziel.modulname} - {self.dauer_sekunden} Sek."
