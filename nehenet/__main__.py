"""python3 -m nehenet: Programm und Fenster starten."""

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request

from . import FASSUNG, ablage, beispiele, schnittstelle, text


NEUSTART = 75      # versteht starter.py: noch einmal starten, mit der neuen Fassung


def laeuft_schon(pfad):
    """Holt ein laufendes Nehe.net nach vorn."""
    try:
        zugang = ablage.lies_json(pfad)
        if not zugang:
            return False
        anfrage = urllib.request.Request(zugang["adresse"] + "/tun/nach_vorn", b"{}", {"X-Nehenet-Wort": zugang["wort"]})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(anfrage, timeout=3) as antwort:
            return json.load(antwort).get("ok", False)
    except (OSError, ValueError, KeyError):
        return False


def eigenes_qml(qml):
    """Kopie von qml6 unter dem Namen „nehenet“ (130 KB): KDE nimmt Name und Symbol des Fensters vom Namen des Programms, sonst steht dort „QML Runtime“."""
    echt, kopie = os.path.realpath(qml), ablage.zustand() / "nehenet"
    try:
        with open(echt, "rb") as f:
            inhalt = f.read(5_000_000)
        if not inhalt.startswith(b"\x7fELF"):      # ein Skript bleibt, was es ist
            return qml
        if not kopie.is_file() or kopie.read_bytes() != inhalt:
            ablage.schreib(kopie, inhalt, 0o755)
        return str(kopie)
    except OSError:
        return qml


def fenster(zugang):
    qml, datei = shutil.which("qml6") or shutil.which("qml"), ablage.PROGRAMM / "fenster" / "Haupt.qml"
    if not qml or not datei.is_file():
        print("Das Fenster fehlt." if qml else "Es fehlt qml6: sudo pacman -S qt6-declarative", file=sys.stderr)
        return None
    befehl = [eigenes_qml(qml), "--apptype", "widget", str(datei), "--", str(zugang)]
    return subprocess.Popen(befehl, env={**os.environ, "QML_XHR_ALLOW_FILE_READ": "1"})


def im_terminal():
    """Aus dem Startmenue ohne qml6: dieselbe Fassung noch einmal in einem Terminal oeffnen."""
    if terminal := shutil.which("konsole"):
        subprocess.Popen([terminal, "-e", sys.executable, "-m", "nehenet", "--text"], start_new_session=True)


def stand_der_dateien():
    """Aendert sich, sobald in fenster/ etwas gespeichert wird."""
    zeiten = {}
    for wurzel, _, namen in os.walk(ablage.PROGRAMM / "fenster"):
        for n in namen:
            if not n.startswith(".") and not n.endswith(("~", ".tmp", ".qmlc")):
                try:
                    zeiten[os.path.join(wurzel, n)] = os.stat(os.path.join(wurzel, n)).st_mtime_ns
                except FileNotFoundError:
                    pass
    return zeiten


def begleite(kern, zugang, neu_laden):
    """Haelt das Fenster offen, bis es geschlossen wird oder das Programm endet."""
    prozess = fenster(zugang)
    if not prozess:
        return 3
    dateien = stand_der_dateien() if neu_laden else None
    try:
        while not kern.ende.wait(0.3):
            if prozess.poll() is not None and not (neu_laden and prozess.returncode):
                return prozess.returncode      # bei --neu-laden darf ein Tippfehler im QML das Programm nicht beenden
            if neu_laden and (neu := stand_der_dateien()) != dateien:
                time.sleep(0.2)      # Editoren schreiben oft in zwei Zuegen
                dateien = stand_der_dateien() if neu else neu
                beende(prozess)
                prozess = fenster(zugang)
        return 0
    finally:
        beende(prozess)


def beende(prozess):
    if prozess.poll() is None:
        prozess.terminate()
        try:
            prozess.wait(3)
        except subprocess.TimeoutExpired:
            prozess.kill()
            prozess.wait()


def main():
    p = argparse.ArgumentParser(prog="nehenet", description=__doc__)
    p.add_argument("--version", action="version", version=FASSUNG)
    p.add_argument("--beispiel", metavar="LAGE", choices=beispiele.LAGEN, help=", ".join(beispiele.LAGEN))
    p.add_argument("--ohne-fenster", action="store_true")
    p.add_argument("--text", action="store_true", help="im Terminal bedienen statt im Fenster")
    p.add_argument("--neu-laden", action="store_true", help="Fenster neu starten, sobald in fenster/ etwas gespeichert wird")
    p.add_argument("--leitung", choices=("wache", "aufraeumen", "trennen"), help=argparse.SUPPRESS)      # leitung.py
    a = p.parse_args()

    if a.leitung:
        from . import leitung, tailscale
        ts = tailscale.Tailscale()
        leitung.bewache(ts) if a.leitung == "wache" else leitung.trenne(ts, a.leitung == "aufraeumen")
        return 0
    wort = secrets.token_urlsafe(24)
    if a.beispiel:
        kern, name = beispiele.Beispiel(a.beispiel, wort), f"beispiel-{os.getpid()}.json"
    else:
        name = "zugang.json"
        from .kern import Kern
        if laeuft_schon(ablage.lauf() / name):
            return 0
        kern = Kern(wort)
        kern.starte()
    server = schnittstelle.Server(kern).starte()
    zugang = schnittstelle.schreib_zugang(server, ablage.lauf(), name)
    ins_terminal = False
    print(zugang, flush=True)
    try:
        if a.ohne_fenster:
            kern.ende.wait()
        else:
            ergebnis = 3 if a.text else begleite(kern, zugang, a.neu_laden)
            if ergebnis == 3 and (a.text or text.geht()):      # kein qml6: im Terminal geht es trotzdem
                ergebnis = text.laufe(kern)
            ins_terminal = ergebnis == 3
            return NEUSTART if getattr(kern, "neustart", False) else ergebnis
    except KeyboardInterrupt:
        pass
    finally:
        zugang.unlink(missing_ok=True)
        kern.schliessen()
        server.shutdown()
        if ins_terminal:
            im_terminal()      # erst jetzt, sonst haelt sich das neue fuer das zweite
    return 0


def beginne():
    ergebnis = main()
    from . import selbst
    if ergebnis == NEUSTART and not selbst.programmordner():      # im Projektordner: gleich selbst noch einmal, mit dem jetzigen Stand der Dateien
        os.chdir(ablage.PROGRAMM)
        os.execv(sys.executable, [sys.executable, "-m", "nehenet", *sys.argv[1:]])
    if ergebnis == NEUSTART and not (ziel := selbst.zielordner()).samefile(selbst.programmordner()):      # umgezogen: von dort weiter, sonst startete starter.py die alte Fassung
        os.chdir(ziel)
        os.execv(sys.executable, [sys.executable, str(ziel / "starter.py"), *sys.argv[1:]])
    return ergebnis


if __name__ == "__main__":
    sys.exit(beginne())
