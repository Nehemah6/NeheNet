#!/usr/bin/env python3
"""Startet Nehe.net. Installiert liegt er in <Ordner>/programm neben den Fassungen; startet eine neue Fassung nicht,
nimmt er die vorige. Im Projektordner startet er einfach nehenet/ daneben. Bleibt absichtlich klein."""

import os
import subprocess
import sys
from pathlib import Path

HIER = Path(__file__).resolve().parent


def lies(name):
    try:
        return (HIER / name).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def rufe(ordner):
    return subprocess.run([sys.executable, "-m", "nehenet", *sys.argv[1:]], cwd=ordner, env={**os.environ, "PYTHONPATH": str(ordner), "PYTHONDONTWRITEBYTECODE": "1"}).returncode


def zahlen(name):
    teile = name.split(".")
    return tuple(int(t) for t in teile) if len(teile) == 3 and all(t.isdigit() for t in teile) else None


def heile():
    """Zeigt „aktuell“ auf eine Fassung, die es nicht gibt, gilt die neueste vorhandene."""
    if (HIER / lies("aktuell") / "nehenet").is_dir():
        return
    da = [o.name for o in HIER.iterdir() if zahlen(o.name) and (o / "nehenet").is_dir()]
    if da:
        (HIER / "aktuell").write_text(max(da, key=zahlen) + "\n", encoding="utf-8")


def main():
    if sys.version_info < (3, 12):
        print("Nehe.net braucht Python 3.12 oder neuer.", file=sys.stderr)
        return 1
    if not lies("aktuell"):
        return rufe(HIER)
    heile()
    if "--leitung" in sys.argv:      # laeuft neben dem Fenster: nie ueber die Fassung urteilen, das macht nur der Start mit Fenster
        name, vorige = lies("aktuell"), lies("vorige")
        return rufe(HIER / (vorige if not (HIER / name / ".laeuft").exists() and vorige and (HIER / vorige / "nehenet").is_dir() else name))
    while True:
        name, vorige = lies("aktuell"), lies("vorige")
        ordner = HIER / name
        bestaetigt = (ordner / ".laeuft").exists()
        ergebnis = 1
        # Eine Fassung, die beim letzten Mal nicht bis zum Fenster kam, bekommt keinen zweiten Versuch
        if bestaetigt or not (ordner / ".versuch").exists() or not vorige:
            if ordner.is_dir() and not bestaetigt:
                (ordner / ".versuch").touch()
            ergebnis = rufe(ordner) if ordner.is_dir() else 1
            if ergebnis == 75:      # Nehe.net bittet um einen Neustart mit der neuen Fassung
                continue
            if ergebnis == 0 or bestaetigt or (ordner / ".laeuft").exists():
                if ergebnis == 0 and not (ordner / ".laeuft").exists():
                    (ordner / ".versuch").unlink(missing_ok=True)      # nur ein Spiel direkt gestartet, sagt nichts aus
                return ergebnis
        if not vorige or vorige == name or not (HIER / vorige).is_dir():
            return ergebnis
        print(f"Nehe.net {name} startet nicht, es geht mit {vorige} weiter.", file=sys.stderr)
        if ordner.is_dir():
            (ordner / ".schlecht").touch()
        (HIER / "aktuell").write_text(vorige + "\n", encoding="utf-8")
        (HIER / "vorige").unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
