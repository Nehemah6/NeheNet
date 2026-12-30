#!/usr/bin/env python3
"""Nimmt ein fertig gepacktes Spiel als neue Fassung in Freigaben/ auf. Gibt nie frei; sehen kann sie nur der Besitzer.

  python3 nehenet/aufnehmen.py <Projekt>/nehenet.json [--fassung NAME] [--freigaben ORDNER]"""

import argparse
import datetime
import fnmatch
import hashlib
import os
import re
import shutil
import stat
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if not __package__:      # direkt aufgerufen
    sys.path[0] = str(Path(__file__).resolve().parent.parent)
    __package__ = "nehenet"

from nehenet import ablage, bestand, pruefen      # noqa: E402
from nehenet.fehler import Fehler      # noqa: E402

AB_DATEI = 8 * 1024 * 1024          # ab hier ein eigenes Paket, roh und verknuepft
BUENDEL = 64 * 1000 * 1000          # so viel kommt hoechstens in ein Buendel, damit ein Update klein bleibt


def lies_beschreibung(datei):
    datei = Path(datei).resolve()
    try:
        b = ablage.lies_json(datei)
    except ValueError as f:
        raise Fehler("beschreibung", f"{datei} ist kein gültiges JSON: {f}") from None
    if not isinstance(b, dict) or b.get("format") != 1:
        raise Fehler("beschreibung", f"{datei} fehlt oder hat nicht \"format\": 1.")
    pruefen.kennung(b.get("id"))
    fehlt = [n for n in ("name", "paket", "start") if not b.get(n)]
    if fehlt:
        raise Fehler("beschreibung", f"In {datei} fehlt: {', '.join(fehlt)}")
    return b, datei


def version(b, projekt):
    """Nummer des Spiels: „version“ in nehenet.json oder die erste Nummer x.y.z in „version_datei“. Fehlt sie, zeigt Nehe.net das Datum."""
    text = str(b.get("version") or "")
    if b.get("version_datei"):
        try:
            text = (Path(projekt) / b["version_datei"]).read_text(encoding="utf-8")
        except OSError:
            raise Fehler("version", f"Die Datei mit der Version fehlt: {b['version_datei']}") from None
        m = re.search(r"\d{1,4}(?:\.\d{1,6}){2}", text)
        text = m[0] if m else "?"
    if text and not pruefen.VERSION.fullmatch(text):
        raise Fehler("version", "Die Version muss aussehen wie 0.1.0.")
    return text or None


def sammle(ordner, ausser):
    """Alle gewoehnlichen Dateien, sortiert: [(relativer Pfad, Groesse, Zeit, Knoten, ausfuehrbar)]
    ausser: Muster auf den ganzen Pfad, ohne Schraegstrich auch auf den Dateinamen."""
    ordner, gefunden = Path(ordner).resolve(), []

    def scheitert(fehler):
        raise fehler
    for wurzel, unter, namen in os.walk(ordner, onerror=scheitert):
        for u in unter:
            if (Path(wurzel) / u).is_symlink():
                raise Fehler("verknuepfung", f"Verknüpfte Ordner gehen nicht: {Path(wurzel) / u}")
        for name in namen:
            voll = Path(wurzel) / name
            relativ = voll.relative_to(ordner).as_posix()
            if any(fnmatch.fnmatchcase(relativ, m) or ("/" not in m and fnmatch.fnmatchcase(name, m)) for m in ausser):
                continue
            if voll.is_symlink() and not voll.resolve().is_relative_to(ordner):
                raise Fehler("verknuepfung", f"Verknüpfung nach außen: {relativ}")
            s = voll.stat()
            if not stat.S_ISREG(s.st_mode):
                raise Fehler("keine_datei", f"Keine gewöhnliche Datei: {relativ}")
            gefunden.append((pruefen.pfad(relativ), s.st_size, s.st_mtime_ns, s.st_ino, bool(s.st_mode & 0o111)))
    return sorted(gefunden)


def buendle(kleine):
    """Teilt die kleinen Dateien nach Ordnern auf: ein Ordner, der passt, bleibt zusammen, sonst je Unterordner.
    So verschiebt eine geaenderte Datei nichts in anderen Buendeln."""
    def teile(vorn, liste):
        if sum(d["groesse"] for d in liste) <= BUENDEL:
            return [(vorn, liste)]
        unter, hier = {}, []
        for d in liste:
            rest = d["pfad"][len(vorn):]
            if "/" in rest:
                unter.setdefault(vorn + rest.split("/", 1)[0] + "/", []).append(d)
            else:
                hier.append(d)
        fertig, stapel, voll = [], [], 0
        for d in hier:
            if stapel and voll + d["groesse"] > BUENDEL:
                fertig.append((vorn, stapel))
                stapel, voll = [], 0
            stapel.append(d)
            voll += d["groesse"]
        if stapel:
            fertig.append((vorn, stapel))
        for name in sorted(unter):
            fertig += teile(name, unter[name])
        return fertig
    return teile("", kleine) if kleine else []


