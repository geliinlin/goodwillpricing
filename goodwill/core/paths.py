"""Location of the application payload, independent of the working directory."""
from pathlib import Path
import sys

if getattr(sys, "frozen", False):
    APP_ROOT = Path(sys._MEIPASS) / "goodwill_app"
else:
    APP_ROOT = Path(__file__).resolve().parents[2]
