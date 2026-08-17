"""Password hashing and the lock dialog used to gate Viewer/Settings."""

import hashlib
import os
import tkinter as tk
from tkinter import messagebox

from . import theme

WIDTH, HEIGHT = 300, 215


def hash_password(password: str, salt_hex: str = None):
    """Returns (hash_hex, salt_hex). Generates a new salt if none is given."""
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return digest.hex(), salt.hex()


def verify_password(password: str, hash_hex: str, salt_hex: str) -> bool:
    if not hash_hex or not salt_hex:
        return True
    check_hash, _ = hash_password(password, salt_hex)
    return check_hash == hash_hex


class PasswordDialog:
    """Modal Toplevel that asks for a password. Sets .result to True/False.

    Remembers wherever you last dragged it, the same way the check-in
    popup does: pass the last-known (x, y) in as `initial_position`, and
    read it back via `on_close_position` (called right before the window
    closes, however it closes) to persist it.
    """

    def __init__(self, parent, theme_name, expected_hash, expected_salt, on_close_position=None, initial_position=None):
        self.result = False
        self.on_close_position = on_close_position
        p = theme.get_palette(theme_name)

        self.window = tk.Toplevel(parent)
        self.window.title("Locked")
        self.window.configure(bg=p["bg"])
        self.window.geometry(self._geometry_string(parent, initial_position))
        self.window.resizable(False, False)
        self.window.attributes("-topmost", True)
        # No .transient(parent) -- some window managers hide/disable the
        # title-bar minimize button on transient windows; grab_set() alone
        # is enough here, it doesn't depend on transient().
        self.window.focus_force()
        self.window.grab_set()

        theme.make_label(self.window, "This section is locked", p, kind="subtitle").pack(pady=(20, 10))
        self.entry = theme.make_entry(self.window, p, show="*", width=28)
        self.entry.pack(ipady=3)
        self.entry.focus_set()

        self.error_label = tk.Label(self.window, text="", fg=p["danger"], bg=p["bg"], font=theme.FONT)
        self.error_label.pack(pady=(6, 0))

        btn_frame = tk.Frame(self.window, bg=p["bg"])
        btn_frame.pack(pady=14)
        theme.make_button(btn_frame, "Unlock", self._submit, p, kind="primary").pack(side="right", padx=5)
        theme.make_button(btn_frame, "Cancel", self._cancel, p, kind="ghost").pack(side="right", padx=5)

        forgot_btn = tk.Button(
            self.window, text="Forgot password?", command=self._show_recovery_info,
            bg=p["bg"], fg=p["muted"], activebackground=p["bg"], activeforeground=p["fg"],
            relief="flat", bd=0, font=theme.FONT, cursor="hand2",
        )
        forgot_btn.pack()

        self._expected_hash = expected_hash
        self._expected_salt = expected_salt

        # Bound on the window itself rather than the entry field, so it
        # doesn't depend on that one widget specifically holding focus.
        # <KP_Enter> is the numeric-keypad Enter key -- a distinct keysym
        # from <Return> in Tk, so both need binding separately.
        self.window.bind("<Return>", lambda e: self._submit())
        self.window.bind("<KP_Enter>", lambda e: self._submit())
        self.window.protocol("WM_DELETE_WINDOW", self._cancel)
        parent.wait_window(self.window)

    @staticmethod
    def _geometry_string(parent, initial_position):
        if initial_position is None:
            return f"{WIDTH}x{HEIGHT}"

        x, y = initial_position
        screen_w = parent.winfo_screenwidth()
        screen_h = parent.winfo_screenheight()
        x = max(0, min(x, screen_w - WIDTH))
        y = max(0, min(y, screen_h - HEIGHT))
        return f"{WIDTH}x{HEIGHT}+{x}+{y}"

    def _close(self):
        if self.on_close_position:
            self.on_close_position(self.window.winfo_x(), self.window.winfo_y())
        self.window.destroy()

    def _submit(self):
        if verify_password(self.entry.get(), self._expected_hash, self._expected_salt):
            self.result = True
            self._close()
        else:
            self.error_label.config(text="Incorrect password.")
            self.entry.delete(0, "end")

    def _show_recovery_info(self):
        # There's no email/server for a local app to verify identity against,
        # so recovery is inherently just clearing the password fields in the
        # config file by hand -- quit the app first so it doesn't overwrite
        # your edit when it next saves. Kept free of any actual filesystem
        # path here: it's the same for every install, and this dialog can
        # end up in screenshots/docs.
        messagebox.showinfo(
            "Forgot password?",
            "There's no password reset from inside the app -- it's a local "
            "file, not an account.\n\n"
            "To reset it:\n"
            "1. Quit the app completely -- press Ctrl+Q if Quit.\n"
            "2. Open config.json, in the project's root folder, in a text editor.\n"
            '3. Set "password_hash" and "password_salt" to null.\n'
            "4. Save the file and relaunch -- the lock is gone.",
            parent=self.window,
        )

    def _cancel(self):
        self.result = False
        self._close()


def require_password(parent, config, on_close_position=None) -> bool:
    """True if access should be granted: no password set, or the user verified one."""
    if not config.get("password_hash"):
        return True
    saved_position = config.get("password_popup_position")
    initial_position = (saved_position["x"], saved_position["y"]) if saved_position else None
    dialog = PasswordDialog(
        parent, config.get("theme", "light"), config["password_hash"], config["password_salt"],
        on_close_position=on_close_position, initial_position=initial_position,
    )
    return dialog.result
