"""Seite „Speicher“, nur beim Besitzer: was auf beiden Rechnern Platz braucht und was davon weg kann.

Loeschbar ist nur, was von selbst wieder entsteht: Testbilder, Zwischenstaende von Unreal, die Ablage der Werkbank, auf dem zweiten Rechner
der Ordner „Löschbar“ (den leert die Werkbank). Gepacktes loescht freigeben.gepackt_loeschen. Quellen und Arbeitsstaende kommen hier nie vor."""

import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import eigenes
from .fehler import Fehler

DARIN = ("Spiele", "Tools")      # in NeheNet/ liegen darin eigene Projekte
BILDORDNER = re.compile(r"Probe|Proben[A-Z0-9]?\w*|ProbeAlles\d*|Paketprobe|Koop|Screenshots|Fern|Sammeltest")
BILDER = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".exr")
ZWISCHEN = ("Intermediate", "DerivedDataCache", "Saved/Logs", "Saved/Crashes", "Saved/ShaderDebugInfo", "Saved/StagedBuilds", "Saved/Cooked")
WAS = {"testbilder": "Testbilder", "zwischen": "Zwischenstände", "ablage": "Protokolle und Ablage"}


def groesse(*orte):
    orte = [str(o) for o in orte if o.is_dir() and not o.is_symlink()]
    if not orte:
        return 0
    p = subprocess.run(["nice", "-n", "15", "du", "-scxB1", "--", *orte], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    zeilen = p.stdout.split("\n")
    return int(zeilen[-2].split()[0]) if len(zeilen) > 1 else 0


def testbilder(projekt):
    saved = projekt / "Saved"
    if saved.is_symlink() or not saved.is_dir():
        return
    for ordner in saved.iterdir():
        if BILDORDNER.fullmatch(ordner.name) and ordner.is_dir() and not ordner.is_symlink():
            for wo, _, namen in os.walk(ordner):      # folgt Verknuepfungen nicht
                for n in namen:
                    datei = Path(wo) / n
                    if n.lower().endswith(BILDER) and not datei.is_symlink():
                        yield datei


def zwischen(projekt):
    if not any(projekt.glob("*.uproject")):
        return []
    return [o for o in (projekt / z for z in ZWISCHEN) if o.is_dir() and not o.is_symlink() and not o.parent.is_symlink()]


def beschaeftigt(projekt):
    """Laeuft gerade etwas mit diesem Projekt (Unreal, Uebersetzen, Packen)?"""
    pfad = re.compile(rf"/{re.escape(projekt.name)}(/|\s|$)")
    for p in Path("/proc").glob("[0-9]*"):
        try:
            zeile = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            continue
        if ("UnrealEditor" in zeile or "UnrealBuildTool" in zeile or "packen.sh" in zeile or "bauen.sh" in zeile) and pfad.search(zeile):
            return True
    return False


def desk(weg, daten=None, frist=8):
    """Fragt die Werkbank des Besitzers (eigenes.py); None, wenn er aus ist oder das nicht kennt."""
    adresse = eigenes.hole("desk_adresse")
    if not adresse:
        return None
    frage = urllib.request.Request(adresse + weg, json.dumps(daten).encode() if daten is not None else None, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(frage, timeout=frist) as a:
            return json.load(a)
    except urllib.error.HTTPError as e:
        try:
            return {"error": json.load(e).get("error") or f"Fehler {e.code}"}
        except (ValueError, AttributeError):
            return None
    except (OSError, ValueError):
        return None


class Speicher:
    def __init__(self, haus):
        self.haus, self.ablage, self.werkzeuge = Path(haus), eigenes.hole("ablage"), tuple(eigenes.hole("werkzeuge") or ())
        self._schloss, self._stand, self._laeuft = threading.Lock(), None, False

    def stand(self, neu=False):
        with self._schloss:
            if not self._laeuft and (neu or self._stand is None):
                self._laeuft, self._stand = True, {"projekte": {}, "drueben": None, "frei": None, "gesamt": None}
                threading.Thread(target=self._messe, daemon=True).start()
            s = self._stand
            return {"laeuft": self._laeuft, "frei": s["frei"], "gesamt": s["gesamt"], "drueben": s["drueben"],
                    "projekte": sorted(s["projekte"].values(), key=lambda p: -p["groesse"])}

    def ordner(self):
        return [o for ort in (self.haus, *(self.haus / "NeheNet" / d for d in DARIN)) if ort.is_dir() for o in ort.iterdir() if o.is_dir() and not o.is_symlink() and not o.name.startswith(".") and (o.name == self.ablage or not o.name.startswith("!"))]

    def _projekt(self, o):
        def bilder():
            n = 0
            for f in testbilder(o):
                try:
                    n += f.lstat().st_size
                except OSError:
                    pass
            return n
        art = "ablage" if o.name == self.ablage else "werkzeug" if o.name in self.werkzeuge else "projekt"
        gesamt, teile = groesse(*(x for x in o.iterdir() if x.name not in DARIN)) if o.name == "NeheNet" else groesse(o), {}
        if art == "ablage":
            teile = {"ablage": gesamt}
        elif art == "projekt":
            teile = {"testbilder": bilder(), "zwischen": groesse(*zwischen(o))}
        return {"name": o.name, "art": art, "groesse": gesamt, "weg": [{"was": w, "name": WAS[w], "groesse": g} for w, g in teile.items() if g > 1_000_000]}

    def _messe(self):
        try:
            platte = shutil.disk_usage(self.haus)
            self._stand.update(frei=platte.free, gesamt=platte.total)

            def eines(o):
                e = self._projekt(o)
                with self._schloss:
                    self._stand["projekte"][o.name] = e

            def drueben():
                self._stand["drueben"] = self._drueben()
            with ThreadPoolExecutor(4) as gruppe:
                for f in [gruppe.submit(drueben), *(gruppe.submit(eines, o) for o in self.ordner())]:
                    f.exception()
        finally:
            with self._schloss:
                self._laeuft = False

    @staticmethod
    def _drueben():
        a = desk("/api/rechner/ordner", frist=95)
        if not a or a.get("error") or "loeschbar" not in a:
            return {"da": False, "text": "Der zweite Rechner oder die Werkbank antwortet gerade nicht."}
        teile = lambda d: [{"name": n, "groesse": mb << 20} for n, mb in d.items()]
        return {"da": True, "text": None, "frei": a["frei_mb"] << 20, "loeschbar": teile(a["loeschbar"]), "werkzeuge": teile(a["werkzeuge"])}

    def loesche(self, name, was):
        if name == "drueben" and was == "loeschbar":
            a = desk("/api/rechner/leeren", {}, frist=600)
            if not a or a.get("error"):
                raise Fehler("drueben", (a or {}).get("error") or "Die Werkbank antwortet nicht.", "Später noch einmal versuchen.")
            self._stand["drueben"] = self._drueben()
            return a["mb"] << 20
        o = next((x for x in self.ordner() if x.name == name), None)
        if not o or was not in WAS or (o.name == self.ablage) != (was == "ablage"):
            raise Fehler("unbekannt", "Das gibt es hier nicht.")
        vorher = shutil.disk_usage(self.haus).free
        if was == "ablage":
            laeufe = desk("/api/laeufe", frist=20)
            if laeufe is None or laeufe.get("error") or any(a.get("status") == "running" for a in laeufe.get("auftraege", ())):
                raise Fehler("beschaeftigt", "Die Werkbank rechnet gerade oder antwortet nicht.", "Warten, bis nichts mehr läuft.")
            for d in o.iterdir():
                if d.is_dir() and not d.is_symlink():      # die Ordner bleiben, data/laeufe zeigt dorthin
                    for x in d.iterdir():
                        shutil.rmtree(x, ignore_errors=True) if x.is_dir() and not x.is_symlink() else x.unlink(missing_ok=True)
        else:
            if beschaeftigt(o):
                raise Fehler("beschaeftigt", f"Mit {name} wird gerade gearbeitet (Unreal, Übersetzen oder Packen).", "Erst beenden, dann löschen.")
            if was == "testbilder":
                for f in list(testbilder(o)):
                    f.unlink(missing_ok=True)
            else:
                for d in zwischen(o):
                    shutil.rmtree(d, ignore_errors=True)
        neu = self._projekt(o)
        with self._schloss:
            if self._stand:
                self._stand["projekte"][name] = neu
                self._stand["frei"] = shutil.disk_usage(self.haus).free
        return max(0, shutil.disk_usage(self.haus).free - vorher)