class _Mitrechner:
    """Reicht Geschriebenes durch und rechnet die Pruefsumme mit."""

    def __init__(self, ziel):
        self.ziel, self.h = ziel, hashlib.sha256()

    def write(self, daten):
        self.h.update(daten)
        return self.ziel.write(daten)


def schreib_buendel(ordner, dateien, ziel):
    """Unverdichtetes tar mit festen Zeiten, Rechten und Reihenfolge. Gibt die Pruefsumme zurueck."""
    with open(ziel, "wb") as roh:
        mit = _Mitrechner(roh)
        with tarfile.open(fileobj=mit, mode="w|", format=tarfile.PAX_FORMAT) as tar:
            for d in dateien:
                info = tarfile.TarInfo(d["pfad"])
                info.size, info.mode, info.mtime = d["groesse"], 0o755 if d["ausfuehrbar"] else 0o644, 0
                with open(ordner / d["pfad"], "rb") as f:
                    tar.addfile(info, f)
        roh.flush()
        os.fsync(roh.fileno())
    return mit.h.hexdigest()


def lege_ab(quelle, ziel, verknuepfen):
    """Harte Verknuepfung, wo es geht, sonst Kopie."""
    neben = ziel.with_name(".neu-" + ziel.name)
    neben.unlink(missing_ok=True)
    try:
        if not verknuepfen:
            raise OSError
        os.link(quelle, neben, follow_symlinks=True)
    except OSError:      # auch: anderes Dateisystem
        shutil.copy2(quelle, neben)
    os.replace(neben, ziel)


def nimm_auf(beschreibung, freigaben, fassung=None, sag=lambda text: None):
    """Gibt {"id", "fassung", "neu", "groesse", "neue_bytes", "weg", "warnungen"} zurueck."""
    b, datei = lies_beschreibung(beschreibung)
    projekt, kennung = datei.parent, b["id"]
    ordner = (projekt / b["paket"]).resolve()
    if not ordner.is_dir():
        raise Fehler("paket_fehlt", f"Der Paketordner fehlt: {ordner}", "Erst das Spiel packen.")
    if fassung:
        pruefen.fassungsname(fassung)
    halle = bestand.Bestand(freigaben)
    hier = halle.ordner / kennung
    for unter in ("pakete", "fassungen"):
        (hier / unter).mkdir(parents=True, exist_ok=True)
    with ablage.sperre(hier):
        return _nimm_auf(halle, hier, b, datei, projekt, ordner, fassung, sag)


