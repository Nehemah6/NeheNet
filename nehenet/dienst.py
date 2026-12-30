#!/usr/bin/env python3
"""Stellt Freigaben/ im Tailscale-Netz bereit: hoert nur auf der Tailscale-Adresse und fragt bei jeder Verbindung,
welches Geraet da ist. Listen und Pakete gibt es nur, wenn die Person das Spiel sieht.

Laeuft mit Nehe.net (kern.py) und endet mit ihm. Allein: python3 -m nehenet.dienst

POST /abmelden
GET  /wer  /spiele  /spiele/<id>  /paket/<sha256> (Range)
POST /besitzer/anmelden  /besitzer/abmelden  /besitzer/tun/<aktion>    GET /besitzer/bereich"""

import argparse
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if not __package__:
    sys.path[0] = str(Path(__file__).resolve().parent.parent)
    __package__ = "nehenet"

from nehenet import ablage, bestand, freigeben, protokoll      # noqa: E402
from nehenet.besitzer import Besitzer      # noqa: E402
from nehenet.fehler import Fehler      # noqa: E402
from nehenet.tailscale import Tailscale, ist_tailscale      # noqa: E402

ANSCHLUSS = int(os.environ.get("NEHENET_ANSCHLUSS") or 47610)      # die Variable nur fuer Tests neben einem laufenden Nehe.net
MERKEN = 30             # Sekunden, die eine Auskunft ueber ein Geraet gilt
GLEICHZEITIG = 48


class _Anfrage(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "nehenet", ""
    timeout = 60

    def log_message(self, *_):
        pass

    def _json(self, wert, status=200):
        inhalt = json.dumps(wert, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(inhalt)))
        self.end_headers()
        self.wfile.write(inhalt)

    def _nichts(self, status=404):
        """Gesperrtes sieht genauso aus wie nicht Vorhandenes."""
        self._json({"ok": False, "code": "gibt_es_nicht", "text": "Das gibt es hier nicht."}, status)

    def _behandle(self, wie):
        try:
            geraet = self.server.wer(self.client_address[0])
            if not geraet:
                self.close_connection = True
                return self._nichts(403)
            besitzer = self.server.besitzer.gilt(self.headers.get("X-Nehenet-Besitzer"), geraet["id"])
            wie(geraet, besitzer)
        except Fehler as f:
            self._json(f.als_dict(), 400)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as f:
            protokoll.fehler("Dienst", f)
            self.close_connection = True
            if not getattr(self, "angefangen", False):
                self._json({"ok": False, "code": "intern", "text": "Beim Gastgeber ist etwas schiefgegangen."}, 500)

    def do_GET(self):
        self._behandle(self._hole)

    def do_POST(self):
        self._behandle(self._tu)

    def _hole(self, geraet, besitzer):
        dienst, weg = self.server, self.path.split("?")[0]
        person = dienst.halle.person_von(geraet["id"])
        if not person and not besitzer:
            dienst.melde_unbekannt(geraet)
        if weg == "/wer":
            return self._json({"dienst": "nehenet", "format": 1, "bekannt": bool(person or besitzer), "besitzer": besitzer, "geraet": geraet["name"]})
        sicht = dienst.sicht(person, besitzer)
        if weg == "/spiele":
            felder = ("id", "name", "fassung", "farbe", "groesse", "neu", "bild", "symbol", "spielstaende", "version")
            dienst.merke_stand(geraet["id"], self.headers.get("X-Nehenet-Da"))
            return self._json({"spiele": [{**{f: s.get(f) for f in felder}, "freigegeben": s["fassung"] == dienst.halle.aktuell(s["id"])} for s in sicht.values()]})
        if weg.startswith("/spiele/"):
            liste = sicht.get(weg[8:])
            return self._json(liste) if liste else self._nichts()
        if m := re.fullmatch(r"/paket/([0-9a-f]{64})", weg):
            for kennung, liste in sicht.items():
                if m[1] in dienst.halle.summen(liste):
                    return self._paket(dienst.halle.paket(kennung, m[1]))
            return self._nichts()
        if weg == "/besitzer/bereich":
            return self._json(dienst.bereich()) if besitzer else self._nichts(403)
        self._nichts()

    def _paket(self, datei):
        self.server.zuletzt = time.monotonic()
        try:
            f = open(datei, "rb")
        except FileNotFoundError:
            return self._nichts()
        with f:
            f.seek(0, 2)
            groesse = f.tell()
            von, bis = 0, groesse - 1
            m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
            if m:
                von, bis = int(m[1]), min(int(m[2]) if m[2] else bis, bis)
                if von > bis:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{groesse}")
                    self.send_header("Content-Length", "0")
                    return self.end_headers()
            self.send_response(206 if m else 200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(bis - von + 1))
            if m:
                self.send_header("Content-Range", f"bytes {von}-{bis}/{groesse}")
            self.angefangen = True
            self.end_headers()
            self.server.laufend += 1
            try:
                if bis >= von:
                    self.connection.sendfile(f, von, bis - von + 1)
            finally:
                self.server.laufend -= 1
                self.server.zuletzt = time.monotonic()
            self.angefangen = False

    def _tu(self, geraet, besitzer):
        dienst = self.server
        laenge = self.headers.get("Content-Length", "")
        if not laenge.isdigit() or int(laenge) > 64 * 1024:
            self.close_connection = True
            return self._nichts(400)
        try:
            daten = json.loads(self.rfile.read(int(laenge)) or b"{}")
        except ValueError:
            daten = None
        if not isinstance(daten, dict):
            return self._nichts(400)
        if self.path == "/besitzer/anmelden":
            wort = dienst.besitzer.melde_an(daten.get("passwort"), geraet["id"], geraet["name"], daten.get("bleiben"))
            return self._json({"ok": True, "wort": wort})
        if self.path == "/abmelden":
            dienst.geraet_geht(geraet, bool(daten.get("zurueck")))
            return self._json({"ok": True})
        if not besitzer:
            return self._nichts(403)
        if self.path == "/besitzer/abmelden":
            dienst.besitzer.widerrufe(geraet=geraet["id"])
            return self._json({"ok": True})
        aktion = self.path.removeprefix("/besitzer/tun/")
        if aktion == "geraet_widerrufen":
            dienst.besitzer.widerrufe(daten.get("id"))
            return self._json({"ok": True})
        if aktion not in freigeben.AKTIONEN:
            return self._nichts()
        self._json({"ok": True, **(freigeben.AKTIONEN[aktion](dienst.halle, daten) or {})})


