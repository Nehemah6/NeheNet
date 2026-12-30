"""Kacheln der Entwicklerseite. Was ein Projekt hat, kommt von selbst dazu (Unreal, bauen.sh, Ordner);
Weiteres steht in seiner nehenet.json: "kacheln": [{"id", "name", "text", "symbol", "start": [...], "ordner"}], dazu die "editoren".
Uebersetzen und Packen laufen immer durch die Warteschlange des Besitzers, wenn eine eingetragen ist (eigenes.py)."""

import re
import statistics
import time
from pathlib import Path

from . import ablage, eigenes


def beschreibung_ohne_datei(uproject):
    """Unreal-Projekt ohne nehenet.json: genug, um es zu zeigen."""
    name = uproject.parent.name
    return {"format": 1, "id": re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-")[:40] or "projekt", "name": name}


def programm(projekt, wort):
    """Startdatei: im Projekt, voller Pfad oder Befehl des Systems (None, wenn sie fehlt)."""
    import shutil
    im = Path(projekt) / wort
    return str(im) if im.is_file() else shutil.which(wort)


def _skript(projekt, name):
    """bauen.sh und packen.sh reihen sich selbst ein oder werden hier eingereiht."""
    datei, schlange = Path(projekt) / name, eigenes.pfad("schlange")
    try:
        if "einreihen" in datei.read_text(encoding="utf-8", errors="replace") or not schlange or not schlange.is_file():
            return [str(datei)]
    except OSError:
        return None
    if name == "bauen.sh":
        return ["python3", str(schlange), "bauen", "--rechner", "hier", "--ordner", str(projekt), "--warten"]
    return ["python3", str(schlange), "rechnung", "--unreal", "--rechner", "hier", "--ordner", str(projekt), "--warten", "--", str(datei)]


def kacheln(b, projekt):
    """[{id, name, text, symbol, art, start, ordner}]; art: programm, lauf (hat ein Ende und ein Ergebnis), editor, ordner."""
    b, projekt, aus = b or {}, Path(projekt), []

    def dazu(kennung, name, text, art, start=None, **mehr):
        if kennung and not any(k["id"] == kennung for k in aus):
            aus.append({"id": kennung, "name": name or kennung, "text": text or "", "art": art, "start": start, "symbol": None, "ordner": None, **mehr})
    app, desk = b.get("art") == "app", eigenes.hole("desk")
    uproject = next(iter(sorted(projekt.glob("*.uproject"))), None)
    if uproject:
        dazu("unreal", "Unreal", "Projekt öffnen", "programm", [str(eigenes.pfad("unreal") or "UnrealEditor"), str(uproject)])
    for e in b.get("editoren") or []:
        dazu(f"editor-{e.get('id')}", e.get("name"), e.get("text") or "Werkzeug", "editor", e.get("start"), symbol=e.get("symbol") or e.get("bild"), editor=e.get("id"))
    for k in b.get("kacheln") or []:
        if isinstance(k, dict) and re.fullmatch(r"[a-z0-9_-]{1,40}", str(k.get("id"))):
            dazu(k["id"], k.get("name"), k.get("text"), "programm" if k.get("start") else "ordner", k.get("start"), symbol=k.get("symbol"), ordner=k.get("ordner"))
    if (projekt / "bauen.sh").is_file() and not app:
        dazu("bauen", "Bauen", "Code übersetzen", "lauf", _skript(projekt, "bauen.sh"))
    if (projekt / "einbauen.sh").is_file() and not app:
        dazu("einbauen", "Einbauen", f"Neues aus dem {desk['name']}" if desk else "Neues ins Spiel bringen", "lauf", [str(projekt / "einbauen.sh")])      # reiht sich selbst ein, die letzte Zeile sagt, was geschah
    if not app:
        if desk:
            dazu(desk["id"], desk["name"], desk.get("text"), "programm", [str(eigenes.pfad("desk_programm") or "")])
        dazu("speicher", "Speicher", "Platz schaffen", "seite")
    dazu("ordner", "Ordner", "Projektordner", "ordner", ordner=".")
    return aus


def lauf(projekt, was):
    """Startbefehl fuer „spielen“ (Entwicklungsstand) und „packen“ oder None."""
    datei = Path(projekt) / f"{was}.sh"
    if not datei.is_file():
        return None
    return _skript(projekt, "packen.sh") if was == "packen" else [str(datei)]


def packstand(datei, gestartet):
    """Wartet der Lauf noch in der Schlange, oder seit wann (Sekunden seit 1970) rechnet er? Die Schlange meldet „Auftrag N: …“ und
    danach „[14:25:52] rechnet“; die Ausgabe von packen.sh selbst kommt erst am Ende, darum wird die Zeit geschaetzt."""
    try:
        with open(datei, encoding="utf-8", errors="replace") as f:
            kopf = f.read(4000)
    except OSError:
        kopf = ""
    if m := re.search(r"^\[(\d\d:\d\d:\d\d)\] rechnet", kopf, re.M):
        jetzt = time.time()
        seit = time.mktime(time.strptime(time.strftime("%Y-%m-%d ", time.localtime(jetzt)) + m[1], "%Y-%m-%d %H:%M:%S"))
        return {"wartet": False, "seit": seit if seit <= jetzt + 5 else seit - 86400, "zeile": ""}
    wartet = bool(re.match(r"Auftrag \d+", kopf))
    return {"wartet": wartet, "seit": None if wartet else gestartet, "zeile": re.sub(r"^\[[\d:]+\] ", "", letzte_zeile(datei)) if wartet else ""}


def packdauer(kennung):
    """Mittlere Dauer der letzten gelungenen Laeufe in Sekunden oder None."""
    zeiten = _packzeiten().get(kennung)
    return statistics.median(zeiten) if zeiten else None


def merke_packdauer(kennung, sekunden):
    alle = _packzeiten()
    ablage.schreib_json(ablage.zustand() / "packzeiten.json", {**alle, kennung: [*alle.get(kennung, []), round(sekunden, 1)][-3:]})


def _packzeiten():
    try:
        alle = ablage.lies_json(ablage.zustand() / "packzeiten.json", {})
    except (OSError, ValueError):
        return {}
    return alle if isinstance(alle, dict) else {}


def letzte_zeile(datei):
    try:
        with open(datei, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4000))
            zeilen = [z.strip() for z in f.read().decode("utf-8", "replace").replace("\r", "\n").split("\n") if z.strip()]
    except OSError:
        return ""
    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", zeilen[-1])[:200] if zeilen else ""
