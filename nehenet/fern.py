"""Fragen an den Dienst auf dem Rechner des Besitzers (dienst.py)."""

import http.client
import json

from .fehler import Fehler

HOECHSTENS = 64 * 1024 * 1024


class Fern:
    def __init__(self, adresse, anschluss=47610, wort=None, da=None):
        self.adresse, self.anschluss, self.wort, self.da = adresse, anschluss, wort, da

    def _kopf(self):
        return {**({"X-Nehenet-Besitzer": self.wort} if self.wort else {}), **({"X-Nehenet-Da": self.da} if self.da is not None else {})}

    def json(self, weg, daten=None, frist=8):
        v = http.client.HTTPConnection(self.adresse, self.anschluss, timeout=frist)
        try:
            if daten is None:
                v.request("GET", weg, headers=self._kopf())
            else:
                v.request("POST", weg, json.dumps(daten).encode(), {**self._kopf(), "Content-Type": "application/json"})
            r = v.getresponse()
            roh = r.read(HOECHSTENS + 1)
            wert = json.loads(roh)
            if len(roh) > HOECHSTENS or not isinstance(wert, dict):
                raise ValueError
        except (OSError, http.client.HTTPException) as f:
            raise nicht_da(f) from None
        except ValueError:
            raise Fehler("antwort", "Der andere Rechner antwortet, aber nicht mit Nehe.net.", "Dem Gastgeber Bescheid geben.") from None
        finally:
            v.close()
        if r.status >= 400 or wert.get("ok") is False:
            mehr = {k: x for k, x in wert.items() if k not in ("ok", "code", "text", "schritt")}
            raise Fehler(str(wert.get("code") or "antwort"), str(wert.get("text") or "Der andere Rechner lehnt ab."), wert.get("schritt"), **mehr)
        return wert

    def paket(self, summe, von=0, frist=20):
        """Offene Verbindung und Antwort; der Aufrufer liest und schliesst."""
        v = http.client.HTTPConnection(self.adresse, self.anschluss, timeout=frist)
        try:
            v.request("GET", f"/paket/{summe}", headers={**self._kopf(), **({"Range": f"bytes={von}-"} if von else {})})
            return v, v.getresponse()
        except BaseException:
            v.close()
            raise


class Hier:
    """Wie Fern, liest aber aus Freigaben/ auf diesem Rechner: So bekommt der Besitzer seine Kopie auf demselben Weg wie alle anderen."""

    def __init__(self, halle, kennung):
        self.halle, self.kennung = halle, kennung

    def json(self, weg, daten=None, frist=0):
        fassung = self.halle.aktuell(self.kennung)
        if not fassung:
            raise Fehler("gibt_es_nicht", "Das Spiel ist nicht freigegeben.")
        return self.halle.lies(self.kennung, fassung)

    def paket(self, summe, von=0, frist=0):
        try:
            f = open(self.halle.paket(self.kennung, summe), "rb")
        except FileNotFoundError:
            return _Zu(None), _Antwort(None, 404, {})
        f.seek(von)
        return _Zu(f), _Antwort(f, 206 if von else 200, {"Content-Range": f"bytes {von}-"} if von else {})


class _Zu:
    sock = None

    def __init__(self, f):
        self.f = f

    def close(self):
        if self.f:
            self.f.close()


class _Antwort:
    def __init__(self, f, status, headers):
        self.f, self.status, self.headers = f, status, headers

    def read1(self, n):
        return self.f.read(n)


def nicht_da(f):
    if isinstance(f, ConnectionRefusedError):
        return Fehler("dienst_fehlt", "Der andere Rechner ist an, stellt die Spiele aber gerade nicht bereit.", "Dem Gastgeber Bescheid geben. Es wird von selbst weiter probiert.")
    return Fehler("nicht_erreichbar", "Der andere Rechner antwortet nicht.", "Es wird von selbst weiter probiert.")
