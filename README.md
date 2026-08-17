# Activity Logger

A lightweight, cross-platform (Windows + Ubuntu) desktop app that pops up an hourly check-in asking what you're working on, and logs it locally to SQLite.
start-at-login, and a real system tray icon for background operation.

## Features

- **Interval checking popup** — Task / Description / Category, non-blocking, runs on a background thread so it never freezes the UI. Only one popup can ever be open at a time — clicking "Log Now" while one's already up just brings it to the front instead of stacking another on top. It also reopens wherever you last dragged it, remembered across restarts.
- **Single instance, always** — launching the app while it's already running (e.g. clicking the desktop icon again because the window seems to have vanished) doesn't spawn a duplicate process. It detects the existing instance, tells it to restore its window, and exits immediately instead.
- **Clock-aligned schedule** — the first automatic popup fires on a clean boundary derived from the interval (every :00 for 60 minutes, every :00/:15/:30/:45 for 15 minutes, etc.) instead of drifting based on whenever the app happened to launch or last restart.
- **Fix or remove a bad entry** — Log Viewer entries aren't set in stone: double-click a row to edit its Task/Description/Category (handy if you logged something vague), or select rows and click Delete (with a confirmation prompt) to remove them. Click empty space below the rows, or press Escape, to deselect. The table auto-refreshes after any change (editing, deleting, or logging a new entry via the popup while the Viewer happens to be open) — no manual refresh button needed.
- **"Enable interval checking" is the master switch** — it's the single control for whether the app has any reason to run unattended, and it drives two things at once: whether the automatic popup fires at all, and what the Quit button / the window's X do. With it **on**, Quit and X both soft-quit (hide to the tray, since the scheduler still has a job to do). With it **off**, Quit and X both hard-quit (exit outright — nothing would happen while hidden anyway). The tray icon's own Quit menu item always hard-quits regardless, as the deliberate last-resort exit.
- **Personalized schedule control** — restrict automatic check-ins to a daily active-hours window (e.g. 09:00–18:00, or overnight windows like 22:00–06:00) so they only fire when you actually want reminders. "Log Now" always works immediately regardless.
- **Auto Lifecycle** — a single toggle, boxed as its own section in Settings, separate from "Start with OS" (login-triggered): when on, the app launches automatically every day at your active-hours *start* time via cron (independent of login time) and hides itself to the background at the *end* time. The end-time action is always a safe hide, never a hard quit. Auto-hide works regardless of platform; auto-start needs cron (Linux).
- **Single-window app, no persistent chrome** — Home is the hub: its four buttons (Log Now / View Logs / Settings / Quit) are the only navigation. Log Viewer and Settings each have their own small **Back** button to return to Home. Pages slide in/out instead of popping open as separate windows. Buttons are uniformly sized throughout, and Settings lays its fields out in two columns instead of one long list.
- **Log Viewer** — filter by date, category, or task keyword; export the currently filtered results to CSV (exporting always applies whatever filter is currently typed, even if you didn't click Filter first).
- **Settings** — check-in interval, active-hours window, Auto Lifecycle, categories, theme, password lock, OS autostart, and the interval-checking master toggle, all from inside the app.
- **Light / dark theme** — toggle in Settings; Light/Dark previews instantly in the Settings panel before you hit Save.
- **Optional password lock** — protects the Log Viewer and Settings (not the hourly popup) with a salted PBKDF2 hash. Unlocked once per running session; setting or changing the password immediately re-locks the current session so it takes effect right away, not just after a restart. There's no in-app password reset (it's a local file, not an account) — the lock screen's "Forgot password?" link explains how to clear it by editing `config.json` directly.
- **Optional "Start with OS"** — a checkbox in Settings that registers the app to launch at login (Linux `~/.config/autostart`, Windows Registry `Run` key). Nothing is registered unless you turn it on.

## Project structure

```
activity_logger/            Python package — all application code
├── __init__.py
├── app.py                  entry point — main window, view switching, tray/scheduler wiring
├── home.py                 HomePanel — default landing view and sole navigation hub
├── tray.py                 system tray icon (pystray) for true background operation
├── popup.py                the hourly (or on-demand) check-in dialog
├── viewer.py                ViewerPanel — filterable log table + CSV export + Back button
├── settings.py              SettingsPanel — interval/categories/theme/password/autostart/logging toggle + Back button
├── database.py               SQLite storage layer (add_log / get_logs)
├── scheduler.py              background thread that triggers the popup on an interval
├── theme.py                 color palettes, fonts, themed widget factories, and the slide-transition helper (light/dark)
├── auth.py                  password hashing + the lock-screen dialog
├── autostart.py             cross-platform "start with OS" (login-triggered) registration
├── cron_schedule.py          Linux-only: daily scheduled auto-launch via cron (independent of login)
├── single_instance.py        loopback-socket mutex so relaunching signals the running instance instead of spawning a duplicate
└── config_store.py          load/save config.json; resolves project-root paths for data + launchers

run.sh                       Linux/macOS launcher — prefers .venv if present
run.bat                      Windows launcher — same logic
ActivityLogger.desktop       Linux app-menu / desktop launcher (points at run.sh)
config.json                  your local settings (auto-created on first run; gitignored)
activity_log.db              your local log data (auto-created on first run; gitignored)
.venv/                       optional virtualenv holding pystray, for the tray icon (gitignored)
```

