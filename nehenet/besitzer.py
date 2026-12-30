"""Anmelden als Besitzer. Auf dem Hauptrechner liegt nur ein scrypt-Pruefwert, das Passwort selbst nirgends;
es wird nie ausgegeben oder protokolliert. Angemeldete Geraete haben ein Wort, von dem hier auch nur die Pruefsumme liegt."""

import datetime
import hashlib
import hmac
import secrets
import time

from . import ablage
from .fehler import Fehler

SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1}
FREIE_VERSUCHE = 5
KURZ = 12 * 3600      # ohne „Angemeldet bleiben“


def _rechne(passwort, salz, n, r, p):
    return hashlib.scrypt(passwort.encode(), salt=bytes.fromhex(salz), n=n, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=32).hex()


def _jetzt():
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def wartezeit(fehlversuche):
    """Nach fuenf Fehlversuchen 30 Sekunden, dann jedes Mal doppelt so lang, hoechstens ein Tag."""
    return 0 if fehlversuche < FREIE_VERSUCHE else min(86400, 30 * 2 ** min(20, fehlversuche - FREIE_VERSUCHE))


class Besitzer:
    def __init__(self, freigaben, uhr=time.time):
        self.ordner, self.datei, self.uhr = freigaben, freigaben / "besitzer.json", uhr

    def _lies(self):
        return ablage.lies_json(self.datei, {}) or {}

    def _schreib(self, d):
        ablage.schreib_json(self.datei, {"format": 1, **d}, 0o600)

    def gesetzt(self):
        return bool(self._lies().get("pruefwert"))

    def setze_passwort(self, neu):
        """Neues Passwort; alle Anmeldungen und Sperren sind danach weg. Wer das darf, prueft der Aufrufer."""
        if not isinstance(neu, str) or len(neu) < 8 or len(neu) > 1000:
            raise Fehler("passwort_kurz", "Das Passwort braucht mindestens 8 Zeichen.")
        salz = secrets.token_hex(16)
        wert = _rechne(neu, salz, **SCRYPT)
        with ablage.sperre(self.ordner):
            self._schreib({"pruefwert": {"salz": salz, **SCRYPT, "wert": wert}, "anmeldungen": [], "versuche": {}})

    def warten(self, geraet):
        return max(0, round(self._lies().get("versuche", {}).get(geraet, {}).get("bis", 0) - self.uhr()))

    def pruefe_passwort(self, passwort, geraet):
        """Wirft Fehler, wenn es falsch ist oder noch gewartet werden muss."""
        with ablage.sperre(self.ordner):
            d = self._lies()
            if not d.get("pruefwert"):
                raise Fehler("kein_passwort", "Am Hauptrechner ist noch kein Passwort gesetzt.", "Dort im Zahnrad „Passwort setzen“.")
            versuche = d.setdefault("versuche", {})
            v = versuche.get(geraet, {"zahl": 0, "bis": 0})
            rest = round(v["bis"] - self.uhr())
            if rest > 0:
                raise Fehler("warten", "Zu viele falsche Versuche.", f"In {rest} Sekunden geht es wieder.", warten=rest)
            # Erst zaehlen, dann rechnen: viele Anfragen zugleich bringen so keinen Vorteil
            v = {"zahl": v["zahl"] + 1}
            v["bis"] = self.uhr() + wartezeit(v["zahl"])
            versuche[geraet] = v
            self._schreib(d)
            w = d["pruefwert"]
            gut = isinstance(passwort, str) and len(passwort) <= 1000 and hmac.compare_digest(_rechne(passwort, w["salz"], w["n"], w["r"], w["p"]), w["wert"])
            if not gut:
                raise Fehler("passwort_falsch", "Das Passwort stimmt nicht.", None, warten=wartezeit(v["zahl"]))
            versuche.pop(geraet)
            self._schreib(d)

    def melde_an(self, passwort, geraet, name, bleiben):
        """Gibt das Wort fuer dieses Geraet zurueck."""
        self.pruefe_passwort(passwort, geraet)
        wort = secrets.token_urlsafe(32)
        with ablage.sperre(self.ordner):
            d = self._lies()
            d["anmeldungen"] = [a for a in d.get("anmeldungen", []) if a["geraet"] != geraet and not self._vorbei(a)] + [{
                "id": "g" + secrets.token_hex(4), "geraet": geraet, "name": name, "wert": hashlib.sha256(wort.encode()).hexdigest(),
                "seit": _jetzt(), "zuletzt": _jetzt(), "bleibt": bool(bleiben), "bis": None if bleiben else self.uhr() + KURZ}]
            self._schreib(d)
        return wort

    def _vorbei(self, a):
        return a["bis"] is not None and a["bis"] < self.uhr()

    def gilt(self, wort, geraet):
        """Das Wort gilt nur auf dem Geraet, auf dem es entstanden ist."""
        if not wort:
            return False
        wert = hashlib.sha256(wort.encode()).hexdigest()
        for a in self._lies().get("anmeldungen", []):
            if a["geraet"] == geraet and hmac.compare_digest(a["wert"], wert) and not self._vorbei(a):
                if a["zuletzt"][:15] != _jetzt()[:15]:      # hoechstens alle zehn Minuten schreiben
                    self._aendere(lambda b: b.update(zuletzt=_jetzt()) if b["id"] == a["id"] else None)
                return True
        return False

    def _aendere(self, wie):
        with ablage.sperre(self.ordner):
            d = self._lies()
            for a in d.get("anmeldungen", []):
                wie(a)
            self._schreib(d)

    def widerrufe(self, kennung=None, geraet=None):
        with ablage.sperre(self.ordner):
            d = self._lies()
            d["anmeldungen"] = [a for a in d.get("anmeldungen", []) if a["id"] != kennung and a["geraet"] != geraet]
            self._schreib(d)

    def liste(self):
        return [{k: a[k] for k in ("id", "name", "seit", "zuletzt", "bleibt")} for a in self._lies().get("anmeldungen", []) if not self._vorbei(a)]
