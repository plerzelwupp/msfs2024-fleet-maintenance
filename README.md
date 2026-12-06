# MSFS 2024 Fleet Maintenance

![MSFS 2024 Fleet Maintenance](images/poster.jpg)

**Check-up, maintenance and wash for all your career-mode companies in one run – no OCR, no fixed mouse positions.**

[![Latest release](https://img.shields.io/github/v/release/plerzelwupp/msfs2024-fleet-maintenance?label=download)](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![MSFS 2024](https://img.shields.io/badge/MSFS-2024-0b5)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

🇩🇪 **Deutsche Anleitung:** [README.de.md](README.de.md)

> **Experimental beta.** The tool spends real in-game credits. It may stop working, fully or partly, after an MSFS update. Use it at your own risk and start with a dry run.

## What it does

In the MSFS 2024 career mode every aircraft of every company has to be opened by hand for check-up, maintenance and wash. This tool does that for you – for the companies you select, or all of them in one go:

- **Check-up** (optionally only if due in less than X hours)
- **Maintenance**, if the check-up finds something
- **Wash**, if the aircraft is dirty

It reads the sim interface as text and clicks the buttons directly through the sim's built-in UI debugger. It does **not** read the screen and does **not** move your mouse, so screen size, resolution, ultrawide, HDR and window position don't matter.

## About this project

This is a private hobby project and **not meant to compete** with existing maintenance tools. The community already has good solutions, e.g. the *Career Maintenance Tool* by StarDreamer05 (detection via screen colours) and [msfs2024-career-maintenance](https://github.com/TryTryAgain/msfs2024-career-maintenance) by TryTryAgain (AutoHotKey). On my setup these screen-based approaches did not work because of my monitor, which led to the idea of reading the sim interface directly as text. If one of the other tools works well for you, keep using it. This one is meant as an alternative where screen-based solutions reach their limits.

Thanks to **JodoL** for testing together.

## Requirements

- Windows PC with **MSFS 2024** (PC version; Xbox/PlayStation not possible)
- Sim language **English (en-US)** or **German (de-DE)**. Both are fully tested (check-up, maintenance, wash). Other sim languages are not supported yet.
- **Developer Mode is not required.**
- **No browser tab with the Coherent inspector** (`127.0.0.1:19999`) open – the sim allows only one connection per page.
- No installation and no Python needed – the `.exe` runs directly.

## Download

Get the zip from the **[latest release](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/releases/latest)**, unpack it into a folder of your choice and start `MSFS-Flottenwartung.exe`.

The exe is built automatically by GitHub Actions from the source code in this repository (see [the build workflow](.github/workflows/release.yml)). The SHA-256 checksum is listed with each release.

**Virus scanner warnings:** The exe is a Python program packed with PyInstaller. A few scanners flag such files generically, even when they are harmless. If you prefer, run the tool from source (see below).

## How to use

![The tool window during a dry run](images/screenshot-tool.jpg)


1. Start the sim, open the career mode and go to the **Headquarters** (the overview of all your companies).
2. Start `MSFS-Flottenwartung.exe`.
3. Click **Connect & load companies** – the company list is scrolled through once and all companies appear with a tick box.
4. Choose companies and tasks. Optional: *Check-up only if due in less than X h*.
5. The first time, leave **Dry run** ticked: the tool only reads and shows the estimated cost at the end. Maintenance that only shows after the check-up is not included, so the real run usually costs more.
6. For the real run, untick Dry run and press **Start**. Optional: **Confirm every single action** – a prompt with aircraft and price appears before every check-up, maintenance and wash (*Yes* = run it, *No* = skip, *Cancel* = end the run after this aircraft).
7. During the run, **do not click anything in the sim**. **Cancel** is possible at any time: the current aircraft is finished first, then the tool returns to the Headquarters.

![The tool next to the sim's aircraft management page (English sim)](images/screenshot-in-sim.jpg)

At the end you get a summary (check-ups, maintenance, washes, credits spent). The tool language (English/German) can be switched at the top right; it starts in your Windows language.

## Result table and logs

Everything is written to the `protokolle` folder next to the exe:

- `flottenwartung-YYYY-MM-DD.txt` – detailed log, one file per day
- `result-YYYY-MM-DD_HHMMSS.csv` – one row per aircraft (company, aircraft, location, condition before/after, components, costs, remark) plus a totals row; dry runs get the suffix `-dryrun`. The **Open result** button opens it, usually in Excel. Separator: comma in English, semicolon in German.

## What it does not touch

- Repaint, sell, insurance and pilot assignment are **never** touched.
- Before every action the tool checks that the opened aircraft is the expected one (location). If not, **nothing** is triggered and a warning is logged.
- If a button shows no price, the action is currently not available in the sim (e.g. check-up right after maintenance) and is skipped.
- With **Wash** selected, every aircraft is opened (the wash state is only shown on the management page). Without wash, only aircraft with something due are opened. Duration: about 6 seconds per aircraft.

## Troubleshooting

| Message | What to do |
|---|---|
| Sim debugger not reachable | Is MSFS 2024 running and the career mode open? |
| Main interface not reachable | Close browser tabs showing `127.0.0.1:19999` and any second instance of the tool |
| Please open the Headquarters | Open the company overview in the sim, then **Connect** again |
| Sim language not supported | Set the sim to English (en-US) or German (de-DE) |
| Returning … failed | Go back to the Headquarters in the sim with ESC and open an issue |

## Feedback

Please use **[Issues](https://github.com/plerzelwupp/msfs2024-fleet-maintenance/issues)**. Attach the day's log from `protokolle` and describe what the sim showed. The logs contain your company names, aircraft and credit balance – remove anything you don't want to share publicly.

Especially welcome: results **without the MSFS SDK installed**, very large companies, and other sim languages (the texts for a new language can be collected from the sim).

## Run or build from source

Requires Python 3.9+ on Windows (tkinter is included in the python.org installer). Only the standard library is used.

```
py MSFS-Flottenwartung.pyw
```

Build the exe yourself: `exe-bauen.bat` (installs PyInstaller and writes `dist\MSFS-Flottenwartung.exe`).

**How it works:** MSFS 2024 renders its interface with Coherent GT, which provides a DevTools-compatible debugger on `127.0.0.1:19999`. The tool connects to the main UI page via WebSocket, evaluates small JavaScript helpers (`Runtime.evaluate`), reads the career data and texts from the DOM and dispatches clicks on the buttons. All sim-language texts are in the `TEXTE` block of `flottenwartung_kern.py`; tool texts are in `MELDUNGEN`.

## Licence

[MIT](LICENSE) © 2026 plerzelwupp. Not an official Microsoft or Asobo product. Developed with the help of an AI assistant (Claude).
