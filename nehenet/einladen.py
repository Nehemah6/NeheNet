"""Einmalschluessel selbst erzeugen, damit Einladen ein Klick ist. Dafuer legt der Besitzer einmal bei Tailscale einen Zugang an
(OAuth, nur „Auth Keys“ mit tag:spieler). Er liegt nur auf dem Hauptrechner, in einer Datei 0600, und steht nie in Protokoll, Bericht oder Antwort."""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from . import ablage, protokoll
from .fehler import Fehler

ADRESSE = "https://api.tailscale.com/api/v2"
KENNZEICHEN = "tag:spieler"
TAG = 24 * 3600
BESCHREIBUNG = "Nehe-net Einladung"      # Tailscale erlaubt nur Buchstaben, Ziffern, Leerzeichen und Bindestrich, sonst 400
ZUGANG = re.compile(r"tskey-client-[A-Za-z0-9]{6,40}-[A-Za-z0-9]{16,80}")


class _KeineUmleitung(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _datei():
    return ablage.konfig() / "einladen.json"


def zugang():
    try:
        return (ablage.lies_json(_datei(), {}) or {}).get("zugang")
    except ValueError:
        return None


def finde(text):
    m = ZUGANG.search(text) if isinstance(text, str) else None
    return m[0] if m else None


def merke(wert):
    ablage.schreib_json(_datei(), {"zugang": wert}, 0o600)


def vergiss():
    _datei().unlink(missing_ok=True)


def _sende(weg, inhalt, kopf):
    anfrage = urllib.request.Request(ADRESSE + weg, data=inhalt, headers={"User-Agent": "nehenet", **kopf})
    try:
        with urllib.request.build_opener(_KeineUmleitung).open(anfrage, timeout=15) as r:
            return json.loads(r.read(100_000))
    except urllib.error.HTTPError as f:
        try:
            grund = str(json.loads(f.read(5000)).get("message"))[:200]
        except (OSError, ValueError, AttributeError):
            grund = ""
        protokoll.sag(f"Einladen: Tailscale antwortet {f.code} auf {weg} {grund}".rstrip(), "fehler")
        if f.code == 401 or weg == "/oauth/token" and f.code in (400, 403):
            raise Fehler("zugang_ungueltig", "Tailscale nimmt den Zugang zum Einladen nicht an.", "Den Zugang noch einmal anlegen und hier einfügen.") from None
        if f.code == 403 or f.code == 400 and "tag" in grund.lower():
            raise Fehler("zugang_rechte", "Der Zugang darf keine Einladung mit „tag:spieler“ ausstellen.", "Neu anlegen: bei „Auth Keys“ „Write“ ankreuzen und „tag:spieler“ wählen.") from None
        raise Fehler("tailscale_seite", "Tailscale kann gerade keine Einladung ausstellen.", "In ein paar Minuten noch einmal versuchen.") from None
    except (OSError, ValueError):
        raise Fehler("kein_internet", "Tailscale ist nicht erreichbar.", "Internetverbindung prüfen, dann noch einmal versuchen.") from None


def erzeuge(wert):
    """Neuer Einmalschluessel: einmal gueltig, ein Tag, immer mit Kennzeichen."""
    wort = _sende("/oauth/token", urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": wert.split("-")[2], "client_secret": wert}).encode(),
                  {"Content-Type": "application/x-www-form-urlencoded"}).get("access_token")
    neu = _sende("/tailnet/-/keys", json.dumps({"description": BESCHREIBUNG, "expirySeconds": TAG, "capabilities": {"devices": {"create": {
        "reusable": False, "ephemeral": False, "preauthorized": True, "tags": [KENNZEICHEN]}}}}).encode(), {"Content-Type": "application/json", "Authorization": f"Bearer {wort}"})
    rechte = ((neu.get("capabilities") or {}).get("devices") or {}).get("create") or {}
    if not neu.get("key") or rechte.get("tags") != [KENNZEICHEN] or rechte.get("reusable"):      # ohne Kennzeichen kaeme das Geraet an alle Rechner des Besitzers
        raise Fehler("zugang_rechte", "Tailscale hat keine passende Einladung ausgestellt.", "Den Zugang neu anlegen, mit „Auth Keys“ und „tag:spieler“.")
    return neu["key"]
