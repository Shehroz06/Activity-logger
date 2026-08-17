"""Entry point: background activity logger.

A single resizable window with no persistent chrome -- Home is the hub (its
four buttons are the only navigation), and Log Viewer / Settings each carry
their own small Back button to return to Home. The hourly check-in still
appears as its own small popup so it can interrupt whatever you're doing.

The Quit button and the window's X (cross) button do the exact same thing,
and which thing depends on "Enable interval checking" in Settings -- that
toggle is the master switch for whether the app has any reason to keep
running unattended:
  - Interval checking ON: soft quit -- hides to a system tray icon (Open /
    Log Now / Quit) instead of closing, since the background scheduler still
    needs to fire popups. Falls back to plain taskbar-minimize if
    pystray/Pillow aren't installed (see README).
  - Interval checking OFF: hard quit -- nothing would happen while hidden
    anyway, so both buttons just exit the process outright.
The tray icon's own "Quit" menu item always hard-quits regardless, since
it's the deliberate last-resort exit once the window is already hidden.
The hourly popup can be paused independently via that same "Enable interval
checking" toggle, and further restricted to a daily active-hours window
(also in Settings) -- outside that window the automatic popup stays quiet,
though "Log Now" always works. Only one popup can be open at a time, and it
reopens wherever you last dragged it.

Settings also has a single "Auto lifecycle" toggle tied to the active-hours
window: when on, it launches automatically every day at the start time
(Linux, via cron -- independent of login, unlike "Start with OS") and
auto-hides to the background at the end time (same safe hide used by the X
button -- never a hard quit, so nothing in progress gets lost).

If a password is set, hiding the window (soft quit, or the auto-hide above)
re-locks the session -- the process stays alive for the scheduler, but
Viewer/Settings require the password again once it's brought back, whether
that's via the tray menu or a relaunch attempt signaling this instance.

Ctrl+Q always hard-quits, no matter what: it deliberately bypasses both the
soft-quit toggle and the password lock, since ending the process doesn't
expose anything protected. Without it, interval checking on + Settings
locked + no visible tray icon would leave no way to fully exit at all.
"""

import os
import tkinter as tk
from datetime import datetime, time as dt_time

from . import auth
from . import single_instance
from . import theme
from .config_store import APP_DIR, load_config, save_config
from .database import Database
from .home import HomePanel
from .popup import ActivityPopup
from .scheduler import Scheduler
from .settings import SettingsPanel
from .viewer import ViewerPanel

try:
    from .tray import TrayIcon
except ImportError:
    TrayIcon = None


