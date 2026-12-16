# Probat

**Capture test proofs in one keystroke and get a ready-to-attach Word document.**

Probat is a small Windows desktop tool for IT testers. While you run a test, press a
hotkey to capture a **selected area** or the **active window**. Each capture becomes a
numbered step that you can describe, mark Pass/Fail, annotate and redact. When you are
done, export the whole session to a **Word (.docx)** evidence document.

It installs and runs **without administrator rights**.

## Features

| | |
|---|---|
| **Area capture** | Freeze the screen (all monitors) and drag a rectangle. The size is shown while you drag. Esc or right-click cancels. |
| **Active window capture** | Captures the window that has the focus, without the invisible Windows 10/11 borders, and records its title. |
| **Full screen** | All monitors at once. |
| **Global hotkeys** | `Ctrl+Shift+A` area · `Ctrl+Shift+W` window · `Ctrl+Shift+F` full screen. You can change them; they work while Probat stays in the background. |
| **Steps** | Description, status (**Pass / Fail / Blocked / Info**), expected/actual comment, timestamp, window title. Steps can be reordered and deleted. |
| **Annotation** | Box, arrow, highlight, text, crop, undo. |
| **Redaction** | **Blur** (pixelate + blur, cannot be reversed) or **Mask** (solid box) for passwords, IBANs or personal data. By default the unblurred original is **not** kept. |
| **Word export** | Test information table, overall result, summary table with coloured statuses, then one section per step with its image fitted to the page. |
| **Auto-save** | Each session is a folder (`Documents\Probat\<date>_<test case>\`) with `session.json` and the PNG files. You can reopen it later. |

## Install without admin rights

### Option 1: portable exe (recommended)
1. Download `Probat.exe`: take the **Probat-windows-portable** artifact from the latest
   *Test and build Probat* GitHub Actions run, or build it yourself (Option 3).
2. Copy it anywhere you can write, e.g. `%LOCALAPPDATA%\Probat\Probat.exe`.
3. Double-click it. You can pin it to the taskbar or Start menu. Nothing is written to
   the registry or `Program Files`.

### Option 2: run from source
Install Python 3.10+ from python.org and choose *Install for current user only*
(no admin needed). Then run:

```bat
pip install --user -r requirements.txt
pythonw -m probat
```

### Option 3: build the exe yourself
```bat
build.bat
```
This creates `dist\Probat.exe` with PyInstaller inside a local virtual environment.

## How to use

1. Fill in the **test information**: project, test case ID, title, tester, environment,
   version, objective.
2. Run your test. At each step, press a hotkey:
   - `Ctrl+Shift+A`: select an area
   - `Ctrl+Shift+W`: capture the active window
   - `Ctrl+Shift+F`: capture the full screen

   A green “Step n captured” toast confirms each capture. If you use the buttons
   instead, Probat hides and waits 2 s (you can change this) so you can click the window
   to capture.
3. Select a step to set its **description**, **status** and **comment**.
4. **Double-click** a capture to annotate or blur it. Shortcuts: `R` box, `A` arrow,
   `H` highlight, `T` text, `B` blur, `M` mask, `C` crop, `Ctrl+Z` undo,
   `Enter` save. To open the editor automatically after every capture, tick
   *Open editor after each capture*.
5. Press `Ctrl+E` (or click **Export to Word**) to create the evidence document.

Settings (*File › Settings*) are stored in `%APPDATA%\Probat\settings.json`.

## Technical notes

- Python + Tkinter. The only dependencies are Pillow and python-docx.
- Windows integration uses user-mode Win32 calls through `ctypes`:
  `RegisterHotKey` (no keyboard hook), `GetForegroundWindow`,
  `DwmGetWindowAttribute(DWMWA_EXTENDED_FRAME_BOUNDS)`, and per-monitor DPI awareness so
  captures are sharp on 125 % and 150 % displays.
- If a hotkey is already used by another application, Probat tells you at startup. You
  can then pick another one in Settings.

## Development

```bash
pip install -r requirements.txt pytest
python -m pytest
```

| Module | Role |
|---|---|
| `probat/app.py` | Main window and capture flow |
| `probat/capture.py`, `probat/winapi.py` | Screen grabbing, active window, DPI |
| `probat/hotkeys.py` | Global hotkeys |
| `probat/region_selector.py` | Area selection overlay |
| `probat/annotator.py`, `probat/imageops.py` | Editor UI and its testable image operations |
| `probat/session.py` | Session and step model, persistence |
| `probat/report_docx.py` | Word export |
