"""SQLite storage layer for activity logs."""

import sqlite3
from datetime import datetime


class Database:
    """Handles all reads/writes to the activity log table."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    task TEXT NOT NULL,
                    description TEXT,
                    category TEXT NOT NULL
                )
                """
            )

    def add_log(self, task: str, description: str, category: str, timestamp: str = None):
        """Insert a new log entry. Timestamp defaults to now."""
        timestamp = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO logs (timestamp, task, description, category) VALUES (?, ?, ?, ?)",
                (timestamp, task, description, category),
            )

    def update_log(self, log_id: int, task: str, description: str, category: str):
        """Fixes a previously saved entry (e.g. one that was vague or wrong)."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE logs SET task = ?, description = ?, category = ? WHERE id = ?",
                (task, description, category, log_id),
            )

    def delete_log(self, log_id: int):
        with self._connect() as conn:
            conn.execute("DELETE FROM logs WHERE id = ?", (log_id,))

    def get_logs(self, date_filter: str = None, category_filter: str = None, keyword_filter: str = None):
        """Return logs matching the given filters, most recent first."""
        query = "SELECT id, timestamp, task, description, category FROM logs WHERE 1=1"
        params = []

        if date_filter:
            query += " AND timestamp LIKE ?"
            params.append(f"{date_filter}%")

        if category_filter and category_filter != "All":
            query += " AND category = ?"
            params.append(category_filter)

        if keyword_filter:
            query += " AND task LIKE ?"
            params.append(f"%{keyword_filter}%")

        query += " ORDER BY timestamp DESC"

        with self._connect() as conn:
            cursor = conn.execute(query, params)
            return cursor.fetchall()
