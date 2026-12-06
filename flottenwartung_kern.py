"""
MSFS 2024 Karrieremodus - Flottenwartung, Kern
Copyright (c) 2026 plerzelwupp - MIT-Lizenz, siehe LICENSE.txt

Steuert die Karriere-Oberflaeche von MSFS 2024 ueber den Coherent-GT-Debugger
(http://127.0.0.1:19999): Text aus dem DOM lesen, Elemente anklicken. Kein OCR,
keine Mausposition, unabhaengig von Bildschirmgroesse. Nur Python-Standardbibliothek.

Wird von der Oberflaeche 'MSFS-Flottenwartung.pyw' benutzt.

Zwei Sprach-Ebenen, unabhaengig voneinander:
  - TEXTE:     Sprache des Sims (de-DE / en-US), wird beim Verbinden erkannt.
  - MELDUNGEN: Sprache des Tools (Fenster + Protokoll), per setze_ui_sprache().
"""
import base64
import csv
import datetime
import json
import os
import re
import socket
import struct
import threading
import time

VERSION = "1.2.0"
HOST, PORT = "127.0.0.1", 19999
KARTEN_ID = "id_0156179588"          # Flugzeugkarte auf der Firmenseite (stabil ueber Sim-Neustarts)
HQ_SCHRITT = 400                      # Pixel pro Scrollschritt in der Firmenliste


# --------------------------------------------------------------------------- Sim-Sprache
# Alles, was vom Sprachpaket des Sims abhaengt, steht hier. Fuer eine neue Sprache einen
# weiteren Block anlegen (Texte per Schnappschuss aus dem Sim uebernehmen).

TEXTE = {
    "de": {
        "hq": "Hauptquartier",
        "firma_verwalten": "Unternehmen verwalten",
        "flugzeugliste": "Flugzeugliste",
        "luftfahrzeug_verwalten": "Luftfahrzeug verwalten",
        "checkup_btn": "Check-up aktualisieren",
        "wartung_btn": "Wartung delegiert",
        "waschen_btn": "Waschen",
        "abbrechen": "Abbrechen",
        "zurueck_regex": "zur(ü|ue)ck",
        "gut": ("Gut", "Neu"),
        "sauber": "Sauber",
        "frisch": "00 Min",
        "komponenten": "Komponentenkategorien",
        "re_kopf": r"^(.*?) Management (\S+) \| ([\d.,]+) Flugstunden",
        "re_checkup": r"Check-up aktualisieren Letzter (.+?) Erforderlich in (.+?)(?: ([\d.,]+) Cr\.)? Wartung delegiert",
        "re_wartung": r"Wartung delegiert Letzter bekannter Zustand (.+?)(?: ([\d.,]+) Cr\.)? Waschen",
        "re_waschen": r"Waschen (\S+)(?: ([\d.,]+) Cr\.)? Umlackieren",
        "re_konto": r"([\d.,]+) cr\.\s*$",
        "re_komp": r"(Triebwerk|Bodenkontakt|Lichtsystem|Allgemeines|Fahrwerk|Elektrisches System|Treibstoffsystem|Flugsteuerung) (Gut|Neu|Zu warten|\S+)",
    },
    # Englisch (en-US): aus zwei Sprach-Schnappschuessen vom 20.11.2026, danach echter Lauf
    # (Check-up, Wartung "Pay for delegated maintenance?" -> "Pay", Waschen) erfolgreich.
    "en": {
        "hq": "Headquarters",
        "firma_verwalten": "Manage company",
        "flugzeugliste": "Aircraft list",
        "luftfahrzeug_verwalten": "Manage Aircraft",
        "checkup_btn": "Update check up",
        "wartung_btn": "Delegated maintenance",
        "waschen_btn": "Wash",
        "abbrechen": "Cancel",
        "zurueck_regex": "back",
        "gut": ("Good", "New"),
        "sauber": "Clean",
        "frisch": "00 min",
        "komponenten": "Component categories",
        "re_kopf": r"^(.*?) Management (\S+) \| ([\d.,]+) flight hours",
        "re_checkup": r"Update check up Last (.+?) Mandatory in (.+?)(?: ([\d.,]+) Cr\.)? Delegated maintenance",
        "re_wartung": r"Delegated maintenance Last known condition (.+?)(?: ([\d.,]+) Cr\.)? Wash",
        "re_waschen": r"Wash (\S+)(?: ([\d.,]+) Cr\.)? Repaint",
        "re_konto": r"([\d.,]+) cr\.\s*$",
        "re_komp": r"(Engine|Ground contact|Hydraulic system|Lights system|General|Landing gear|Electrical system|Fuel system|Flight controls) (Good|New|\S+(?: \S+)?)",
    },
}

# Hinweise auf bekannte, aber noch nicht unterstuetzte Sim-Sprachen: Wort -> (Name de, Name en)
UNBEKANNT_HINWEISE = {"Siège": ("Französisch", "French"), "Sede": ("Italienisch/Spanisch", "Italian/Spanish")}
SPRACHNAMEN = {"de": ("Deutsch (de-DE)", "German (de-DE)"), "en": ("Englisch (en-US)", "English (en-US)")}


# --------------------------------------------------------------------------- Tool-Sprache
UI_SPRACHEN = {"de": "Deutsch", "en": "English"}
_ui = {"sprache": "de"}


def setze_ui_sprache(code):
    _ui["sprache"] = code if code in UI_SPRACHEN else "de"


def ui_sprache():
    return _ui["sprache"]


def windows_sprache():
    """'de', wenn Windows auf Deutsch laeuft, sonst 'en'."""
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "de" if (lid & 0x3FF) == 0x07 else "en"
    except Exception:  # noqa: BLE001  (kein Windows)
        import locale
        name = (locale.getlocale()[0] or "").lower()
        return "de" if name.startswith(("de", "german")) else "en"


def _(schluessel, **werte):
    """Meldung in der Tool-Sprache."""
    de, en = MELDUNGEN[schluessel]
    text = en if _ui["sprache"] == "en" else de
    return text.format(**werte) if werte else text


