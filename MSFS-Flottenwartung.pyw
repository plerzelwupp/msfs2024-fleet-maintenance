"""
MSFS 2024 Karrieremodus - Flottenwartung
Copyright (c) 2026 plerzelwupp - MIT-Lizenz, siehe LICENSE.txt

Fenster-Oberflaeche (Deutsch/Englisch umschaltbar). Doppelklick startet ohne Konsolenfenster.
Benoetigt Python 3.9+ (tkinter ist dabei) und 'flottenwartung_kern.py' im selben Ordner.
Die gewaehlte Sprache wird in 'einstellungen.json' gespeichert; beim ersten Start gilt
die Windows-Sprache (Deutsch -> Deutsch, sonst Englisch).
"""
import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

if getattr(sys, "frozen", False):          # als .exe gebaut
    ORDNER = os.path.dirname(sys.executable)
else:
    ORDNER = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, ORDNER)

import flottenwartung_kern as kern  # noqa: E402
from flottenwartung_kern import _  # noqa: E402

EINSTELLUNGEN = os.path.join(ORDNER, "einstellungen.json")


def einstellungen_lesen():
    try:
        with open(EINSTELLUNGEN, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def einstellungen_schreiben(daten):
    try:
        with open(EINSTELLUNGEN, "w", encoding="utf-8") as f:
            json.dump(daten, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def titel():
    return f"{_('titel')} v{kern.VERSION} – plerzelwupp"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.einst = einstellungen_lesen()
        kern.setze_ui_sprache(self.einst.get("sprache") or kern.windows_sprache())
        self.geometry("1000x740")
        self.minsize(840, 580)
        self.q = queue.Queue()
        self.arbeit = None
        self.firmen_namen = None          # None = noch nicht verbunden
        self.firmen_vars = {}
        self.status = ("status_start", {})
        self.fort_text = ""
        self.protokoll_zeilen = []
        # Zustand bleibt beim Sprachwechsel erhalten
        self.v_check = tk.BooleanVar(value=True)
        self.v_wartung = tk.BooleanVar(value=True)
        self.v_waschen = tk.BooleanVar(value=True)
        self.v_schwelle = tk.StringVar(value="")
        self.v_probe = tk.BooleanVar(value=True)
        self.v_einzeln = tk.BooleanVar(value=False)
        self.v_sprache = tk.StringVar(value=kern.UI_SPRACHEN[kern.ui_sprache()])
        self.fw = kern.Flottenwartung(log=lambda t: self.q.put(("log", t)),
                                      fortschritt=lambda d: self.q.put(("fortschritt", d)),
                                      protokoll_ordner=os.path.join(ORDNER, "protokolle"),
                                      frage=self._frage_aus_thread)
        self._aufbau()
        self.protocol("WM_DELETE_WINDOW", self._schliessen)
        self.after(100, self._abholen)

    # ------------------------------------------------------------------ Aufbau
    def _aufbau(self):
        for w in self.winfo_children():
            w.destroy()
        self.title(titel())
        pad = {"padx": 8, "pady": 4}

        oben = ttk.Frame(self)
        oben.pack(fill="x", **pad)
        self.btn_verbinden = ttk.Button(oben, text=_("verbinden"), command=self._verbinden)
        self.btn_verbinden.pack(side="left")
        self.lbl_status = ttk.Label(oben, text="")
        self.lbl_status.pack(side="left", padx=12)
        self.cmb_sprache = ttk.Combobox(oben, textvariable=self.v_sprache, state="readonly", width=9,
                                        values=list(kern.UI_SPRACHEN.values()))
        self.cmb_sprache.pack(side="right")
        self.cmb_sprache.bind("<<ComboboxSelected>>", self._sprache_gewaehlt)
        ttk.Label(oben, text=_("sprache")).pack(side="right", padx=(0, 4))
        self._status_zeigen()

        mitte = ttk.Frame(self)
        mitte.pack(fill="x", **pad)

        # Firmen
        rahmen_f = ttk.LabelFrame(mitte, text=_("firmen"))
        rahmen_f.pack(side="left", fill="both", expand=True, padx=(0, 8))
        knoepfe = ttk.Frame(rahmen_f)
        knoepfe.pack(fill="x", padx=6, pady=(4, 0))
        ttk.Button(knoepfe, text=_("alle"), width=8, command=lambda: self._alle(True)).pack(side="left")
        ttk.Button(knoepfe, text=_("keine"), width=8, command=lambda: self._alle(False)).pack(side="left", padx=4)
        leinwand = tk.Canvas(rahmen_f, height=170, highlightthickness=0)
        rollen = ttk.Scrollbar(rahmen_f, orient="vertical", command=leinwand.yview)
        self.firmen_feld = ttk.Frame(leinwand)
        self.firmen_feld.bind("<Configure>", lambda e: leinwand.configure(scrollregion=leinwand.bbox("all")))
        leinwand.create_window((0, 0), window=self.firmen_feld, anchor="nw")
        leinwand.configure(yscrollcommand=rollen.set)
        leinwand.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        rollen.pack(side="right", fill="y")
        self._firmen_zeichnen()

        # Aufgaben + Modus
        rechts = ttk.Frame(mitte)
        rechts.pack(side="left", fill="y")
        rahmen_a = ttk.LabelFrame(rechts, text=_("aufgaben"))
        rahmen_a.pack(fill="x")
        ttk.Checkbutton(rahmen_a, text=_("cb_check"), variable=self.v_check).pack(anchor="w", padx=6)
        ttk.Checkbutton(rahmen_a, text=_("cb_wartung"), variable=self.v_wartung).pack(anchor="w", padx=6)
        ttk.Checkbutton(rahmen_a, text=_("cb_waschen"), variable=self.v_waschen).pack(anchor="w", padx=6)
        zeile = ttk.Frame(rahmen_a)
        zeile.pack(anchor="w", padx=6, pady=(4, 6))
        ttk.Label(zeile, text=_("schwelle_vor")).pack(side="left")
        ttk.Entry(zeile, textvariable=self.v_schwelle, width=5).pack(side="left", padx=4)
        ttk.Label(zeile, text=_("schwelle_nach")).pack(side="left")

        rahmen_m = ttk.LabelFrame(rechts, text=_("modus"))
        rahmen_m.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(rahmen_m, text=_("probe"), variable=self.v_probe,
                        command=self._modus_hinweis).pack(anchor="w", padx=6, pady=(4, 0))
        self.cb_einzeln = ttk.Checkbutton(rahmen_m, text=_("einzeln"), variable=self.v_einzeln,
                                          command=self._modus_hinweis)
        self.cb_einzeln.pack(anchor="w", padx=6)
        self.lbl_hinweis = tk.Label(rahmen_m, text="", fg="#b00020", justify="left", wraplength=360)
        self.lbl_hinweis.pack(anchor="w", padx=6, pady=(2, 6))
        self._modus_hinweis()

        start = ttk.Frame(rechts)
        start.pack(fill="x", pady=(8, 0))
        self.btn_start = ttk.Button(start, text=_("start"), command=self._start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(start, text=_("abbrechen"), command=self._abbrechen)
        self.btn_stop.pack(side="left", padx=6)
        self.btn_ergebnis = ttk.Button(start, text=_("ergebnis_oeffnen"), command=self._ergebnis_oeffnen)
        self.btn_ergebnis.pack(side="left")

        # Fortschritt
        fort = ttk.Frame(self)
        fort.pack(fill="x", **pad)
        self.lbl_fort = ttk.Label(fort, text=self.fort_text)
        self.lbl_fort.pack(anchor="w")
        self.balken = ttk.Progressbar(fort, mode="determinate", maximum=1000)
        self.balken.pack(fill="x", pady=(2, 0))

        # Protokoll
        rahmen_p = ttk.LabelFrame(self, text=_("protokoll"))
        rahmen_p.pack(fill="both", expand=True, **pad)
        self.txt = ScrolledText(rahmen_p, height=14, wrap="word", font=("Consolas", 9), state="disabled")
        self.txt.pack(fill="both", expand=True, padx=4, pady=4)
        if self.protokoll_zeilen:
            self.txt.config(state="normal")
            self.txt.insert("end", "\n".join(self.protokoll_zeilen) + "\n")
            self.txt.see("end")
            self.txt.config(state="disabled")

        ttk.Label(self, text=_("fuss"), foreground="#555", wraplength=960, justify="left")\
            .pack(anchor="w", padx=8, pady=(0, 6))
        self._beschaeftigt(self.arbeit is not None and self.arbeit.is_alive())

    # ------------------------------------------------------------------ Sprache
    def _sprache_gewaehlt(self, _e=None):
        code = next((c for c, n in kern.UI_SPRACHEN.items() if n == self.v_sprache.get()), "de")
        if code == kern.ui_sprache():
            return
        kern.setze_ui_sprache(code)
        self.einst["sprache"] = code
        einstellungen_schreiben(self.einst)
        self.fort_text = ""
        self._aufbau()

    # ------------------------------------------------------------------ Hilfen
    def _status(self, schluessel, **werte):
        self.status = (schluessel, werte)
        self._status_zeigen()

    def _status_zeigen(self):
        schluessel, werte = self.status
        werte = {k: (kern.cr(v) if k == "konto" else v) for k, v in werte.items()}
        if "konto" in werte:
            werte["k"] = werte.pop("konto")
        self.lbl_status.config(text=_(schluessel, **werte))

    def _modus_hinweis(self):
        if self.v_probe.get():
            self.lbl_hinweis.config(text=_("hinweis_probe"), fg="#2e7d32")
        elif self.v_einzeln.get():
            self.lbl_hinweis.config(text=_("hinweis_einzeln"), fg="#b00020")
        else:
            self.lbl_hinweis.config(text=_("hinweis_echt"), fg="#b00020")
        busy = self.arbeit is not None and self.arbeit.is_alive()
        self.cb_einzeln.config(state="disabled" if (self.v_probe.get() or busy) else "normal")

    def _schreib(self, text):
        self.protokoll_zeilen.append(text)
        if len(self.protokoll_zeilen) > 5000:
            del self.protokoll_zeilen[:1000]
        self.txt.config(state="normal")
        self.txt.insert("end", text + "\n")
        self.txt.see("end")
        self.txt.config(state="disabled")

    def _alle(self, wert):
        for v in self.firmen_vars.values():
            v.set(wert)

    def _firmen_zeichnen(self):
        for w in self.firmen_feld.winfo_children():
            w.destroy()
        if self.firmen_namen is None:
            ttk.Label(self.firmen_feld, text=_("erst_verbinden")).pack(anchor="w")
            return
        if not self.firmen_namen:
            ttk.Label(self.firmen_feld, text=_("keine_firmen")).pack(anchor="w")
            return
        for n in self.firmen_namen:
            ttk.Checkbutton(self.firmen_feld, text=n, variable=self.firmen_vars[n]).pack(anchor="w")

    def _beschaeftigt(self, ja):
        self.btn_verbinden.config(state="disabled" if ja else "normal")
        self.btn_start.config(state="disabled" if ja or not self.firmen_vars else "normal")
        self.btn_stop.config(state="normal" if ja else "disabled")
        self.cmb_sprache.config(state="disabled" if ja else "readonly")
        self.cb_einzeln.config(state="disabled" if (ja or self.v_probe.get()) else "normal")
        datei = self.fw.ergebnis_datei
        self.btn_ergebnis.config(state="normal" if (not ja and datei and os.path.exists(datei)) else "disabled")

    def _im_hintergrund(self, name, funktion):
        def lauf():
            try:
                self.q.put((name, funktion()))
            except kern.SimFehler as e:
                self.q.put(("fehler", str(e)))
            except Exception as e:  # noqa: BLE001
                self.fw.log(_("log_unerwartet", e=repr(e)), nur_datei=True)
                self.q.put(("fehler", _("unerwartet", e=repr(e))))
            finally:
                self.q.put(("fertig", None))
        self.arbeit = threading.Thread(target=lauf, daemon=True)
        self._beschaeftigt(True)
        self.arbeit.start()

    # ------------------------------------------------------------------ Aktionen
    def _verbinden(self):
        self._status("verbinde")

        def tun():
            self.fw.verbinden()
            return self.fw.firmen_laden()
        self._im_hintergrund("firmen", tun)

    def _firmen_anzeigen(self, namen, konto):
        alt = {n: v.get() for n, v in self.firmen_vars.items()}
        self.firmen_namen = list(namen)
        self.firmen_vars = {n: tk.BooleanVar(value=alt.get(n, True)) for n in namen}
        self._firmen_zeichnen()
        self._status("status_verbunden", n=len(namen), konto=konto)

    def _start(self):
        firmen = [n for n, v in self.firmen_vars.items() if v.get()]
        aufgaben = ("c" if self.v_check.get() else "") + ("w" if self.v_wartung.get() else "") \
            + ("s" if self.v_waschen.get() else "")
        if not firmen:
            messagebox.showinfo(titel(), _("min_firma"))
            return
        if not aufgaben:
            messagebox.showinfo(titel(), _("min_aufgabe"))
            return
        s = self.v_schwelle.get().strip().replace(",", ".")
        try:
            schwelle = float(s) if s else None
        except ValueError:
            messagebox.showinfo(titel(), _("keine_zahl"))
            return
        probe = self.v_probe.get()
        einzeln = self.v_einzeln.get()
        self.balken["value"] = 0
        self._schreib("")
        self._im_hintergrund("zusammenfassung", lambda: self.fw.lauf(firmen, aufgaben, schwelle, probe, einzeln))

    def _abbrechen(self):
        self.fw.stop.set()
        self.fort_text = _("abbruch_angefordert")
        self.lbl_fort.config(text=self.fort_text)
        self.btn_stop.config(state="disabled")

    def _zusammenfassung(self, z):
        if z["probelauf"]:
            text = _("probe_ende", f=z["flugzeuge"], k=kern.cr(z["geplant"]))
        else:
            text = _("lauf_ende", abg=_("abg_klammer") if z["abgebrochen"] else "", f=z["flugzeuge"],
                     c=z["checkups"], w=z["wartungen"], s=z["waschen"], k=kern.cr(z["ausgegeben"]))
        if z["nicht_erreicht"] or z["warnungen"]:
            text += _("achtung_ende", n=z["nicht_erreicht"], w=z["warnungen"])
        if z.get("abgelehnt"):
            text += _("abgelehnt_ende", n=z["abgelehnt"])
        if z.get("ergebnis_datei"):
            text += _("ergebnis_hinweis")
        if z["fehler"]:
            messagebox.showwarning(titel(), text + _("fehler_anhang") + z["fehler"])
        else:
            messagebox.showinfo(titel(), text)
        self.fort_text = _("abgebrochen") if z["abgebrochen"] else _("fertig")
        self.lbl_fort.config(text=self.fort_text)
        if z["ende_konto"] is not None:
            self._status("status_konto", konto=z["ende_konto"])

    # ------------------------------------------------------------------ Nachrichten aus dem Hintergrund
    def _frage_aus_thread(self, info):
        """Wird vom Arbeits-Thread aufgerufen: Rueckfrage im Hauptthread zeigen und auf die Antwort warten."""
        box = {"antwort": None, "ev": threading.Event()}
        self.q.put(("frage", (info, box)))
        while not box["ev"].wait(0.3):
            if self.fw.stop.is_set():
                return "abbruch"
        return box["antwort"]

    def _frage_zeigen(self, info):
        text = _("frage_aktion", **info)
        try:                               # Fenster nach vorn, auch wenn der Sim im Vordergrund ist
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.bell()
        except tk.TclError:
            pass
        try:
            antwort = messagebox.askyesnocancel(titel(), text, icon="question", parent=self)
        finally:
            try:
                self.attributes("-topmost", False)
            except tk.TclError:
                pass
        return "ja" if antwort is True else ("nein" if antwort is False else "abbruch")

    def _ergebnis_oeffnen(self):
        datei = self.fw.ergebnis_datei
        if not datei or not os.path.exists(datei):
            return
        try:
            if hasattr(os, "startfile"):
                os.startfile(datei)        # Windows: mit dem fuer CSV eingestellten Programm (meist Excel)
            else:
                import webbrowser
                webbrowser.open("file://" + datei)
        except OSError as e:
            messagebox.showerror(titel(), _("ergebnis_fehler", e=e))

    def _abholen(self):
        try:
            while True:
                art, wert = self.q.get_nowait()
                if art == "log":
                    self._schreib(wert)
                elif art == "frage":
                    info, box = wert
                    box["antwort"] = self._frage_zeigen(info)
                    box["ev"].set()
                elif art == "fortschritt":
                    d = wert
                    teil = (d["flugzeug_nr"] / d["flugzeuge"]) if d["flugzeuge"] else 0
                    self.balken["value"] = 1000 * ((d["firma_nr"] - 1) + teil) / max(1, d["firmen"])
                    self.fort_text = _("fort_firma", nr=d["firma_nr"], n=d["firmen"], firma=d["firma"]) \
                        + (_("fort_flz", nr=d["flugzeug_nr"], n=d["flugzeuge"]) if d["flugzeuge"] else "")
                    self.lbl_fort.config(text=self.fort_text)
                elif art == "firmen":
                    self._firmen_anzeigen(*wert)
                elif art == "zusammenfassung":
                    self.balken["value"] = 1000
                    self._zusammenfassung(wert)
                elif art == "fehler":
                    self._status("status_fehler")
                    messagebox.showerror(titel(), wert)
                elif art == "fertig":
                    self.arbeit = None
                    self._beschaeftigt(False)
        except queue.Empty:
            pass
        self.after(100, self._abholen)

    def _schliessen(self):
        if self.arbeit and self.arbeit.is_alive():
            if not messagebox.askyesno(titel(), _("schliessen_frage")):
                return
            self.fw.stop.set()
        self.fw.trennen()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
