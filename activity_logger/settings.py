"""Settings panel: interval, categories, theme, password lock, and autostart.

Embedded directly in the main window's content area (see app.py) rather
than opened as its own Toplevel, so the whole app stays a single window.
"""

import sys
import tkinter as tk

from . import auth
from . import autostart
from . import cron_schedule
from . import theme
from .config_store import LAUNCHER_BAT, LAUNCHER_SH


class SettingsPanel(tk.Frame):
    def __init__(self, parent, config, on_saved, on_cancel):
        self.config = dict(config)
        self.on_saved = on_saved
        self.on_cancel = on_cancel
        self.new_password = None  # only set if the user picks a new password this session
        self.palette_name = self.config["theme"]

        p = theme.get_palette(self.palette_name)
        super().__init__(parent, bg=p["bg"])

        self._init_vars()
        self._build(p)

    def _init_vars(self):
        # Created once so rebuilding the panel (e.g. for a theme preview)
        # doesn't wipe out whatever the user has already typed/toggled.
        self.interval_var = tk.StringVar(value=str(self.config["interval_minutes"]))
        self.categories_var = tk.StringVar(value=", ".join(self.config["categories"]))
        self.theme_var = tk.StringVar(value=self.config["theme"])
        self.password_enabled_var = tk.BooleanVar(value=bool(self.config.get("password_hash")))
        self.autostart_var = tk.BooleanVar(value=self.config.get("autostart_enabled", False))
        self.logging_enabled_var = tk.BooleanVar(value=self.config.get("logging_enabled", True))
        self.active_start_var = tk.StringVar(value=self.config.get("active_start_time", "00:00"))
        self.active_end_var = tk.StringVar(value=self.config.get("active_end_time", "23:59"))
        self.auto_lifecycle_var = tk.BooleanVar(value=self.config.get("auto_lifecycle_enabled", False))

    def _checkbutton(self, parent, p, text, variable, command=None, state="normal"):
        return tk.Checkbutton(
            parent, text=text, variable=variable,
            bg=p["bg"], fg=p["fg"], selectcolor=p["surface"],
            activebackground=p["bg"], activeforeground=p["fg"], font=theme.FONT,
            command=command, state=state,
        )

    def _build(self, p):
        for child in self.winfo_children():
            child.destroy()
        self.configure(bg=p["bg"])

        container = tk.Frame(self, bg=p["bg"])
        container.pack(anchor="nw", fill="both", expand=True, padx=24, pady=24)

        theme.make_label(container, "Settings", p, kind="title").pack(anchor="w", pady=(0, 16))

        columns = tk.Frame(container, bg=p["bg"])
        columns.pack(anchor="nw", fill="x")
        left_col = tk.Frame(columns, bg=p["bg"])
        left_col.pack(side="left", anchor="n", padx=(0, 48))
        right_col = tk.Frame(columns, bg=p["bg"])
        right_col.pack(side="left", anchor="n")

        # -- Left column: check-in schedule -----------------------------------

        theme.make_label(left_col, "Interval Checking", p, kind="subtitle").pack(anchor="w")
        self._checkbutton(left_col, p, "Enable interval checking", self.logging_enabled_var).pack(anchor="w", pady=(4, 16))

        theme.make_label(left_col, "Check-in interval (minutes)", p, kind="subtitle").pack(anchor="w")
        theme.make_entry(left_col, p, textvariable=self.interval_var, width=10).pack(anchor="w", pady=(4, 16), ipady=3)

        theme.make_label(left_col, "Active hours", p, kind="subtitle").pack(anchor="w")
        active_hours_frame = tk.Frame(left_col, bg=p["bg"])
        active_hours_frame.pack(anchor="w", pady=(4, 16))
        theme.make_entry(active_hours_frame, p, textvariable=self.active_start_var, width=8).pack(side="left", ipady=3)
        theme.make_label(active_hours_frame, "  to  ", p, kind="muted").pack(side="left")
        theme.make_entry(active_hours_frame, p, textvariable=self.active_end_var, width=8).pack(side="left", ipady=3)

        lifecycle_box = tk.LabelFrame(
            left_col, text="Auto Lifecycle", bg=p["bg"], fg=p["fg"], font=theme.FONT_BOLD,
            labelanchor="nw", bd=1, relief="groove",
        )
        lifecycle_box.pack(anchor="w", fill="x", pady=(0, 16))
        self._checkbutton(
            lifecycle_box, p, "Start and hide automatically with Active Hours", self.auto_lifecycle_var,
        ).pack(anchor="w", padx=10, pady=(8, 2))
        if not cron_schedule.is_supported():
            theme.make_label(
                lifecycle_box, "Auto-hide works regardless; auto-start needs cron, unavailable here.", p, kind="muted",
            ).pack(anchor="w", padx=10, pady=(0, 8))
        else:
            tk.Frame(lifecycle_box, height=4, bg=p["bg"]).pack()  # bottom breathing room to match padding above

        theme.make_label(left_col, "Categories", p, kind="subtitle").pack(anchor="w")
        theme.make_entry(left_col, p, textvariable=self.categories_var, width=32).pack(fill="x", pady=(4, 16), ipady=3)

        # -- Right column: appearance & access --------------------------------

        theme.make_label(right_col, "Theme", p, kind="subtitle").pack(anchor="w")
        theme_frame = tk.Frame(right_col, bg=p["bg"])
        theme_frame.pack(anchor="w", pady=(4, 16))
        for value, label in (("light", "Light"), ("dark", "Dark")):
            tk.Radiobutton(
                theme_frame, text=label, variable=self.theme_var, value=value,
                bg=p["bg"], fg=p["fg"], selectcolor=p["surface"],
                activebackground=p["bg"], activeforeground=p["fg"], font=theme.FONT,
                command=self._preview_theme,
            ).pack(side="left", padx=(0, 12))

        theme.make_label(right_col, "Password lock", p, kind="subtitle").pack(anchor="w")
        self._checkbutton(
            right_col, p, "Require a password", self.password_enabled_var, command=self._on_password_toggle,
        ).pack(anchor="w", pady=(4, 4))
        self.password_btn = theme.make_button(right_col, "Set / Change Password", self._open_password_dialog, p, kind="ghost", width=24)
        self.password_btn.pack(anchor="w", pady=(0, 16))
        self._sync_password_button_state()

        supported = autostart.is_supported()
        theme.make_label(right_col, "Startup", p, kind="subtitle").pack(anchor="w")
        self._checkbutton(
            right_col, p, "Start with OS" + ("" if supported else " (not supported on this OS)"),
            self.autostart_var, state="normal" if supported else "disabled",
        ).pack(anchor="w", pady=(4, 16))

        self.error_label = tk.Label(container, text="", fg=p["danger"], bg=p["bg"], font=theme.FONT)
        self.error_label.pack(anchor="w", pady=(8, 0))

        btn_frame = tk.Frame(container, bg=p["bg"])
        btn_frame.pack(fill="x", pady=(10, 0))
        theme.make_button(btn_frame, "Save", self._save, p, kind="primary", width=12).pack(side="right")
        theme.make_button(btn_frame, "Back", self.on_cancel, p, kind="ghost", width=12).pack(side="right", padx=(0, 8))

    def _preview_theme(self):
        # Re-skins this panel immediately so Light/Dark can be compared
        # before committing with Save; the rest of the app only switches
        # once Save is pressed.
        self.palette_name = self.theme_var.get()
        p = theme.get_palette(self.palette_name)
        theme.configure_ttk_style(self.palette_name)
        self._build(p)

    def _sync_password_button_state(self):
        self.password_btn.configure(state="normal" if self.password_enabled_var.get() else "disabled")

    def _on_password_toggle(self):
        self._sync_password_button_state()
        if not self.password_enabled_var.get():
            self.new_password = None  # protection turned off; any pending new password is discarded

    def _open_password_dialog(self):
        dialog = _NewPasswordDialog(self.winfo_toplevel(), theme.get_palette(self.palette_name))
        if dialog.result:
            self.new_password = dialog.result

    @staticmethod
    def _parse_hhmm(value: str):
        """Returns the normalized "HH:MM" string if valid, else None."""
        parts = value.strip().split(":")
        if len(parts) != 2:
            return None
        try:
            hour, minute = int(parts[0]), int(parts[1])
        except ValueError:
            return None
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            return None
        return f"{hour:02d}:{minute:02d}"

    def _save(self):
        try:
            interval = int(self.interval_var.get())
            if interval <= 0:
                raise ValueError
        except ValueError:
            self.error_label.config(text="Interval must be a positive whole number of minutes.")
            return

        categories = [c.strip() for c in self.categories_var.get().split(",") if c.strip()]
        if not categories:
            self.error_label.config(text="At least one category is required.")
            return

        active_start = self._parse_hhmm(self.active_start_var.get())
        active_end = self._parse_hhmm(self.active_end_var.get())
        if active_start is None or active_end is None:
            self.error_label.config(text="Active hours must be in 24h HH:MM format, e.g. 09:00.")
            return

        new_config = dict(self.config)
        new_config["interval_minutes"] = interval
        new_config["categories"] = categories
        new_config["active_start_time"] = active_start
        new_config["active_end_time"] = active_end
        new_config["theme"] = self.theme_var.get()
        new_config["logging_enabled"] = self.logging_enabled_var.get()

        # The cron half of Auto Lifecycle (auto-start) only works if cron is
        # available; the auto-hide half is a plain in-app timer and works
        # either way, so the single checkbox is never disabled for it.
        lifecycle_changed = self.auto_lifecycle_var.get() != self.config.get("auto_lifecycle_enabled", False)
        active_hours_changed = (
            active_start != self.config.get("active_start_time") or active_end != self.config.get("active_end_time")
        )
        if cron_schedule.is_supported():
            if self.auto_lifecycle_var.get() and (lifecycle_changed or active_hours_changed):
                try:
                    cron_schedule.enable(active_start, LAUNCHER_SH)
                except Exception as exc:
                    self.error_label.config(text=f"Could not schedule daily launch: {exc}")
                    return
            elif not self.auto_lifecycle_var.get() and lifecycle_changed:
                try:
                    cron_schedule.disable()
                except Exception as exc:
                    self.error_label.config(text=f"Could not remove scheduled launch: {exc}")
                    return
        new_config["auto_lifecycle_enabled"] = self.auto_lifecycle_var.get()

        if self.password_enabled_var.get():
            if self.new_password:
                password_hash, salt = auth.hash_password(self.new_password)
                new_config["password_hash"] = password_hash
                new_config["password_salt"] = salt
            elif not new_config.get("password_hash"):
                self.error_label.config(text="Set a password before enabling the password lock.")
                return
        else:
            new_config["password_hash"] = None
            new_config["password_salt"] = None

        if self.autostart_var.get() != self.config.get("autostart_enabled", False):
            try:
                if self.autostart_var.get():
                    launcher = LAUNCHER_BAT if sys.platform.startswith("win") else LAUNCHER_SH
                    autostart.enable(launcher)
                else:
                    autostart.disable()
                new_config["autostart_enabled"] = self.autostart_var.get()
            except OSError as exc:
                self.error_label.config(text=f"Could not update startup registration: {exc}")
                return

        self.on_saved(new_config)


