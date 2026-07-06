import json
import os
import sys

# When frozen by PyInstaller (--onefile), __file__ points inside a temp
# extraction folder that's deleted after the app closes - save next to the
# .exe itself instead so mappings.json actually persists between runs.
if getattr(sys, "frozen", False):
    _BASE_DIR = os.path.dirname(sys.executable)
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MAPPINGS_FILE = os.path.join(_BASE_DIR, "mappings.json")


def load_mappings():
    """Returns a list of mapping dicts, or [] if the file doesn't exist yet
    or is corrupted (so a bad file never crashes the app on startup)."""
    if not os.path.exists(MAPPINGS_FILE):
        return []
    try:
        with open(MAPPINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def save_mappings(mappings):
    with open(MAPPINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(mappings, f, indent=2)
