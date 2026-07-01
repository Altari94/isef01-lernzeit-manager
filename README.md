# ISEF01 Lernzeit-Manager

Prototypische Webanwendung zur Planung, Erfassung und Auswertung von Lernzeiten für Studierende.

## Projekt

Der Lernzeit-Manager wurde im Rahmen des Moduls **ISEF01 – Projekt Software Engineering** entwickelt.

Ziel des Projekts ist die prototypische Umsetzung einer Webanwendung, mit der Studierende

- Lernziele verwalten,
- Lernzeiten planen,
- Lernzeiten erfassen,
- Zwischenziele dokumentieren und
- ihren Lernfortschritt auswerten können.

## Live-Demo

Die aktuelle Version des Prototyps ist unter folgendem Link erreichbar:

**https://isef01-lernzeit-manager.onrender.com**

Für die Projektabnahme stehen im Dashboard zusätzliche Demo-Funktionen zur Verfügung:

- **Demodaten laden** – erzeugt einen vollständigen Beispieldatensatz.
- **Alle Daten löschen** – setzt den Datenbestand vollständig zurück.

Diese Funktionen dienen ausschließlich der Demonstration des Prototyps.

---

## Projektteam

- Thorsten Gallmann – Projektleitung
- Andreas Felten – Requirements Engineering & Testing
- Marcel Kröncke – Lead Developer
- Shannon Pfalzgraf – Requirements Engineering & UI/UX

---

## Technologien

- Python 3.13
- Django
- SQLite
- HTML
- CSS
- Bootstrap
- Git
- GitHub
- Render

---

## Repository-Struktur

```text
config/                 Django-Projektkonfiguration
learning_manager/       Fachlogik und Anwendungslogik
static/                 CSS, JavaScript und statische Ressourcen
templates/              HTML-Templates
manage.py               Einstiegspunkt der Django-Anwendung
requirements.txt        Python-Abhängigkeiten
render.yaml             Deployment-Konfiguration für Render
README.md               Projektübersicht

```

---

## Lokale Entwicklung

### Repository klonen

```bash
git clone https://github.com/Altari94/isef01-lernzeit-manager.git
cd isef01-lernzeit-manager
```

### Virtuelle Umgebung

```bash
python3 -m venv .venv

source .venv/bin/activate      # macOS/Linux
```

Windows:

```bash
.venv\Scripts\activate
```

### Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

### Datenbank initialisieren

```bash
python manage.py migrate
```

### Entwicklungsserver starten

```bash
python manage.py runserver
```

Anschließend ist die Anwendung erreichbar unter:

```
http://127.0.0.1:8000
```

---

## Branch-Strategie

| Branch | Zweck |
|---------|------|
| `main` | Produktiver Stand (Deployment) |
| `develop` | Gemeinsamer Entwicklungs- und Teststand |
| `feature/*` | Neue Funktionen |
| `fix/*` | Fehlerkorrekturen |

Neue Funktionen werden zunächst in Feature-Branches entwickelt, anschließend nach `develop` integriert und nach erfolgreichem Test nach `main` übernommen.

---

## Deployment

Das Deployment erfolgt automatisch über **Render**.

Bei jedem Merge in den Branch `main`

- wird der aktuelle Stand aus GitHub geladen,
- werden alle Python-Abhängigkeiten installiert,
- werden die statischen Dateien erzeugt (`collectstatic`),
- werden Datenbankmigrationen ausgeführt (`migrate`),
- wird anschließend die Django-Anwendung mit Gunicorn gestartet.

Die Produktionsumgebung verwendet unter anderem folgende Konfiguration:

- `DEBUG=False`
- `SECRET_KEY` als Environment Variable
- WhiteNoise für statische Dateien
- SQLite als Datenbank des Prototyps

---


## Projektstatus

Aktueller Stand:

**MS4 – Prototyp implementiert und für die Projektabnahme bereitgestellt.**