class Dienst(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, freigaben, adresse, anschluss=ANSCHLUSS, tailscale=None):
        self.halle, self.besitzer = bestand.Bestand(freigaben), Besitzer(Path(freigaben))
        self.tailscale = tailscale or Tailscale()
        self._wer, self._wache, self._listen, self._geklopft, self._gegangen = {}, threading.Lock(), {}, {}, {}
        self.laufend, self.zuletzt = 0, -1000.0
        self._platz = threading.BoundedSemaphore(GLEICHZEITIG)
        super().__init__((adresse, anschluss), _Anfrage)

    # Nicht mehr als GLEICHZEITIG Verbindungen auf einmal
    def process_request(self, request, client_address):
        if not self._platz.acquire(blocking=False):
            return self.shutdown_request(request)
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._platz.release()

    def handle_error(self, request, client_address):
        pass

    def laedt_jemand(self):
        """Gerade oder eben noch; zwischen zwei Paketen ist kurz Pause."""
        return self.laufend > 0 or time.monotonic() - self.zuletzt < 5

    def merke_stand(self, geraet, kopf):
        """„spiel=fassung,…“: was auf dem anderen Rechner installiert ist, fuer die Liste der Freunde."""
        da = dict(t.split("=", 1) for t in (kopf or "")[:4000].split(",") if re.fullmatch(r"[a-z0-9_-]{1,41}=[A-Za-z0-9._-]{1,61}", t))
        if kopf is not None:
            freigeben.merke_stand(self.halle, geraet, da)

    def wer(self, adresse):
        with self._wache:
            wer, bis = self._wer.get(adresse, (None, 0))
        if bis > time.monotonic():
            return wer
        wer = self.tailscale.wer(adresse)
        with self._wache:
            if len(self._wer) > 500:
                self._wer.clear()
            self._wer[adresse] = (wer, time.monotonic() + (MERKEN if wer else 3))
        return wer

    def melde_unbekannt(self, geraet):
        with self._wache:
            if self._geklopft.get(geraet["id"], 0) > time.monotonic():
                return
            self._geklopft[geraet["id"]] = time.monotonic() + 60
        freigeben.merke_unbekannt(self.halle, geraet["id"], geraet["name"], geraet["kennzeichen"])

    def geraet_geht(self, geraet, zurueck=False):
        """Ein Geraet meldet sich ab und verschwindet aus allen Listen; nur sich selbst kann es streichen. „zurueck“: das Abmelden scheiterte drueben."""
        kennung = geraet["id"]
        if zurueck:
            with self._wache:
                person = self._gegangen.pop(kennung, None)
                self._geklopft.pop(kennung, None)
            return freigeben.geraet_zurueck(self.halle, geraet, person) if person else None
        with self._wache:
            self._geklopft[kennung] = time.monotonic() + 300      # fragt es bis zum Trennen noch einmal, gilt es nicht als neu
        person = freigeben.geraet_streichen(self.halle, kennung)
        self.besitzer.widerrufe(geraet=kennung)
        if person:
            with self._wache:
                self._gegangen[kennung] = person

    def _liste(self, kennung, fassung):
        datei = self.halle.ordner / kennung / "fassungen" / f"{fassung}.json"
        zeit = datei.stat().st_mtime_ns
        merk = self._listen.get(kennung)
        if not merk or merk[0] != (fassung, zeit):
            merk = self._listen[kennung] = ((fassung, zeit), self.halle.lies(kennung, fassung))
        return merk[1]

    def sicht(self, person, besitzer):
        """Kennung -> Liste, die dieses Geraet sehen darf. Der angemeldete Besitzer sieht schon die neueste gepackte."""
        ergebnis = {}
        for kennung in self.halle.spiele():
            if besitzer:
                alle = self.halle.fassungen(kennung)
                if alle:
                    ergebnis[kennung] = alle[0]
            elif person and kennung in person["spiele"]:
                name = self.halle.aktuell(kennung)
                if name:
                    ergebnis[kennung] = self._liste(kennung, name)
        return ergebnis

    def bereich(self):
        return {**freigeben.bereich(self.halle), "angemeldete": self.besitzer.liste(), "passwort_gesetzt": True,
                "rechner": eigener_name(self.tailscale), "dienst": {"laeuft": True, "an": True, "text": None}}


