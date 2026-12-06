# MSFS 2024 Flottenwartung

![MSFS 2024 Flottenwartung](images/poster.jpg)

**Check-up, Wartung und Waschen für alle Firmen im Karrieremodus in einem Durchgang – ohne OCR, ohne feste Mauspositionen.**

[![Neueste Version](https://img.shields.io/github/v/release/plerzelwupp/msfs2024-fleet-maintenance?label=download)](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/releases/latest)
![Plattform](https://img.shields.io/badge/platform-Windows-blue)
![MSFS 2024](https://img.shields.io/badge/MSFS-2024-0b5)
[![Lizenz: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

🇬🇧 **English version:** [README.md](README.md)

> **Experimentelle Beta.** Das Tool gibt echte Credits im Karrieremodus aus. Nach einem MSFS-Update kann es ganz oder teilweise nicht mehr funktionieren. Nutzung auf eigenes Risiko – immer mit einem Probelauf beginnen.

## Was das Tool macht

Im Karrieremodus von MSFS 2024 muss man jedes Flugzeug jeder Firma einzeln öffnen, um Check-up, Wartung und Wäsche auszulösen. Das übernimmt dieses Tool – für ausgewählte Firmen oder alle auf einmal:

- **Check-up** (wahlweise nur, wenn er in weniger als X Stunden fällig ist)
- **Wartung**, wenn der Check-up etwas findet
- **Waschen**, wenn das Flugzeug schmutzig ist

Es liest die Sim-Oberfläche als Text und klickt die Knöpfe direkt über den eingebauten UI-Debugger des Sims an. Es liest **nicht** den Bildschirm und bewegt **nicht** die Maus. Bildschirmgröße, Auflösung, Ultrawide, HDR und Fensterposition spielen deshalb keine Rolle.

## Über dieses Projekt

Dies ist ein privates Hobby-Projekt und **kein Konkurrenzprodukt** zu bestehenden Wartungs-Tools. Es gibt bereits gute Lösungen aus der Community, z. B. das *Career Maintenance Tool* von StarDreamer05 (Erkennung über Bildschirmfarben) und [msfs2024-career-maintenance](https://github.com/TryTryAgain/msfs2024-career-maintenance) von TryTryAgain (AutoHotKey). Bei mir haben diese bildschirmbasierten Ansätze wegen meines Bildschirms nicht funktioniert. Daraus entstand die Idee, die Sim-Oberfläche direkt als Text auszulesen. Wem eines der anderen Tools gut passt, der soll es gern weiter nutzen. Dieses hier ist als Alternative gedacht, wenn bildschirmbasierte Lösungen an ihre Grenzen kommen.

Danke an **JodoL** fürs gemeinsame Testen.

## Voraussetzungen

- Windows-PC mit **MSFS 2024** (PC-Version; Xbox/PlayStation nicht möglich)
- Sim-Sprache **Deutsch (de-DE)** oder **Englisch (en-US)**. Beide sind vollständig getestet (Check-up, Wartung, Waschen). Andere Sim-Sprachen werden noch nicht unterstützt.
- **Developer Mode wird nicht benötigt.**
- **Kein Browser-Tab mit dem Coherent-Inspektor** (`127.0.0.1:19999`) offen – der Sim erlaubt nur eine Verbindung pro Seite.
- Keine Installation und kein Python nötig – die `.exe` läuft direkt.

## Download

Die Zip aus dem **[neuesten Release](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/releases/latest)** herunterladen, in einen beliebigen Ordner entpacken und `MSFS-Flottenwartung.exe` starten.

Die exe baut GitHub Actions automatisch aus dem Quellcode in diesem Repository (siehe [Bau-Ablauf](.github/workflows/release.yml)). Die SHA-256-Prüfsumme steht bei jedem Release.

**Warnungen von Virenscannern:** Die exe ist ein mit PyInstaller verpacktes Python-Programm. Einige Scanner melden solche Dateien pauschal, auch wenn sie harmlos sind. Wer mag, startet das Tool direkt aus dem Quellcode (siehe unten).

## Bedienung

![Das Tool-Fenster während eines Probelaufs (englische Oberfläche)](images/screenshot-tool.jpg)


1. Sim starten, Karrieremodus öffnen und ins **Hauptquartier** gehen (*Meine Unternehmen → Übersicht über Unternehmen*).
2. `MSFS-Flottenwartung.exe` starten.
3. **Verbinden & Firmen laden** – die Firmenliste wird einmal durchgescrollt, alle Firmen erscheinen mit Häkchen.
4. Firmen und Aufgaben wählen. Optional: *Check-up nur, wenn fällig in weniger als X Std.*
5. Beim ersten Mal **Probelauf** angehakt lassen: Es wird nur gelesen, am Ende stehen die geschätzten Kosten. Wartungen, die erst nach dem Check-up sichtbar werden, sind darin nicht enthalten – der echte Lauf kostet meist mehr.
6. Für den echten Lauf den Probelauf abhaken und **Start** drücken. Optional: **Jede Aktion einzeln bestätigen** – vor jedem Check-up, jeder Wartung und jedem Waschen erscheint eine Rückfrage mit Flugzeug und Preis (*Ja* = ausführen, *Nein* = überspringen, *Abbrechen* = Lauf nach diesem Flugzeug beenden).
7. Während des Laufs **im Sim nichts anklicken**. **Abbrechen** ist jederzeit möglich: Das aktuelle Flugzeug wird noch fertig bearbeitet, dann geht es zurück ins Hauptquartier.

![Das Tool neben der Wartungsseite des Sims (englischer Sim)](images/screenshot-in-sim.jpg)

Am Ende kommt eine Zusammenfassung (Check-ups, Wartungen, Wäschen, ausgegebene Credits). Die Sprache des Tools (Deutsch/Englisch) lässt sich oben rechts umschalten; beim Start gilt die Windows-Sprache.

## Ergebnistabelle und Protokolle

Alles landet im Ordner `protokolle` neben der exe:

- `flottenwartung-JJJJ-MM-TT.txt` – ausführliches Protokoll, eine Datei pro Tag
- `ergebnis-JJJJ-MM-TT_HHMMSS.csv` – eine Zeile pro Flugzeug (Firma, Flugzeug, Standort, Zustand vorher/nachher, Komponenten, Kosten, Bemerkung) plus Summenzeile; Probeläufe mit der Endung `-probelauf`. Der Knopf **Ergebnis öffnen** öffnet sie, meist in Excel. Trennzeichen: Semikolon auf Deutsch, Komma auf Englisch.

## Was das Tool nicht anfasst

- Umlackieren, Verkaufen, Versicherung und Pilotenzuweisung werden **nie** angefasst.
- Vor jeder Aktion prüft das Tool, ob das geöffnete Flugzeug das erwartete ist (Standort). Passt es nicht, wird **nichts** ausgelöst und eine Warnung protokolliert.
- Steht im Knopf kein Preis, ist die Aktion im Sim gerade nicht verfügbar (z. B. Check-up kurz nach einer Wartung) und wird übersprungen.
- Ist **Waschen** gewählt, wird jedes Flugzeug geöffnet (der Waschzustand steht nur auf der Wartungsseite). Ohne Waschen werden nur Flugzeuge geöffnet, bei denen etwas fällig ist. Dauer: etwa 6 Sekunden pro Flugzeug.

## Fehlermeldungen

| Meldung | Abhilfe |
|---|---|
| Sim-Debugger nicht erreichbar | Läuft MSFS 2024 und ist der Karrieremodus offen? |
| Hauptoberfläche nicht erreichbar | Browser-Tabs mit `127.0.0.1:19999` und eine zweite Instanz des Tools schließen |
| Bitte Hauptquartier öffnen | Im Sim die Übersicht über Unternehmen aufrufen, dann erneut **Verbinden** |
| Sim-Sprache nicht unterstützt | Sim auf Deutsch (de-DE) oder Englisch (en-US) stellen |
| Rückweg fehlgeschlagen | Im Sim per ESC ins Hauptquartier und ein Issue anlegen |

## Rückmeldung

Bitte über **[Issues](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/issues)** (gern auf Deutsch). Das Protokoll des Tages aus `protokolle` anhängen und beschreiben, was im Sim zu sehen war. Die Protokolle enthalten Firmennamen, Flugzeuge und Kontostand – alles entfernen, was nicht öffentlich sein soll.

Besonders willkommen: Erfahrungen **ohne installiertes MSFS-SDK**, sehr große Firmen und andere Sim-Sprachen. Für Beta-Tester gibt es eine [Checkliste](docs/Beta-Checkliste.md).

## Aus dem Quellcode starten oder selbst bauen

Benötigt Python 3.9+ unter Windows (tkinter ist im Installer von python.org enthalten). Es wird nur die Standardbibliothek verwendet.

```
py MSFS-Flottenwartung.pyw
```

Die exe selbst bauen: `exe-bauen.bat` (installiert PyInstaller und schreibt `dist\MSFS-Flottenwartung.exe`).

**So funktioniert es:** MSFS 2024 zeichnet seine Oberfläche mit Coherent GT. Das bringt einen DevTools-kompatiblen Debugger auf `127.0.0.1:19999` mit. Das Tool verbindet sich per WebSocket mit der Hauptseite der Oberfläche, führt kleine JavaScript-Hilfen aus (`Runtime.evaluate`), liest Karrieredaten und Texte aus dem DOM und löst Klicks auf die Knöpfe aus. Alle Texte der Sim-Sprache stehen im Block `TEXTE` in `flottenwartung_kern.py`, die Texte des Tools in `MELDUNGEN`.

## Lizenz

[MIT](LICENSE) © 2026 plerzelwupp. Kein offizielles Produkt von Microsoft oder Asobo. Mit Hilfe eines KI-Assistenten (Claude) entwickelt.
