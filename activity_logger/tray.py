"""System tray icon for true background operation.

Closing the main window hides it completely (no taskbar entry) and shows a
tray icon instead, with a right-click menu to reopen the app, log an entry
on demand, or quit. Requires `pystray` + `Pillow` (see README) -- app.py
falls back to plain taskbar-minimize if this module can't be imported.
"""

import os
import sys
import threading

# pystray's Linux backend auto-detection crashes (raises ValueError instead
# of a catchable ImportError) on desktops without AppIndicator3/
# AyatanaAppIndicator3 GObject bindings -- common on a plain GNOME session.
# Forcing the plain X11 backend sidesteps that; it only needs Xlib, which is
# already available anywhere Tkinter itself works.
if sys.platform.startswith("linux"):
    os.environ.setdefault("PYSTRAY_BACKEND", "xorg")

import pystray
from PIL import Image, ImageDraw


def _build_icon_image(size=64):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((2, 2, size - 2, size - 2), fill=(20, 20, 20, 255))
    draw.rectangle((size * 0.46, size * 0.20, size * 0.54, size * 0.52), fill="white")
    draw.rectangle((size * 0.50, size * 0.46, size * 0.74, size * 0.54), fill="white")
    return img


class TrayIcon:
    """Wraps pystray so the app can hide to a tray icon instead of the taskbar."""

    def __init__(self, on_open, on_log_now, on_quit):
        menu = pystray.Menu(
            pystray.MenuItem("Open Activity Logger", lambda: on_open(), default=True),
            pystray.MenuItem("Log Now", lambda: on_log_now()),
            pystray.MenuItem("Quit", lambda: on_quit()),
        )
        self._icon = pystray.Icon("activity_logger", _build_icon_image(), "Activity Logger", menu)
        self._thread = None

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def stop(self):
        if self._thread is not None and self._thread.is_alive():
            self._icon.stop()