def eigener_name(tailscale):
    try:
        return (tailscale.stand().get("Self") or {}).get("DNSName", "").rstrip(".") or None
    except Fehler:
        return None


def eigene_adresse(tailscale):
    try:
        s = tailscale.stand()
    except Fehler:
        return None
    if s.get("BackendState") != "Running":
        return None
    return next((a for a in s.get("TailscaleIPs") or [] if ist_tailscale(a)), None)


def laufe(freigaben, tailscale=None, halt=None, melde=lambda dienst, fehler=None: None):
    """Wartet auf Tailscale, stellt bereit und zieht um, wenn sich die Adresse aendert."""
    tailscale, halt = tailscale or Tailscale(), halt or threading.Event()
    dienst = adresse = None
    while not halt.is_set():
        neu = eigene_adresse(tailscale)
        if dienst and neu != adresse:
            dienst.shutdown()
            dienst.server_close()
            dienst = None
            melde(None)
        if neu and not dienst:
            try:
                dienst = Dienst(freigaben, neu, tailscale=tailscale)
                adresse = neu
                threading.Thread(target=dienst.serve_forever, daemon=True).start()
                protokoll.sag("Dienst bereit")
                melde(dienst)
            except OSError as f:
                protokoll.fehler("Dienst kann den Anschluss nicht belegen", f)
                melde(None, "Der Anschluss 47610 ist belegt, vermutlich stellt schon ein anderes Nehe.net bereit.")
        halt.wait(20 if dienst else 5)
    if dienst:
        dienst.shutdown()
        dienst.server_close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--freigaben", default=bestand.suche_ordner(ablage.Einstellungen()) or ablage.PROGRAMM / "Freigaben")
    a = p.parse_args()
    if not (Path(a.freigaben) / "besitzer.json").is_file():
        print("Hier ist noch kein Besitzer eingerichtet.", file=sys.stderr)
        return 1
    try:
        laufe(a.freigaben)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
