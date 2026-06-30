# ISEF01 Lernzeit-Manager

Prototypische Webanwendung zur Planung, Erfassung und Auswertung von Lernzeiten für Studierende.

## Projektziel

Ziel des Projekts ist die Entwicklung eines Lernzeit-Managers, mit dem Studierende Lernziele definieren, Lernzeiten planen, Lernzeiten erfassen und ihren Fortschritt nachvollziehen können.

Die Anwendung wird als browserbasierte Webanwendung umgesetzt und dient als funktionaler Prototyp im Rahmen des Moduls ISEF01.

## Projektteam

* Thorsten Gallmann – Projektleitung
* Andreas Felten – Requirements Engineering & Testing
* Marcel Kröncke – Lead Developer
* Shannon Pfalzgraf – Requirements Engineering & UI/UX

## Projektstatus

Das Projekt befindet sich aktuell in der Entwicklungsphase (MS4).

Die fachlichen Anforderungen wurden im Rahmen von MS3 spezifiziert und werden nun schrittweise umgesetzt, getestet und bereitgestellt.

## Technologiestack

* Python 3.13
* Django
* HTML
* CSS
* Bootstrap
* SQLite
* GitHub
* Render

## Projektstruktur

```text
config/
    Django-Konfiguration

learning_manager/
    Models
    Views
    Forms
    URLs
    Fachlogik

templates/
    Benutzeroberfläche

static/
    CSS
    JavaScript
    Bilder

docs/
    Projektdokumentation
```

## Entwicklungsansatz

Die Umsetzung erfolgt Use-Case-orientiert.

Für jeden Use Case wird zunächst ein UI-Grundgerüst auf Basis der Mockups erstellt. Anschließend werden Datenmodell, Fachlogik und Persistenz schrittweise integriert.

Die fachliche Abnahme erfolgt anhand der definierten Akzeptanzkriterien und Testfälle. Die Oberfläche wird während der Entwicklung iterativ verfeinert.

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

## Branch-Strategie

* `main` → produktiver und deploybarer Stand
* `develop` → gemeinsamer Entwicklungs- und Teststand
* `feature/<name>` → Umsetzung einzelner Use Cases oder Funktionen
* `fix/<name>` → Fehlerkorrekturen

Neue Funktionen werden ausschließlich über Feature-Branches entwickelt und anschließend über Pull Requests in `develop` integriert.

Erfolgreich getestete Änderungen werden von `develop` nach `main` übernommen.

## Render Deployment

Für Render ist jetzt eine [render.yaml](/Users/marcel/Documents/Studium/Kurse/Projekt%20Software%20Engineering/lernzeit-manager/render.yaml) im Repository enthalten.

Wichtige Punkte der Deployment-Konfiguration:

* `DEBUG` wird auf Render per Umgebungsvariable auf `False` gesetzt.
* Lokal bleibt `DEBUG=True`, solange keine `DEBUG`-Umgebungsvariable gesetzt ist.
* `SECRET_KEY` muss in Produktivumgebungen als Umgebungsvariable gesetzt sein; lokal nutzt Django ohne `SECRET_KEY` einen Entwicklungs-Fallback.
* In der `render.yaml` wird `SECRET_KEY` über `generateValue: true` automatisch erzeugt.
* Wenn `DATABASE_URL` gesetzt ist, verwendet Django diese Datenbank; lokal ohne `DATABASE_URL` bleibt SQLite aktiv.
* `python manage.py collectstatic --noinput` läuft im Render-Build.
* `python manage.py migrate` läuft vor jedem App-Start automatisch.

Verwendeter Start Command auf Render:

```bash
python manage.py migrate && gunicorn config.wsgi:application
```
