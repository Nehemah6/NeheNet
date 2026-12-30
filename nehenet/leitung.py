"""Die Leitung (Tailscale) ist nur an, solange Nehe.net laeuft. Nie „logout“: „down“ behaelt die Anmeldung.

Merkzettel zustand()/leitung.json: {"pid", "beginn", "zurueck"}. Es gibt ihn nur, solange Nehe.net eine Leitung offen haelt;
getrennt wird nur, was dort steht. „zurueck“ ist das eigene Netz, das vorher an war. Fuer Absturz, Abmelden und hartes
Ausschalten raeumen ein Waechter (eigener Prozess) und eine systemd-Einheit des Benutzers auf:
  python3 -m nehenet --leitung wache | aufraeumen | trennen"""

import fcntl
import os
import shutil
import subprocess
import sys
import time

from . import ablage, protokoll, spiele, verbinden
from .fehler import Fehler

EINHEIT = "nehenet-leitung.service"


def _merkzettel():
    return ablage.zustand() / "leitung.json"


def lies():
    try:
        return ablage.lies_json(_merkzettel())
    except ValueError:
        return {}


def _lebt(merk):
    return bool(merk.get("beginn")) and spiele.beginn(merk.get("pid")) == merk["beginn"]


def merke(zurueck=None):
    """Dieses Programm haelt die Leitung offen."""
    ich, alt = os.getpid(), lies() or {}
    neu = {"pid": ich, "beginn": spiele.beginn(ich), "zurueck": zurueck or alt.get("zurueck")}
    if neu != alt:
        ablage.schreib_json(_merkzettel(), neu, 0o600)


def vergiss():
    _merkzettel().unlink(missing_ok=True)


def _profile(ts):
    return verbinden.profile(ts.rufe("switch", "--list").stdout)


def _befehl(ts, *worte, frist=40):
    e = ts.rufe(*worte, frist=frist)
    if e.returncode:
        protokoll.sag(f"tailscale {worte[0]}: {(e.stdout + e.stderr).strip()[-300:]}", "fehler")
        raise Fehler("leitung", "Die Verbindung ließ sich nicht schalten.", "Oben auf das Verbindungszeichen klicken und erneut versuchen.")


def oeffne(ts, profil=None):
    """Ohne Passwort, sobald der Benutzer als Bediener eingetragen ist. profil: Netz von Nehe.net, None am Hauptrechner."""
    lage = ts.stand().get("BackendState")
    aktiv = next((k for k, an in _profile(ts) if an), None) if profil else None
    zurueck = aktiv if profil and aktiv != profil and lage == "Running" else None
    if profil and aktiv != profil:
        _befehl(ts, "switch", profil)
        lage = ts.stand().get("BackendState")
    merke(zurueck)
    if lage == "Stopped":
        _befehl(ts, "up")


def trenne(ts, nur_verwaist=False):
    """Schaltet ab, was Nehe.net offen hielt, und stellt das vorige eigene Netz wieder her."""
    merk = lies()
    if merk is None or (nur_verwaist and _lebt(merk)):
        return False
    try:
        _befehl(ts, "down", frist=15)
        if merk.get("zurueck"):
            _befehl(ts, "switch", merk["zurueck"], frist=20)
    except Fehler as f:
        protokoll.fehler("Leitung trennen", f)
        return False
    vergiss()
    protokoll.sag("Leitung getrennt")
    return True


def bewache(ts, pause=3, geduld=8):
    """Laeuft neben Nehe.net und trennt, wenn es weg ist. geduld: Zeit fuer einen Neustart mit neuer Fassung."""
    with open(ablage.lauf() / "wache.sperre", "w") as sperre:
        for versuch in range(6):      # nach einem Neustart wacht der vorige noch: einer genuegt. Warten, falls er gerade aufhoert
            try:
                fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return _wache(ts, pause, geduld)
            except BlockingIOError:
                time.sleep(geduld / 2)


def _wache(ts, pause, geduld):
    """Endet von selbst: beim normalen Schliessen, weil der Merkzettel weg ist, sonst nach dem Trennen, spaetestens nach zehn Versuchen."""
    versuche = 0
    while (merk := lies()) is not None:
        if not _lebt(merk):
            time.sleep(geduld)
            merk = lies()
            if merk is None:
                return
            if not _lebt(merk):
                versuche += 1
                if trenne(ts, True) or versuche >= 10:      # den Rest raeumt der naechste Start oder die systemd-Einheit auf
                    return
        time.sleep(pause)


def starte_waechter():
    """Mit dieser Fassung, nicht ueber starter.py: der hielte eine neue Fassung sonst fuer gescheitert, solange ihr Fenster noch nicht da ist."""
    subprocess.Popen([sys.executable, "-m", "nehenet", "--leitung", "wache"], cwd=ablage.PROGRAMM, env={**os.environ, "PYTHONPATH": str(ablage.PROGRAMM), "PYTHONDONTWRITEBYTECODE": "1"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def einheit(startbefehl):
    def wort(w):
        return '"' + str(w).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%").replace("$", "$$") + '"'
    befehl = " ".join(wort(w) for w in startbefehl)
    return f"""[Unit]
Description=Nehe.net: Verbindung nur, solange Nehe.net laeuft

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart={befehl} --leitung aufraeumen
ExecStop={befehl} --leitung trennen

[Install]
WantedBy=default.target
"""


def richte_einheit_ein(startbefehl):
    """Raeumt beim Anmelden auf und trennt beim Abmelden. Fehlt systemd, bleibt der Waechter."""
    ort = ablage.konfig().parent / "systemd" / "user" / EINHEIT
    inhalt = einheit(startbefehl)
    try:
        if ort.read_text(encoding="utf-8") == inhalt:
            return
    except OSError:
        pass
    ablage.schreib(ort, inhalt)
    if shutil.which("systemctl") and not os.environ.get("NEHENET_KONFIG"):
        for worte in (("daemon-reload",), ("enable", "--now", EINHEIT)):
            subprocess.run(["systemctl", "--user", *worte], capture_output=True, timeout=20)


def entferne_einheit():
    ort = ablage.konfig().parent / "systemd" / "user" / EINHEIT
    if ort.is_file():
        if shutil.which("systemctl") and not os.environ.get("NEHENET_KONFIG"):
            subprocess.run(["systemctl", "--user", "disable", EINHEIT], capture_output=True, timeout=20)
        ort.unlink()
