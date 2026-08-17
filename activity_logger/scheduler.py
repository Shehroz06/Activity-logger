"""Background scheduler that triggers a callback at a fixed interval.

The first fire is anchored to a clean clock boundary derived from
`interval_seconds` (e.g. every :00 for 60 minutes, every :00/:15/:30/:45 for
15 minutes) rather than firing interval_seconds after whenever the app
happened to launch. Every fire after that is a plain interval_seconds wait,
which -- because the first one was aligned -- keeps landing on the same grid.
"""

import threading
from datetime import datetime


class Scheduler:
    """Runs `trigger_fn` every `interval_seconds` on a background thread.

    Tkinter is not thread-safe, so `trigger_fn` should not touch the UI
    directly. Instead, pass a function that hands off to the main thread,
    e.g. `lambda: root.after(0, show_popup)`.
    """

    def __init__(self, interval_seconds: int, trigger_fn):
        self.interval_seconds = interval_seconds
        self.trigger_fn = trigger_fn
        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stop_event.set()

    def _seconds_until_next_boundary(self) -> float:
        now = datetime.now()
        seconds_since_midnight = now.hour * 3600 + now.minute * 60 + now.second + now.microsecond / 1_000_000
        remainder = seconds_since_midnight % self.interval_seconds
        return self.interval_seconds - remainder if remainder else self.interval_seconds

    def _run(self):
        delay = self._seconds_until_next_boundary()
        while True:
            if self._stop_event.wait(delay):
                return  # stop() was called during the wait
            self.trigger_fn()
            delay = self.interval_seconds
