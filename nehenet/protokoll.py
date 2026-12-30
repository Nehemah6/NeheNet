"""Kleines Protokoll fuer den Bericht. Schluessel, Adressen und Namen gehen schon beim Schreiben heraus."""

import collections
import datetime
import getpass
import os
import platform
import re
import threading
import traceback
from pathlib import Path

from . import ablage

HOECHSTENS = 300 * 1000
_wache = threading.Lock()
_geheim = set()             # Woerter dieses Laufs: Rechnernamen, Konten
letzte = collections.deque(maxlen=60)

_MUSTER = [
    (re.compile(r"tskey-[\w-]+", re.I), "<Schlüssel>"),
    (re.compile(r"\bk[A-Za-z0-9]{6,20}CNTRL\b"), "<Schlüssel>"),
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)*"), "<Konto>"),
    (re.compile(r"\b[\w-]+(\.[\w-]+)*\.ts\.net\b\.?", re.I), "<Rechner>"),
    (re.compile(r"\b[\w-]+\.beta\.tailscale\.net\b", re.I), "<Rechner>"),
    (re.compile(r"(?<![\w.])\d{1,3}(\.\d{1,3}){3}(?![\w.])"), "<Adresse>"),
    (re.compile(r"(?<![\w:])(?=[0-9a-f:]*:[0-9a-f:]*:)[0-9a-f:]*[0-9a-f][0-9a-f:]*(%\w+)?(?![\w:])", re.I), "<Adresse>"),
    (re.compile(r"\b(nodekey|mkey|discokey|privkey):[0-9a-f]+", re.I), "<Schlüssel>"),
    (re.compile(r"/(home|Users)/[^/\s\"']+"), "~"),
    (re.compile(r"/run/media/[^/\s\"']+"), "/run/media/<Benutzer>"),
]


def verbirg(*woerter):
    """Merkt Namen, die in keinem Bericht stehen duerfen."""
    for w in woerter:
        if w and len(w) >= 2 and w.lower() not in ("localhost", "nehe.net", "nehenet", "linux", "tailscale"):
            _geheim.add(w)


def _eigene():
    """Benutzer- und Rechnername dieses Rechners, auch der volle Name."""
    namen = {platform.node(), platform.node().split(".")[0], Path.home().name}
    try:
        namen.add(getpass.getuser())
        import pwd
        voll = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0]
        namen |= {voll, *voll.split()}
    except (KeyError, OSError, ImportError):
        pass
    return {n for n in namen if len(n) >= 2 and n.lower() not in ("localhost", "root")}


def saeubere(text):
    # Uhrzeiten sehen aus wie IPv6, darum vorher schuetzen
    text = re.sub(r"\b(\d\d):(\d\d):(\d\d)\b", "\\1\x01\\2\x01\\3", str(text))
    heim = str(Path.home())
    text = text.replace(heim, "~")
    for muster, statt in _MUSTER:
        text = muster.sub(statt, text)
    for wort in sorted(_geheim | _eigene(), key=len, reverse=True):
        text = re.sub(rf"(?<![A-Za-z0-9]){re.escape(wort)}(?![A-Za-z0-9])", "<Name>", text, flags=re.I)
    return text.replace("\x01", ":")


def sag(text, art="info"):
    zeile = f"{datetime.datetime.now():%m-%d %H:%M:%S} {art}: {saeubere(text)}".replace("\n", " | ")
    with _wache:
        letzte.append(zeile)
        try:
            datei = ablage.zustand() / "protokoll.txt"
            datei.parent.mkdir(parents=True, exist_ok=True)
            if datei.exists() and datei.stat().st_size > HOECHSTENS:
                os.replace(datei, datei.with_suffix(".alt.txt"))
            with open(datei, "a", encoding="utf-8") as f:
                f.write(zeile + "\n")
        except OSError:
            pass


def fehler(wobei, f):
    code = getattr(f, "code", None)
    if code:
        sag(f"{wobei}: [{code}] {f}", "fehler")
    else:
        ort = traceback.extract_tb(f.__traceback__)[-1:] if f.__traceback__ else []
        sag(f"{wobei}: {type(f).__name__}: {f}" + "".join(f" ({Path(o.filename).name}:{o.lineno})" for o in ort), "fehler")


def zeilen(anzahl=200):
    try:
        return (ablage.zustand() / "protokoll.txt").read_text(encoding="utf-8").splitlines()[-anzahl:]
    except OSError:
        return list(letzte)
