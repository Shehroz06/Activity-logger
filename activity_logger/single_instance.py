"""Ensures only one copy of the app runs at a time.

Without this, closing the window (which hides it rather than quitting --
see app.py) combined with a tray icon that isn't always easy to spot means
launching the app again looks like the only way to "reopen" it, silently
spawning a duplicate background process each time instead.

Uses a local TCP socket on loopback as a cross-platform mutex: the first
instance binds a fixed port and keeps listening; any later instance that
finds the port already taken sends a short "show yourself" signal to the
first instance and then exits immediately, instead of building a second
window.
"""

import socket
import sys
import threading

_PORT = 47821  # arbitrary, unlikely to collide with anything else on loopback
_HOST = "127.0.0.1"


def try_become_primary(on_show_request) -> bool:
    """Returns True if this process is the primary (first) instance.

    If another instance is already running, signals it via on_show_request
    (called on ITS side, via its own listening thread) and returns False --
    the caller should exit without building any UI.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if not sys.platform.startswith("win"):
        # Lets a quick restart rebind immediately instead of hitting a stale
        # TIME_WAIT from the just-closed previous socket and being mistaken
        # for "already running". Skipped on Windows, where SO_REUSEADDR is
        # far more permissive and could let two processes bind the same
        # port at once -- which would defeat the point of this lock.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((_HOST, _PORT))
    except OSError:
        sock.close()
        _signal_existing_instance()
        return False

    sock.listen(5)

    def _serve():
        while True:
            try:
                conn, _addr = sock.accept()
            except OSError:
                return  # socket was closed (app is quitting)
            conn.close()
            on_show_request()

    threading.Thread(target=_serve, daemon=True).start()
    return True


def _signal_existing_instance():
    try:
        with socket.create_connection((_HOST, _PORT), timeout=2):
            pass
    except OSError:
        pass  # best-effort -- if even this fails, there's nothing more to do