MELDUNGEN = {
    # ---- Fenster
    "titel": ("MSFS 2024 Flottenwartung", "MSFS 2024 Fleet Maintenance"),
    "sprache": ("Sprache:", "Language:"),
    "verbinden": ("Verbinden & Firmen laden", "Connect & load companies"),
    "status_start": ("Nicht verbunden. Im Sim das Hauptquartier (Übersicht über Unternehmen) öffnen.",
                     "Not connected. Open the Headquarters (company overview) in the sim."),
    "verbinde": ("Verbinde und lese Firmenliste …", "Connecting and reading the company list …"),
    "status_verbunden": ("Verbunden – {n} Firmen – Kontostand {k}", "Connected – {n} companies – balance {k}"),
    "status_konto": ("Verbunden – Kontostand {k}", "Connected – balance {k}"),
    "status_fehler": ("Fehler – siehe Meldung.", "Error – see message."),
    "firmen": ("Firmen", "Companies"),
    "alle": ("Alle", "All"),
    "keine": ("Keine", "None"),
    "erst_verbinden": ("(erst verbinden)", "(connect first)"),
    "keine_firmen": ("Keine Firmen gefunden.", "No companies found."),
    "aufgaben": ("Aufgaben", "Tasks"),
    "cb_check": ("Check-up", "Check-up"),
    "cb_wartung": ("Wartung, wenn nötig", "Maintenance if needed"),
    "cb_waschen": ("Waschen, wenn schmutzig", "Wash if dirty"),
    "schwelle_vor": ("Check-up nur, wenn fällig in weniger als", "Check-up only if due in less than"),
    "schwelle_nach": ("Std. (leer = immer)", "h (empty = always)"),
    "modus": ("Modus", "Mode"),
    "probe": ("Probelauf – nur lesen, nichts kaufen", "Dry run – read only, buy nothing"),
    "hinweis_probe": ("Es wird nur gelesen; am Ende siehst du die geschätzten Kosten.",
                      "Read only; at the end you will see the estimated cost."),
    "hinweis_echt": ("Achtung: Check-up, Wartung und Waschen kosten Credits. Abbrechen ist jederzeit möglich – "
                     "das aktuelle Flugzeug wird noch fertig bearbeitet, dann geht es zurück ins Hauptquartier.",
                     "Attention: check-up, maintenance and wash cost credits. You can cancel at any time – "
                     "the current aircraft is finished first, then the tool returns to the Headquarters."),
    "start": ("Start", "Start"),
    "abbrechen": ("Abbrechen", "Cancel"),
    "protokoll": ("Protokoll", "Log"),
    "fuss": ("Während eines Laufs im Sim nichts anklicken. Kein Browser-Inspektor (127.0.0.1:19999) gleichzeitig offen. "
             "Sim-Sprache: Deutsch (de-DE) oder Englisch (en-US). Protokolle: Ordner 'protokolle'.  "
             "© 2026 plerzelwupp – MIT-Lizenz, Nutzung auf eigenes Risiko.",
             "Do not click anything in the sim during a run. Do not keep the browser inspector (127.0.0.1:19999) open. "
             "Sim language: German (de-DE) or English (en-US). Logs: folder 'protokolle'.  "
             "© 2026 plerzelwupp – MIT licence, use at your own risk."),
    "min_firma": ("Bitte mindestens eine Firma auswählen.", "Please select at least one company."),
    "min_aufgabe": ("Bitte mindestens eine Aufgabe auswählen.", "Please select at least one task."),
    "keine_zahl": ("Die Stundenzahl für den Check-up ist keine Zahl.", "The check-up hours value is not a number."),
    "abbruch_angefordert": ("Abbruch angefordert – aktuelles Flugzeug wird noch abgeschlossen …",
                            "Cancellation requested – finishing the current aircraft …"),
    "probe_ende": ("Probelauf beendet.\n\nFlugzeuge geöffnet: {f}\nGeschätzte Kosten: {k}\n"
                   "(Wartungen zeigen sich erst nach dem Check-up.)",
                   "Dry run finished.\n\nAircraft opened: {f}\nEstimated cost: {k}\n"
                   "(Maintenance only shows after the check-up.)"),
    "lauf_ende": ("Lauf beendet{abg}.\n\nFlugzeuge geöffnet: {f}\nCheck-ups: {c}\nWartungen: {w}\nWäschen: {s}\n\n"
                  "Ausgegeben: {k}",
                  "Run finished{abg}.\n\nAircraft opened: {f}\nCheck-ups: {c}\nMaintenance: {w}\nWashes: {s}\n\n"
                  "Spent: {k}"),
    "abg_klammer": (" (abgebrochen)", " (cancelled)"),
    "achtung_ende": ("\n\nACHTUNG: {n} nicht erreicht, {w} Standort-Warnung(en) – siehe Protokoll.",
                     "\n\nATTENTION: {n} not reached, {w} location warning(s) – see log."),
    "fehler_anhang": ("\n\nFehler:\n", "\n\nError:\n"),
    "fertig": ("Fertig.", "Done."),
    "abgebrochen": ("Abgebrochen.", "Cancelled."),
    "fort_firma": ("Firma {nr}/{n}: {firma}", "Company {nr}/{n}: {firma}"),
    "fort_flz": (" – Flugzeug {nr}/{n}", " – aircraft {nr}/{n}"),
    "unerwartet": ("Unerwarteter Fehler:\n{e}\n\nDetails im Protokoll-Ordner.",
                   "Unexpected error:\n{e}\n\nDetails in the log folder."),
    "log_unerwartet": ("Unerwarteter Fehler: {e}", "Unexpected error: {e}"),
    "schliessen_frage": ("Ein Lauf ist noch aktiv. Trotzdem beenden?\nDer Sim bleibt dann evtl. auf einer Unterseite stehen.",
                         "A run is still active. Quit anyway?\nThe sim may then stay on a sub-page."),

    # ---- Verbindung / Sprache
    "err_debugger": ("Der Sim-Debugger ist nicht erreichbar (127.0.0.1:19999).\nLäuft MSFS 2024?",
                     "The sim debugger is not reachable (127.0.0.1:19999).\nIs MSFS 2024 running?"),
    "err_hauptseite": ("Die Hauptoberfläche des Sims ist nicht erreichbar.", "The sim's main interface is not reachable."),
    "err_inspektor": ("\nBitte alle Browser-Tabs mit dem Coherent-Inspektor (127.0.0.1:19999) schließen.",
                      "\nPlease close all browser tabs showing the Coherent inspector (127.0.0.1:19999)."),
    "log_verbunden": ("Verbunden (Sim-Sprache: {sprache}, Hauptseite {main}, Dialogseiten {dialog})",
                      "Connected (sim language: {sprache}, main page {main}, dialog pages {dialog})"),
    "unterstuetzt": ("Unterstützte Sim-Sprachen: Deutsch (de-DE) und Englisch (en-US).",
                     "Supported sim languages: German (de-DE) and English (en-US)."),
    "err_sprache_vorbereitung": ("Die Sim-Sprache {name} ist in Vorbereitung und noch nicht freigegeben.\n{u}",
                                 "The sim language {name} is in preparation and not released yet.\n{u}"),
    "err_sprache_fremd": ("Die Sim-Sprache {name} wird noch nicht unterstützt.\n{u}",
                          "The sim language {name} is not supported yet.\n{u}"),
    "err_sprache_unbekannt": ("Sim-Sprache nicht erkannt. Bitte im Sim das Hauptquartier öffnen und erneut verbinden.\n{u}",
                              "Sim language not recognised. Please open the Headquarters in the sim and connect again.\n{u}"),
    "err_hq": ("Bitte im Sim das Hauptquartier öffnen\n(Meine Unternehmen → Übersicht über Unternehmen).",
               "Please open the Headquarters in the sim\n(the overview of all your companies)."),

    # ---- Protokoll
    "log_klick": ("    Klick {p}: {r}", "    Click {p}: {r}"),
    "log_dialog": ("    Dialog: {titel} → {ok}", "    Dialog: {titel} → {ok}"),
    "log_dialog_antwort": ("    Dialog-Antwort: {r}", "    Dialog answer: {r}"),
    "log_dialog_antwort_maus": ("    Dialog-Antwort (Maus): {r}", "    Dialog answer (mouse): {r}"),
    "log_firmen": ("Firmen gefunden ({n}): {namen}", "Companies found ({n}): {namen}"),
    "log_karte": ("    Karte klicken: {r}", "    Clicking card: {r}"),
    "mgmt": ("{name} | {ort} | {stunden} h | Check-up fällig in {faellig} | Zustand: {zustand}",
             "{name} | {ort} | {stunden} h | check-up due in {faellig} | condition: {zustand}"),
    "zu_warten": (" | zu warten: {liste}", " | needs maintenance: {liste}"),
    "akt_c": ("Check-up", "Check-up"),
    "akt_w": ("Wartung", "Maintenance"),
    "akt_s": ("Waschen", "Wash"),
    "nicht_verfuegbar": ("    {name}: im Moment nicht verfügbar (kein Preis angezeigt) – übersprungen",
                         "    {name}: currently not available (no price shown) – skipped"),
    "probe_wuerde": ("    [Probelauf] {name} würde ausgelöst ({preis})", "    [Dry run] {name} would be triggered ({preis})"),
    "wegen_abbruch": ("    {name} wegen Abbruch nicht mehr ausgelöst", "    {name} not triggered because of cancellation"),
    "aktion": ("    {name} ({preis})", "    {name} ({preis})"),
    "knopf_fehlt": ("    {name}: Knopf nicht gefunden", "    {name}: button not found"),
    "keine_reaktion": ("    {name}: keine Reaktion im Sim", "    {name}: no reaction in the sim"),
    "dialog_haengt": ("    {name}: Dialog ließ sich nicht bestätigen – wird abgebrochen",
                      "    {name}: dialog could not be confirmed – cancelling it"),
    "err_dialog": ("Bestätigungsdialog bei '{name}' reagiert nicht. Lauf gestoppt.",
                   "Confirmation dialog for '{name}' does not respond. Run stopped."),
    "warn_standort": ("  WARNUNG: Standort {ist} statt {soll} – falsches Flugzeug, nichts ausgelöst",
                      "  WARNING: location {ist} instead of {soll} – wrong aircraft, nothing triggered"),
    "cu_nicht_faellig": ("    Check-up noch nicht fällig", "    Check-up not due yet"),
    "nach_cu": ("    nach Check-up: Zustand {zustand}", "    after check-up: condition {zustand}"),
    "nach_w": ("    nach Wartung: Zustand {zustand}", "    after maintenance: condition {zustand}"),
    "w_ohne_preis": ("    Wartung: Zustand '{zustand}', aber kein Preis – ggf. erst Check-up nötig",
                     "    Maintenance: condition '{zustand}', but no price – a check-up may be needed first"),
    "nach_s": ("    nach Waschen: {sauber}", "    after wash: {sauber}"),
    "firma_titel": ("\n=== {firma} ===", "\n=== {firma} ==="),
    "firma_fehlt": ("  Firma in der Liste nicht gefunden – übersprungen", "  Company not found in the list – skipped"),
    "firmenseite_fehlt": ("  Firmenseite nicht erreicht – übersprungen", "  Company page not reached – skipped"),
    "liste_fehlt": ("  Flugzeugliste nicht lesbar – übersprungen", "  Aircraft list not readable – skipped"),
    "abbruch_firma": ("  Abbruch angefordert – Firma wird verlassen", "  Cancellation requested – leaving the company"),
    "flz_nicht_geladen": ("\n  Flugzeug {nr}/{n}: konnte nicht geladen werden – übersprungen",
                          "\n  Aircraft {nr}/{n}: could not be loaded – skipped"),
    "flz": ("\n  Flugzeug {nr}/{n}: {name} {icao} ({ort})", "\n  Aircraft {nr}/{n}: {name} {icao} ({ort})"),
    "nichts_zu_tun": ("    nichts zu tun", "    nothing to do"),
    "karte_fehlt": ("    WARNUNG: Karte nicht gefunden – übersprungen", "    WARNING: card not found – skipped"),
    "menue_fehlt": ("    Menü nicht erschienen – übersprungen", "    Menu did not appear – skipped"),
    "mgmt_fehlt": ("    Management-Seite nicht erreicht – übersprungen", "    Management page not reached – skipped"),
    "err_rueck_firma": ("Rückweg zur Firmenseite fehlgeschlagen. Bitte im Sim per ESC zurückgehen.",
                        "Returning to the company page failed. Please go back in the sim with ESC."),
    "nicht_erreicht_firma": ("  ACHTUNG: {n} Flugzeug(e) dieser Firma nicht erreicht",
                             "  ATTENTION: {n} aircraft of this company not reached"),
    "err_rueck_hq": ("Rückweg ins Hauptquartier fehlgeschlagen. Bitte im Sim per ESC zurückgehen.",
                     "Returning to the Headquarters failed. Please go back in the sim with ESC."),
    "log_start": ("\n######## Start {zeit} | {modus} | Aufgaben: {aufgaben} | Check-up-Schwelle: {schwelle} | Firmen: {firmen}",
                  "\n######## Start {zeit} | {modus} | tasks: {aufgaben} | check-up threshold: {schwelle} | companies: {firmen}"),
    "datum": ("%d.%m.%Y %H:%M", "%Y-%m-%d %H:%M"),
    "modus_probe": ("PROBELAUF", "DRY RUN"),
    "modus_echt": ("AUSFÜHREN", "EXECUTE"),
    "immer": ("immer", "always"),
    "log_fehler": ("\nFEHLER: {f}", "\nERROR: {f}"),
    "zus_titel": ("\n======== Zusammenfassung ========", "\n======== Summary ========"),
    "zus": ("Flugzeuge geöffnet: {f} | Check-ups: {c} | Wartungen: {w} | Wäschen: {s} | nicht verfügbar (übersprungen): {nv}",
            "Aircraft opened: {f} | check-ups: {c} | maintenance: {w} | washes: {s} | not available (skipped): {nv}"),
    "zus_probe": ("Probelauf – geschätzte Kosten: {k} (ohne Wartungen, die erst nach dem Check-up sichtbar werden)",
                  "Dry run – estimated cost: {k} (excluding maintenance that only shows after the check-up)"),
    "zus_konto": ("Kontostand: {a} → {b} | ausgegeben: {c}", "Balance: {a} → {b} | spent: {c}"),
    "zus_achtung": ("ACHTUNG: {n} Flugzeug(e) nicht erreicht, {w} Standort-Warnung(en)",
                    "ATTENTION: {n} aircraft not reached, {w} location warning(s)"),
    "zus_abgebrochen": ("Lauf wurde abgebrochen.", "The run was cancelled."),
    "zus_abgelehnt": ("Per Rückfrage übersprungen: {n} Aktion(en)", "Skipped at prompt: {n} action(s)"),
    "zus_ergebnis": ("Ergebnistabelle: {datei}", "Result table: {datei}"),

    # ---- Einzelbestätigung
    "einzeln": ("Jede Aktion einzeln bestätigen", "Confirm every single action"),
    "hinweis_einzeln": ("Achtung: Vor jedem Check-up, jeder Wartung und jedem Waschen erscheint eine Rückfrage mit Flugzeug und Preis. "
                        "Bei vielen Flugzeugen sind das sehr viele Rückfragen. Der Sim wartet währenddessen – im Sim nichts anklicken. "
                        "Ist das Tool-Fenster nicht zu sehen: Sim im Fenstermodus starten oder das Tool auf einen zweiten Bildschirm legen.",
                        "Attention: before every check-up, maintenance and wash a prompt shows the aircraft and the price. "
                        "With many aircraft that means a lot of prompts. The sim waits meanwhile – do not click anything in the sim. "
                        "If the tool window is not visible: run the sim in windowed mode or move the tool to a second screen."),
    "frage_aktion": ("{firma} – {flugzeug} ({icao}, {ort})\n\n{aktion} für {preis} ausführen?\n\n"
                     "Ja = ausführen\nNein = überspringen\nAbbrechen = Lauf nach diesem Flugzeug beenden",
                     "{firma} – {flugzeug} ({icao}, {ort})\n\nRun {aktion} for {preis}?\n\n"
                     "Yes = run it\nNo = skip it\nCancel = end the run after this aircraft"),
    "einzeln_abbruch": ("    Lauf auf Rückfrage beendet – restliche Aktionen entfallen",
                        "    Run ended at the prompt – remaining actions are skipped"),
    "einzeln_uebersprungen": ("    {name}: auf Rückfrage übersprungen", "    {name}: skipped at the prompt"),
    "modus_einzeln": (" + EINZELN BESTÄTIGEN", " + CONFIRM EACH"),
    "abgelehnt_ende": ("\nPer Rückfrage übersprungen: {n}", "\nSkipped at the prompt: {n}"),

    # ---- Ergebnistabelle (CSV)
    "ergebnis_oeffnen": ("Ergebnis öffnen", "Open result"),
    "ergebnis_fehler": ("Die Ergebnisdatei konnte nicht geöffnet werden:\n{e}", "The result file could not be opened:\n{e}"),
    "ergebnis_schreibfehler": ("Ergebnisdatei konnte nicht geschrieben werden: {e}", "Result file could not be written: {e}"),
    "ergebnis_hinweis": ("\n\nErgebnistabelle: Knopf „Ergebnis öffnen“.", "\n\nResult table: button “Open result”."),
    "csv_praefix": ("ergebnis", "result"),
    "csv_probe_suffix": ("-probelauf", "-dryrun"),
    "csv_spalten": ("Firma|Flugzeug|ICAO|Standort|Zustand vorher|Zustand nachher|Zu warten (Komponenten)|"
                    "Check-up (Cr.)|Wartung (Cr.)|Waschen (Cr.)|Summe (Cr.)|Bemerkung",
                    "Company|Aircraft|ICAO|Location|Condition before|Condition after|Needs maintenance (components)|"
                    "Check-up (cr.)|Maintenance (cr.)|Wash (cr.)|Total (cr.)|Remarks"),
    "csv_spalten_probe": ("Firma|Flugzeug|ICAO|Standort|Zustand vorher|Zustand nachher|Zu warten (Komponenten)|"
                          "Check-up geplant (Cr.)|Wartung geplant (Cr.)|Waschen geplant (Cr.)|Summe geplant (Cr.)|Bemerkung",
                          "Company|Aircraft|ICAO|Location|Condition before|Condition after|Needs maintenance (components)|"
                          "Check-up planned (cr.)|Maintenance planned (cr.)|Wash planned (cr.)|Total planned (cr.)|Remarks"),
    "csv_summe": ("Summe", "Total"),
    "csv_summe_probe": ("Summe (geschätzt)", "Total (estimated)"),
    "csv_summe_konto": ("Kontostand {a} → {b}", "Balance {a} → {b}"),
    "csv_summe_probe_hinweis": ("Ohne Wartungen, die erst nach dem Check-up sichtbar werden",
                                "Excluding maintenance that only shows after the check-up"),
    "n_nichts": ("nichts zu tun", "nothing to do"),
    "n_cu_nicht_faellig": ("Check-up noch nicht fällig", "check-up not due yet"),
    "n_nv": ("{name} nicht verfügbar (kein Preis)", "{name} not available (no price)"),
    "n_abgelehnt": ("{name} auf Rückfrage übersprungen", "{name} skipped at the prompt"),
    "n_abbruch": ("{name} wegen Abbruch nicht ausgelöst", "{name} not triggered because of cancellation"),
    "n_fehler": ("{name} fehlgeschlagen", "{name} failed"),
    "n_standort": ("WARNUNG: Standort {ist} statt {soll} – nichts ausgelöst",
                   "WARNING: location {ist} instead of {soll} – nothing triggered"),
    "n_w_ohne_preis": ("Wartung nötig, aber kein Preis – ggf. erst Check-up",
                       "maintenance needed but no price – a check-up may be needed first"),
    "n_nicht_geladen": ("nicht erreicht: Flugzeug nicht geladen", "not reached: aircraft not loaded"),
    "n_karte": ("nicht erreicht: Karte nicht gefunden", "not reached: card not found"),
    "n_menue": ("nicht erreicht: Menü nicht erschienen", "not reached: menu did not appear"),
    "n_mgmt": ("nicht erreicht: Management-Seite nicht erreicht", "not reached: management page not reached"),
    "n_firma_fehlt": ("Firma in der Liste nicht gefunden – übersprungen", "company not found in the list – skipped"),
    "n_firmenseite": ("Firmenseite nicht erreicht – übersprungen", "company page not reached – skipped"),
    "n_liste": ("Flugzeugliste nicht lesbar – übersprungen", "aircraft list not readable – skipped"),
}


