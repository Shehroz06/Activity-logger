"""Popup window prompting the user for their current activity."""

import tkinter as tk
from tkinter import ttk

from . import theme

WIDTH, HEIGHT = 360, 400


class ActivityPopup:
    """Themed Toplevel with Task/Description/Category fields.

    Remembers wherever you last dragged it: pass the last-known (x, y) in
    as `initial_position`, and read it back via `on_close_position` (called
    right before the window closes, however it closes) to persist it.
    `initial_category` similarly pre-selects whatever category you used
    last time, instead of always defaulting to the first one in the list.

    Grabs input while open (like the app's other dialogs) rather than
    staying strictly non-modal: on this app's window manager, that grab is
    what makes keyboard input -- specifically Return-to-submit -- land
    reliably, regardless of focus quirks that plain -topmost/focus_force()
    couldn't work around.
    """

    def __init__(self, root, categories, theme_name, on_save, on_close_position=None, initial_position=None, initial_category=None):
        self.on_save = on_save
        self.on_close_position = on_close_position
        p = theme.get_palette(theme_name)
        theme.configure_ttk_style(theme_name)

        self.window = tk.Toplevel(root)
        self.window.title("What are you working on?")
        self.window.configure(bg=p["bg"])
        self.window.resizable(False, False)
        self.window.attributes("-topmost", True)
        self.window.geometry(self._geometry_string(root, initial_position))
        # No .transient(root) here -- many Linux window managers hide/
        # disable the minimize button on windows marked transient (tied to
        # a parent, expected to minimize along with it), which took away
        # the title-bar minimize control entirely. grab_set() alone is
        # enough for reliable keyboard input; it doesn't need transient().
        self.window.grab_set()

        container = tk.Frame(self.window, bg=p["bg"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        theme.make_label(container, "Quick check-in", p, kind="title").pack(anchor="w")
        theme.make_label(container, "What have you been working on?", p, kind="muted").pack(anchor="w", pady=(0, 15))

        theme.make_label(container, "Task", p, kind="subtitle").pack(anchor="w")
        self.task_entry = theme.make_entry(container, p, width=36)
        self.task_entry.pack(fill="x", pady=(4, 12), ipady=4)
        self.task_entry.focus_set()

        theme.make_label(container, "Description", p, kind="subtitle").pack(anchor="w")
        self.description_text = tk.Text(
            container, width=36, height=6, bg=p["entry_bg"], fg=p["fg"],
            insertbackground=p["fg"], relief="flat",
            highlightthickness=1, highlightbackground=p["border"], highlightcolor=p["accent"],
            font=theme.FONT,
        )
        self.description_text.pack(fill="x", pady=(4, 12))
        # No per-field Enter binding here -- see _on_return_key: Enter
        # always tries to submit, and _save() itself requires this field
        # to be non-empty, same as Task.

        theme.make_label(container, "Category", p, kind="subtitle").pack(anchor="w")
        self.category_var = tk.StringVar(value=initial_category if initial_category in categories else categories[0])
        category_box = ttk.Combobox(
            container, textvariable=self.category_var, values=categories,
            state="readonly", font=theme.FONT,
        )
        category_box.pack(fill="x", pady=(4, 12))

        self.error_label = tk.Label(container, text="", fg=p["danger"], bg=p["bg"], font=theme.FONT)
        self.error_label.pack(anchor="w")

        button_frame = tk.Frame(container, bg=p["bg"])
        button_frame.pack(fill="x", pady=(10, 0))
        theme.make_button(button_frame, "Save", self._save, p, kind="primary", width=10).pack(side="right")
        theme.make_button(button_frame, "Skip", self._close, p, kind="ghost", width=10).pack(side="right", padx=(0, 8))

        self.window.protocol("WM_DELETE_WINDOW", self._close)
        # Bound on the window itself rather than per-field: Return submits
        # no matter which widget currently has focus, so it doesn't depend
        # on precisely re-targeting focus onto one specific entry (Task
        # instead moves on to Description -- see _on_return_key). <KP_Enter>
        # (numeric keypad) is a distinct keysym from <Return> in Tk, so
        # both need binding separately.
        self.window.bind("<Return>", self._on_return_key)
        self.window.bind("<KP_Enter>", self._on_return_key)
        theme.fade_in(self.window)
        # Deferred rather than called immediately: forcing focus on a
        # Toplevel before the window manager has actually mapped it can
        # trigger a fatal X11 protocol error on some window managers (this
        # took the whole app down once already) -- giving it a beat first
        # avoids that, and the try/except is a second line of defense.
        self.window.after(50, self._raise_and_focus)

    def _raise_and_focus(self):
        try:
            self.window.lift()
            self.window.focus_force()
            self.task_entry.focus_set()  # re-assert: focus_force() targets the window, not this specific field
        except tk.TclError:
            pass

    def _on_return_key(self, event):
        if event.widget is self.task_entry:
            # Task -> Description, like tabbing to the next field, rather
            # than submitting immediately -- gives you a chance to add a
            # description before this dialog closes.
            self.description_text.focus_set()
            return
        self._save()

    @staticmethod
    def _geometry_string(root, initial_position):
        if initial_position is None:
            return f"{WIDTH}x{HEIGHT}"

        x, y = initial_position
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        x = max(0, min(x, screen_w - WIDTH))
        y = max(0, min(y, screen_h - HEIGHT))
        return f"{WIDTH}x{HEIGHT}+{x}+{y}"

    def _close(self):
        if self.on_close_position:
            self.on_close_position(self.window.winfo_x(), self.window.winfo_y())
        self.window.destroy()

    def _save(self):
        task = self.task_entry.get().strip()
        description = self.description_text.get("1.0", "end").strip()
        category = self.category_var.get()

        if not task:
            self.error_label.config(text="Task is required.")
            self.task_entry.focus_set()
            return

        if not description:
            # <Return> may have just auto-inserted a lone newline via Tk's
            # own default Text-widget behavior -- clear it back out so the
            # field doesn't look like it silently gained a blank line while
            # we're telling the user it's empty.
            self.description_text.delete("1.0", "end")
            self.error_label.config(text="Description is required.")
            self.description_text.focus_set()
            return

        self.on_save(task, description, category)
        self._close()
