# Testanleitung für den Develop-Stand

Diese Anleitung beschreibt, wie Teammitglieder den aktuellen Entwicklungsstand des Lernzeit-Managers lokal einrichten, ausführen und testen.

---

## Ziel

Der Branch `develop` dient als gemeinsamer Entwicklungs- und Teststand.

Neue Funktionen werden zunächst dort integriert und anhand der definierten Use Cases, Akzeptanzkriterien und Testfälle geprüft, bevor sie in den freigegebenen Branch `main` übernommen werden.

---

## Voraussetzungen

* Git
* Python 3.13
* PyCharm oder eine andere Python-IDE
* Zugriff auf das GitHub-Repository

---

## Repository klonen

```bash
git clone https://github.com/Altari94/isef01-lernzeit-manager.git
cd isef01-lernzeit-manager
```

---

## Develop-Branch laden

```bash
git checkout develop
git pull origin develop
```

Der Branch `develop` enthält den aktuellen Entwicklungs- und Teststand.

---

## Virtuelle Umgebung erstellen

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

---

## Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

---

## Datenbank vorbereiten

```bash
python manage.py migrate
```

---

## Anwendung starten

```bash
python manage.py runserver
```

Die Anwendung ist anschließend erreichbar unter:

```text
http://127.0.0.1:8000/
```

---

## Testdurchführung

Die Prüfung erfolgt manuell im Browser anhand der definierten:

* Use Cases
* Akzeptanzkriterien
* Testfälle
* Testprotokolle

Für jeden Testfall werden mindestens folgende Informationen dokumentiert:

| Feld                   | Beschreibung                         |
| ---------------------- | ------------------------------------ |
| Testfall-ID            | Eindeutige Kennung des Testfalls     |
| Use Case               | Zugeordneter Anwendungsfall          |
| Akzeptanzkriterium     | Geprüftes Kriterium                  |
| Vorbedingungen         | Voraussetzungen für die Durchführung |
| Testschritte           | Auszuführende Schritte               |
| Erwartetes Ergebnis    | Soll-Ergebnis                        |
| Tatsächliches Ergebnis | Beobachtetes Ergebnis                |
| Status                 | Bestanden / Nicht bestanden          |
| Testende Person        | Verantwortliche Person               |
| Testdatum              | Datum der Durchführung               |

---

## Fehlermeldung und Bug-Tracking

Festgestellte Fehler werden im Miro-Kanban-Board dokumentiert.

Ein Bug-Ticket enthält mindestens:

| Feld                   | Beschreibung                     |
| ---------------------- | -------------------------------- |
| Fehlerbeschreibung     | Kurze Beschreibung des Problems  |
| Use Case               | Betroffener Anwendungsfall       |
| Akzeptanzkriterium     | Betroffenes Kriterium            |
| Reproduktion           | Schritte zur Fehlerwiederholung  |
| Erwartetes Ergebnis    | Soll-Verhalten                   |
| Tatsächliches Ergebnis | Beobachtetes Verhalten           |
| Priorität              | Hoch / Mittel / Niedrig          |
| Status                 | Offen / In Bearbeitung / Behoben |
| Verantwortliche Person | Zuständige Person                |
| Nachtestergebnis       | Ergebnis der erneuten Prüfung    |

---

## Freigabeprozess

Tester nehmen keine direkten Änderungen am Branch `main` vor.

Der Freigabeprozess erfolgt nach folgendem Ablauf:

```text
Feature-Branch
        ↓
Develop-Branch
        ↓
Manueller Test
        ↓
Fehlerkorrektur und Nachtest
        ↓
Freigabe
        ↓
Pull Request nach Main
        ↓
Automatisches Deployment über Render
```

---

## Bereitstellung

Der Branch `main` enthält ausschließlich den freigegebenen und stabilen Stand der Anwendung.

Render ist ausschließlich mit dem Branch `main` verbunden und stellt nur freigegebene Änderungen öffentlich bereit.