def _nimm_auf(halle, hier, b, datei, projekt, ordner, fassung, sag):
    kennung, warnungen, neue_bytes = b["id"], [], 0
    z = halle.zwischen(kennung)
    alt, heile = z["dateien"], z["pakete"]
    gefunden = sammle(ordner, b.get("ausser") or [])

    def rechne(d):
        merk = alt.get(d[0])
        if merk and merk[:3] == list(d[1:4]):
            return merk[3], 0
        return pruefen.summe(ordner / d[0]), 1
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as gruppe:
        summen = list(gruppe.map(rechne, gefunden))
    sag(f"{len(gefunden)} Dateien, davon {sum(n for _, n in summen)} neu gerechnet")
    eintraege = [{"pfad": d[0], "groesse": d[1], "sha256": s, "ausfuehrbar": d[4]} for d, (s, _) in zip(gefunden, summen)]

    # Vorher nachsehen, ob jemand in schon Abgelegtes hineingeschrieben hat
    vorhanden = halle.fassungen(kennung)
    for f in vorhanden:
        kaputt = [s for s in halle.summen(f) if halle.paket(kennung, s).is_file() and not halle.heil(kennung, s, heile)]
        if kaputt:
            warnungen.append(f"Fassung {f['fassung']}: {len(kaputt)} Pakete sind unbrauchbar, weil in die gepackte Datei geschrieben wurde statt sie neu anzulegen")
            for s in kaputt:
                halle.paket(kennung, s).unlink()

    def merke(summe):
        s = halle.paket(kennung, summe).stat()
        heile[summe] = [s.st_size, s.st_mtime_ns]
        return s.st_size

    pakete, grosse = [], {}
    for d in eintraege:
        if d["groesse"] >= AB_DATEI:
            grosse.setdefault(d["sha256"], []).append(d)
    for summe, gleiche in grosse.items():
        if not halle.heil(kennung, summe, heile):
            lege_ab(ordner / gleiche[0]["pfad"], halle.paket(kennung, summe), True)
            neue_bytes += merke(summe)
        pakete.append({"sha256": summe, "groesse": gleiche[0]["groesse"], "art": "datei", "name": Path(gleiche[0]["pfad"]).stem, "dateien": gleiche})
    buendel = {}
    for vorn, dateien in buendle([d for d in eintraege if d["groesse"] < AB_DATEI]):
        schluessel = hashlib.sha256(repr([(d["pfad"], d["sha256"], d["ausfuehrbar"]) for d in dateien]).encode()).hexdigest()
        summe = z["buendel"].get(schluessel)
        if not summe or not halle.heil(kennung, summe, heile):
            neben = hier / "pakete" / ".neu-buendel"
            summe = schreib_buendel(ordner, dateien, neben)
            schon = halle.paket(kennung, summe).exists()
            os.replace(neben, halle.paket(kennung, summe))
            neue_bytes += 0 if schon else merke(summe)
        buendel[schluessel] = summe
        pakete.append({"sha256": summe, "groesse": merke(summe), "art": "buendel", "name": vorn.rstrip("/").rsplit("/", 1)[-1] or "Kleine Dateien", "dateien": dateien})

    # Hat sich waehrend des Rechnens etwas geaendert, waere die Fassung falsch
    if sammle(ordner, b.get("ausser") or []) != gefunden:
        raise Fehler("veraendert", "Der Paketordner wurde währenddessen verändert.", "Warten, bis das Packen fertig ist, dann noch einmal.")

    erstellt = datetime.datetime.now().replace(microsecond=0)
    liste = {"format": 1, "id": kennung, "name": b["name"], "version": version(b, projekt), "fassung": fassung or erstellt.strftime("%Y%m%d%H%M"), "erstellt": erstellt.isoformat(),
             "start": b["start"], "startmenue": b.get("startmenue") or {}, "farbe": b.get("farbe"), "spielstaende": b.get("spielstaende"), "neu": "",
             "bild": None, "symbol": None, "groesse": sum(d["groesse"] for d in eintraege), "pakete": pakete}
    for art in ("bild", "symbol"):
        if b.get(art) and not (projekt / b[art]).is_file():
            warnungen.append(f"{art} fehlt: {b[art]}")
        elif b.get(art):
            liste[art] = pruefen.summe(projekt / b[art])
            if not halle.heil(kennung, liste[art], heile):
                lege_ab(projekt / b[art], halle.paket(kennung, liste[art]), False)
                merke(liste[art])
    pruefen.fassung(liste)
    warnungen += [f"{p['name']} ist mit {pruefen.lesbar(p['groesse'])} sehr groß, besser in Stücke um 250 MB teilen" for p in pakete if p["groesse"] > 600e6]
    ablage.schreib_json(hier / "projekt.json", {"datei": str(datei)}, 0o600)

    def inhalt(f):
        return {k: v for k, v in f.items() if k not in ("fassung", "erstellt", "neu")}
    neu = not (vorhanden and inhalt(vorhanden[0]) == inhalt(liste) and fassung in (None, vorhanden[0]["fassung"]))
    if neu:
        namen, grund, n = {f["fassung"] for f in vorhanden}, liste["fassung"], 2
        if fassung in namen:
            raise Fehler("fassung_da", f"Die Fassung {fassung} gibt es schon, mit anderem Inhalt.", "Einen anderen Namen nehmen.")
        while liste["fassung"] in namen:
            liste["fassung"], n = f"{grund}-{n}", n + 1
        ablage.schreib_json(hier / "fassungen" / f"{liste['fassung']}.json", liste)
    else:
        liste = vorhanden[0]
    weg = halle.aufraeumen(kennung)
    halle.merke_zwischen(kennung, {
        "dateien": {d[0]: [*d[1:4], s] for d, (s, _) in zip(gefunden, summen)}, "buendel": buendel,
        "pakete": {s: m for s, m in heile.items() if halle.paket(kennung, s).is_file()}})
    return {"id": kennung, "fassung": liste["fassung"], "neu": neu, "groesse": liste["groesse"], "neue_bytes": neue_bytes, "weg": weg, "warnungen": warnungen}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("beschreibung")
    p.add_argument("--fassung")
    p.add_argument("--freigaben", default=os.environ.get("NEHENET_FREIGABEN") or ablage.PROGRAMM / "Freigaben")
    a = p.parse_args()
    try:
        e = nimm_auf(a.beschreibung, a.freigaben, a.fassung, lambda t: print("Nehe.net:", t))
    except (Fehler, OSError) as f:
        print(f"Nehe.net: {f}" + (f" {f.schritt}" if getattr(f, "schritt", None) else ""), file=sys.stderr)
        return 1
    for w in e["warnungen"]:
        print("Nehe.net: Achtung:", w)
    print(f"Nehe.net: {e['id']} {e['fassung']} " + ("aufgenommen, nur für dich" if e["neu"] else "ist unverändert, keine neue Fassung")
          + f" ({pruefen.lesbar(e['groesse'])}, davon neu {pruefen.lesbar(e['neue_bytes']) if e['neue_bytes'] else 'nichts'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
