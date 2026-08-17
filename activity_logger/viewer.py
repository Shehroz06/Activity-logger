"""Log viewer panel: table view, filters, CSV export, and editing/deleting entries.

Embedded directly in the main window's content area (see app.py) rather
than opened as its own Toplevel, so the whole app stays a single window.
"""

import csv
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from . import theme


class ViewerPanel(tk.Frame):
    """Displays logged activity in a filterable, themed table with CSV export.

    Double-click a row to fix a vague/wrong entry; select one or more rows
    and click Delete to remove them.
    """

    def __init__(self, parent, db, categories, theme_name, on_back):
        p = theme.get_palette(theme_name)
        super().__init__(parent, bg=p["bg"])
        self.db = db
        self.categories = categories
        self.palette_name = theme_name
        theme.configure_ttk_style(theme_name)

        self._build_header(p, on_back)
        self._build_filters(categories, p)
        self._build_table(p)
        self._build_action_buttons(p)

        self.refresh()

    def _build_header(self, p, on_back):
        header = tk.Frame(self, bg=p["bg"])
        header.pack(fill="x", padx=16, pady=(16, 0))
        theme.make_button(header, "Back", on_back, p, kind="ghost", width=10).pack(side="left")

    def _build_filters(self, categories, p):
        filter_frame = tk.Frame(self, bg=p["bg"])
        filter_frame.pack(fill="x", padx=16, pady=(12, 16))

        theme.make_label(filter_frame, "Date (YYYY-MM-DD)", p, kind="muted").grid(row=0, column=0, padx=(0, 6), sticky="w")
        self.date_var = tk.StringVar()
        theme.make_entry(filter_frame, p, textvariable=self.date_var, width=14).grid(row=1, column=0, padx=(0, 12), ipady=3)

        theme.make_label(filter_frame, "Category", p, kind="muted").grid(row=0, column=1, padx=6, sticky="w")
        self.category_var = tk.StringVar(value="All")
        ttk.Combobox(
            filter_frame, textvariable=self.category_var,
            values=["All"] + categories, state="readonly", width=12,
        ).grid(row=1, column=1, padx=12)

        theme.make_label(filter_frame, "Task keyword", p, kind="muted").grid(row=0, column=2, padx=6, sticky="w")
        self.keyword_var = tk.StringVar()
        theme.make_entry(filter_frame, p, textvariable=self.keyword_var, width=16).grid(row=1, column=2, padx=12, ipady=3)

        theme.make_button(filter_frame, "Filter", self.refresh, p, kind="primary", width=10).grid(row=1, column=3, padx=(12, 6))
        theme.make_button(filter_frame, "Clear", self._clear_filters, p, kind="ghost", width=10).grid(row=1, column=4)

    def _build_table(self, p):
        table_frame = tk.Frame(self, bg=p["bg"])
        table_frame.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        columns = ("id", "timestamp", "task", "description", "category")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")

        headings = {"id": "ID", "timestamp": "Timestamp", "task": "Task", "description": "Description", "category": "Category"}
        widths = {"id": 40, "timestamp": 140, "task": 150, "description": 320, "category": 90}
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col])

        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", self._on_row_double_click)
        # Click on empty space below the rows, or press Escape, to deselect --
        # add="+" so this runs alongside (not instead of) the default click-
        # to-select behavior.
        self.tree.bind("<Button-1>", self._deselect_if_empty_area, add="+")
        self.tree.bind("<Escape>", lambda _e: self._deselect_all())

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

    def _build_action_buttons(self, p):
        btn_frame = tk.Frame(self, bg=p["bg"])
        btn_frame.pack(pady=(0, 16))
        theme.make_button(btn_frame, "Export to CSV", self._export_csv, p, kind="primary", width=16).pack(side="left", padx=(0, 8))
        theme.make_button(btn_frame, "Delete Selected", self._delete_selected, p, kind="danger", width=16).pack(side="left")

    def _clear_filters(self):
        self.date_var.set("")
        self.category_var.set("All")
        self.keyword_var.set("")
        self.refresh()

    def _deselect_if_empty_area(self, event):
        if not self.tree.identify_row(event.y):
            self._deselect_all()

    def _deselect_all(self):
        self.tree.selection_remove(*self.tree.selection())

    def refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        rows = self.db.get_logs(
            date_filter=self.date_var.get().strip() or None,
            category_filter=self.category_var.get(),
            keyword_filter=self.keyword_var.get().strip() or None,
        )
        for row in rows:
            self.tree.insert("", "end", values=row)

    def _on_row_double_click(self, _event):
        selected = self.tree.selection()
        if not selected:
            return
        log_id, timestamp, task, description, category = self.tree.item(selected[0])["values"]

        dialog = _EditLogDialog(self.winfo_toplevel(), self.palette_name, self.categories, task, description, category)
        if dialog.result is None:
            return
        new_task, new_description, new_category = dialog.result
        self.db.update_log(log_id, new_task, new_description, new_category)
        self.refresh()

    def _delete_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Delete", "Select one or more rows to delete first.")
            return

        count = len(selected)
        noun = "entry" if count == 1 else "entries"
        if not messagebox.askyesno("Delete", f"Delete {count} selected {noun}? This can't be undone."):
            return

        for item in selected:
            log_id = self.tree.item(item)["values"][0]
            self.db.delete_log(log_id)
        self.refresh()

    def _export_csv(self):
        self.refresh()  # apply whatever filters are currently typed, even if "Filter" was never clicked
        row_ids = self.tree.get_children()
        if not row_ids:
            messagebox.showinfo("Export to CSV", "No logs to export.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="activity_logs.csv",
        )
        if not file_path:
            return

        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Timestamp", "Task", "Description", "Category"])
            for row_id in row_ids:
                writer.writerow(self.tree.item(row_id)["values"])

        messagebox.showinfo("Export to CSV", f"Logs exported to:\n{file_path}")