class LoggerApp:
    def __init__(self):
        self.config = load_config()

        db_path = os.path.join(APP_DIR, self.config["db_path"])
        self.db = Database(db_path)

        self.root = tk.Tk()
        self.root.withdraw()  # stays hidden until we've confirmed we're the only instance

        # If another instance is already running, this signals it to
        # restore its window and we exit without ever showing our own --
        # otherwise "reopening" the app via a launcher/icon each time it
        # looks closed just piles up duplicate background processes.
        if not single_instance.try_become_primary(lambda: self.root.after(0, self._restore_from_tray)):
            self.is_duplicate = True
            self.root.destroy()
            return
        self.is_duplicate = False

        self.root.deiconify()
        self.root.title("Activity Logger")
        self.root.geometry("900x600")
        self.root.minsize(700, 450)
        self.root.resizable(True, True)

        self._unlocked = not bool(self.config.get("password_hash"))
        self.active_view = None
        self.current_panel = None
        self.scheduler = None
        self._active_popup = None

        self.tray = None
        if TrayIcon is not None:
            self.tray = TrayIcon(
                on_open=lambda: self.root.after(0, self._restore_from_tray),
                on_log_now=lambda: self.root.after(0, self.show_popup),
                on_quit=lambda: self.root.after(0, self._quit_app),
            )

        self.content_frame = tk.Frame(self.root)
        self.content_frame.pack(fill="both", expand=True)

        self._apply_theme()
        self.show_home()
        self._start_scheduler()
        self._check_lifecycle()  # kicks off the once-a-minute auto-hide-at-end check

        self.root.protocol("WM_DELETE_WINDOW", self._on_exit_request)
        # Guaranteed way out regardless of the soft/hard-quit toggle or a
        # password lock: quitting doesn't expose anything protected, it
        # just ends the process, so this bypasses both intentionally --
        # otherwise someone with interval checking on and Settings locked
        # (and no visible tray icon) would have no way to fully exit at all.
        self.root.bind_all("<Control-q>", lambda e: self._quit_app())

    # -- Shell ------------------------------------------------------------

    def _apply_theme(self):
        p = theme.style_window(self.root, self.config["theme"])
        self.content_frame.configure(bg=p["bg"])
        theme.configure_ttk_style(self.config["theme"])

    def _switch_view(self, view_key, build_fn):
        """Builds the new panel and slides it in over whatever's showing now."""
        self.active_view = view_key
        new_panel = build_fn(self.content_frame)
        theme.slide_switch(self.content_frame, self.current_panel, new_panel)
        self.current_panel = new_panel

    # -- Views ----------------------------------------------------------------

    def show_home(self):
        self._switch_view(
            "home",
            lambda parent: HomePanel(parent, self.config, self.show_popup, self.show_viewer, self.show_settings, self._on_exit_request),
        )

    def show_viewer(self):
        if not self._ensure_unlocked():
            self._show_locked(self.show_viewer)
            return
        self._switch_view(
            "viewer",
            lambda parent: ViewerPanel(parent, self.db, self.config["categories"], self.config["theme"], self.show_home),
        )

    def show_settings(self):
        if not self._ensure_unlocked():
            self._show_locked(self.show_settings)
            return
        self._switch_view(
            "settings",
            lambda parent: SettingsPanel(parent, self.config, self._on_settings_saved, self.show_home),
        )

    def _show_locked(self, retry_command):
        # Cancelling the password prompt from the locked screen re-enters
        # this same method -- without this check, that replays the slide
        # animation for a screen that already looks identical to the one
        # on screen, which just reads as a pointless glitch/jump.
        if self.active_view is None and self.current_panel is not None:
            return
        self._switch_view(None, lambda parent: self._build_locked_placeholder(parent, retry_command))

    def _build_locked_placeholder(self, parent, retry_command):
        p = theme.get_palette(self.config["theme"])
        frame = tk.Frame(parent, bg=p["bg"])
        wrapper = tk.Frame(frame, bg=p["bg"])
        wrapper.place(relx=0.5, rely=0.5, anchor="center")
        theme.make_label(wrapper, "This app is locked.", p, kind="title").pack(pady=(0, 12))
        theme.make_button(wrapper, "Unlock", retry_command, p, kind="primary", width=18).pack(pady=(0, 8))
        theme.make_button(wrapper, "Back to Home", self.show_home, p, kind="ghost", width=18).pack()
        return frame

    def _ensure_unlocked(self) -> bool:
        # Password is asked once per running session, not on every nav click.
        if self._unlocked:
            return True
        if auth.require_password(self.root, self.config, on_close_position=self._remember_password_popup_position):
            self._unlocked = True
            return True
        return False

    def _remember_password_popup_position(self, x, y):
        self.config["password_popup_position"] = {"x": x, "y": y}
        save_config(self.config)

    # -- Scheduler ----------------------------------------------------------

    def _start_scheduler(self):
        if not self.config.get("logging_enabled", True):
            self.scheduler = None  # hourly reminders paused from Settings
            return
        interval_seconds = self.config["interval_minutes"] * 60
        self.scheduler = Scheduler(interval_seconds, lambda: self.root.after(0, self._scheduled_popup_trigger))
        self.scheduler.start()

    def _restart_scheduler(self):
        if self.scheduler:
            self.scheduler.stop()
        self._start_scheduler()

    def _scheduled_popup_trigger(self):
        # Automatic hourly firing respects the configured active-hours
        # window; "Log Now" (manual) always works regardless of it.
        if self._within_active_hours():
            self.show_popup()

    def _within_active_hours(self) -> bool:
        start = self._parse_time(self.config.get("active_start_time", "00:00"))
        end = self._parse_time(self.config.get("active_end_time", "23:59"))
        now = datetime.now().time()
        if start <= end:
            return start <= now <= end
        return now >= start or now <= end  # window spans midnight, e.g. 22:00-06:00

    @staticmethod
    def _parse_time(value: str) -> dt_time:
        hour, minute = value.split(":")
        return dt_time(int(hour), int(minute))

    def _past_active_end(self) -> bool:
        """True once the current time has passed the active-hours end boundary."""
        start = self._parse_time(self.config.get("active_start_time", "00:00"))
        end = self._parse_time(self.config.get("active_end_time", "23:59"))
        now = datetime.now().time()
        if start <= end:
            return now > end
        return end < now < start  # overnight window: the gap is between end and start

    def _check_lifecycle(self):
        # Runs once a minute regardless of the check-in interval, so the
        # auto-hide boundary is reasonably precise without needing its own
        # background thread.
        if self.config.get("auto_lifecycle_enabled", False) and self._past_active_end():
            if self.root.state() != "withdrawn" and self.root.state() != "iconic":
                self._hide_to_background()
        self.root.after(60_000, self._check_lifecycle)

    # -- Actions --------------------------------------------------------------

    def show_popup(self):
        # Only one check-in popup at a time -- if one's already open (from
        # the last scheduled fire or a previous "Log Now" click), bring it
        # to the front instead of stacking a second one on top of it.
        if self._active_popup is not None and self._active_popup.window.winfo_exists():
            self._active_popup.window.lift()
            self._active_popup.window.focus_force()
            return

        saved_position = self.config.get("popup_position")
        initial_position = (saved_position["x"], saved_position["y"]) if saved_position else None
        self._active_popup = ActivityPopup(
            self.root, self.config["categories"], self.config["theme"], self._save_log,
            on_close_position=self._remember_popup_position, initial_position=initial_position,
            initial_category=self.config.get("last_category"),
        )

    def _remember_popup_position(self, x, y):
        self.config["popup_position"] = {"x": x, "y": y}
        save_config(self.config)

    def _save_log(self, task, description, category):
        self.db.add_log(task, description, category)
        self.config["last_category"] = category
        save_config(self.config)
        # If the Log Viewer happens to already be open, show the new entry
        # immediately instead of leaving it stale until the next visit.
        if self.active_view == "viewer" and self.current_panel is not None:
            self.current_panel.refresh()

    def _on_settings_saved(self, new_config):
        old_interval = self.config["interval_minutes"]
        old_logging_enabled = self.config.get("logging_enabled", True)
        old_password_hash = self.config.get("password_hash")
        self.config = new_config
        save_config(self.config)

        if self.config["interval_minutes"] != old_interval or self.config.get("logging_enabled", True) != old_logging_enabled:
            self._restart_scheduler()

        new_password_hash = self.config.get("password_hash")
        if new_password_hash != old_password_hash:
            # Password newly set or changed -> re-lock so it actually takes
            # effect this session, not just after the next restart. Removed
            # entirely -> nothing left to unlock.
            self._unlocked = new_password_hash is None

        self._apply_theme()
        self.show_home()

    def _on_exit_request(self):
        # Shared by the Quit button and the window's X: "Enable interval
        # checking" is the master switch for whether there's any reason to
        # keep running unattended, so both do the same thing here.
        if self.config.get("logging_enabled", True):
            self._hide_to_background()  # soft quit -- scheduler still has a job to do
        else:
            self._quit_app()  # hard quit -- nothing would happen while hidden anyway

    def _hide_to_background(self):
        # Reset to Home before hiding, so reopening the window always lands
        # back on Home instead of wherever you left off. Also re-lock (if a
        # password is set): the process keeps running for the scheduler's
        # sake, but hiding the window should behave like logging out --
        # otherwise anyone who brings it back (tray menu, or a relaunch
        # attempt signaling this instance) gets Viewer/Settings for free.
        self.show_home()
        if self.config.get("password_hash"):
            self._unlocked = False
        if self.tray is not None:
            self.tray.start()
            self.root.withdraw()  # fully hidden -- no taskbar entry, tray icon takes over
        else:
            self.root.iconify()  # fallback: no pystray/Pillow installed, just minimize

    def _restore_from_tray(self):
        self.root.deiconify()
        self.root.lift()

    def _quit_app(self):
        if self.scheduler:
            self.scheduler.stop()
        if self.tray is not None:
            self.tray.stop()
        # Cancel any in-flight slide-transition step so it doesn't fire
        # against a widget that's about to be destroyed.
        pending_job = getattr(self.content_frame, "_slide_job", None)
        if pending_job is not None:
            try:
                self.content_frame.after_cancel(pending_job)
            except tk.TclError:
                pass
        self.root.destroy()

    def run(self):
        if self.is_duplicate:
            return  # already signaled the running instance; nothing left to do
        self.root.mainloop()


if __name__ == "__main__":
    app = LoggerApp()
    app.run()