The package is run as a module (`python -m activity_logger.app`), never as a
loose script — its files use package-relative imports, and `config.json` /
`activity_log.db` are deliberately kept at the project root (not inside
`activity_logger/`) so user data stays separate from the code.

## Requirements

- Python 3.8+
- Tkinter (bundled with most Python installs; on Ubuntu if missing: `sudo apt install python3-tk`)
- **Optional, for the system tray icon:** `pystray` + `Pillow`. Without them the app still runs fine, it just falls back to minimizing to the taskbar instead of hiding to a tray icon when you close the window.

To get the tray icon, create a virtualenv once and install `pystray` into it:

**Linux** (Ubuntu's system Python blocks plain `pip install` outside a venv, hence `--system-site-packages` so Tkinter/Pillow are still inherited):
```bash
cd /path/to/this/project   # wherever you cloned it
python3 -m venv --system-site-packages .venv
.venv/bin/pip install pystray
```

**Windows** (Tkinter ships with the standard python.org installer either way, so a plain venv is enough):
```bat
cd \path\to\this\project
python -m venv .venv
.venv\Scripts\pip install pystray Pillow
```

`run.sh` / `run.bat` automatically use the venv's Python if it exists, falling back to plain `python3`/`pythonw` otherwise — so this is a one-time setup step either way.

**Note (Linux only):** on a plain GNOME session without the AppIndicator extension, `pystray`'s auto-detected backend can crash; `tray.py` works around this by forcing its X11 backend, which needs nothing beyond what Tkinter itself already relies on.

## Running

**From inside the project folder:**
```bash
./run.sh
```

**From a terminal, anywhere:**
```bash
/path/to/this/project/run.sh
```

**Without a terminal at all (Ubuntu):** the app-menu/Desktop `.desktop` launcher isn't included in this repo, since it has to point at wherever *you* cloned the project. To create one:
```bash
cd /path/to/this/project
cat > ActivityLogger.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Activity Logger
Comment=Hourly activity check-in logger
Exec="$(pwd)/run.sh"
Path=$(pwd)
Terminal=false
Categories=Utility;
EOF
chmod +x ActivityLogger.desktop
cp ActivityLogger.desktop ~/.local/share/applications/
# optional: cp ActivityLogger.desktop ~/Desktop/ && chmod +x ~/Desktop/ActivityLogger.desktop
```
Then search "Activity Logger" in your app launcher, or double-click the Desktop copy (right-click → *Allow Launching* the first time, GNOME/Nautilus trust prompt).

**Windows:** double-click `run.bat`, or point a shortcut at it. Install the tray extras first with `pip install pystray Pillow` (or into a `.venv` the same way as above).

**Do not run `python app.py` directly** — the package uses relative imports (`from . import theme`, etc.) that only resolve when it's launched as a module. Always go through `run.sh`/`run.bat`, or run `python -m activity_logger.app` from the project root yourself.

On first run, `config.json` and `activity_log.db` are created automatically at the project root with sensible defaults (60-minute interval, Work/Study/Personal/Other categories, light theme, no password, hourly check-in enabled).

## Packaging with PyInstaller

```bash
pip install pyinstaller pystray Pillow
pyinstaller --onefile --windowed --add-data "config.json:." -n ActivityLogger pyinstaller_entry.py
```

- Build from `pyinstaller_entry.py`, not `activity_logger/app.py` directly — `app.py` uses package-relative imports that only resolve when imported normally; the entry script does a plain absolute import that PyInstaller's analysis can follow to bundle the whole package.
- `--windowed` suppresses the console window.
- On Windows, `--add-data` uses a semicolon instead of a colon: `--add-data "config.json;."`.
- For a onefile build, point `db_path` in `config.json` to an absolute path (e.g. `~/.activity_logger/activity_log.db`) before building, so your log data doesn't end up in a temporary extraction folder.

## License

MIT — see [LICENSE](LICENSE).
