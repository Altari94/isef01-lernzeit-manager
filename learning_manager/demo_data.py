from learning_manager.models import Grobplanung, LernzeitSession, Lernziel, Zwischenziel


MONATSNAMEN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]

DEMO_LERNZIELE = [
    {
        "modulname": "Statistik",
        "workload": 10,
        "zieltyp": Lernziel.ZIELTYP_MODUL,
        "pruefungsdatum_offset": None,
        "status": Lernziel.STATUS_OFFEN,
        "grobplanung_eintraege": [],
        "zwischenziele": [],
        "sessions": [],
    },
    {
        "modulname": "Usability Engineering",
        "workload": 16,
        "zieltyp": "",
        "pruefungsdatum_offset": None,
        "status": Lernziel.STATUS_ABGESCHLOSSEN,
        "grobplanung_eintraege": [
            {"monats_offset": 1, "stunden": 4},
        ],
        "zwischenziele": [
            {
                "beschreibung": "Interviewleitfaden fertigstellen",
                "tage_offset": 2,
                "stunden": 2,
                "status": Zwischenziel.STATUS_ABGESCHLOSSEN,
            },
        ],
        "sessions": [
            {"tage_offset": -2, "startstunde": 12, "dauer_minuten": 60},
        ],
    },
    {
        "modulname": "Software Engineering Projekt",
        "workload": 18,
        "zieltyp": Lernziel.ZIELTYP_MODUL,
        "pruefungsdatum_offset": None,
        "status": Lernziel.STATUS_IN_BEARBEITUNG,
        "grobplanung_eintraege": [
            {"monats_offset": 0, "stunden": 4},
            {"monats_offset": 1, "stunden": 2},
            {"monats_offset": 2, "stunden": 2},
        ],
        "zwischenziele": [
            {
                "beschreibung": "Sprint-Backlog schaerfen",
                "tage_offset": 1,
                "stunden": 5,
                "status": Zwischenziel.STATUS_IN_BEARBEITUNG,
            },
            {
                "beschreibung": "Review-Meeting vorbereiten",
                "tage_offset": 7,
                "stunden": 4,
                "status": Zwischenziel.STATUS_OFFEN,
            },
        ],
        "sessions": [],
    },
    {
        "modulname": "Wirtschaftsrecht",
        "workload": 6,
        "zieltyp": Lernziel.ZIELTYP_MODUL,
        "pruefungsdatum_offset": 14,
        "status": Lernziel.STATUS_ABGESCHLOSSEN,
        "grobplanung_eintraege": [
            {"monats_offset": 0, "stunden": 2},
            {"monats_offset": 1, "stunden": 2},
            {"monats_offset": 2, "stunden": 2},
        ],
        "zwischenziele": [
            {
                "beschreibung": "Faelle zum Vertragsrecht abschliessen",
                "tage_offset": 5,
                "stunden": 2,
                "status": Zwischenziel.STATUS_ABGESCHLOSSEN,
            },
            {
                "beschreibung": "Lernkarten wiederholen",
                "tage_offset": 12,
                "stunden": 1,
                "status": Zwischenziel.STATUS_ERREICHT,
            },
        ],
        "sessions": [
            {"tage_offset": -8, "startstunde": 9, "dauer_minuten": 120},
            {"tage_offset": -7, "startstunde": 11, "dauer_minuten": 120},
            {"tage_offset": -5, "startstunde": 16, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "Projektmanagement",
        "workload": 6,
        "zieltyp": Lernziel.ZIELTYP_BERICHT,
        "pruefungsdatum_offset": 3,
        "status": Lernziel.STATUS_ERREICHT,
        "grobplanung_eintraege": [
            {"monats_offset": 0, "stunden": 3},
            {"monats_offset": 1, "stunden": 3},
            {"monats_offset": 2, "stunden": 2},
        ],
        "zwischenziele": [],
        "sessions": [
            {"tage_offset": -6, "startstunde": 10, "dauer_minuten": 120},
            {"tage_offset": -4, "startstunde": 13, "dauer_minuten": 120},
            {"tage_offset": -2, "startstunde": 15, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "Datenbanken",
        "workload": 8,
        "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
        "pruefungsdatum_offset": 0,
        "status": Lernziel.STATUS_OFFEN,
        "grobplanung_eintraege": [
            {"monats_offset": 0, "stunden": 3},
            {"monats_offset": 1, "stunden": 3},
            {"monats_offset": 2, "stunden": 2},
        ],
        "zwischenziele": [
            {
                "beschreibung": "SQL-Joins festigen",
                "tage_offset": 4,
                "stunden": 4,
                "status": Zwischenziel.STATUS_OFFEN,
            },
        ],
        "sessions": [
            {"tage_offset": -3, "startstunde": 8, "dauer_minuten": 120},
            {"tage_offset": -2, "startstunde": 15, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "Softwaretechnik",
        "workload": 20,
        "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
        "pruefungsdatum_offset": 30,
        "status": Lernziel.STATUS_IN_BEARBEITUNG,
        "grobplanung_eintraege": [
            {"monats_offset": 2, "stunden": 8},
        ],
        "zwischenziele": [
            {
                "beschreibung": "Sequenzdiagramme wiederholen",
                "tage_offset": 9,
                "stunden": 2,
                "status": Zwischenziel.STATUS_IN_BEARBEITUNG,
            },
        ],
        "sessions": [
            {"tage_offset": -2, "startstunde": 9, "dauer_minuten": 120},
        ],
    },
    {
        "modulname": "IT-Sicherheit",
        "workload": 12,
        "zieltyp": Lernziel.ZIELTYP_KLAUSUR,
        "pruefungsdatum_offset": 1,
        "status": Lernziel.STATUS_OFFEN,
        "grobplanung_eintraege": [
            {"monats_offset": 0, "stunden": 4},
        ],
        "zwischenziele": [
            {
                "beschreibung": "Kryptographie-Aufgaben rechnen",
                "tage_offset": 6,
                "stunden": 2,
                "status": Zwischenziel.STATUS_OFFEN,
            },
            {
                "beschreibung": "Alte Klausur bearbeiten",
                "tage_offset": 13,
                "stunden": 3,
                "status": Zwischenziel.STATUS_IN_BEARBEITUNG,
            },
        ],
        "sessions": [
            {"tage_offset": -2, "startstunde": 17, "dauer_minuten": 120},
            {"tage_offset": -2, "startstunde": 19, "dauer_minuten": 240},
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
