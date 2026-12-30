"""Strenge Pruefung von Namen, Pfaden und Paketlisten, beim Aufnehmen wie beim Laden, dazu Pruefsummen."""

import hashlib
import re
import shutil
from pathlib import Path

from .fehler import Angehalten, Fehler

KENNUNG = re.compile(r"[a-z0-9][a-z0-9_-]{0,40}")
FASSUNG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")
SUMME = re.compile(r"[0-9a-f]{64}")
VERSION = re.compile(r"\d{1,4}(\.\d{1,6}){1,2}")
FARBE = re.compile(r"#[0-9a-fA-F]{6}")
EIGEN = ".nehenet"      # Unterordner im Spiel fuer Liste und Halbgeladenes
BLOCK = 1024 * 1024


def _falsch(was):
    return Fehler("liste_falsch", f"Die Paketliste ist nicht in Ordnung: {was}", "Dem Gastgeber Bescheid geben, es wurde nichts verändert.")


def kennung(wert):
    if not isinstance(wert, str) or not KENNUNG.fullmatch(wert):
        raise _falsch("ungültige Kennung")
    return wert


def fassungsname(wert):
    if not isinstance(wert, str) or not FASSUNG.fullmatch(wert):
        raise _falsch("ungültiger Fassungsname")
    return wert


def pfad(wert):
    """Nur einfache Pfade nach unten: relativ, ohne .., ohne Steuerzeichen, auch unter Windows harmlos."""
    if not isinstance(wert, str) or not wert or len(wert.encode("utf-8", "replace")) > 1000:
        raise _falsch("leerer oder zu langer Pfad")
    if any(ord(z) < 32 or ord(z) == 127 or 0xD800 <= ord(z) < 0xE000 for z in wert) or "\\" in wert or ":" in wert:
        raise _falsch("Pfad mit unerlaubten Zeichen")
    teile = wert.split("/")
    if any(t in ("", ".", "..") for t in teile) or teile[0].lower() == EIGEN:
        raise _falsch(f"unerlaubter Pfad {wert!r}")
    return wert


def _zahl(wert):
    if type(wert) is not int or not 0 <= wert < 2 ** 50:
        raise _falsch("ungültige Größe")
    return wert


def _summe(wert):
    if not isinstance(wert, str) or not SUMME.fullmatch(wert):
        raise _falsch("ungültige Prüfsumme")
    return wert


def fassung(liste, erwartet=None):
    """Prueft eine ganze Paketliste und gibt sie zurueck. Alles, was von aussen kommt, geht hier durch."""
    if not isinstance(liste, dict) or liste.get("format") != 1:
        raise Fehler("format", "Diese Fassung braucht ein neueres Nehe.net.", "Nehe.net schließen und neu öffnen, es holt sich dann selbst.")
    if kennung(liste.get("id")) != (erwartet or liste["id"]):
        raise _falsch("anderes Spiel")
    fassungsname(liste.get("fassung"))
    if not isinstance(liste.get("name"), str) or not 0 < len(liste["name"]) <= 100 or any(ord(z) < 32 for z in liste["name"]):
        raise _falsch("ungültiger Name")
    if liste.get("farbe") is not None and not (isinstance(liste["farbe"], str) and FARBE.fullmatch(liste["farbe"])):
        raise _falsch("ungültige Farbe")
    if liste.get("version") is not None and not (isinstance(liste["version"], str) and VERSION.fullmatch(liste["version"])):
        raise _falsch("ungültige Version")
    for art in ("bild", "symbol"):
        if liste.get(art) is not None:
            _summe(liste[art])
    _zahl(liste.get("groesse"))
    pakete, gesehen = liste.get("pakete"), {}
    if not isinstance(pakete, list):
        raise _falsch("keine Pakete")
    summen = set()
    for p in pakete:
        if not isinstance(p, dict) or p.get("art") not in ("datei", "buendel") or not isinstance(p.get("dateien"), list) or not p["dateien"]:
            raise _falsch("unbekannte Paketart")
        if _summe(p.get("sha256")) in summen:
            raise _falsch("Paket doppelt")
        summen.add(p["sha256"])
        _zahl(p.get("groesse"))
        if not isinstance(p.get("name"), str):
            raise _falsch("Paket ohne Namen")
        for d in p["dateien"]:
            if not isinstance(d, dict):
                raise _falsch("ungültiger Dateieintrag")
            ziel = pfad(d.get("pfad"))
            _zahl(d.get("groesse"))
            _summe(d.get("sha256"))
            if ziel in gesehen:
                raise _falsch(f"{ziel!r} steht doppelt darin")
            gesehen[ziel] = d
            if p["art"] == "datei" and (d["sha256"], d["groesse"]) != (p["sha256"], p["groesse"]):
                raise _falsch(f"{ziel!r} passt nicht zum Paket")
    for ziel in gesehen:
        oben = ziel
        while "/" in oben:
            oben = oben.rsplit("/", 1)[0]
            if oben in gesehen:
                raise _falsch(f"{oben!r} ist Datei und Ordner zugleich")
    start = liste.get("start")
    if not isinstance(start, list) or not start or not all(isinstance(t, str) and "\0" not in t for t in start) or start[0] not in gesehen:
        raise _falsch("das Startprogramm fehlt")
    menue = liste.setdefault("startmenue", {})
    if not isinstance(menue, dict) or (menue.get("symbol") is not None and menue["symbol"] not in gesehen):
        raise _falsch("das Symbol fürs Startmenü fehlt")
    return liste


def dateien(liste):
    """Pfad -> Eintrag ueber alle Pakete."""
    return {d["pfad"]: d for p in (liste or {}).get("pakete", []) for d in p["dateien"]}


def im_ordner(wurzel, relativ):
    """Voller Pfad; haelt an, wenn unterwegs eine Verknuepfung aus dem Spielordner hinausfuehrt."""
    ziel = Path(wurzel)
    teile = pfad(relativ).split("/")
    for teil in teile[:-1]:
        ziel = ziel / teil
        if ziel.is_symlink():
            raise Fehler("verknuepfung", f"Im Spielordner führt eine Verknüpfung nach außen: {relativ}", "Die Verknüpfung entfernen und reparieren.")
    return ziel / teile[-1]


def summe(datei, halt=None, gelesen=None):
    """Pruefsumme einer Datei; halt ist ein threading.Event, gelesen bekommt jede Blockgroesse."""
    h = hashlib.sha256()
    with open(datei, "rb", buffering=0) as f:
        puffer = memoryview(bytearray(BLOCK))
        while n := f.readinto(puffer):
            if halt is not None and halt.is_set():
                raise Angehalten
            h.update(puffer[:n])
            if gelesen:
                gelesen(n)
    return h.hexdigest()


def platz(ordner):
    """(frei, gesamt) dort, wo der Ordner liegt oder liegen wird."""
    ordner = Path(ordner)
    while not ordner.exists():
        ordner = ordner.parent
    s = shutil.disk_usage(ordner)
    return s.free, s.total


def lesbar(bytes_):
    for teiler, einheit in ((1000 ** 4, "TB"), (1000 ** 3, "GB"), (1000 ** 2, "MB")):
        if bytes_ >= teiler:
            return f"{bytes_ / teiler:.1f} {einheit}".replace(".", ",")
    return f"{max(1, bytes_ // 1000)} kB"
