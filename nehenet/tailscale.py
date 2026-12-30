"""Duenner Umgang mit dem Programm tailscale. Jeder Aufruf hat eine Frist, nichts haengt stumm.
Hier wird nur gelesen; was etwas aendert, steht in verbinden.py und laeuft ueber als_root()."""

import datetime
import getpass
import json
import os
import re
import shutil
import subprocess

from .fehler import Fehler


class Tailscale:
    def __init__(self, programm=None, pkexec=None):
        self.programm = programm or os.environ.get("NEHENET_TAILSCALE") or "tailscale"
        self.pkexec = pkexec or os.environ.get("NEHENET_PKEXEC") or "pkexec"

    def ort(self):
        return shutil.which(self.programm)

    def rufe(self, *worte, frist=6):
        ort = self.ort()
        if not ort:
            raise Fehler("tailscale_fehlt", "Tailscale ist nicht installiert.", "Auf „Installieren“ klicken.")
        try:
            return subprocess.run([ort, *worte], capture_output=True, text=True, errors="replace", timeout=frist, stdin=subprocess.DEVNULL,
                                  env={**os.environ, "LC_ALL": "C"})
        except subprocess.TimeoutExpired:
            raise Fehler("tailscale_haengt", f"Tailscale antwortet nicht (nach {frist} Sekunden).", "Rechner neu starten, dann erneut versuchen.") from None

    def fassung(self):
        try:
            return self.rufe("version", frist=4).stdout.split("\n")[0].strip() or None
        except Fehler:
            return None

    def stand(self):
        """Das JSON von „tailscale status“. Laeuft der Dienst nicht, kommt Fehler „dienst_aus“."""
        e = self.rufe("status", "--json")
        try:
            return json.loads(e.stdout)
        except ValueError:
            raise Fehler("dienst_aus", "Der Hintergrunddienst von Tailscale läuft nicht.", "Auf „Einschalten“ klicken.") from None

    def adresse(self, name):
        """IPv4 eines Rechners im Netz, auch ohne Namensaufloesung des Systems."""
        e = self.rufe("ip", "-4", name.split(":")[0])
        zeile = e.stdout.strip().split("\n")[0]
        return zeile if e.returncode == 0 and ist_tailscale(zeile) else None

    def wer(self, adresse):
        """Welches Geraet hinter einer Adresse steckt, oder None."""
        try:
            e = self.rufe("whois", "--json", adresse, frist=5)
            knoten = json.loads(e.stdout)["Node"] if e.returncode == 0 else {}
        except (Fehler, ValueError, KeyError, OSError):
            return None
        if not knoten.get("StableID"):
            return None
        name = knoten.get("ComputedName") or (knoten.get("Name") or "").split(".")[0] or "Gerät"
        return {"id": knoten["StableID"], "name": name, "kennzeichen": knoten.get("Tags") or []}

    def als_root(self, befehl, frist=120):
        """Ueber das Passwortfenster des Systems."""
        if not shutil.which(self.pkexec):
            raise Fehler("pkexec_fehlt", "Das Passwortfenster des Systems (polkit) fehlt.", "Im Terminal: sudo pacman -S polkit")
        try:
            e = subprocess.run([self.pkexec, *befehl], capture_output=True, text=True, errors="replace", timeout=frist, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            raise Fehler("frist", "Das hat zu lange gedauert.", "Erneut versuchen; das Passwortfenster kann hinter anderen Fenstern liegen.") from None
        if e.returncode in (126, 127):
            if noch := passwort_gesperrt():
                raise Fehler("passwort_gesperrt", "Das System nimmt gerade kein Passwort an, auch nicht das richtige: Es gab zu viele falsche Versuche.", f"Etwa {noch} Minuten warten oder den Rechner neu starten, dann noch einmal.")
            raise Fehler("passwort_abgebrochen", "Ohne das Passwort deines Rechners geht dieser Schritt nicht.", "Noch einmal klicken und das Passwort eingeben.")
        return e


def passwort_gesperrt(datei="/etc/security/faillock.conf"):
    """Nach drei falschen Passwoertern sperrt pam_faillock den Benutzer fuer 10 Minuten und sagt es nirgends. Minuten bis zum Ende oder None."""
    grenzen = {"deny": 3, "unlock_time": 600}
    try:
        with open(datei, encoding="utf-8") as f:
            grenzen |= {n: int(w) for n, w in re.findall(r"^\s*(deny|unlock_time)\s*=\s*(\d+)", f.read(), re.M)}
    except OSError:
        pass
    try:
        text = subprocess.run(["faillock", "--user", getpass.getuser()], capture_output=True, text=True, errors="replace", timeout=3, stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C"}).stdout
        falsche = [datetime.datetime.fromisoformat(z) for z in re.findall(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) .*\bV\s*$", text, re.M)]
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not grenzen["deny"] or len(falsche) < grenzen["deny"]:
        return None
    rest = grenzen["unlock_time"] - (datetime.datetime.now() - max(falsche)).total_seconds()
    return max(1, round(rest / 60 + 0.5)) if rest > 0 else None


def ist_tailscale(adresse):
    """100.64.0.0/10"""
    teile = adresse.split(".")
    return len(teile) == 4 and all(t.isdigit() and int(t) < 256 for t in teile) and teile[0] == "100" and 64 <= int(teile[1]) < 128
