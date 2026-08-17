"""Centralized color palette, fonts, and widget factories for light/dark themes.

Keeping all styling here means every window (popup, viewer, settings) looks
and behaves consistently, and adding/adjusting a theme is a one-place change.
"""

import tkinter as tk
from tkinter import ttk

FONT = ("Helvetica", 10)
FONT_BOLD = ("Helvetica", 10, "bold")
FONT_TITLE = ("Helvetica", 16, "bold")
FONT_HERO = ("Helvetica", 26, "bold")  # Home page's app name only -- everywhere else keeps the smaller "title"

PALETTES = {
    "light": {
        "bg": "#f5f6f8",
        "surface": "#ffffff",
        "fg": "#1f2430",
        "muted": "#6b7280",
        "accent": "#4f6df5",
        "accent_hover": "#3d59d9",
        "danger": "#e5484d",
        "danger_hover": "#c53d41",
        "border": "#d8dbe0",
        "entry_bg": "#ffffff",
    },
    "dark": {
        "bg": "#1b1d23",
        "surface": "#24272e",
        "fg": "#e7e9ee",
        "muted": "#9aa0ab",
        "accent": "#6c8bff",
        "accent_hover": "#8aa0ff",
        "danger": "#f16268",
        "danger_hover": "#f47f84",
        "border": "#343841",
        "entry_bg": "#2c2f38",
    },
}


def get_palette(theme_name: str) -> dict:
    return PALETTES.get(theme_name, PALETTES["light"])


def style_window(window, theme_name: str) -> dict:
    """Sets the window background and returns its palette."""
    p = get_palette(theme_name)
    window.configure(bg=p["bg"])
    return p


def configure_ttk_style(theme_name: str):
    """Applies the palette to ttk widgets (Combobox, Treeview, Scrollbar)."""
    p = get_palette(theme_name)
    style = ttk.Style()
    style.theme_use("clam")

    style.configure(
        "TCombobox", fieldbackground=p["entry_bg"], background=p["surface"],
        foreground=p["fg"], arrowcolor=p["fg"], bordercolor=p["border"],
    )
    style.map("TCombobox", fieldbackground=[("readonly", p["entry_bg"])])

    style.configure(
        "Treeview", background=p["surface"], fieldbackground=p["surface"],
        foreground=p["fg"], rowheight=26, font=FONT, borderwidth=0,
    )
    style.configure("Treeview.Heading", background=p["bg"], foreground=p["fg"], font=FONT_BOLD)
    style.map("Treeview", background=[("selected", p["accent"])], foreground=[("selected", "#ffffff")])

    style.configure("TScrollbar", background=p["surface"], troughcolor=p["bg"], bordercolor=p["bg"])

    # The Combobox dropdown is an internal plain Listbox, not a ttk widget,
    # so it isn't reachable through style.configure -- it's set through Tk's
    # option database instead. Without this, the hovered/highlighted row
    # while scrolling through options uses the OS-default blue selection
    # regardless of theme; this makes it just look like normal themed text.
    if tk._default_root is not None:
        # "interactive" is the highest option-database priority, so these
        # values win even if ttk's own theme engine registers its Listbox
        # defaults at a later point -- without a high priority here, that
        # ordering isn't guaranteed and the blue can silently win back.
        for pattern, value in (
            ("*TCombobox*Listbox.background", p["entry_bg"]),
            ("*TCombobox*Listbox.foreground", p["fg"]),
            ("*TCombobox*Listbox.selectBackground", p["entry_bg"]),
            ("*TCombobox*Listbox.selectForeground", p["fg"]),
            ("*TCombobox*Listbox.font", FONT),
        ):
            tk._default_root.option_add(pattern, value, "interactive")

    return style


def make_button(parent, text, command, palette, kind="primary", width=None):
    """A flat button with a hover color, styled per theme.

    Pass `width` (character units) to make a row of buttons a uniform size
    regardless of label length, e.g. the nav bar tabs.
    """
    variants = {
        "primary": (palette["accent"], palette["accent_hover"], "#ffffff"),
        "danger": (palette["danger"], palette["danger_hover"], "#ffffff"),
        "ghost": (palette["surface"], palette["border"], palette["fg"]),
    }
    bg, hover_bg, fg = variants.get(kind, variants["primary"])

    btn = tk.Button(
        parent, text=text, command=command, bg=bg, fg=fg,
        activebackground=hover_bg, activeforeground=fg,
        relief="flat", bd=0, padx=14, pady=8, font=FONT_BOLD, cursor="hand2",
        width=width,
    )
    btn.bind("<Enter>", lambda e: btn.config(bg=hover_bg))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg))
    return btn


def make_entry(parent, palette, **kwargs):
    return tk.Entry(
        parent, bg=palette["entry_bg"], fg=palette["fg"], insertbackground=palette["fg"],
        relief="flat", highlightthickness=1, highlightbackground=palette["border"],
        highlightcolor=palette["accent"], font=FONT, **kwargs,
    )


def make_label(parent, text, palette, kind="body", **kwargs):
    fonts = {"title": FONT_TITLE, "subtitle": FONT_BOLD, "body": FONT, "muted": FONT, "hero": FONT_HERO}
    fg = palette["muted"] if kind == "muted" else palette["fg"]
    return tk.Label(parent, text=text, bg=palette["bg"], fg=fg, font=fonts.get(kind, FONT), **kwargs)


def fade_in(window, step: float = 0.12, delay: int = 12):
    """Gently fades a window in via its alpha channel. No-ops where unsupported."""
    try:
        window.attributes("-alpha", 0.0)
    except tk.TclError:
        return

    def _step(alpha=0.0):
        alpha = min(1.0, alpha + step)
        try:
            window.attributes("-alpha", alpha)
        except tk.TclError:
            return
        if alpha < 1.0:
            window.after(delay, _step, alpha)


def slide_switch(container, old_widget, new_widget, steps: int = 18, duration_ms: int = 220):
    """Slides new_widget in from the right while old_widget slides out left.

    Plain Frames have no alpha channel (only Toplevels do), so a horizontal
    slide via place() is what stands in for a "smooth" page transition here.
    old_widget may be None (nothing to slide out, e.g. first view shown).

    If a new transition starts before a prior one on this container has
    finished (fast repeated clicks), the prior chain's remaining steps are
    cancelled first -- otherwise its late callbacks can try to reposition or
    reference a widget the newer transition has already destroyed.
    """
    pending_job = getattr(container, "_slide_job", None)
    if pending_job is not None:
        try:
            container.after_cancel(pending_job)
        except tk.TclError:
            pass
        container._slide_job = None

    width = container.winfo_width() or container.winfo_reqwidth() or 1
    new_widget.place(x=width, y=0, relwidth=1, relheight=1)
    if old_widget is not None:
        old_widget.place(x=0, y=0, relwidth=1, relheight=1)

    delay = max(1, duration_ms // steps)

    def _step(i=1):
        eased = 1 - (1 - i / steps) ** 2  # ease-out
        try:
            new_widget.place_configure(x=int(width * (1 - eased)))
            if old_widget is not None:
                old_widget.place_configure(x=int(-width * eased))
        except tk.TclError:
            return  # a widget in this chain no longer exists; abandon it

        if i < steps:
            container._slide_job = container.after(delay, _step, i + 1)
        else:
            container._slide_job = None
            try:
                new_widget.place_configure(x=0)
            except tk.TclError:
                pass
            if old_widget is not None:
                try:
                    old_widget.destroy()
                except tk.TclError:
                    pass

    _step()
