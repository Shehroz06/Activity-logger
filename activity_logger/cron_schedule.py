"""Linux-only: schedules the app to auto-launch daily at a specific time via cron.

This is distinct from "Start with OS" (autostart.py), which launches once at
login. This launches at a fixed clock time every day regardless of login
time, using the user's crontab. Nothing is registered unless enable() is
called explicitly from Settings.
"""

import shutil
import subprocess
import sys

TAG = "# ActivityLogger-ScheduledStart"


def is_supported() -> bool:
    return sys.platform.startswith("linux") and shutil.which("crontab") is not None


def _read_lines():
    result = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if result.returncode != 0:
        return []  # no crontab for this user yet
    return [line for line in result.stdout.splitlines() if line.strip()]


def _write_lines(lines):
    content = "\n".join(lines) + ("\n" if lines else "")
    subprocess.run(["crontab", "-"], input=content, text=True, check=True)


def is_enabled() -> bool:
    return any(TAG in line for line in _read_lines())


def enable(time_str: str, launcher_path: str):
    hour, minute = time_str.split(":")
    lines = [line for line in _read_lines() if TAG not in line]
    lines.append(f'{int(minute)} {int(hour)} * * * "{launcher_path}" {TAG}')
    _write_lines(lines)


def disable():
    lines = [line for line in _read_lines() if TAG not in line]
    _write_lines(lines)
