# ISEF01 Lernzeit-Manager

Prototypische Webanwendung zur Planung, Erfassung und Auswertung von Lernzeiten für Studierende.

## Projektziel

Ziel des Projekts ist die Entwicklung eines Lernzeit-Managers, mit dem Studierende ihre Lernziele planen, Lernzeiten erfassen und ihren Fortschritt nachvollziehen können.

Der Fokus liegt auf der Umsetzung eines funktionsfähigen Prototyps im Rahmen des Moduls ISEF01.

## Projektteam

- Thorsten Gallmann – Projektleitung
- Andreas Felten – Requirements Engineering & Testing
- Marcel Kröncke – Lead Developer
- Shannon Pfalzgraf – Requirements Engineering & UI/UX

## Aktueller Projektstatus

Das Projekt befindet sich derzeit in der Konzeptions- und Planungsphase.

Die fachlichen Anforderungen werden im Rahmen der Meilensteine konkretisiert und anschließend technisch umgesetzt.

## Aktuell favorisierte Technologien

- Python
- Django
- HTML / CSS / Bootstrap
- SQLite
- GitHub
- Render

Hinweis: Die finale Technologieauswahl erfolgt im Rahmen von MS3.

## Repository

Dieses Repository dient als zentrale Ablage für Quellcode, Dokumentation und technische Artefakte des Projekts.


## Lokale Einrichtung

### Voraussetzungen

* Python 3.13
* Git
* PyCharm oder eine andere Python-IDE

### Repository klonen

```bash
git clone https://github.com/Altari94/isef01-lernzeit-manager.git
cd isef01-lernzeit-manager
```

### Virtuelle Umgebung erstellen

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

### Datenbank vorbereiten

```bash
python manage.py migrate
```

### Entwicklungsserver starten

```bash
python manage.py runserver
```

Die Anwendung ist anschließend unter folgender Adresse erreichbar:

```text
http://127.0.0.1:8000/
```

## Branch-Struktur

* `main`: freigegebener und stabiler Stand
* `develop`: gemeinsamer Entwicklungs- und Teststand
* `feature/<name>`: Umsetzung einzelner Funktionen
* `fix/<name>`: Fehlerkorrekturen

Neue Funktionen werden nicht direkt auf `main` entwickelt.