class _EditLogDialog:
    """Modal dialog to fix a vague/wrong entry. Sets .result to (task, description, category) on save."""

    def __init__(self, parent, theme_name, categories, task, description, category):
        self.result = None
        p = theme.get_palette(theme_name)

        self.window = tk.Toplevel(parent)
        self.window.title("Edit Log Entry")
        self.window.configure(bg=p["bg"])
        self.window.geometry("360x380")
        self.window.resizable(False, False)
        # No .transient(parent) -- some window managers hide/disable the
        # title-bar minimize button on transient windows; grab_set() alone
        # is enough here, it doesn't depend on transient().
        # grab_set() blocks input to every other window in the app, so if
        # this one isn't also explicitly raised and focused, some window
        # managers leave it sitting behind the main window -- everything
        # looks frozen because input is grabbed by a dialog you can't see.
        self.window.lift()
        self.window.focus_force()
        self.window.grab_set()

        container = tk.Frame(self.window, bg=p["bg"])
        container.pack(fill="both", expand=True, padx=20, pady=20)

        theme.make_label(container, "Task", p, kind="subtitle").pack(anchor="w")
        self.task_entry = theme.make_entry(container, p, width=36)
        self.task_entry.insert(0, task)
        self.task_entry.pack(fill="x", pady=(4, 12), ipady=4)
        self.task_entry.focus_set()

        theme.make_label(container, "Description", p, kind="subtitle").pack(anchor="w")
        self.description_text = tk.Text(
            container, width=36, height=6, bg=p["entry_bg"], fg=p["fg"],
            insertbackground=p["fg"], relief="flat",
            highlightthickness=1, highlightbackground=p["border"], highlightcolor=p["accent"],
            font=theme.FONT,
        )
        self.description_text.insert("1.0", description)
        self.description_text.pack(fill="x", pady=(4, 12))
        # No per-field Enter binding here -- see _on_return_key: Enter
        # always tries to submit, and _save() itself requires this field
        # to be non-empty, same as Task.

        theme.make_label(container, "Category", p, kind="subtitle").pack(anchor="w")
        self.category_var = tk.StringVar(value=category if category in categories else categories[0])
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
        theme.make_button(button_frame, "Cancel", self.window.destroy, p, kind="ghost", width=10).pack(side="right", padx=(0, 8))

        # Bound on the window itself rather than per-field: Return submits
        # no matter which widget currently has focus (Task instead moves on
        # to Description -- see _on_return_key). <KP_Enter> (numeric keypad)
        # is a distinct keysym from <Return> in Tk, so both need binding.
        self.window.bind("<Return>", self._on_return_key)
        self.window.bind("<KP_Enter>", self._on_return_key)

        self.window.protocol("WM_DELETE_WINDOW", self.window.destroy)
        parent.wait_window(self.window)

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

        self.result = (task, description, category)
        self.window.destroy()

    def _on_return_key(self, event):
        if event.widget is self.task_entry:
            # Task -> Description, like tabbing to the next field, rather
            # than submitting immediately.
            self.description_text.focus_set()
            return
        self._save()