def _name(paar):
    return paar[1] if _ui["sprache"] == "en" else paar[0]


class SimFehler(Exception):
    """Fehler mit verstaendlicher Meldung fuer die Oberflaeche."""


def cr(wert):
    if wert is None:
        return "?"
    s = f"{wert:,}"
    return (s if _ui["sprache"] == "en" else s.replace(",", ".")) + " Cr."


def zahl(s):
    return int(re.sub(r"[.,\s]", "", s)) if s else None


# --------------------------------------------------------------------------- WebSocket (minimal)

class WS:
    def __init__(self, nr, timeout=2):
        self.nr = nr
        self.s = socket.create_connection((HOST, PORT), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET /devtools/page/{nr} HTTP/1.1\r\nHost: {HOST}:{PORT}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.s.sendall(req.encode())
        antwort = b""
        while b"\r\n\r\n" not in antwort:
            teil = self.s.recv(4096)
            if not teil:
                break
            antwort += teil
        kopf, _x, self.buf = antwort.partition(b"\r\n\r\n")
        if b" 101 " not in kopf.split(b"\r\n")[0]:
            raise ConnectionRefusedError(f"Seite {nr}: Verbindung abgelehnt")
        self.s.settimeout(10)
        self._id = 0
        self.lib = ""

    def _lesen(self, n):
        while len(self.buf) < n:
            teil = self.s.recv(65536)
            if not teil:
                raise EOFError("Verbindung geschlossen")
            self.buf += teil
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def _senden(self, text):
        daten = text.encode()
        n = len(daten)
        kopf = bytearray([0x81])
        if n < 126:
            kopf.append(0x80 | n)
        elif n < 65536:
            kopf.append(0x80 | 126)
            kopf += struct.pack(">H", n)
        else:
            kopf.append(0x80 | 127)
            kopf += struct.pack(">Q", n)
        m = os.urandom(4)
        kopf += m
        self.s.sendall(bytes(kopf) + bytes(b ^ m[i % 4] for i, b in enumerate(daten)))

    def _empfangen(self):
        text = b""
        while True:
            b1, b2 = self._lesen(2)
            op, fin = b1 & 0x0F, bool(b1 & 0x80)
            ln = b2 & 0x7F
            if ln == 126:
                ln = struct.unpack(">H", self._lesen(2))[0]
            elif ln == 127:
                ln = struct.unpack(">Q", self._lesen(8))[0]
            p = self._lesen(ln)
            if op == 8:
                raise EOFError("Server hat geschlossen")
            if op in (0, 1):
                text += p
                if fin:
                    return text.decode("utf-8", "replace")

    def js(self, ausdruck):
        self._id += 1
        i = self._id
        self._senden(json.dumps({"id": i, "method": "Runtime.evaluate",
                                 "params": {"expression": self.lib + "(function(W){ return (" + ausdruck + "); })(window.__mw)",
                                            "returnByValue": True}}))
        for _x in range(500):
            a = json.loads(self._empfangen())
            if a.get("id") == i:
                r = a.get("result", {})
                if r.get("wasThrown"):
                    raise RuntimeError("JS-Fehler: " + json.dumps(r)[:300])
                return r.get("result", {}).get("value")
        return None

    def schliessen(self):
        try:
            self.s.close()
        except OSError:
            pass


# Hilfsfunktionen in der Sim-Seite. Platzhalter __...__ werden beim Verbinden ersetzt.
LIB_VORLAGE = r'''(function(){ if (window.__mw && window.__mw.version === "__VERSION__") return; const W = {version: "__VERSION__"};
W.sichtbar = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
W.txt = e => (e.innerText || e.textContent || "").replace(/\s+/g, " ").trim();
W.maus = el => { const r = el.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
  const o = {bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, buttons: 1, view: window};
  const z = document.elementFromPoint(x, y) || el;
  ["mouseover", "mouseenter", "mousemove", "mousedown"].forEach(t => z.dispatchEvent(new MouseEvent(t, o)));
  setTimeout(() => { const o2 = Object.assign({}, o, {buttons: 0});
    ["mouseup", "click"].forEach(t => z.dispatchEvent(new MouseEvent(t, o2))); }, 120);
  return z.tagName.toLowerCase() + "#" + z.id; };
W.finde = (praefix, wurzelText) => { let w = document;
  if (wurzelText) { w = [...document.querySelectorAll("virtual-list-wrapper")].find(e => W.txt(e).startsWith(wurzelText));
    if (!w) return null; }
  const c = [...w.querySelectorAll("[tabindex]")].filter(e => W.sichtbar(e) && W.txt(e).startsWith(praefix));
  c.sort((a, b) => { const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    return ra.width * ra.height - rb.width * rb.height; });
  return c[0] || null; };
W.klick = (praefix, wurzelText, maus) => { const el = W.finde(praefix, wurzelText);
  if (!el) return "NICHT GEFUNDEN: " + praefix;
  if (maus) return "maus " + W.maus(el);
  el.click(); return "klick " + el.tagName.toLowerCase() + "#" + el.id; };
W.liste = () => { const k = document.querySelector("#__KARTE__"); return k && k.closest("virtual-list"); };
W.dialogTeile = () => {
  const abs = [...document.querySelectorAll("[tabindex]")].filter(e => W.sichtbar(e) && W.txt(e).startsWith("__ABBRECHEN__") && W.txt(e).length < 40);
  for (const ab of abs) { const spalte = ab.parentElement;
    const ok = [...spalte.children].filter(e => e !== ab && e.hasAttribute("tabindex") && W.sichtbar(e) && W.txt(e))[0];
    if (ok) return {ab: ab, ok: ok, spalte: spalte}; }
  return null; };
W.dialog = () => { const d = W.dialogTeile(); if (!d) return null;
  let p = d.spalte; for (let i = 0; i < 3 && p.parentElement; i++) p = p.parentElement;
  const titel = [...document.querySelectorAll("*")].filter(e => e.children.length === 0 && W.sichtbar(e) && /\?$/.test(W.txt(e))).map(W.txt)[0] || "";
  return JSON.stringify({titel: titel, ok: W.txt(d.ok), text: W.txt(p).slice(0, 300)}); };
W.dialogKlick = (bestaetigen, maus) => { const d = W.dialogTeile(); if (!d) return "kein Dialog";
  const el = bestaetigen ? d.ok : d.ab;
  if (maus) return "maus " + W.maus(el);
  el.click(); return "klick " + W.txt(el); };
W.firmenliste = () => { const w = [...document.querySelectorAll("virtual-list-wrapper")].find(e => W.txt(e).includes(" __FIRMA_VERWALTEN__"));
  return w && (w.closest("real-scroll") || w.closest("virtual-list-v2")); };
W.hqScroll = pos => { const rs = W.firmenliste(); if (!rs || typeof rs.clampScroll !== "function") return -1;
  if (pos !== null && pos !== undefined) rs.clampScroll(pos);
  return rs.maxScroll || 0; };
W.zurueckEl = () => [...document.querySelectorAll("[tabindex]")].filter(e => W.sichtbar(e) && /__ZURUECK__/i.test(W.txt(e)) && W.txt(e).length < 40)[0] || null;
window.__mw = W; })(); '''


JS_ITEMS = r'''(() => {
  const l = W.liste(); if (!l || !l.state || !Array.isArray(l.state.items)) return null;
  const out = [];
  for (let i = 0; i < l.state.items.length; i++) {
    const it = l.state.items[i]; const d = (it && it.data) || {}; const det = {};
    (d.details || []).forEach(x => { det[x.name] = x.value; });
    out.push({i: i, geladen: !!(it && it.data), guid: d.aircraftGuid || "", icao: d.iCAO || "", ort: d.location || "",
              name: d.displayName || "", checkup_s: (det.CheckUpInTime === undefined ? null : det.CheckUpInTime),
              zustand: (d.condition && d.condition.valueStr) || ""});
  }
  return JSON.stringify(out);
})()'''


# --------------------------------------------------------------------------- Wartung

class Flottenwartung:
    """Kapselt Verbindung und Ablauf. log(text) und fortschritt(dict) sind Rueckrufe der Oberflaeche."""

    def __init__(self, log=None, fortschritt=None, protokoll_ordner=None, frage=None):
        self._log_cb = log or (lambda t: None)
        self._fortschritt_cb = fortschritt or (lambda d: None)
        self._frage_cb = frage            # frage(info) -> 'ja' | 'nein' | 'abbruch' (nur bei Einzelbestaetigung)
        self.stop = threading.Event()
        self.ordner = protokoll_ordner
        self.einzeln = False
        self.ergebnis = []                # eine Zeile (dict) pro Flugzeug fuer die Ergebnistabelle
        self.ergebnis_datei = None
        self._zeile = None                # Zeile des Flugzeugs, das gerade bearbeitet wird
        self._ctx = {}                    # Firma/Flugzeug fuer die Rueckfrage
        self.main = None
        self.dialogseiten = []
        self.sprache = None
        self.T = None
        self.protokoll = None
        if protokoll_ordner:
            os.makedirs(protokoll_ordner, exist_ok=True)
            self.protokoll = os.path.join(protokoll_ordner, f"flottenwartung-{datetime.date.today():%Y-%m-%d}.txt")

    # ---- Protokoll
    def log(self, text, nur_datei=False):
        if self.protokoll:
            try:
                with open(self.protokoll, "a", encoding="utf-8") as f:
                    f.write(f"[{datetime.datetime.now():%H:%M:%S}] {text}\n")
            except OSError:
                pass
        if not nur_datei:
            self._log_cb(text)

    # ---- Verbindung
    def verbinden(self):
        self.trennen()
        try:
            socket.create_connection((HOST, PORT), timeout=2).close()
        except OSError:
            raise SimFehler(_("err_debugger"))
        abgelehnt = False
        for nr in range(0, 16):
            try:
                ws = WS(nr)
                ws.s.settimeout(3)
                pfad = str(ws.js("location.pathname"))
            except ConnectionRefusedError:
                abgelehnt = True
                continue
            except Exception:  # noqa: BLE001  (Seite gibt es nicht)
                continue
            if pfad.endswith("/Global/mainUI.html") and self.main is None:
                self.main = ws
            elif pfad.endswith("/Global/notifications.html"):
                self.dialogseiten.append(ws)
            else:
                ws.schliessen()
        if self.main is None:
            raise SimFehler(_("err_hauptseite") + (_("err_inspektor") if abgelehnt else ""))
        for w in [self.main] + self.dialogseiten:
            w.s.settimeout(10)
        self._sprache_erkennen()
        self.log(_("log_verbunden", sprache=self.sprache, main=self.main.nr,
                   dialog=[d.nr for d in self.dialogseiten]), nur_datei=True)

    def trennen(self):
        for w in ([self.main] if self.main else []) + self.dialogseiten:
            w.schliessen()
        self.main, self.dialogseiten = None, []

    def _sprache_erkennen(self):
        t = str(self.main.js("document.body.innerText"))
        u = _("unterstuetzt")
        for code, texte in TEXTE.items():
            if texte["hq"] in t or texte["firma_verwalten"] in t or texte["luftfahrzeug_verwalten"] in t:
                if texte.get("unvollstaendig"):
                    raise SimFehler(_("err_sprache_vorbereitung", name=_name(SPRACHNAMEN.get(code, (code, code))), u=u))
                self._sprache_setzen(code)
                return
        for wort, namen in UNBEKANNT_HINWEISE.items():
            if wort in t:
                raise SimFehler(_("err_sprache_fremd", name=_name(namen), u=u))
        raise SimFehler(_("err_sprache_unbekannt", u=u))

    def _sprache_setzen(self, code):
        self.sprache, self.T = code, TEXTE[code]
        lib = (LIB_VORLAGE.replace("__VERSION__", f"{VERSION}-{code}")
               .replace("__ABBRECHEN__", self.T["abbrechen"])
               .replace("__ZURUECK__", self.T["zurueck_regex"])
               .replace("__FIRMA_VERWALTEN__", self.T["firma_verwalten"])
               .replace("__KARTE__", KARTEN_ID))
        for w in [self.main] + self.dialogseiten:
            w.lib = lib

    # ---- Grundfunktionen
    def text(self):
        return str(self.main.js("W.txt(document.body)"))

    def warten(self, bedingung, sekunden=8, schritt=0.3):
        ende = time.time() + sekunden
        while time.time() < ende:
            t = self.text()
            if bedingung(t):
                return t
            time.sleep(schritt)
        return None

    def klick(self, praefix, wurzel=None, maus=False):
        r = self.main.js(f"W.klick({json.dumps(praefix)}, {json.dumps(wurzel)}, {json.dumps(maus)})")
        self.log(_("log_klick", p=repr(praefix), r=r), nur_datei=True)
        return not str(r).startswith("NICHT")

    def im_hauptquartier(self, t=None):
        t = t if t is not None else self.text()
        return self.T["hq"] in t and self.T["firma_verwalten"] in t

    def konto(self, t=None):
        k = re.search(self.T["re_konto"], t if t is not None else self.text())
        return zahl(k.group(1)) if k else None

    # ---- Dialog
    def dialog(self):
        for d in self.dialogseiten + [self.main]:
            r = d.js("W.dialog()")
            if r:
                return d, json.loads(r)
        return None, None

    def warten_auf_dialog(self, sekunden=4):
        ende = time.time() + sekunden
        while time.time() < ende:
            d, info = self.dialog()
            if d:
                return d, info
            time.sleep(0.3)
        return None, None

    def dialog_antwort(self, seite, bestaetigen):
        self.log(_("log_dialog_antwort", r=seite.js(f"W.dialogKlick({json.dumps(bestaetigen)}, false)")), nur_datei=True)
        time.sleep(1.5)
        if self.dialog()[0]:
            self.log(_("log_dialog_antwort_maus", r=seite.js(f"W.dialogKlick({json.dumps(bestaetigen)}, true)")),
                     nur_datei=True)
            time.sleep(1.5)
        return self.dialog()[0] is None

    # ---- Zurueck (ESC-Knopf der Fussleiste)
    def zurueck(self):
        vorher = self.text()[:150]
        for d in self.dialogseiten:
            r = d.js('(() => { const e = W.zurueckEl(); return e ? W.maus(e) : null; })()')
            if r and self.warten(lambda t: t[:150] != vorher, 6):
                time.sleep(0.8)
                return True
        return False

    # ---- Firmenliste im Hauptquartier
    def _hq_scroll(self, pos=None):
        m = self.main.js(f"W.hqScroll({'null' if pos is None else int(pos)})")
        return m if isinstance(m, (int, float)) else -1

    def _hq_positionen(self):
        maxi = self._hq_scroll()
        if maxi is None or maxi < 0:
            return [0]
        return list(range(0, int(maxi) + 1, HQ_SCHRITT)) + [int(maxi)]

    def _firmen_sichtbar(self):
        fv = self.T["firma_verwalten"]
        return json.loads(self.main.js(
            f'JSON.stringify([...document.querySelectorAll("virtual-list-wrapper")].map(W.txt)'
            f'.filter(t => t.includes(" {fv}")).map(t => t.split(" {fv}")[0]))'))

    def firmen_laden(self):
        """Liefert (alphabetisch sortierte Firmennamen, Kontostand). Sim muss im Hauptquartier stehen."""
        t = self.text()
        if not self.im_hauptquartier(t):
            raise SimFehler(_("err_hq"))
        namen = []
        for pos in self._hq_positionen():
            self._hq_scroll(pos)
            time.sleep(0.7)
            for n in self._firmen_sichtbar():
                if n not in namen:
                    namen.append(n)
        self._hq_scroll(0)
        time.sleep(0.6)
        namen.sort(key=str.casefold)
        self.log(_("log_firmen", n=len(namen), namen=namen), nur_datei=True)
        return namen, self.konto(t)

    def _firma_anzeigen(self, firma):
        if firma in self._firmen_sichtbar():
            return True
        for pos in self._hq_positionen():
            self._hq_scroll(pos)
            time.sleep(0.7)
            if firma in self._firmen_sichtbar():
                time.sleep(0.4)
                return True
        return False

    # ---- Flugzeugliste der Firmenseite
    def _items(self):
        return json.loads(self.main.js(JS_ITEMS) or "null")

    def _item_holen(self, i):
        self.main.js(f"(() => {{ const l = W.liste(); if (l) try {{ l.scrollIndexIntoView({i}, true); }} catch (e) {{}} return 1; }})()")
        ende = time.time() + 6
        while time.time() < ende:
            time.sleep(0.4)
            alle = self._items() or []
            if i < len(alle) and alle[i]["geladen"] and self.main.js(
                    f"(() => {{ const l = W.liste(); if (!l) return false;"
                    f" for (const [el, info] of l.SlotInfos) if (info && info.slot === {i}) return true; return false; }})()"):
                time.sleep(0.6)
                return alle[i]
        return None

    def _item_klicken(self, i):
        r = self.main.js(f"(() => {{ const l = W.liste(); if (!l) return 'keine Liste';"
                         f" for (const [el, info] of l.SlotInfos) {{ if (info && info.slot === {i}) {{"
                         f"   const k = (el.matches && el.matches('#{KARTEN_ID}')) ? el : el.querySelector('#{KARTEN_ID}');"
                         f"   if (!k) return 'Platz ohne Karte'; k.click(); return 'ok'; }} }} return 'kein Platz'; }})()")
        if r != "ok":
            self.log(_("log_karte", r=r), nur_datei=True)
        return r == "ok"

    # ---- Management-Seite
    def management_lesen(self, t):
        T, m = self.T, {}
        k = re.search(T["re_kopf"], t)
        m["name"], m["ort"], m["stunden"] = (k.group(1), k.group(2), k.group(3)) if k else ("?", "?", "?")
        c = re.search(T["re_checkup"], t)
        m["cu_letzter"], m["cu_faellig"], m["cu_preis"] = (c.group(1), c.group(2), zahl(c.group(3))) if c else ("?", "?", None)
        w = re.search(T["re_wartung"], t)
        m["zustand"], m["wartung_preis"] = (w.group(1), zahl(w.group(2))) if w else ("?", None)
        s = re.search(T["re_waschen"], t)
        m["sauber"], m["wasch_preis"] = (s.group(1), zahl(s.group(2))) if s else ("?", None)
        teil = t.split(T["komponenten"], 1)[1] if T["komponenten"] in t else ""
        m["defekt"] = [n for n, z in re.findall(T["re_komp"], teil) if z not in T["gut"]]
        return m

    @staticmethod
    def management_text(m):
        return (_("mgmt", name=m["name"], ort=m["ort"], stunden=m["stunden"], faellig=m["cu_faellig"], zustand=m["zustand"])
                + (f" ({cr(m['wartung_preis'])})" if m["wartung_preis"] else "")
                + f" | {m['sauber']}" + (f" ({cr(m['wasch_preis'])})" if m["wasch_preis"] else "")
                + (_("zu_warten", liste=", ".join(m["defekt"])) if m["defekt"] else ""))

    # ---- Ergebnistabelle (CSV) und Rueckfrage
    def _zustand_aus_liste(self, roh):
        """Zustandswort aus dem Datenmodell (z. B. 'WEARANDTEAR.STATE.GOOD') in die Sim-Sprache uebersetzen."""
        s = (roh or "").split(".")[-1].upper()
        if s == "GOOD":
            return self.T["gut"][0]
        if s == "NEW":
            return self.T["gut"][1]
        return s.capitalize() if s else "?"

    def _neue_zeile(self, firma, it=None):
        it = it or {}
        z = {"firma": firma, "name": it.get("name", ""), "icao": it.get("icao", ""), "ort": it.get("ort", ""),
             "vor": self._zustand_aus_liste(it.get("zustand")) if it else "", "nach": "",
             "defekt": [], "akt": {}, "notiz": []}
        self.ergebnis.append(z)
        return z

    def _merke(self, art, status, preis):
        """Haelt fest, was bei der Aktion passiert ist: ok, probe, nv, abgelehnt, abbruch, fehler."""
        if self._zeile is not None:
            self._zeile["akt"][art] = (status, preis)

    def _frage_aktion(self, name, preis):
        if not self._frage_cb:
            return "ja"
        c = self._ctx
        return self._frage_cb({"firma": c.get("firma", ""), "flugzeug": c.get("flugzeug", ""),
                               "icao": c.get("icao", ""), "ort": c.get("ort", ""),
                               "aktion": name, "preis": cr(preis)})

    def _ergebnis_schreiben(self, probelauf, start_konto, ende_konto, abgebrochen):
        """Schreibt die Ergebnistabelle als CSV (UTF-8 mit BOM, damit Excel Umlaute richtig zeigt)."""
        if not self.ordner:
            return None
        trenner = "," if _ui["sprache"] == "en" else ";"
        kopf = _("csv_spalten_probe" if probelauf else "csv_spalten").split("|")
        pfad = os.path.join(self.ordner, "{}-{}{}.csv".format(
            _("csv_praefix"), datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S"),
            _("csv_probe_suffix") if probelauf else ""))
        summen = {"c": 0, "w": 0, "s": 0}
        zeilen = []
        for r in self.ergebnis:
            kosten, gesamt, notizen = [], 0, list(r["notiz"])
            for art in ("c", "w", "s"):
                st = r["akt"].get(art)
                if st and st[0] in ("ok", "probe") and st[1]:
                    kosten.append(st[1])
                    summen[art] += st[1]
                    gesamt += st[1]
                else:
                    kosten.append("")
                if st and st[0] in ("nv", "abgelehnt", "abbruch", "fehler"):
                    notizen.append(_("n_" + st[0], name=_("akt_" + art)))
            zeilen.append([r["firma"], r["name"], r["icao"], r["ort"], r["vor"], r["nach"], ", ".join(r["defekt"]),
                           *kosten, gesamt if gesamt else "", "; ".join(notizen)])
        if probelauf:
            bemerkung = _("csv_summe_probe_hinweis")
        elif start_konto is not None and ende_konto is not None:
            bemerkung = _("csv_summe_konto", a=cr(start_konto), b=cr(ende_konto))
        else:
            bemerkung = ""
        if abgebrochen:
            bemerkung = (bemerkung + "; " if bemerkung else "") + _("zus_abgebrochen")
        zeilen.append([_("csv_summe_probe" if probelauf else "csv_summe"), "", "", "", "", "", "",
                       summen["c"], summen["w"], summen["s"], sum(summen.values()), bemerkung])
        try:
            with open(pfad, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f, delimiter=trenner)
                w.writerow(kopf)
                w.writerows(zeilen)
        except OSError as e:
            self.log(_("ergebnis_schreibfehler", e=e))
            return None
        return pfad

    def _aktion(self, art, praefix, preis, probelauf, statistik):
        """art: 'c' (Check-up), 'w' (Wartung), 's' (Waschen)."""
        name = _("akt_" + art)
        if preis is None:
            # Ohne Preis im Knopf ist die Aktion im Sim gerade nicht verfuegbar (z. B. Check-up kurz nach Wartung)
            self.log(_("nicht_verfuegbar", name=name))
            statistik["nicht_verfuegbar"] = statistik.get("nicht_verfuegbar", 0) + 1
            self._merke(art, "nv", None)
            return False
        if probelauf:
            self.log(_("probe_wuerde", name=name, preis=cr(preis)))
            statistik["geplant"] = statistik.get("geplant", 0) + (preis or 0)
            self._merke(art, "probe", preis)
            return False
        if self.stop.is_set():
            self.log(_("wegen_abbruch", name=name))
            self._merke(art, "abbruch", preis)
            return False
        if self.einzeln:
            antwort = self._frage_aktion(name, preis)
            if antwort == "abbruch":
                self.stop.set()
                self.log(_("einzeln_abbruch"))
                self._merke(art, "abbruch", preis)
                return False
            if antwort == "nein":
                self.log(_("einzeln_uebersprungen", name=name))
                statistik["abgelehnt"] = statistik.get("abgelehnt", 0) + 1
                self._merke(art, "abgelehnt", preis)
                return False
        self.log(_("aktion", name=name, preis=cr(preis)))
        vorher = self.text()
        if not self.klick(praefix):
            self.log(_("knopf_fehlt", name=name))
            self._merke(art, "fehler", preis)
            return False
        seite, info = self.warten_auf_dialog(4)
        if not seite and self.text()[:400] == vorher[:400]:
            self.klick(praefix, maus=True)
            seite, info = self.warten_auf_dialog(4)
        if not seite:
            if self.text()[:400] != vorher[:400]:
                statistik[art] = statistik.get(art, 0) + 1
                self._merke(art, "ok", preis)
                return True
            self.log(_("keine_reaktion", name=name))
            self._merke(art, "fehler", preis)
            return False
        self.log(_("log_dialog", titel=info["titel"], ok=info["ok"]), nur_datei=True)
        if self.dialog_antwort(seite, True):
            statistik[art] = statistik.get(art, 0) + 1
            self._merke(art, "ok", preis)
            return True
        self.log(_("dialog_haengt", name=name))
        self._merke(art, "fehler", preis)
        self.dialog_antwort(seite, False)
        raise SimFehler(_("err_dialog", name=name))

    def _flugzeug(self, aufgaben, probelauf, statistik, checkup_faellig, soll_icao):
        T = self.T
        z = self._zeile if self._zeile is not None else {"vor": "", "nach": "", "defekt": [], "akt": {}, "notiz": []}
        m = self.management_lesen(self.text())
        self.log("  " + self.management_text(m))
        z["vor"] = m["zustand"]
        z["defekt"] = list(m["defekt"])
        if soll_icao and m["ort"] != soll_icao:
            self.log(_("warn_standort", ist=m["ort"], soll=soll_icao))
            z["notiz"].append(_("n_standort", ist=m["ort"], soll=soll_icao))
            statistik["warnungen"] = statistik.get("warnungen", 0) + 1
            return
        if "c" in aufgaben:
            if not checkup_faellig:
                self.log(_("cu_nicht_faellig"))
                z["notiz"].append(_("n_cu_nicht_faellig"))
            else:
                vorher = m["cu_letzter"]
                if self._aktion("c", T["checkup_btn"], m["cu_preis"], probelauf, statistik):
                    self.warten(lambda x: self.management_lesen(x)["cu_letzter"] != vorher
                                or self.management_lesen(x)["cu_letzter"].startswith(T["frisch"]), 20)
                    time.sleep(1.0)
                    m = self.management_lesen(self.text())
                    z["nach"] = m["zustand"]
                    if m["defekt"]:
                        z["defekt"] = list(m["defekt"])
                    self.log(_("nach_cu", zustand=m["zustand"])
                             + (_("zu_warten", liste=", ".join(m["defekt"])) if m["defekt"] else ""))
        if "w" in aufgaben and m["zustand"] not in T["gut"]:
            if m["wartung_preis"]:
                if self._aktion("w", T["wartung_btn"], m["wartung_preis"], probelauf, statistik):
                    self.warten(lambda x: self.management_lesen(x)["zustand"] in T["gut"], 15)
                    time.sleep(1.0)
                    nach = self.management_lesen(self.text())["zustand"]
                    z["nach"] = nach
                    self.log(_("nach_w", zustand=nach))
            else:
                self.log(_("w_ohne_preis", zustand=m["zustand"]))
                z["notiz"].append(_("n_w_ohne_preis"))
        if "s" in aufgaben and m["wasch_preis"] and m["sauber"] != T["sauber"]:
            if self._aktion("s", T["waschen_btn"], m["wasch_preis"], probelauf, statistik):
                self.warten(lambda x: self.management_lesen(x)["sauber"] == T["sauber"], 15)
                time.sleep(1.0)
                self.log(_("nach_s", sauber=self.management_lesen(self.text())["sauber"]))
        if not z["akt"] and not z["notiz"]:
            z["notiz"].append(_("n_nichts"))

    def _firma(self, firma, nr, anzahl_firmen, aufgaben, schwelle_h, probelauf, statistik):
        T = self.T
        self.log(_("firma_titel", firma=firma))
        self._fortschritt_cb({"firma": firma, "firma_nr": nr, "firmen": anzahl_firmen, "flugzeug_nr": 0, "flugzeuge": 0})
        if not self._firma_anzeigen(firma):
            self.log(_("firma_fehlt"))
            self._neue_zeile(firma)["notiz"].append(_("n_firma_fehlt"))
            return
        self.klick(T["firma_verwalten"], wurzel=firma)
        if not self.warten(lambda x: T["flugzeugliste"] in x and firma in x, 10):
            self.log(_("firmenseite_fehlt"))
            self._neue_zeile(firma)["notiz"].append(_("n_firmenseite"))
            return
        time.sleep(1.2)
        items = self._items()
        if not items:
            self.log(_("liste_fehlt"))
            self._neue_zeile(firma)["notiz"].append(_("n_liste"))
            self.zurueck()
            return
        nicht_erreicht = 0
        for i in range(len(items)):
            if self.stop.is_set():
                self.log(_("abbruch_firma"))
                break
            self._fortschritt_cb({"firma": firma, "firma_nr": nr, "firmen": anzahl_firmen,
                                  "flugzeug_nr": i + 1, "flugzeuge": len(items)})
            it = self._item_holen(i)
            if not it:
                self.log(_("flz_nicht_geladen", nr=i + 1, n=len(items)))
                z = self._neue_zeile(firma)
                z["name"] = f"#{i + 1}"
                z["notiz"].append(_("n_nicht_geladen"))
                nicht_erreicht += 1
                continue
            cs = int(it["checkup_s"]) if it["checkup_s"] is not None else None
            faellig = schwelle_h is None or cs is None or cs <= schwelle_h * 3600
            gut = any(w in it["zustand"].upper() for w in ("GOOD", "NEW"))
            noetig = ("s" in aufgaben) or ("c" in aufgaben and faellig) or ("w" in aufgaben and not gut)
            self.log(_("flz", nr=i + 1, n=len(items), name=it["name"], icao=it["icao"], ort=it["ort"]))
            z = self._neue_zeile(firma, it)
            if not noetig:
                self.log(_("nichts_zu_tun"))
                z["nach"] = z["vor"]
                z["notiz"].append(_("n_nichts"))
                continue
            self._ctx = {"firma": firma, "flugzeug": it["name"], "icao": it["icao"], "ort": it["ort"]}
            if not self._item_klicken(i):
                self.log(_("karte_fehlt"))
                z["notiz"].append(_("n_karte"))
                nicht_erreicht += 1
                continue
            if not self.warten(lambda x: bool(self.main.js(f'!!W.finde({json.dumps(T["luftfahrzeug_verwalten"])})')), 5):
                self.log(_("menue_fehlt"))
                z["notiz"].append(_("n_menue"))
                nicht_erreicht += 1
                continue
            self.klick(T["luftfahrzeug_verwalten"])
            if not self.warten(lambda x: T["checkup_btn"] in x, 10):
                self.log(_("mgmt_fehlt"))
                z["notiz"].append(_("n_mgmt"))
                nicht_erreicht += 1
                continue
            time.sleep(1.2)
            statistik["flugzeuge"] = statistik.get("flugzeuge", 0) + 1
            self._zeile = z
            self._flugzeug(aufgaben, probelauf, statistik, faellig, it["icao"])
            self._zeile = None
            if not probelauf and not z["nach"]:
                z["nach"] = z["vor"]
            if not self.zurueck() or not self.warten(lambda x: T["flugzeugliste"] in x, 8):
                raise SimFehler(_("err_rueck_firma"))
            time.sleep(1.0)
        if nicht_erreicht:
            self.log(_("nicht_erreicht_firma", n=nicht_erreicht))
            statistik["nicht_erreicht"] = statistik.get("nicht_erreicht", 0) + nicht_erreicht
        if not self.zurueck() or not self.warten(lambda x: self.im_hauptquartier(x), 8):
            raise SimFehler(_("err_rueck_hq"))
        time.sleep(1.0)

    def lauf(self, firmen, aufgaben, schwelle_h, probelauf, einzeln=False):
        """Hauptablauf. Liefert eine Zusammenfassung (dict). einzeln: vor jeder Aktion nachfragen (nur echter Lauf)."""
        self.stop.clear()
        self.ergebnis = []
        self.ergebnis_datei = None
        self._zeile = None
        self.einzeln = bool(einzeln) and not probelauf and self._frage_cb is not None
        t = self.text()
        if not self.im_hauptquartier(t):
            raise SimFehler(_("err_hq"))
        start_konto = self.konto(t)
        statistik = {}
        self.log(_("log_start", zeit=datetime.datetime.now().strftime(_("datum")),
                   modus=(_("modus_probe") if probelauf else _("modus_echt") + (_("modus_einzeln") if self.einzeln else "")),
                   aufgaben=aufgaben,
                   schwelle=schwelle_h if schwelle_h is not None else _("immer"), firmen=", ".join(firmen)))
        fehler = None
        try:
            for nr, f in enumerate(firmen, 1):
                if self.stop.is_set():
                    break
                self._firma(f, nr, len(firmen), aufgaben, schwelle_h, probelauf, statistik)
        except SimFehler as e:
            fehler = str(e)
            self.log(_("log_fehler", f=fehler))
        except Exception:
            self.ergebnis_datei = self._ergebnis_schreiben(probelauf, start_konto, None, True)
            raise
        ende_konto = self.konto()
        z = {"probelauf": probelauf, "abgebrochen": self.stop.is_set(), "fehler": fehler,
             "flugzeuge": statistik.get("flugzeuge", 0), "checkups": statistik.get("c", 0),
             "wartungen": statistik.get("w", 0), "waschen": statistik.get("s", 0),
             "nicht_erreicht": statistik.get("nicht_erreicht", 0), "warnungen": statistik.get("warnungen", 0),
             "geplant": statistik.get("geplant", 0), "abgelehnt": statistik.get("abgelehnt", 0),
             "start_konto": start_konto, "ende_konto": ende_konto,
             "ausgegeben": (start_konto - ende_konto) if (start_konto is not None and ende_konto is not None) else None}
        z["ergebnis_datei"] = self.ergebnis_datei = self._ergebnis_schreiben(
            probelauf, start_konto, ende_konto, z["abgebrochen"])
        self.log(_("zus_titel"))
        self.log(_("zus", f=z["flugzeuge"], c=z["checkups"], w=z["wartungen"], s=z["waschen"],
                   nv=statistik.get("nicht_verfuegbar", 0)))
        if probelauf:
            self.log(_("zus_probe", k=cr(z["geplant"])))
        else:
            self.log(_("zus_konto", a=cr(start_konto), b=cr(ende_konto), c=cr(z["ausgegeben"])))
        if z["nicht_erreicht"] or z["warnungen"]:
            self.log(_("zus_achtung", n=z["nicht_erreicht"], w=z["warnungen"]))
        if z["abgelehnt"]:
            self.log(_("zus_abgelehnt", n=z["abgelehnt"]))
        if z["abgebrochen"]:
            self.log(_("zus_abgebrochen"))
        if z["ergebnis_datei"]:
            self.log(_("zus_ergebnis", datei=z["ergebnis_datei"]))
        return z
