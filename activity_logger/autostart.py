"""Cross-platform 'start with OS' registration.

Linux: drops a .desktop file in ~/.config/autostart/
Windows: adds a value under HKCU...\\CurrentVersion\\Run
Nothing is registered unless enable() is called explicitly from Settings.

enable()/disable() take the launcher script's path (run.sh / run.bat) rather
than the Python interpreter + app.py directly -- app.py uses package-relative
imports now, so it can only run via `python -m activity_logger.app`, which is
exactly what the launcher scripts already do (and they also pick the right
interpreter, venv or system). The launcher path gets quoted since project
paths containing spaces (e.g. "...VS Code...") would otherwise break Exec
parsing -- this bit us once already.
"""

import os
import sys

APP_NAME = "ActivityLogger"


def is_supported() -> bool:
    return sys.platform.startswith("linux") or sys.platform.startswith("win")


def _linux_autostart_path() -> str:
    return os.path.expanduser(f"~/.config/autostart/{APP_NAME}.desktop")


def is_enabled() -> bool:
    if sys.platform.startswith("linux"):
        return os.path.exists(_linux_autostart_path())

    if sys.platform.startswith("win"):
        import winreg
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run")
            winreg.QueryValueEx(key, APP_NAME)
            return True
        except FileNotFoundError:
            return False

    return False


def enable(launcher_path: str):
    if sys.platform.startswith("linux"):
        path = _linux_autostart_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={APP_NAME}\n"
                f'Exec="{launcher_path}"\n'
                "X-GNOME-Autostart-enabled=true\n"
            )
        return

    if sys.platform.startswith("win"):
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE
        )
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{launcher_path}"')
        winreg.CloseKey(key)
        return

    raise OSError("Autostart is not supported on this platform.")


def disable():
    if sys.platform.startswith("linux"):
        path = _linux_autostart_path()
        if os.path.exists(path):
            os.remove(path)
        return

    if sys.platform.startswith("win"):
        import winreg
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE
            )
            winreg.DeleteValue(key, APP_NAME)
            winreg.CloseKey(key)
        except FileNotFoundError:
            pass
