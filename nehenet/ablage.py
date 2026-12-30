"""Orte, JSON-Dateien und Sperren. Schreiben ist immer ganz oder gar nicht."""

import contextlib
import json
import os
import tempfile
import threading
from pathlib import Path

PROGRAMM = Path(__file__).resolve().parent.parent   # darin liegen nehenet/ und fenster/


def _ort(variable, xdg, sonst):
    eigener = os.environ.get(variable)
    if eigener:
        return Path(eigener)
    return Path(os.environ.get(xdg) or Path.home() / sonst) / "nehenet"


def konfig():
    return _ort("NEHENET_KONFIG", "XDG_CONFIG_HOME", ".config")


def zustand():
    return _ort("NEHENET_ZUSTAND", "XDG_STATE_HOME", ".local/state")


def lauf():
    """Fluechtiges, nur fuer den Benutzer lesbar (Zugangsdatei, Schluesseldatei)."""
    eigener = os.environ.get("NEHENET_LAUF")
    basis = os.environ.get("XDG_RUNTIME_DIR")
    ordner = Path(eigener) if eigener else (Path(basis) / "nehenet" if basis else zustand() / "lauf")
    ordner.mkdir(parents=True, exist_ok=True, mode=0o700)
    ordner.chmod(0o700)
    return ordner


def daten():
    """Wo Startmenue-Eintraege liegen."""
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def lies_json(pfad, sonst=None):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, NotADirectoryError):
        return sonst


def schreib(pfad, inhalt, rechte=0o644):
    """Text oder Bytes; erst daneben, dann umbenennen, damit nie etwas Halbes liegen bleibt."""
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(inhalt, str):
        inhalt = inhalt.encode()
    nr, neben = tempfile.mkstemp(dir=pfad.parent, prefix=".schreibt-")
    try:
        with os.fdopen(nr, "wb") as f:
            f.write(inhalt)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(neben, rechte)
        os.replace(neben, pfad)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(neben)
        raise


def schreib_json(pfad, wert, rechte=0o644):
    schreib(pfad, json.dumps(wert, ensure_ascii=False, indent=1) + "\n", rechte)


_faden_sperren = {}
_faden_wache = threading.Lock()


@contextlib.contextmanager
def sperre(ordner):
    """Eine Sperre je Ordner, ueber Faeden und Programme hinweg (Dienst, Fenster, Aufnehmen)."""
    ordner = Path(ordner)
    ordner.mkdir(parents=True, exist_ok=True)
    with _faden_wache:
        faden = _faden_sperren.setdefault(str(ordner.resolve()), threading.RLock())
    with faden:
        with open(ordner / ".sperre", "a+b") as f:
            try:
                import fcntl
            except ImportError:      # Windows, spaeter
                yield
                return
            # Dieselbe Sperre im selben Faden noch einmal: flock haengt am Oeffnen, darum nur aussen nehmen
            tiefe = getattr(faden_tiefe, str(ordner), 0)
            if not tiefe:
                fcntl.flock(f, fcntl.LOCK_EX)
            setattr(faden_tiefe, str(ordner), tiefe + 1)
            try:
                yield
            finally:
                setattr(faden_tiefe, str(ordner), tiefe)


faden_tiefe = threading.local()


class Einstellungen:
    """~/.config/nehenet/einstellungen.json, nur fuer den Benutzer lesbar."""

    def __init__(self, pfad=None):
        self.pfad = Path(pfad) if pfad else konfig() / "einstellungen.json"
        self._wache = threading.RLock()
        try:
            self._werte = lies_json(self.pfad, {}) or {}
        except ValueError:      # unlesbar: beiseitelegen statt gar nicht zu starten
            os.replace(self.pfad, self.pfad.with_suffix(".kaputt"))
            self._werte = {}

    def hole(self, name, sonst=None):
        with self._wache:
            return self._werte.get(name, sonst)

    def setze(self, **werte):
        with self._wache:
            for name, wert in werte.items():
                if wert is None:
                    self._werte.pop(name, None)
                else:
                    self._werte[name] = wert
            schreib_json(self.pfad, self._werte, 0o600)
