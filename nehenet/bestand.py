"""Der Ordner Freigaben/: was darin liegt, was freigegeben ist, wer was sieht. Lesen und kleine Bausteine;
die Handgriffe des Besitzers stehen in freigeben.py.

Freigaben/<id>/pakete/<sha256>  fassungen/<fassung>.json  aktuell (Name der freigegebenen)  zwischen.json  projekt.json
Freigaben/personen.json  unbekannt.json  besitzer.json"""

import os
import time
from pathlib import Path

from . import ablage, eigenes, pruefen, werkstatt
from .fehler import Fehler


def suche_ordner(einstellungen=None):
    """Freigaben/ dieses Rechners oder None. Gueltig nur mit Besitzerdatei."""
    orte = [os.environ.get("NEHENET_FREIGABEN")]
    if not orte[0]:
        orte = [einstellungen and einstellungen.hole("freigaben"), ablage.PROGRAMM / "Freigaben", (eigenes.pfad("haupthaus") or ablage.PROGRAMM) / "Freigaben"]
    for ort in orte:
        if ort and (Path(ort) / "besitzer.json").is_file():
            return Path(ort)
    return None


class Bestand:
    def __init__(self, ordner):
        self.ordner, self._werkbank = Path(ordner), (0, {})

    # Spiele und Fassungen
    def spiele(self):
        if not self.ordner.is_dir():
            return []
        return sorted(o.name for o in self.ordner.iterdir() if pruefen.KENNUNG.fullmatch(o.name) and any((o / "fassungen").glob("[!.]*.json")))

    def spiel(self, kennung):
        if not isinstance(kennung, str) or not pruefen.KENNUNG.fullmatch(kennung) or not (self.ordner / kennung / "fassungen").is_dir():
            raise Fehler("spiel_unbekannt", "Dieses Spiel gibt es hier nicht.")
        return self.ordner / kennung

    def lies(self, kennung, fassung):
        pruefen.fassungsname(fassung)
        liste = ablage.lies_json(self.spiel(kennung) / "fassungen" / f"{fassung}.json")
        if liste is None:
            raise Fehler("fassung_unbekannt", "Diese Fassung gibt es nicht mehr.")
        return liste

    def fassungen(self, kennung):
        """Alle Listen, neueste zuerst."""
        listen = [ablage.lies_json(d) for d in (self.spiel(kennung) / "fassungen").glob("[!.]*.json")]
        return sorted((x for x in listen if x), key=lambda x: (x["erstellt"], x["fassung"]), reverse=True)

    def aktuell(self, kennung):
        """Name der freigegebenen Fassung oder None."""
        try:
            name = (self.ordner / kennung / "aktuell").read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return None
        return name if name and (self.ordner / kennung / "fassungen" / f"{name}.json").is_file() else None

    @staticmethod
    def summen(liste):
        """Alles, was unter pakete/ zu einer Fassung gehoert, auch Bild und Symbol."""
        return {p["sha256"] for p in liste["pakete"]} | {liste[a] for a in ("bild", "symbol") if liste.get(a)}

    # Pakete
    def paket(self, kennung, summe):
        return self.ordner / kennung / "pakete" / summe

    def heil(self, kennung, summe, merk):
        """Liegt das Paket unveraendert da? Nachgerechnet wird nur, wenn Groesse oder Zeit nicht mehr stimmen
        (jemand hat in die gepackte Datei geschrieben, die hier nur verknuepft ist)."""
        datei = self.paket(kennung, summe)
        try:
            s = datei.stat()
        except FileNotFoundError:
            return False
        if merk.get(summe) == [s.st_size, s.st_mtime_ns]:
            return True
        if pruefen.summe(datei) != summe:
            return False
        merk[summe] = [s.st_size, s.st_mtime_ns]
        return True

    def zwischen(self, kennung):
        """Zwischenspeicher der Pruefsummen; geht er verloren, wird nur neu gerechnet."""
        try:
            z = ablage.lies_json(self.ordner / kennung / "zwischen.json", {}) or {}
        except ValueError:
            z = {}
        return {"dateien": z.get("dateien", {}), "buendel": z.get("buendel", {}), "pakete": z.get("pakete", {})}

    def merke_zwischen(self, kennung, z):
        ablage.schreib_json(self.ordner / kennung / "zwischen.json", z)

    def vollstaendig(self, kennung, liste, genau=False):
        if not genau:
            return all(self.paket(kennung, s).is_file() for s in self.summen(liste))
        z = self.zwischen(kennung)
        gut = all([self.heil(kennung, s, z["pakete"]) for s in self.summen(liste)])
        self.merke_zwischen(kennung, z)
        return gut

    def aufraeumen(self, kennung):
        """Nur die neueste Fassung bleibt, dazu die freigegebene. Danach gehen die Pakete,
        die keine Fassung mehr braucht. Ist eine Liste unlesbar, bricht das vorher ab und loescht nichts."""
        with ablage.sperre(self.spiel(kennung)):
            alle = self.fassungen(kennung)
            bleibt = {f["fassung"] for f in alle[:1]} | {self.aktuell(kennung)}
            gebraucht = set().union(*(self.summen(f) for f in alle if f["fassung"] in bleibt))
            weg = [f["fassung"] for f in alle if f["fassung"] not in bleibt]
            for name in weg:
                (self.ordner / kennung / "fassungen" / f"{name}.json").unlink()
            for datei in list((self.ordner / kennung / "pakete").iterdir()):
                if datei.name not in gebraucht and (pruefen.SUMME.fullmatch(datei.name) or datei.name.startswith(".neu-")):
                    datei.unlink()
            return weg

    # Personen
    def personen(self):
        return ablage.lies_json(self.ordner / "personen.json", {"personen": []})["personen"]

    def person_von(self, geraet):
        return next((p for p in self.personen() if any(g["id"] == geraet for g in p["geraete"])), None)

    def unbekannte(self, ausgeblendet=False):
        bekannt = {g["id"] for p in self.personen() for g in p["geraete"]}
        return [u for u in ablage.lies_json(self.ordner / "unbekannt.json", []) if u["id"] not in bekannt and bool(u.get("aus")) == ausgeblendet]

    def werkbank(self):
        """{id: Datei}: Projekte in Spiele/ und Tools/ oder neben NeheNet ohne gepackte Fassung (mit nehenet.json oder nur *.uproject), dazu Apps ohne Spiel. Nur fuer den Besitzer."""
        if self._werkbank[0] > time.monotonic():
            return self._werkbank[1]
        aus = self._suche_werkbank()
        self._werkbank = (time.monotonic() + 3, aus)
        return aus

    def vergiss_werkbank(self):
        self._werkbank = (0, {})

    def _suche_werkbank(self):
        haus, aus = self.ordner.resolve().parent, {}
        if not (haus / "nehenet").is_dir():
            return aus
        def projekte(name):                    # Spiele liegen in Spiele/, Werkzeuge in Tools/
            return [d for ort in (haus / "Spiele", haus / "Tools", haus.parent) for d in sorted(ort.glob(f"*/{name}"))]
        for datei in projekte("nehenet.json"):
            try:
                b = ablage.lies_json(datei) or {}
            except (ValueError, OSError):
                continue
            if isinstance(b, dict) and (b.get("editoren") or b.get("kacheln") or b.get("paket")) and pruefen.KENNUNG.fullmatch(str(b.get("id"))) and b["id"] not in self.spiele():
                aus.setdefault(b["id"], datei)
        for datei in projekte("*.uproject"):
            if not (datei.parent / "nehenet.json").is_file() and (k := werkstatt.beschreibung_ohne_datei(datei)["id"]) not in self.spiele():
                aus.setdefault(k, datei)
        return aus

    def projekt(self, kennung):
        """nehenet.json des Projekts auf diesem Rechner samt Ordner, sonst (None, None). Verlaesst den Rechner nie."""
        ort = (ablage.lies_json(self.ordner / kennung / "projekt.json", {}) or {}).get("datei") or self.werkbank().get(kennung)
        if ort and str(ort).endswith(".uproject"):
            return werkstatt.beschreibung_ohne_datei(Path(ort)), Path(ort).parent
        try:
            beschreibung = ablage.lies_json(ort) if ort else None
        except ValueError:
            beschreibung = None
        return (beschreibung, Path(ort).parent) if beschreibung else (None, None)
