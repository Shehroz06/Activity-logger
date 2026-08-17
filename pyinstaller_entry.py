"""PyInstaller entry point.

activity_logger/app.py can't be frozen directly -- it uses package-relative
imports (from . import theme, etc.) that only resolve when the package is
imported normally, not when the file is run as a loose script. This tiny
top-level script does a plain absolute import instead, which PyInstaller's
static analysis can follow to bundle the whole package correctly.
"""

from activity_logger.app import LoggerApp

if __name__ == "__main__":
    LoggerApp().run()
