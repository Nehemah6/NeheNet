"""Lokaler HTTP-Dienst fuer das Fenster: 127.0.0.1, zufaelliger Anschluss, Einmalwort je Start.
Welche Felder und Aktionen es gibt, steht in docs/SCHNITTSTELLE.md. Den Inhalt liefert kern.Kern oder beispiele.Beispiel."""

import hmac
import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .fehler import Fehler

HOECHSTENS = 256 * 1024


class _Anfrage(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *_):
        pass

    def _antwort(self, status, inhalt, art="application/json; charset=utf-8"):
        if not isinstance(inhalt, bytes):
            inhalt = json.dumps(inhalt, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", art)
        self.send_header("Content-Length", str(len(inhalt)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(inhalt)

    def _darf(self, wort):
        # Der Host-Kopf haelt fremde Webseiten ab, die einen eigenen Namen auf 127.0.0.1 zeigen lassen
        if self.headers.get("Host") == self.server.host and hmac.compare_digest((wort or "").encode(), self.server.kern.wort.encode()):
            return True
        self.close_connection = True
        self._antwort(403, {"ok": False, "code": "wort", "text": "Kein Zugang.", "schritt": None})
        return False

    def do_GET(self):
        kern, teile = self.server.kern, urllib.parse.urlsplit(self.path)
        frage = dict(urllib.parse.parse_qsl(teile.query))
        try:
            if teile.path.startswith("/bild/"):
                if self._darf(frage.get("wort")):
                    inhalt = kern.bild(teile.path[6:])
                    if inhalt is None:
                        self._antwort(404, b"", "text/plain")
                    else:
                        self._antwort(200, inhalt, _bildart(inhalt))
            elif self._darf(self.headers.get("X-Nehenet-Wort")):
                if teile.path != "/stand":
                    return self._antwort(404, {"ok": False, "code": "unbekannt", "text": "Das gibt es nicht.", "schritt": None})
                kern.fenster_da()
                if frage.get("seit", "").isdigit():
                    kern.warte(int(frage["seit"]))
                self._antwort(200, kern.stand())
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        if not self._darf(self.headers.get("X-Nehenet-Wort")):
            return
        try:
            laenge = int(self.headers.get("Content-Length") or 0)
            if not 0 <= laenge <= HOECHSTENS:
                raise ValueError
            daten = json.loads(self.rfile.read(laenge) or b"{}")
            if not isinstance(daten, dict) or not self.path.startswith("/tun/"):
                raise ValueError
        except ValueError:
            self.close_connection = True
            return self._antwort(400, {"ok": False, "code": "anfrage", "text": "Die Anfrage ist nicht lesbar.", "schritt": None})
        try:
            antwort = self.server.kern.tun(self.path[5:], daten)
        except Fehler as f:
            antwort = f.als_dict()
        except Exception as f:      # das Fenster soll nie ohne Antwort dastehen
            from . import protokoll
            protokoll.fehler(f"Aktion {self.path[5:]}", f)
            antwort = {"ok": False, "code": "intern", "text": "Da ist etwas schiefgegangen.", "schritt": "Bericht kopieren und schicken."}
        try:
            self._antwort(200, antwort)
        except (BrokenPipeError, ConnectionResetError):
            pass


def _bildart(inhalt):
    for anfang, art in ((b"\x89PNG", "image/png"), (b"\xff\xd8", "image/jpeg"), (b"RIFF", "image/webp"), (b"<", "image/svg+xml")):
        if inhalt.startswith(anfang):
            return art
    return "application/octet-stream"


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, kern):
        super().__init__(("127.0.0.1", 0), _Anfrage)
        self.kern = kern
        self.host = f"127.0.0.1:{self.server_port}"
        self.adresse = "http://" + self.host

    def handle_error(self, request, client_address):
        pass

    def starte(self):
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True).start()
        return self


def schreib_zugang(server, ordner, name="zugang.json"):
    from . import ablage
    pfad = Path(ordner) / name
    ablage.schreib_json(pfad, {"adresse": server.adresse, "wort": server.kern.wort}, 0o600)
    return pfad
