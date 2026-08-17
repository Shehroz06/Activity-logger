"""Home panel: the app's landing page with quick actions.

This recreates the original small control-panel screen (title + the four
primary actions), now embedded as the default view inside the single main
window instead of being the whole window itself.
"""

import tkinter as tk

from . import theme


class HomePanel(tk.Frame):
    def __init__(self, parent, config, on_log_now, on_view_logs, on_settings, on_quit):
        p = theme.get_palette(config["theme"])
        super().__init__(parent, bg=p["bg"])

        wrapper = tk.Frame(self, bg=p["bg"])
        wrapper.place(relx=0.5, rely=0.42, anchor="center")

        theme.make_label(wrapper, "Activity Logger", p, kind="hero").pack(pady=(0, 32))

        theme.make_button(wrapper, "Log Now", on_log_now, p, kind="primary", width=20).pack(fill="x", pady=6)
        theme.make_button(wrapper, "View Logs", on_view_logs, p, kind="ghost", width=20).pack(fill="x", pady=6)
        theme.make_button(wrapper, "Settings", on_settings, p, kind="ghost", width=20).pack(fill="x", pady=6)
        theme.make_button(wrapper, "Quit", on_quit, p, kind="danger", width=20).pack(fill="x", pady=6)