class _NewPasswordDialog:
    """Modal dialog to collect and confirm a new password. Sets .result on success."""

    def __init__(self, parent, p):
        self.result = None

        self.window = tk.Toplevel(parent)
        self.window.title("Set Password")
        self.window.configure(bg=p["bg"])
        self.window.geometry("300x240")
        self.window.resizable(False, False)
        # No .transient(parent) -- some window managers hide/disable the
        # title-bar minimize button on transient windows; grab_set() alone
        # is enough here, it doesn't depend on transient().
        self.window.lift()
        self.window.focus_force()
        self.window.grab_set()

        theme.make_label(self.window, "New password", p, kind="subtitle").pack(pady=(16, 4))
        self.pw1 = theme.make_entry(self.window, p, show="*", width=28)
        self.pw1.pack(ipady=3)
        self.pw1.focus_set()

        theme.make_label(self.window, "Confirm password", p, kind="subtitle").pack(pady=(12, 4))
        self.pw2 = theme.make_entry(self.window, p, show="*", width=28)
        self.pw2.pack(ipady=3)

        self.error_label = tk.Label(self.window, text="", fg=p["danger"], bg=p["bg"], font=theme.FONT)
        self.error_label.pack(pady=(6, 0))

        btn_frame = tk.Frame(self.window, bg=p["bg"])
        btn_frame.pack(pady=14)
        theme.make_button(btn_frame, "Confirm", self._confirm, p, kind="primary", width=10).pack(side="right", padx=5)
        theme.make_button(btn_frame, "Cancel", self.window.destroy, p, kind="ghost", width=10).pack(side="right", padx=5)

        # Bound on the window itself (not per-field) so it doesn't depend on
        # exactly which entry has focus: Return in "New password" moves on
        # to "Confirm password", Return anywhere else (i.e. "Confirm
        # password") submits. <KP_Enter> (numeric keypad) is a distinct
        # keysym from <Return> in Tk, so both need binding separately.
        self.window.bind("<Return>", self._on_return_key)
        self.window.bind("<KP_Enter>", self._on_return_key)

        parent.wait_window(self.window)

    def _on_return_key(self, event):
        if event.widget is self.pw1:
            self.pw2.focus_set()
        else:
            self._confirm()

    def _confirm(self):
        pw1, pw2 = self.pw1.get(), self.pw2.get()
        if not pw1:
            self.error_label.config(text="Password cannot be empty.")
            return
        if pw1 != pw2:
            self.error_label.config(text="Passwords do not match.")
            return
        self.result = pw1
        self.window.destroy()
