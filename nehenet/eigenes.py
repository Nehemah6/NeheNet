"""Was nur den Rechner des Besitzers betrifft (Pfade und Namen seiner Werkzeuge). Steht in ~/.config/nehenet/werkstatt.json, nie im Programm; fehlt sie, fehlen nur diese Kacheln."""

from pathlib import Path

from . import ablage


def hole(name, sonst=None):
    try:
        wert = ablage.lies_json(ablage.konfig() / "werkstatt.json", {})
    except (OSError, ValueError):
        return sonst
    return wert.get(name, sonst) if isinstance(wert, dict) else sonst


def pfad(name):
    """Voller Pfad oder None, wenn nichts eingetragen ist."""
    wert = hole(name)
    return Path(wert).expanduser() if isinstance(wert, str) and wert else None
