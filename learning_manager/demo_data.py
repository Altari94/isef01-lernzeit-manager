from learning_manager.models import Grobplanung, LernzeitSession, Lernziel, Zwischenziel


MONATSNAMEN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]

DEMO_LERNZIELE = [
    {
        "modulname": "Softwaretechnik",
        "workload": 24,
        "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
        "pruefungsdatum_offset": 0,
        "status": Lernziel.STATUS_IN_BEARBEITUNG,
        "grobplanung": [2, 3, 3],
        "zwischenziele": [
            {"beschreibung": "Sequenzdiagramme wiederholen", "tage_offset": 1, "stunden": 2, "status": Zwischenziel.STATUS_IN_BEARBEITUNG},
            {"beschreibung": "Mock-Klausur loesen", "tage_offset": 9, "stunden": 3, "status": Zwischenziel.STATUS_OFFEN},
        ],
        "sessions": [
            {"tage_offset": -3, "startstunde": 9, "dauer_minuten": 60},
            {"tage_offset": -2, "startstunde": 10, "dauer_minuten": 30},
            {"tage_offset": -2, "startstunde": 18, "dauer_minuten": 30},
        ],
    },
    {
        "modulname": "Datenbanken",
        "workload": 8,
        "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
        "pruefungsdatum_offset": 1,
        "status": Lernziel.STATUS_OFFEN,
        "grobplanung": [3, 3, 2],
        "zwischenziele": [
            {"beschreibung": "SQL-Joins festigen", "tage_offset": 4, "stunden": 4, "status": Zwischenziel.STATUS_OFFEN},
        ],
        "sessions": [
            {"tage_offset": -3, "startstunde": 8, "dauer_minuten": 120},
            {"tage_offset": -2, "startstunde": 15, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "Projektmanagement",
        "workload": 6,
        "zieltyp": Lernziel.ZIELTYP_BERICHT,
        "pruefungsdatum_offset": 3,
        "status": Lernziel.STATUS_ERREICHT,
        "grobplanung": [2, 2, 4],
        "zwischenziele": [],
        "sessions": [
            {"tage_offset": -6, "startstunde": 10, "dauer_minuten": 120},
            {"tage_offset": -4, "startstunde": 13, "dauer_minuten": 120},
            {"tage_offset": -2, "startstunde": 15, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "Wirtschaftsrecht",
        "workload": 6,
        "zieltyp": Lernziel.ZIELTYP_MODUL,
        "pruefungsdatum_offset": 14,
        "status": Lernziel.STATUS_ABGESCHLOSSEN,
        "grobplanung": [2, 2, 2],
        "zwischenziele": [
            {"beschreibung": "Faelle zum Vertragsrecht abschliessen", "tage_offset": 5, "stunden": 2, "status": Zwischenziel.STATUS_ABGESCHLOSSEN},
            {"beschreibung": "Lernkarten wiederholen", "tage_offset": 12, "stunden": 1, "status": Zwischenziel.STATUS_ERREICHT},
        ],
        "sessions": [
            {"tage_offset": -8, "startstunde": 9, "dauer_minuten": 120},
            {"tage_offset": -7, "startstunde": 11, "dauer_minuten": 120},
            {"tage_offset": -5, "startstunde": 16, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "Software Engineering Projekt",
        "workload": 18,
        "zieltyp": Lernziel.ZIELTYP_MODUL,
        "pruefungsdatum_offset": None,
        "status": Lernziel.STATUS_IN_BEARBEITUNG,
        "grobplanung": [4, 2, 2],
        "zwischenziele": [
            {"beschreibung": "Sprint-Backlog schaerfen", "tage_offset": 1, "stunden": 5, "status": Zwischenziel.STATUS_IN_BEARBEITUNG},
            {"beschreibung": "Review-Meeting vorbereiten", "tage_offset": 7, "stunden": 4, "status": Zwischenziel.STATUS_OFFEN},
        ],
        "sessions": [],
    },
    {
        "modulname": "IT-Sicherheit",
        "workload": 4,
        "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
        "pruefungsdatum_offset": 30,
        "status": Lernziel.STATUS_OFFEN,
        "grobplanung": [1, 1, 2],
        "zwischenziele": [
            {"beschreibung": "Kryptographie-Aufgaben rechnen", "tage_offset": 6, "stunden": 2, "status": Zwischenziel.STATUS_OFFEN},
            {"beschreibung": "Alte Klausur bearbeiten", "tage_offset": 13, "stunden": 3, "status": Zwischenziel.STATUS_IN_BEARBEITUNG},
        ],
        "sessions": [
            {"tage_offset": -2, "startstunde": 17, "dauer_minuten": 120},
            {"tage_offset": -2, "startstunde": 19, "dauer_minuten": 240},
        ],
    },
    {
        "modulname": "Usability Engineering",
        "workload": 10,
        "zieltyp": "",
        "pruefungsdatum_offset": None,
        "status": Lernziel.STATUS_ABGESCHLOSSEN,
        "grobplanung_eintraege": [
            {"monats_offset": 1, "stunden": 4},
        ],
        "zwischenziele": [
            {"beschreibung": "Interviewleitfaden fertigstellen", "tage_offset": 2, "stunden": 2, "status": Zwischenziel.STATUS_ABGESCHLOSSEN},
        ],
        "sessions": [
            {"tage_offset": -2, "startstunde": 12, "dauer_minuten": 60},
        ],
    },
]


def demo_modulnamen():
    return [eintrag["modulname"] for eintrag in DEMO_LERNZIELE]


def clear_application_data():
    geloeschte_objekte = 0

    for modell in (LernzeitSession, Zwischenziel, Grobplanung, Lernziel):
        geloeschte_objekte += modell.objects.all().delete()[0]

    return geloeschte_objekte
