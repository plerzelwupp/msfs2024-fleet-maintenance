# Beta-Checkliste – MSFS 2024 Flottenwartung v1.2.0

Danke fürs Testen! Bitte die Punkte der Reihe nach durchgehen und am Ende den Rückmeldebogen ausfüllen.
Anleitung: [README.de.md](../README.de.md). Fragen und Probleme bitte als [Issue auf GitHub](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/issues).

> **Wichtig:** Beginne immer mit dem **Probelauf** (Häkchen ist voreingestellt). Erst wenn der sauber durchläuft, einen echten Lauf starten – der kostet Credits.

## Vorbereitung

- [ ] MSFS 2024 läuft, Karrieremodus geöffnet
- [ ] Im Sim: **Meine Unternehmen → Übersicht über Unternehmen** (Hauptquartier mit der Firmenliste)
- [ ] Kein Browser-Tab mit `127.0.0.1:19999` offen
- [ ] Sim-Sprache ist **Deutsch (de-DE)** oder **Englisch (en-US)** – andere Sim-Sprachen werden noch nicht unterstützt
- [ ] Notiert: Ist das **MSFS-SDK** installiert? Ist der **Developer Mode** an oder aus?

## Tests

| Nr. | Test | Erwartung | OK? |
|---|---|---|---|
| T1 | `MSFS-Flottenwartung.exe` starten | Fenster „MSFS 2024 Flottenwartung v1.2.0“ (bzw. „Fleet Maintenance“) öffnet sich in der Windows-Sprache | [ ] |
| T1b | Oben rechts die **Sprache** umschalten (Deutsch/English), Programm neu starten | Oberfläche wechselt sofort, nach dem Neustart bleibt die gewählte Sprache | [ ] |
| T2 | **Verbinden & Firmen laden** | Alle eigenen Firmen erscheinen mit Häkchen, Kontostand stimmt | [ ] |
| T3 | Vergleich: Anzahl Firmen im Tool = Anzahl Firmen im Sim? | gleich | [ ] |
| T4 | **Probelauf** mit **einer kleinen Firma** (1–3 Flugzeuge), alle Aufgaben | Sim springt selbst in die Firma, öffnet jedes Flugzeug, kehrt ins Hauptquartier zurück; keine Warnung | [ ] |
| T5 | **Probelauf mit allen Firmen** | Alle Flugzeuge werden geöffnet; Zusammenfassung ohne „ACHTUNG“ | [ ] |
| T6 | Während eines Probelaufs **Abbrechen** drücken | Aktuelles Flugzeug wird beendet, Sim landet wieder im Hauptquartier | [ ] |
| T7 | **Echter Lauf** mit **einer** Firma | Check-up / Wartung / Waschen werden ausgeführt; ausgegebene Credits passen zur Zusammenfassung | [ ] |
| T8 | Echter Lauf direkt **ein zweites Mal** mit derselben Firma | Nichts wird doppelt bezahlt (Check-up „nicht verfügbar“, schon sauber) | [ ] |
| T9 | Optional: Sim im **kleineren Fenster** (z. B. 1920×1080), Probelauf | Funktioniert genauso | [ ] |
| T10 | Optional: **Developer Mode aus**, Sim neu starten, Probelauf | Funktioniert genauso | [ ] |
| T11 | Nach einem Probelauf **Ergebnis öffnen** drücken | Tabelle öffnet sich (Excel o. ä.): eine Zeile pro Flugzeug, Summenzeile unten, Spalten wie in der README | [ ] |
| T12 | Nach einem echten Lauf **Ergebnis öffnen**, Summe mit der Zusammenfassung vergleichen | Summe der Tabelle = „Ausgegeben“ in der Zusammenfassung | [ ] |
| T13 | Optional: echter Lauf mit **Jede Aktion einzeln bestätigen** (nur eine kleine Firma) | Vor jeder Aktion kommt eine Rückfrage; *Nein* überspringt nur diese Aktion, *Abbrechen* beendet den Lauf nach dem Flugzeug | [ ] |

## Wenn etwas schiefgeht

1. Im Sim per **ESC** zurück ins Hauptquartier.
2. Fehlermeldung abfotografieren oder abschreiben.
3. Protokoll des Tages aus dem Ordner `protokolle` (neben dem Programm) mitschicken: `flottenwartung-JJJJ-MM-TT.txt` und, falls vorhanden, die `ergebnis-….csv` des Laufs.

## Rückmeldebogen (bitte ausfüllen und schicken)

```
Tester:
Datum:
Programm-Version (Fenstertitel):
Sim-Sprache:
MSFS-SDK installiert: ja / nein
Developer Mode: an / aus
Bildschirmauflösung / Fenstermodus:
Anzahl Firmen / Flugzeuge:
Tests OK (Nummern):
Tests fehlgeschlagen (Nummer + was passiert ist):
Dauer Probelauf alle Firmen (ca.):
Virenscanner-Meldung bei der .exe: ja / nein
Sonstiges / Wünsche:
```

## Besonders gesucht

- Jemand **ohne installiertes SDK** (nur T1–T4 reichen schon).
- Jemand mit **englischem** Sim (Englisch ist Beta – besonders T7 mit einer fälligen Wartung ist interessant).
- Jemand mit **anderer** Sim-Sprache: Das Tool meldet dann „Sprache nicht unterstützt“. Bitte als Issue melden – es gibt ein Hilfsskript, mit dem sich die nötigen Texte sammeln lassen.
- Jemand mit **sehr großer Flotte** (viele Flugzeuge in einer Firma).
