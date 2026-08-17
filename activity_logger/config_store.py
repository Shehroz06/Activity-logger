"""Load/save the JSON config shared by the app, popup, viewer, and settings window."""

import json
import os

# This file lives in <project_root>/activity_logger/, but config.json and
# the launcher scripts live at the project root alongside README/LICENSE, so
# user data stays separate from the package code.
PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(PACKAGE_DIR)
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
LAUNCHER_SH = os.path.join(APP_DIR, "run.sh")
LAUNCHER_BAT = os.path.join(APP_DIR, "run.bat")

DEFAULTS = {
    "interval_minutes": 60,
    "db_path": "activity_log.db",
    "categories": ["Work", "Study", "Personal", "Other"],
    "theme": "light",
    "password_hash": None,
    "password_salt": None,
    "autostart_enabled": False,
    "logging_enabled": True,
    "active_start_time": "00:00",
    "active_end_time": "23:59",
    "auto_lifecycle_enabled": False,
    "popup_position": None,
    "password_popup_position": None,
    "last_category": None,
}


def load_config():
    if not os.path.exists(CONFIG_PATH):
        save_config(DEFAULTS)
        return dict(DEFAULTS)

    with open(CONFIG_PATH, "r") as f:
        config = json.load(f)

    # Fill in any keys missing from an older config file on disk.
    for key, value in DEFAULTS.items():
        config.setdefault(key, value)
    return config


def save_config(config):
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=4)
