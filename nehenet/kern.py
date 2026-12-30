"""Haelt den ganzen Zustand zusammen und fuehrt Aktionen aus. Aufbau von stand() und tun(): docs/SCHNITTSTELLE.md.
Lange Arbeiten an Spielen laufen nacheinander in einem Faden, die Verbindung prueft ein zweiter."""

import html
import collections
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import FASSUNG, ablage, aufnehmen, bericht, bestand, dienst, eigenes, einladen, freigeben, guete, laden, leitung, pakete, protokoll, pruefen, reste, selbst, speicher, spiele, verbinden, werkstatt
from .besitzer import Besitzer
from .fehler import Angehalten, Fehler
from .fern import Fern, Hier
from .tailscale import Tailscale, ist_tailscale as tailscale_adresse


def _merke(sekunden):
    """Kleiner Zwischenspeicher fuer teure Abfragen ohne Argumente."""
    def huelle(f):
        name = "_merk_" + f.__name__

        def gemerkt(self):
            bis, wert = getattr(self, name, (0, None))
            if bis < time.monotonic():
                wert = f(self)
                setattr(self, name, (time.monotonic() + sekunden, wert))
            return wert
        return gemerkt
    return huelle


class Arbeit:
    def __init__(self, art, **daten):
        self.art, self.daten, self.lader, self.halt, self.dran = art, daten, None, threading.Event(), False
        self.f = laden.Fortschritt()

    def anhalten(self):
        self.halt.set()
        if self.lader:
            self.lader.anhalten()


class Kern:
    def __init__(self, wort="", tailscale=None, anschluss=dienst.ANSCHLUSS, auswahl=None, meldung=None):
        self.wort, self.anschluss, self.auswahl = wort, anschluss, auswahl
        self.e, self.ts = ablage.Einstellungen(), tailscale or Tailscale()
        self.spiele = spiele.Spiele(self.e)
        self.ende, self.neustart = threading.Event(), False
        self._nummer, self._bedingung = 1, threading.Condition()
        self._wecker, self._gruendlich = threading.Event(), True
        self._pruefe_einzeln = threading.Lock()
        self._wache = threading.RLock()
        self.nach_vorn = 0
        self.programm = {"fassung": FASSUNG, "zustand": "aus", "neue_fassung": None, "anteil": None, "text": None}
        self.verbindung, self.naechster, self.arbeitet = verbinden.Ergebnis(), None, False
        self.meldungen, self._meldungsnummer = collections.deque(maxlen=20), 0
        try:
            self.angebot = ablage.lies_json(ablage.zustand() / "angebot.json", {}) or {}      # letztes bekanntes, fuer Namen und Bilder ohne Netz
        except ValueError:
            self.angebot = {}
        self.listen, self._installiert, self._bilder = {}, {}, {}
        self.arbeiten, self._schlange = {}, queue.Queue()
        self.reste, self._laufend, self._fenster = [], set(), False
        self._besitzer_wort = self.e.hole("besitzer_wort")
        self._bereich, self._warten_bis = None, 0
        self._dienst = {"laeuft": False, "an": True, "text": None}
        self._diensthalt, self._dienstprogramm, self._speicher = None, None, None
        self._nachsehen, self._nachgesehen, self._selbst_dran = False, 0, threading.Lock()
        self._beigetreten = (None, 0)      # („neu“ oder „schon_dabei“, wann), fuer die Meldung im Fenster
        self._online = {}      # {Kennung: online} der anderen Geraete, nur am Hauptrechner
        self._leitung_zu = False      # der Benutzer wollte ausdruecklich in sein eigenes Netz
        self._adresse_hier, self._laeufe = None, {}
        self._oeffne_halle()
        if meldung:
            self.melde(meldung, auswahl)

    def _oeffne_halle(self):
        ort = bestand.suche_ordner(self.e)
        self.halle = bestand.Bestand(ort) if ort else None
        self.besitzer = Besitzer(ort) if ort else None

    # Leben
    def starte(self):
        protokoll.sag(f"Start {FASSUNG}")
        self.spiele.finde_wieder()
        for ziel in (self._arbeite, self._verbinde_immer, self._takt, self._selbst):
            threading.Thread(target=ziel, daemon=True, name=ziel.__name__).start()
        if self.halle and self.e.hole("bereitstellen", True):
            self._stelle_bereit()
        return self

    # Bereitstellen laeuft mit dem Programm
    def _stelle_bereit(self):
        if self._diensthalt:
            return
        halt = self._diensthalt = threading.Event()

        def melde(d, fehler=None):
            self._dienstprogramm = d
            self._dienst = {"laeuft": bool(d), "an": True, "text": fehler}
            self._wecker.set()
        self._dienst = {"laeuft": False, "an": True, "text": None}
        threading.Thread(target=dienst.laufe, args=(self.halle.ordner, self.ts, halt, melde), daemon=True).start()

    def _stelle_nicht_bereit(self):
        if self._diensthalt:
            self._diensthalt.set()
        self._diensthalt = self._dienstprogramm = None
        self._dienst = {"laeuft": False, "an": False, "text": None}

    # Leitung: offen nur, solange dieses Programm laeuft
    def _oeffne_leitung(self):
        if self._leitung_zu or not self.e.hole("bediener") or not (self.halle or self.e.hole("profil_nehenet")):
            return
        erstes = leitung.lies() is None
        leitung.oeffne(self.ts, None if self.halle else self.e.hole("profil_nehenet"))
        if erstes or not getattr(self, "_waechter", False):
            self._waechter = True
            leitung.starte_waechter()

    def schliessen(self):
        """Haelt Laufendes an; es geht beim naechsten Start weiter. Beim Neustart mit neuer Fassung bleibt die Leitung."""
        self.ende.set()
        self._wecker.set()
        with self._wache:
            laufend = list(self.arbeiten.values())
        for a in laufend:
            a.anhalten()
        ende = time.monotonic() + 5
        while any(a.dran for a in self.arbeiten.values()) and time.monotonic() < ende:
            time.sleep(0.05)
        self._stelle_nicht_bereit()
        if not self.neustart:
            leitung.trenne(self.ts)

    def fenster_da(self):
        """Das Fenster fragt zum ersten Mal: diese Fassung von Nehe.net laeuft."""
        if not self._fenster:
            self._fenster = True
            selbst.bestaetige()

    def aendern(self):
        with self._bedingung:
            self._nummer += 1
            self._bedingung.notify_all()

    def warte(self, seit, frist=10):
        with self._bedingung:
            self._bedingung.wait_for(lambda: self._nummer > seit or self.ende.is_set(), frist)

    def melde(self, f, spiel=None, art="fehler"):
        with self._wache:
            self.meldungen = collections.deque((m for m in self.meldungen if (m["code"], m["spiel"]) != (f.code, spiel)), maxlen=20)
            self._meldungsnummer += 1
            self.meldungen.append({"id": f"m{self._meldungsnummer}", "art": art, "code": f.code, "text": f.text, "schritt": f.schritt, "spiel": spiel, "knopf": None})
        protokoll.fehler(spiel or "Nehe.net", f)
        self.aendern()

    def _ohne_meldungen(self, spiel):
        with self._wache:
            self.meldungen = collections.deque((m for m in self.meldungen if m["spiel"] != spiel), maxlen=20)

    def _hinten(self, f, *a, **k):
        """Einrichten im Hintergrund, eins nach dem anderen; danach wird die Verbindung neu geprueft."""
        with self._wache:
            if self.arbeitet:
                raise Fehler("beschaeftigt", "Es läuft schon ein Schritt.", "Das Passwortfenster des Systems beantworten.")
            self.arbeitet = True

        def lauf():
            try:
                f(*a, **k)
            except Fehler as g:
                self.melde(g)
            except Exception as g:
                protokoll.fehler("Einrichten", g)
                self.melde(Fehler("intern", "Da ist etwas schiefgegangen.", "Bericht kopieren und schicken."))
            finally:
                self.arbeitet = False
                self._gruendlich = True
                self._wecker.set()
                self.aendern()
        threading.Thread(target=lauf, daemon=True).start()
        self.aendern()

    # Verbindung
    def _verbinde_immer(self):
        while not self.ende.is_set():
            self._wecker.clear()
            if not self.arbeitet:
                zeigen, self._gruendlich = self._gruendlich, False
                try:
                    try:
                        self._oeffne_leitung()
                    except Fehler as f:
                        protokoll.fehler("Leitung", f)
                    self.pruefe_verbindung(zeigen)
                except Exception as f:
                    protokoll.fehler("Verbindung", f)
                if self._nachsehen and not self._wecker.is_set():
                    self._nachsehen, self._nachgesehen = False, self._nachgesehen + 1
            pause = 10 if self.verbindung.lage == "hauptrechner" else 30 if self.verbindung.lage == "verbunden" else 5 if self.verbindung.lage in ("verbinde", "unbekannt") else 20
            self.naechster = None if self.verbindung.lage in ("verbunden", "hauptrechner") else time.monotonic() + pause
            self.aendern()
            self._wecker.wait(pause)

    def pruefe_verbindung(self, zeigen=True):
        """zeigen: Zwischenschritte anzeigen (auf Knopfdruck); sonst bleibt die Anzeige ruhig, bis ein Ergebnis da ist."""
        with self._pruefe_einzeln:
            def melde(e):
                if zeigen:
                    self.verbindung = e
                    self.aendern()
            if self.halle:
                self._pruefe_hauptrechner()
                return
            vorher = self.verbindung.lage
            e = verbinden.pruefe(self.ts, self.e.hole("rechner"), self.anschluss, melde)
            self.verbindung = e
            if e.lage != vorher:
                haengt = next((s["code"] for s in e.schritte if s["zustand"] == "fehler"), None)
                protokoll.sag(f"Verbindung: {e.lage}" + (f" [{haengt}]" if haengt else ""), "fehler" if haengt and haengt != "rechner_aus" else "info")
            if e.adresse and e.lage == "verbunden":
                if (self.e.hole("adresse"), self.e.hole("rechner")) != (e.adresse, e.rechner):
                    self.e.setze(adresse=e.adresse, rechner=e.rechner)
                self._sieh_nach()

    def _pruefe_hauptrechner(self):
        e = verbinden.Ergebnis()
        e.lage, e.farbe, e.text, e.netz = "hauptrechner", "gruen", "Dieser Rechner stellt die Spiele bereit", {"art": "nehenet", "name": "Nehe.net"}
        e.rechner = None
        try:
            if not self.ts.ort():
                raise Fehler("tailscale_fehlt", "Tailscale ist nicht installiert.", "Auf „Installieren“ klicken.")
            e.gut("programm")
            stand = self.ts.stand()
            e.gut("dienst")
            self._online = {p.get("ID"): bool(p.get("Online")) for p in (stand.get("Peer") or {}).values()} if stand.get("BackendState") == "Running" else {}
            e.rechner = (stand.get("Self") or {}).get("DNSName", "").rstrip(".") or None
            self._adresse_hier = next((a for a in stand.get("TailscaleIPs") or (stand.get("Self") or {}).get("TailscaleIPs") or [] if tailscale_adresse(a)), None)
            if stand.get("BackendState") != "Running":
                raise Fehler("nicht_angemeldet", "Tailscale ist nicht verbunden, die anderen erreichen dich nicht.", "Auf „Verbinden“ klicken.")
            for k in ("angemeldet", "netz", "rechner", "adresse"):
                e.gut(k)
            if not self.e.hole("bediener"):
                raise Fehler("bediener_fehlt", "Die Verbindung soll nur an sein, solange Nehe.net offen ist. Das braucht einmal dein Passwort.", "Auf „Einrichten“ klicken.")
            if not self._dienst["laeuft"]:
                raise Fehler("dienst_fehlt", self._dienst["text"] or "Die Spiele werden gerade nicht bereitgestellt.", "Auf „Bereitstellen“ klicken.")
            e.gut("spiele")
        except Fehler as f:
            wo = next(s["id"] for s in e.schritte if s["zustand"] == "offen")
            knopf = {"programm": ("tailscale_installieren", "Installieren"), "dienst": ("tailscale_einschalten", "Einschalten"),
                     "angemeldet": ("tailscale_verbinden", "Verbinden"), "spiele": ("leitung_einrichten", "Einrichten") if f.code == "bediener_fehlt" else ("dienst_einschalten", "Bereitstellen")}[wo]
            e.schlecht(wo, f, knopf, "hauptrechner", "gelb", "Dieser Rechner stellt gerade nicht bereit")
        self.verbindung = e
        self._halte_bereit()

    def _ist_hier(self, kennung):
        return bool(self.halle) and kennung in self.halle.spiele()

    def _angebot(self, kennung):
        """Die Fassung, die alle bekommen; am Rechner des Besitzers die freigegebene aus Freigaben/."""
        if not self._ist_hier(kennung):
            return self.angebot.get(kennung)
        fassung = self.halle.aktuell(kennung)
        return self.halle.lies(kennung, fassung) if fassung else None

    def _halte_bereit(self):
        """Der Besitzer spielt dieselbe Fassung wie alle: Freigegebenes kommt als eigene Kopie von selbst nach Bibliothek/."""
        for kennung in self.halle.spiele():
            neu, da, offen = self._angebot(kennung), self._liste_da(kennung), self.e.hole("offen", {}).get(kennung, {})
            if neu and (not da or da["fassung"] != neu["fassung"] or offen) and kennung not in self.arbeiten and offen.get("grund") not in ("fehler", "benutzer", "laeuft"):
                self._reihe_ein(kennung, Arbeit("laden", genau=offen.get("genau", False)))

    def fern(self):
        adresse = self.verbindung.adresse or self.e.hole("adresse")
        if not adresse:
            raise Fehler("nicht_erreichbar", "Der Rechner mit den Spielen ist noch nicht verbunden.", "Oben auf das Verbindungszeichen klicken.")
        da = {k: self._liste_da(k) for k in self.spiele.alle()}
        return Fern(adresse, self.anschluss, self._besitzer_wort, ",".join(f"{k}={x['fassung']}" for k, x in da.items() if x))

    def _sieh_nach(self):
        """Neues Angebot holen, Bilder dazu, Unterbrochenes fortsetzen. Ein Update laedt erst auf Knopfdruck."""
        fern = self.fern()
        try:
            if self._besitzer_wort:
                self._hole_bereich(fern)
            neu = {}
            for s in fern.json("/spiele").get("spiele", []):
                pruefen.fassungsname(s["fassung"])
                neu[pruefen.kennung(s["id"])] = s
            for kennung, s in neu.items():
                if self.listen.get(kennung, {}).get("fassung") != s["fassung"]:
                    self.listen[kennung] = pruefen.fassung(fern.json(f"/spiele/{kennung}", frist=20), kennung)
                for art in ("bild", "symbol"):
                    if s.get(art):
                        self._hole_bild(fern, s[art])
        except Fehler as f:
            protokoll.fehler("Angebot", f)
            return
        except (KeyError, TypeError, OSError) as f:
            protokoll.fehler("Angebot", f)
            return
        if neu != self.angebot:
            self.angebot = neu
            ablage.schreib_json(ablage.zustand() / "angebot.json", neu)
        for kennung, offen in self.e.hole("offen", {}).items():
            if offen["grund"] in ("ende", "netz") and kennung not in self.arbeiten and kennung in neu:
                self._reihe_ein(kennung, Arbeit("laden", genau=offen.get("genau", False)))

    def _hole_bild(self, fern, summe):
        import http.client
        ziel = ablage.zustand() / "bilder" / summe
        if not pruefen.SUMME.fullmatch(summe) or ziel.exists():
            return
        try:
            v, antwort = fern.paket(summe)
            try:
                roh = antwort.read(20_000_001)
            finally:
                v.close()
        except (OSError, http.client.HTTPException):
            return
        import hashlib
        if antwort.status == 200 and hashlib.sha256(roh).hexdigest() == summe:
            ablage.schreib(ziel, roh)

    def _hole_bereich(self, fern=None):
        try:
            self._bereich = (fern or self.fern()).json("/besitzer/bereich")
        except Fehler as f:
            if f.code == "gibt_es_nicht":      # widerrufen oder abgelaufen
                self._vergiss_anmeldung()

    def _vergiss_anmeldung(self):
        self._besitzer_wort = self._bereich = None
        self.e.setze(besitzer_wort=None)

    # Beobachten
    def _takt(self):
        while not self.ende.wait(1.5):
            werkzeuge = {d.stem for art in ("editor", "kachel") for d in ablage.zustand().glob(art + "-*.json")}      # stehen auch in prozesse, sind aber keine Spiele
            laufend = {("laeuft", k) for k in {*self.spiele.alle(), *self.spiele.prozesse} - werkzeuge if self.spiele.laeuft(k, self._ort(k))}
            laufend |= {("editor", k) for k in werkzeuge if self._editor_nummer(k)}
            laufend |= {("packt", f"{k} {self._packstand(k)}") for art, k in laufend if art == "editor" and k.startswith("kachel-") and k.endswith("-packen")}      # neue Meldung der Schlange
            for k in self.spiele.alle():
                try:
                    self.spiele.pruefe_platte(k)
                except Fehler:
                    laufend.add(("fehlt", k))
            if laufend != self._laufend:
                self._laufend = laufend
                self.aendern()
            for k, offen in self.e.hole("offen", {}).items():      # wartete nur darauf, dass das Spiel endet
                if offen["grund"] == "laeuft" and ("laeuft", k) not in laufend and k not in self.arbeiten and (self.verbindung.lage == "verbunden" or self._ist_hier(k)):
                    self._reihe_ein(k, Arbeit("laden", genau=offen.get("genau", False)))

    def _selbst(self):
        try:
            self.spiele.raeume_altes()
            self.spiele.raeume_eintraege()
            selbst.erneuere_eintrag()
            selbst.setze_favorit(self.e)
            if alt := selbst.altes_programm(self.e.hole("altes_programm")):
                shutil.rmtree(alt, ignore_errors=True)
                self.e.setze(altes_programm=None)
        except (OSError, subprocess.SubprocessError):
            pass
        if not self.halle:
            self.reste = reste.suche()
            self.aendern()
        self._suche_programm()

    def _suche_programm(self):
        if self._selbst_dran.acquire(blocking=False):
            try:
                self._hole_programm()
            finally:
                self._selbst_dran.release()

    def _hole_programm(self):
        quelle, ordner = selbst.quelle(self.e), selbst.zielordner()
        if not quelle or not ordner or self.programm["zustand"] == "neustart":
            return
        p = self.programm
        try:
            p["zustand"] = "sucht"
            self.aendern()
            neu = selbst.suche_neue(quelle)
            if not neu:
                p["zustand"] = "aktuell"
                return
            p.update(zustand="laedt", neue_fassung=neu["fassung"], anteil=0.0)

            def gelesen(n):
                p["anteil"] = min(1, n / max(1, neu.get("groesse") or 1))
                self.aendern()
            if selbst.lade(quelle, neu, ordner, gelesen):
                p.update(zustand="neustart", anteil=None, text=f"Nehe.net {neu['fassung']} ist bereit.")
            else:
                p.update(zustand="aktuell", neue_fassung=None, anteil=None, text=f"Die Fassung {neu['fassung']} startete nicht, es läuft die vorige.")
        except Exception as f:
            protokoll.fehler("Selbst aktualisieren", f)
            p.update(zustand="fehler", anteil=None, text=f.text if isinstance(f, Fehler) else "Die neue Fassung ließ sich nicht holen.")
        finally:
            self.aendern()

    # Arbeiten an Spielen
    def _reihe_ein(self, kennung, arbeit):
        with self._wache:
            if kennung in self.arbeiten:
                raise Fehler("beschaeftigt", "An diesem Spiel wird gerade gearbeitet.", "Erst anhalten oder abwarten.")
            arbeit.f = laden.Fortschritt(self.aendern)
            self.arbeiten[kennung] = arbeit
            self._ohne_meldungen(kennung)
        if arbeit.art == "laden":
            self._offen(kennung, "ende", arbeit.daten.get("genau", False))
        self._schlange.put(kennung)
        self.aendern()

    def _offen(self, kennung, grund=None, genau=False):
        with self._wache:
            alle = dict(self.e.hole("offen", {}))
            alle.pop(kennung, None)
            if grund:
                alle[kennung] = {"grund": grund, "genau": genau}
            self.e.setze(offen=alle)

    def _arbeite(self):
        while not self.ende.is_set():
            try:
                kennung = self._schlange.get(timeout=0.5)
            except queue.Empty:
                continue
            a = self.arbeiten.get(kennung)
            if not a:
                continue
            genau = a.daten.get("genau", False)
            try:
                a.dran = True
                if a.halt.is_set():
                    raise Angehalten
                getattr(self, "_mache_" + a.art)(kennung, a)
                if a.art == "laden":
                    self._offen(kennung)
            except Angehalten:
                if a.art == "laden" and not self.ende.is_set():
                    self._offen(kennung, "benutzer", genau)
            except Fehler as f:
                if a.art == "laden":
                    grund = {"nicht_erreichbar": "netz", "dienst_fehlt": "netz", "spiel_laeuft": "laeuft"}.get(f.code, "fehler")
                    self._offen(kennung, grund, genau)
                    if grund == "netz":
                        self._wecker.set()
                        protokoll.fehler(kennung, f)
                    else:
                        self.melde(f, kennung, "hinweis" if grund == "laeuft" else "fehler")
                else:
                    self.melde(f, kennung)
            except Exception as f:
                protokoll.fehler(f"{a.art} {kennung}", f)
                if a.art == "laden":
                    self._offen(kennung, "fehler", genau)
                platte = isinstance(f, OSError)
                self.melde(Fehler("platte" if platte else "intern", "Die Platte macht Schwierigkeiten." if platte else "Da ist etwas schiefgegangen.",
                                  "Prüfen, ob sie angeschlossen und beschreibbar ist, dann noch einmal." if platte else "Bericht kopieren und schicken."), kennung)
            finally:
                a.dran = False
                with self._wache:
                    self.arbeiten.pop(kennung, None)
                self.aendern()

    def _mache_laden(self, kennung, a):
        for versuch in range(3):
            fern = Hier(self.halle, kennung) if self._ist_hier(kennung) else self.fern()
            try:
                liste = pruefen.fassung(fern.json(f"/spiele/{kennung}", frist=20), kennung)
            except Fehler as f:
                if f.code == "gibt_es_nicht":
                    raise Fehler("nicht_freigegeben", "Dieses Spiel ist für dich gerade nicht freigeschaltet.", "Dem Gastgeber Bescheid geben.") from None
                raise
            self.listen[kennung] = liste
            self.spiele.pruefe_platte(kennung)
            ordner = self.spiele.ordner(kennung) or self.spiele.lege_an(kennung, liste["name"])
            a.lader = laden.Lader(fern, ordner, a.f, lambda: self.spiele.laeuft(kennung))
            if a.halt.is_set():
                raise Angehalten
            try:
                a.lader.hole(liste, a.daten.get("genau", False))
                break
            except Fehler as f:      # inzwischen etwas anderes freigegeben: neue Liste holen, Geladenes bleibt nutzbar
                if f.code != "liste_alt" or versuch == 2:
                    raise
        self.spiele.merke(kennung, name=liste["name"])
        protokoll.sag(f"{kennung} {liste['fassung']} ist fertig")

    def _mache_verlegen(self, kennung, a):
        self.spiele.verlege(kennung, a.daten["ordner"], a.f, a.halt, a.daten.get("einzeln", True))
        if a.daten.get("games_danach"):
            self._games_fertig(a.daten["ordner"])

    def _games_fertig(self, ordner):
        """Der Spiele-Ordner gilt erst als verlegt, wenn alle Spiele drueben sind."""
        offen = [k for k, e in self.spiele.alle().items() if not e.get("einzeln") and Path(e["pfad"]).parent != Path(ordner)]
        if not offen:
            alt = self.spiele.games()
            self.e.setze(games=str(ordner), games_platte=spiele.einhaengepunkt(ordner))
            try:
                alt.rmdir()
            except OSError:
                pass

    def _mache_entfernen(self, kennung, a):
        if not self.spiele.entferne(kennung, a.f):
            self.melde(Fehler("fremdes_bleibt", "Das Spiel ist entfernt. Eigene Dateien im Spielordner sind geblieben.", None), None, "hinweis")
        self._offen(kennung)

    # Zustand
    def _liste_da(self, kennung):
        """Installierte Liste, nur bei Aenderung neu gelesen."""
        ordner = self.spiele.ordner(kennung)
        try:
            zeit = (str(ordner), (laden.eigen(ordner) / "fassung.json").stat().st_mtime_ns)
        except (OSError, TypeError):
            return None
        merk = self._installiert.get(kennung)
        if not merk or merk[0] != zeit:
            merk = self._installiert[kennung] = (zeit, laden.installiert(ordner))
        return merk[1]

    def _bildweg(self, summe):
        return f"/bild/{summe}?wort={self.wort}" if summe and self._bilddatei(summe) else None

    def _bilddatei(self, summe):
        if summe in self._bilder:
            return self._bilder[summe]
        if not isinstance(summe, str) or not pruefen.SUMME.fullmatch(summe):
            return None
        orte = [ablage.zustand() / "bilder" / summe] + [self.halle.paket(k, summe) for k in (self.halle.spiele() if self.halle else ())]
        return next((o for o in orte if o.is_file()), None)

    def bild(self, summe):
        datei = self._bilddatei(summe)
        return datei.read_bytes() if datei and datei.stat().st_size < 20_000_000 else None

    def _ort(self, kennung):
        """Ordner, aus dem ein Spiel hier laeuft; beim Besitzer vor dem Freigeben der Paketordner."""
        if self._ist_hier(kennung) and not self.halle.aktuell(kennung):
            b, projekt = self.halle.projekt(kennung)
            return (projekt / b["paket"]).resolve() if b else None
        return self.spiele.ordner(kennung)

    @staticmethod
    def _knopf(aktion, name, aktiv=True):
        return {"aktion": aktion, "name": name, "aktiv": aktiv}

    def _spiel_hier(self, kennung):
        """Eintrag am Rechner des Besitzers: freigegeben wie bei allen anderen, vorher nur der Paketordner."""
        liste, frei = self.halle.fassungen(kennung)[0], self.halle.aktuell(kennung)
        b, projekt = self.halle.projekt(kennung)
        if frei:
            s = self._spiel_dort(kennung)
        else:
            ordner, laeuft = self._ort(kennung), ("laeuft", kennung) in self._laufend
            s = self._grund(kennung, liste, ordner)
            s.update(fassung_da=liste["fassung"], version_da=liste.get("version"), zu_laden=0,
                     zustand="laeuft" if laeuft else "bereit", knopf=self._knopf("spielen", "Läuft" if laeuft else "Spielen", not laeuft))
            if not b or not ordner or not (ordner / b["start"][0]).is_file():
                f = {"code": "paket_fehlt", "text": "Der Paketordner fehlt oder wird gerade neu gepackt.", "schritt": "Das Spiel packen, dann erscheint es wieder."}
                s.update(zustand="fehler", fehler=f, knopf=self._knopf("spielen", "Spielen", False))
        s.update(quelle="paketordner", freigegeben=bool(frei), oeffentlich=bool(frei), fassung_gepackt=liste["fassung"], version_gepackt=liste.get("version"))
        s["editoren"], s["werkstatt"] = self._editoren(kennung, b, projekt), self._werkstatt(kennung, b, projekt)
        return s

    def _werkzeug(self, kennung):
        """Eintrag nur beim Besitzer: Spiel mit Editoren, das noch nicht gepackt ist, oder eine App ohne Spiel (steht unten)."""
        b, projekt = self.halle.projekt(kennung)
        s = self._grund(kennung, b or {}, projekt)
        s["editoren"], s["werkstatt"] = self._editoren(kennung, b, projekt), self._werkstatt(kennung, b, projekt)
        for art in ("bild", "symbol"):
            if (b or {}).get(art) and (projekt / b[art]).is_file():
                self._bilder[f"{art}-{kennung}"] = projekt / b[art]
                s[art] = self._bildweg(f"{art}-{kennung}")
        app = (b or {}).get("art") == "app"
        s.update(quelle="app" if app else "projekt", zustand="app" if app else "nur_editoren", freigegeben=False, groesse=None, neu=(b or {}).get("text") or "")
        if app and s["editoren"]:
            s["knopf"] = {**self._knopf("editor_starten", "Nach vorn holen" if s["editoren"][0]["laeuft"] else "Öffnen"), "daten": {"editor": s["editoren"][0]["id"]}}
        return s

    def _editoren(self, kennung, b, projekt):
        aus = []
        for ed in (b or {}).get("editoren") or []:
            schluessel = f"editor-{kennung}-{ed.get('id')}"
            bild, protokolldatei = projekt / ed["bild"] if ed.get("bild") else None, ablage.zustand() / f"{schluessel}.txt"
            if bild and bild.is_file():
                self._bilder[schluessel] = bild
            aus.append({"id": ed.get("id"), "name": ed.get("name"), "bild": self._bildweg(schluessel) if bild and bild.is_file() else None,
                                  "laeuft": bool(self._editor_nummer(schluessel)), "ordner": str(projekt / ed["ordner"]) if ed.get("ordner") else None,
                                  "protokoll": str(protokolldatei) if protokolldatei.is_file() else None})
        return aus

    def _werkstatt(self, kennung, b, projekt):
        """Was die Entwicklerseite zu einem Projekt zeigt, in der Reihenfolge des Besitzers."""
        if not projekt:
            return None
        aus, ordnung, versteckt = [], self.e.hole("kacheln", {}).get(kennung, []), self.e.hole("kacheln_aus", {}).get(kennung, [])
        for k in werkstatt.kacheln(b, projekt):
            schluessel = f"editor-{kennung}-{k['editor']}" if k["art"] == "editor" else f"kachel-{kennung}-{k['id']}"
            symbol = projekt / k["symbol"] if k["symbol"] else None
            if symbol and symbol.is_file():
                self._bilder[f"symbol-{schluessel}"] = symbol
            fehlt = not (projekt / (k["ordner"] or ".")).is_dir() if k["art"] == "ordner" else k["art"] != "seite" and (not k["start"] or not werkstatt.programm(projekt, k["start"][0]))      # eine Seite wie „Speicher“ hat kein Programm
            aus.append({"id": k["id"], "name": k["name"], "text": k["text"], "art": k["art"], "editor": k.get("editor"), "fehlt": fehlt, "versteckt": k["id"] in versteckt,
                        "symbol": self._bildweg(f"symbol-{schluessel}"), "laeuft": bool(self._editor_nummer(schluessel)), "ergebnis": self._laeufe.get(schluessel)})
        aus.sort(key=lambda k: ordnung.index(k["id"]) if k["id"] in ordnung else len(ordnung))      # Neues haengt sich hinten an
        teile = {}
        for was in ("spielen", "packen"):
            schluessel = f"kachel-{kennung}-{was}"
            laeuft = bool(self._editor_nummer(schluessel))
            teile[was] = {"laeuft": laeuft, "ergebnis": self._laeufe.get(schluessel),
                          "zeile": None} if werkstatt.lauf(projekt, was) else None
            if was == "packen" and teile[was]:
                teile[was].update(wartet=False, seit=None, dauer=None)
                if laeuft:
                    teile[was].update(self._packstand(schluessel), dauer=werkstatt.packdauer(kennung))
        teile["gepackt"] = {"laeuft": bool(self._editor_nummer(f"kachel-{kennung}-gepackt"))}
        try:
            version = aufnehmen.version(b or {}, projekt)
        except Fehler:
            version = None
        return {"kacheln": aus, "version": version, **teile}

    @staticmethod
    def _packstand(schluessel):
        try:
            gestartet = (ablage.zustand() / f"{schluessel}.json").stat().st_mtime
        except OSError:
            gestartet = None
        return werkstatt.packstand(ablage.zustand() / f"{schluessel}.txt", gestartet)

    def _editor_nummer(self, schluessel):
        """Prozessnummer des laufenden Editors oder None; er laeuft weiter, wenn Nehe.net zugeht, darum steht sie in einer Datei."""
        p = self.spiele.prozesse.get(schluessel)
        if p:
            return p.pid if p.poll() is None else None
        try:
            merk = ablage.lies_json(ablage.zustand() / f"{schluessel}.json") or {}
        except ValueError:
            return None
        return merk.get("pid") if merk.get("beginn") and spiele.beginn(merk.get("pid")) == merk["beginn"] else None

    def _grund(self, kennung, liste, ordner):
        return {"id": kennung, "name": liste.get("name") or kennung, "farbe": liste.get("farbe"), "bild": self._bildweg(liste.get("bild")),
                "symbol": self._bildweg(liste.get("symbol")), "zustand": "neu", "knopf": None, "nebenknopf": None, "fassung_da": None,
                "fassung_neu": liste.get("fassung"), "neu": liste.get("neu") or "", "groesse": liste.get("groesse"), "zu_laden": None,
                "ordner": str(ordner) if ordner else None, "einzeln": False, "quelle": "geladen", "freigegeben": True,
                "spielstaende": liste.get("spielstaende"), "fortschritt": None, "fehler": None, "editoren": [], "werkstatt": None,
                "version_da": None, "version_neu": liste.get("version"), "frei": None, "fehlt": 0}

    def _spiel_dort(self, kennung):
        angebot, da, merk = self._angebot(kennung), self._liste_da(kennung), self.spiele.alle().get(kennung)
        s = self._grund(kennung, angebot or da or {"name": (merk or {}).get("name")}, (merk or {}).get("pfad") or self.spiele.games() / kennung)
        s["einzeln"], s["freigegeben"] = bool((merk or {}).get("einzeln")), (angebot or {}).get("freigegeben", True)
        s["fassung_da"], s["version_da"] = da and da["fassung"], (da or {}).get("version")
        hier = self._ist_hier(kennung)
        neu = angebot if hier else self.listen.get(kennung)
        if neu and angebot and neu["fassung"] == angebot["fassung"]:
            alt = pruefen.dateien(da)
            s["zu_laden"] = sum(p["groesse"] for p in neu["pakete"] if any(alt.get(d["pfad"], {}).get("sha256") != d["sha256"] for d in p["dateien"]))
        if s["zu_laden"] or not da:
            try:
                s["frei"] = pruefen.platz(s["ordner"])[0]
                s["fehlt"] = max(0, (s["zu_laden"] or s["groesse"] or 0) - (self._geladen(kennung) if merk else 0) + laden.RESERVE - s["frei"])
            except OSError:
                pass
        verbunden, a, offen = hier or self.verbindung.lage == "verbunden", self.arbeiten.get(kennung), self.e.hole("offen", {}).get(kennung)
        spielen = self._knopf("spielen", "Spielen")
        if ("laeuft", kennung) in self._laufend:
            spielen = self._knopf("spielen", "Läuft", False)
        try:
            if merk:
                self.spiele.pruefe_platte(kennung)
        except Fehler as f:
            s.update(zustand="platte_fehlt", knopf=self._knopf("erneut", "Erneut suchen"), fehler={"code": f.code, "text": f.text, "schritt": f.schritt})
            return s
        if a:
            zustand = {"laden": ("prueft" if a.f.was == "pruefen" and a.daten.get("genau") else "laedt") if a.dran else "wartet",
                       "verlegen": "verlegt", "entfernen": "entfernt"}[a.art]
            s.update(zustand=zustand, knopf=self._knopf("anhalten", "Anhalten", a.art != "entfernen" and not a.halt.is_set()), fortschritt=a.f.als_dict())
            if a.art == "laden" and da:
                s["nebenknopf"] = spielen      # die alte Fassung laeuft bis zum Austausch
        elif offen and offen["grund"] == "laeuft":
            s.update(zustand="laeuft", knopf=self._knopf("spielen", "Läuft", False))
        elif offen and offen["grund"] == "fehler":
            m = next((m for m in reversed(self.meldungen) if m["spiel"] == kennung), None)
            f = {k: m[k] for k in ("code", "text", "schritt")} if m else {"code": "unterbrochen", "text": "Das Laden ist beim letzten Mal gescheitert.", "schritt": "Erneut versuchen."}
            s.update(zustand="fehler", fehler=f, knopf=self._knopf("fortsetzen", "Erneut versuchen", verbunden), nebenknopf=spielen if da else None)
        elif offen:
            s.update(zustand="angehalten", knopf=self._knopf("fortsetzen", "Fortsetzen", verbunden), nebenknopf=spielen if da else None)
            if s["zu_laden"]:
                fertig = min(s["zu_laden"], self._geladen(kennung))
                s["fortschritt"] = {"was": "laden", "paket": None, "pakete": None, "name": None, "fertig": fertig, "gesamt": s["zu_laden"],
                                    "anteil": fertig / s["zu_laden"], "tempo": None, "restzeit": None}
        elif not da:
            s.update(knopf=self._knopf("installieren", "Installieren", verbunden and bool(angebot)))
        elif angebot and angebot["fassung"] != da["fassung"]:
            s.update(zustand="update", knopf=self._knopf("aktualisieren", "Aktualisieren", verbunden), nebenknopf=spielen)
        else:
            s.update(zustand="bereit", knopf=spielen)
        if not a and ("laeuft", kennung) in self._laufend:
            s.update(zustand="laeuft", knopf=spielen, nebenknopf=None)
        return s

    def _geladen(self, kennung):
        try:
            return sum(d.stat().st_size for d in (laden.eigen(self.spiele.ordner(kennung)) / "laden").iterdir())
        except (OSError, TypeError):
            return 0

    @_merke(5)
    def _platten(self):
        return spiele.platten()

    @_merke(2)
    def _bereich_hier(self):
        b = freigeben.bereich(self.halle)
        for p in b["personen"]:
            p["online"] = any(self._online.get(g["id"]) for g in p["geraete"])
        return {**b, "angemeldete": self.besitzer.liste(), "passwort_gesetzt": self.besitzer.gesetzt(),
                "rechner": self.verbindung.rechner, "dienst": self._dienst}

    def _besitzerteil(self):
        if self.halle:
            return {"hier": True, "angemeldet": True, "einrichten_moeglich": False, "warten": 0, "bereich": self._bereich_hier(),
                    "regel": {"adresse": self._adresse_hier, "bestaetigt": self.e.hole("regel_adresse")}, "einrichten_jetzt": False,
                    "einladen_selbst": bool(einladen.zugang())}
        return {"hier": False, "angemeldet": bool(self._besitzer_wort), "einrichten_moeglich": bool(self._projektordner()),
                "warten": max(0, round(self._warten_bis - time.monotonic())), "bereich": self._bereich, "regel": None, "einrichten_jetzt": self._hat_spiele()}

    @staticmethod
    def _projektordner():
        """Hier koennte ein Besitzer eingerichtet werden: im Projektordner NeheNet."""
        if os.environ.get("NEHENET_FREIGABEN"):
            return Path(os.environ["NEHENET_FREIGABEN"])
        if not selbst.programmordner() and (ablage.PROGRAMM / "docs" / "KONZEPT.md").is_file():
            return ablage.PROGRAMM / "Freigaben"
        ort = eigenes.pfad("haupthaus")
        return ort / "Freigaben" if ort and (ort / "docs" / "KONZEPT.md").is_file() else None

    @_merke(5)
    def _hat_spiele(self):
        """Der Rechner mit den Spielen, nur fehlt noch der Besitzer: Einrichtung von selbst zeigen."""
        ort = self._projektordner()
        return bool(ort and ort.is_dir() and bestand.Bestand(ort).spiele())

    def _offenhalten(self):
        """Warum Nehe.net und die Leitung nach dem Schliessen des Fensters noch gebraucht werden."""
        d = self._dienstprogramm
        spiel = any(art == "laeuft" or (art == "editor" and n.startswith("kachel-") and n.endswith(("-spielen", "-gepackt"))) for art, n in self._laufend)
        return {"spiel": spiel, "laedt_jemand": bool(d and d.laedt_jemand())}

    def stand(self):
        with self._bedingung:
            nummer = self._nummer
        hier = [k for k in self.halle.spiele() if self.halle.fassungen(k)] if self.halle else []
        dort = [k for k in {**self.angebot, **self.spiele.alle()} if k not in hier] if not self.halle else [k for k in self.spiele.alle() if k not in hier]
        v = self.verbindung
        eintraege = [self._spiel_hier(k) for k in hier] + [self._spiel_dort(k) for k in dort] + [self._werkzeug(k) for k in (self.halle.werkbank() if self.halle else ()) if k not in dort]
        return {
            "format": 1, "nummer": nummer, "beispiel": None, "erster_start": not self.halle and not self.e.hole("nehenet"),
            "nach_vorn": self.nach_vorn, "auswahl": self.auswahl, "tutorial": not self.e.hole("tutorial_gesehen"),
            "nachsehen": {"laeuft": self._nachsehen, "fertig": self._nachgesehen}, "offenhalten": self._offenhalten(), "ansicht": self.e.hole("ansicht", "spiel"), "leiste": self.e.hole("leiste"), "programm": dict(self.programm),
            "ordner": {"nehenet": self.e.hole("nehenet"), "games": str(self.spiele.games()), "vorschlag": str(Path.home() / "Nehe.net"), "platten": self._platten()},
            "verbindung": {"lage": "verbinde" if self.arbeitet else v.lage, "farbe": "gelb" if self.arbeitet else v.farbe, "text": "Verbinde …" if self.arbeitet else v.text,
                           "netz": v.netz, "rechner": v.rechner or self.e.hole("rechner"), "schluessel_noetig": v.schluessel_noetig and not self.arbeitet,
                           "zurueck_moeglich": bool(self.e.hole("profil_vorher")) and v.netz["art"] == "nehenet" and not self.halle, "arbeitet": self.arbeitet,
                           "beigetreten": self._beigetreten[0] if time.monotonic() - self._beigetreten[1] < 300 else None,
                           "naechster_versuch": max(0, round(self.naechster - time.monotonic())) if self.naechster else None, "schritte": [dict(s) for s in v.schritte]},
            "spiele": spiele.sortiert(eintraege, self.e.hole("reihenfolge")),
            "meldungen": list(self.meldungen), "reste": [{k: w for k, w in r.items() if k != "ort"} for r in self.reste], "besitzer": self._besitzerteil()}

    # Aktionen
    def tun(self, aktion, daten):
        tat = getattr(self, "tu_" + aktion, None) if aktion.replace("_", "").isalnum() else None
        try:
            if tat:
                antwort = tat(daten)
            elif aktion in freigeben.AKTIONEN or aktion == "geraet_widerrufen":
                antwort = self._als_besitzer(aktion, daten)
            else:
                raise Fehler("unbekannt", f"Die Aktion „{aktion[:40]}“ gibt es nicht.")
        finally:
            self.aendern()
        return {"ok": True, **(antwort or {})}

    def _spiel(self, daten, da=False):
        kennung = daten.get("spiel")
        if not isinstance(kennung, str) or not pruefen.KENNUNG.fullmatch(kennung) or kennung not in {**self.angebot, **self.spiele.alle()} and not (self.halle and kennung in self.halle.spiele()):
            raise Fehler("spiel_unbekannt", "Dieses Spiel gibt es hier nicht.")
        if da and kennung not in self.spiele.alle():
            raise Fehler("nicht_installiert", "Das Spiel ist hier nicht installiert.")
        return kennung

    def tu_guete(self, daten):
        """Ping, Weg und Tempo: zum Rechner mit den Spielen, am Hauptrechner zu einem Geraet („geraet“)."""
        if not self.halle:
            return {"guete": guete.miss(self.ts, name=self.verbindung.rechner or self.e.hole("rechner"))}
        if not isinstance(daten.get("geraet"), str) or not daten["geraet"]:
            raise Fehler("unbekannt", "Es fehlt, zu welchem Gerät gemessen werden soll.")
        return {"guete": guete.miss(self.ts, kennung=daten["geraet"])}

    def tu_erneut(self, daten):
        self._gruendlich = True
        self._wecker.set()

    def tu_nachsehen(self, daten):
        """Der Knopf mit den zwei Pfeilen: Spiele und Nehe.net selbst."""
        self._nachsehen = True
        self.tu_erneut(daten)
        threading.Thread(target=self._suche_programm, daemon=True).start()

    def tu_tutorial_gesehen(self, daten):
        self.e.setze(tutorial_gesehen=None if daten.get("nochmal") else True)

    def tu_ansicht(self, daten):
        self.e.setze(ansicht="entwickler" if daten.get("ansicht") == "entwickler" else "spiel")

    def tu_leiste(self, daten):
        """Gezogene Breite der Spieleliste."""
        breite = daten.get("breite")
        if type(breite) not in (int, float) or not 100 <= breite <= 4000:
            raise Fehler("breite", "Diese Breite geht nicht.")
        self.e.setze(leiste=round(breite))

    def tu_spiele_ordnen(self, daten):
        """ordnung: Kennungen, wie sie nach dem Ziehen stehen; nicht gezeigte Eintraege behalten ihren Platz."""
        ordnung = daten.get("ordnung")
        if not isinstance(ordnung, list) or not all(isinstance(k, str) and pruefen.KENNUNG.fullmatch(k) for k in ordnung):
            raise Fehler("ordnung", "Die Reihenfolge ist nicht lesbar.")
        self.e.setze(reihenfolge=spiele.umgeordnet(self.e.hole("reihenfolge"), [s["id"] for s in self.stand()["spiele"]], ordnung))

    def tu_nach_vorn(self, daten):
        self.nach_vorn += 1
        if daten.get("spiel"):
            self.auswahl = daten["spiel"]

    def tu_rechner_setzen(self, daten):
        name = str(daten.get("rechner") or "").strip().strip("`").rstrip(".").lower()
        if not verbinden.NAME.fullmatch(name) or name.replace(".", "").isdigit():
            raise Fehler("rechner_name", "Das ist kein Rechnername.", "Den Namen aus der Einladung einfügen, nicht die Zahlenadresse.")
        self.e.setze(rechner=name, adresse=None)
        self.tu_erneut(daten)

    def tu_einladung_lesen(self, daten):
        schluessel, rechner = verbinden.lies_einladung(daten.get("text"))
        return {"rechner": rechner, "schluessel_da": bool(schluessel)}

    def _eigene_kennung(self):
        try:
            return (self.ts.stand().get("Self") or {}).get("ID")
        except Fehler:
            return None

    def tu_verbinden(self, daten):
        schluessel, rechner = verbinden.lies_einladung(daten.get("text"))
        rechner = rechner or daten.get("rechner")
        if not schluessel:
            if rechner and not daten.get("rechner"):
                self.tu_rechner_setzen({"rechner": rechner})
            raise Fehler("schluessel_fehlt", "Darin steht kein Einmalschlüssel, er beginnt mit tskey-auth-.", "Die ganze private Nachricht des Gastgebers kopieren.")
        if rechner:
            self.tu_rechner_setzen({"rechner": rechner})

        self._beigetreten = (None, 0)

        def alles():
            hosts = next((r["ort"] for r in reste.suche() if r["id"] == "hosts"), None)      # Passwort nur einmal
            vorher = self._eigene_kennung()
            verbinden.melde_an(self.ts, schluessel, self.e, hosts)
            self._beigetreten = ("schon_dabei" if vorher and vorher == self._eigene_kennung() else "neu", time.monotonic())
            self._leitung_zu = False
            leitung.merke(self.e.hole("profil_vorher"))
            if self.e.hole("bediener"):
                leitung.richte_einheit_ein(selbst.startbefehl())
            self.reste = reste.suche()
        self._hinten(alles)

    def tu_wechseln(self, daten):
        if not self.e.hole("profil_nehenet"):
            raise Fehler("schluessel_noetig", "Dieser Rechner war noch nicht bei Nehe.net angemeldet.", "Füge die Einladung oder den Einmalschlüssel ein.")
        self._leitung_zu = False
        self._hinten(verbinden.wechsle, self.ts, self.e.hole("profil_nehenet"))

    def tu_zurueck_wechseln(self, daten):
        if not self.e.hole("profil_vorher"):
            raise Fehler("kein_netz", "Es ist kein früheres Netz bekannt.")
        self._leitung_zu = True
        leitung.vergiss()
        self._hinten(verbinden.wechsle, self.ts, self.e.hole("profil_vorher"))

    def tu_spiel_loeschen(self, daten):
        """Alles auf einmal: Freigabe, Gepacktes und das hier Installierte."""
        kennung = self._spiel(daten)
        if self.spiele.laeuft(kennung):
            raise Fehler("laeuft_schon", "Das Spiel läuft gerade.", "Erst beenden, dann löschen.")
        if kennung in self.arbeiten:
            raise Fehler("beschaeftigt", "An diesem Spiel wird gerade gearbeitet.", "Erst anhalten oder abwarten.")
        if self.halle and self._dienstprogramm and self._dienstprogramm.laedt_jemand():
            raise Fehler("laedt_jemand", "Gerade lädt jemand etwas von dir.", "Abwarten, dann löschen.")
        antwort = self._als_besitzer("spiel_loeschen", daten)
        if self.spiele.ordner(kennung):
            self._reihe_ein(kennung, Arbeit("entfernen"))
        return antwort

    def tu_abmelden(self, daten):
        if self.halle:
            raise Fehler("hauptrechner", "Dieser Rechner stellt die Spiele bereit und bleibt angemeldet.")
        self._beigetreten = (None, 0)

        def alles():
            gesagt = self._sag_ab()
            try:
                leitung.vergiss()
                verbinden.melde_ab(self.ts, self.e)
            except Exception:
                if gesagt:
                    self._sag_ab(zurueck=True)
                raise
        self._hinten(alles)

    def _sag_ab(self, zurueck=False):
        """Sagt dem Gastgeber, dass dieses Geraet geht, damit es bei ihm nicht stehen bleibt. Ist er aus, geht das Abmelden trotzdem."""
        try:
            self.fern().json("/abmelden", {"zurueck": zurueck}, frist=4)
            return True
        except Fehler as f:
            protokoll.sag(f"Abmelden beim Gastgeber: {f.code}")
            return False

    def tu_geraet_melden(self, daten):
        """Meldung des Systems, falls das Fenster gerade nicht vorn ist."""
        if ort := shutil.which("notify-send"):
            subprocess.Popen([ort, "-a", "Nehe.net", "-i", str(ablage.PROGRAMM / "fenster" / "symbol.svg"), "--", "Neues Gerät wartet", html.escape(f"„{str(daten.get('name'))[:60]}“ braucht noch einen Namen.")],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def tu_tailscale_installieren(self, daten):
        self._hinten(verbinden.installiere, self.ts)

    def tu_tailscale_einschalten(self, daten):
        self._hinten(verbinden.schalte_ein, self.ts)

    def tu_tailscale_verbinden(self, daten):
        self._hinten(verbinden.verbinde, self.ts)

    def tu_ordner_waehlen(self, daten):
        ziel = spiele.pruefe_ziel(daten.get("pfad"))
        if self.arbeiten:
            raise Fehler("beschaeftigt", "Gerade wird noch an einem Spiel gearbeitet.", "Erst anhalten oder abwarten.")
        if any(not e.get("einzeln") for e in self.spiele.alle().values()):
            raise Fehler("games_da", "Es sind schon Spiele installiert.", "Den Spiele-Ordner im Zahnrad verlegen.")
        try:
            (ziel / "Bibliothek").mkdir(parents=True, exist_ok=True)
            alt, neu = selbst.programmordner(), selbst.ziehe_um(ziel)
        except OSError as f:
            raise Fehler("ordner_gesperrt", f"In {ziel} lässt sich nichts anlegen.", "Einen anderen Ordner wählen.") from f
        self.e.setze(nehenet=str(ziel), games=None, games_platte=spiele.einhaengepunkt(ziel))
        if neu and neu != alt:
            self.e.setze(altes_programm=str(alt))
            selbst.merke_ort(neu)
            if self.e.hole("bediener"):
                leitung.richte_einheit_ein([sys.executable, str(neu / "starter.py")])
        return {"pfad": str(ziel)}

    def tu_ordner_anlegen(self, daten):
        name = str(daten.get("name") or "").strip()
        if not name or name in (".", "..") or "/" in name or len(name.encode()) > 200 or any(ord(z) < 32 for z in name):
            raise Fehler("ordner_name", "So kann ein Ordner nicht heißen.", "Einen Namen ohne Schrägstrich eingeben.")
        ziel = spiele.pruefe_ziel(str(Path(str(daten.get("eltern") or "")) / name))
        try:
            ziel.mkdir(parents=True, exist_ok=True)
        except OSError as f:
            raise Fehler("ordner_gesperrt", f"{ziel} lässt sich nicht anlegen.", "Einen anderen Ort wählen.") from f
        return {"pfad": str(ziel)}

    def tu_ordner_pruefen(self, daten):
        ziel = spiele.pruefe_ziel(daten.get("pfad"))
        frei, noetig = pruefen.platz(ziel)[0], 0
        if daten.get("spiel"):
            kennung = self._spiel(daten)
            noetig = (self._angebot(kennung) or self._liste_da(kennung) or {}).get("groesse") or 0
        return {"pfad": str(ziel), "frei": frei, "noetig": noetig, "reicht": frei >= noetig + laden.RESERVE}

    def tu_installieren(self, daten):
        kennung = self._spiel(daten)
        angebot = self._angebot(kennung)
        if not angebot:
            raise Fehler("nicht_im_angebot", "Dieses Spiel wird gerade nicht angeboten.")
        if kennung in self.arbeiten:
            raise Fehler("beschaeftigt", "An diesem Spiel wird schon gearbeitet.")
        self.spiele.lege_an(kennung, angebot["name"], daten.get("ordner"))
        self._reihe_ein(kennung, Arbeit("laden"))

    def tu_aktualisieren(self, daten):
        kennung = self._spiel(daten, da=True)
        self._reihe_ein(kennung, Arbeit("laden", genau=self.e.hole("offen", {}).get(kennung, {}).get("genau", False)))

    tu_fortsetzen = tu_aktualisieren

    def tu_reparieren(self, daten):
        self._reihe_ein(self._spiel(daten, da=True), Arbeit("laden", genau=True))

    def tu_anhalten(self, daten):
        a = self.arbeiten.get(self._spiel(daten))
        if a and a.art != "entfernen":
            a.anhalten()

    def tu_pakete_installieren(self, daten):
        return {"pakete": pakete.installiere(self.ts)}

    def tu_spielen(self, daten):
        kennung = self._spiel(daten)
        if not daten.get("trotzdem"):
            pakete.pruefe()
        if self._ist_hier(kennung) and not self.halle.aktuell(kennung):
            p = starte_aus_paket(self.spiele, self.halle, kennung)
        else:
            a = self.arbeiten.get(kennung)
            if a and (a.art != "laden" or a.f.was == "tauschen"):
                raise Fehler("beschaeftigt", "An diesem Spiel wird gerade gearbeitet.", "Kurz warten.")
            p = self.spiele.starte(kennung)
        self._laufend = self._laufend | {("laeuft", kennung)}
        threading.Thread(target=self._sieh_zu, args=(kennung, p), daemon=True).start()

    def _sieh_zu(self, kennung, prozess):
        wert = spiele.bald_beendet(prozess)
        if wert:
            self.melde(Fehler("absturz", f"Das Spiel hat sich gleich wieder beendet (Code {wert}).", "Reparieren. Hilft das nicht, den Bericht schicken."), kennung)
        elif reste.ist_spiel(kennung) and not self.halle and prozess.wait() == 0:
            self._raeume_reste()

    def _raeume_reste(self):
        """Das neue Spiel lief einmal sauber: Dateien des alten Installierers gehen von selbst weg. Spielstaende nie, nichts mit Passwort."""
        ids = [r["id"] for r in reste.suche() if not r["passwort"]]
        if not ids:
            return
        try:
            reste.entferne(ids, self.ts)
            self.melde(Fehler("reste_weg", "Die Dateien des alten Installierers sind weggeräumt. Deine Spielstände sind noch da.", None), None, "hinweis")
        except Fehler as f:
            protokoll.fehler("Reste", f)
        self.reste = reste.suche()
        self.aendern()

    def tu_verlegen(self, daten):
        kennung = self._spiel(daten, da=True)
        ziel = spiele.pruefe_ziel(daten.get("ordner"))
        self._reihe_ein(kennung, Arbeit("verlegen", ordner=str(ziel), einzeln=ziel != self.spiele.games()))

    def tu_games_verlegen(self, daten):
        ziel = spiele.pruefe_ziel(daten.get("ordner"))
        dabei = [k for k, e in self.spiele.alle().items() if not e.get("einzeln")]
        if any(k in self.arbeiten for k in dabei):
            raise Fehler("beschaeftigt", "Gerade wird noch an einem Spiel gearbeitet.", "Erst anhalten oder abwarten.")
        for k in dabei:
            self.spiele.pruefe_platte(k)
        for k in dabei:
            self._reihe_ein(k, Arbeit("verlegen", ordner=str(ziel), einzeln=False, games_danach=True))
        if not dabei:
            self._games_fertig(ziel)

    def tu_deinstallieren(self, daten):
        self._reihe_ein(self._spiel(daten, da=True), Arbeit("entfernen"))

    def tu_ordner_oeffnen(self, daten):
        if daten.get("editor"):
            _, projekt, ed = self._editor(daten)
            ordner = projekt / (ed.get("ordner") or ".")
        else:
            ordner = self._ort(self._spiel(daten))
        self._zeige_ordner(ordner)

    @staticmethod
    def _zeige_ordner(ordner):
        if not ordner or not Path(ordner).is_dir():
            raise Fehler("ordner_fehlt", "Den Ordner gibt es noch nicht.")
        subprocess.Popen(["xdg-open", str(ordner)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def tu_nehenet_deinstallieren(self, daten):
        if self.halle:
            raise Fehler("hauptrechner", "Auf diesem Rechner liegen die Freigaben, hier wird nichts entfernt.")
        if self.arbeiten:
            raise Fehler("beschaeftigt", "Gerade wird noch an einem Spiel gearbeitet.", "Erst anhalten oder abwarten.")
        if daten.get("spiele_behalten") is not True:
            for kennung in self.spiele.alle():
                self.spiele.entferne(kennung)
        leitung.trenne(self.ts)
        leitung.entferne_einheit()
        self.spiele.raeume_eintraege()
        (ablage.daten() / "applications" / "nehenet.desktop").unlink(missing_ok=True)
        ordner = selbst.programmordner()
        if ordner:
            shutil.rmtree(ordner, ignore_errors=True)
        for o in (self.spiele.games(), ordner and ordner.parent):
            try:
                o and o.rmdir()      # nur, wenn leer
            except OSError:
                pass
        shutil.rmtree(ablage.konfig(), ignore_errors=True)
        shutil.rmtree(ablage.zustand(), ignore_errors=True)
        self._beende_bald()

    def _beende_bald(self):
        threading.Timer(0.5, self.ende.set).start()      # erst noch antworten

    def tu_reste_entfernen(self, daten):
        ids = [i for i in daten.get("ids") or [] if isinstance(i, str)]

        def weg():
            try:
                reste.entferne(ids, self.ts)
            finally:
                self.reste = reste.suche()
        self._hinten(weg)

    def tu_bericht(self, daten):
        kurz, voll = bericht.schreibe(self.stand(), self.ts.fassung())
        return {"kurz": kurz, "voll": voll}

    def tu_bericht_speichern(self, daten):
        ziel = Path(daten.get("pfad") or Path.home() / "Nehe.net-Bericht.txt").expanduser()
        if not ziel.is_absolute() or ziel.is_dir():
            raise Fehler("ordner", "Bitte einen vollständigen Dateinamen angeben.")
        ablage.schreib(ziel, self.tu_bericht({})["voll"])
        return {"pfad": str(ziel)}

    def tu_meldung_weg(self, daten):
        with self._wache:
            self.meldungen = collections.deque((m for m in self.meldungen if m["id"] != daten.get("id")), maxlen=20)

    def tu_neu_starten(self, daten):
        """suchen: vorher nach einer neuen Fassung sehen und sie laden. Neu gestartet wird in jedem Fall, auch ohne Netz."""
        def los():
            if daten.get("suchen"):
                with self._selbst_dran:      # laeuft die Suche schon, auf sie warten
                    self._hole_programm()
            self.neustart = True
            self._beende_bald()
        threading.Thread(target=los, daemon=True).start()

    def tu_beenden(self, daten):
        self._beende_bald()

    # Besitzer
    def tu_besitzer_anmelden(self, daten):
        if self.halle:
            return
        try:
            antwort = self.fern().json("/besitzer/anmelden", {"passwort": daten.get("passwort"), "bleiben": bool(daten.get("bleiben"))}, frist=15)
        except Fehler as f:
            self._warten_bis = time.monotonic() + (f.mehr.get("warten") or 0)
            raise
        self._besitzer_wort = antwort["wort"]
        self.e.setze(besitzer_wort=antwort["wort"] if daten.get("bleiben") else None)
        self._hole_bereich()
        self.tu_erneut(daten)

    def tu_besitzer_abmelden(self, daten):
        if self._besitzer_wort:
            try:
                self.fern().json("/besitzer/abmelden", {})
            finally:
                self._vergiss_anmeldung()
                self.tu_erneut(daten)

    def _als_besitzer(self, aktion, daten):
        if self.halle:
            self._merk__bereich_hier = (0, None)
            if aktion == "geraet_widerrufen":
                return self.besitzer.widerrufe(daten.get("id"))
            antwort = freigeben.AKTIONEN[aktion](self.halle, daten)
            if aktion == "freigeben":
                if daten["spiel"] not in self.arbeiten:
                    self._offen(daten["spiel"])      # ein Fehler bei der vorigen Fassung zaehlt nicht mehr
                self._wecker.set()      # holt die eigene Kopie
            return antwort
        if not self._besitzer_wort:
            raise Fehler("nicht_besitzer", "Dafür musst du als Besitzer angemeldet sein.")
        antwort = self.fern().json(f"/besitzer/tun/{aktion}", daten, frist=120)
        self._hole_bereich()
        self._wecker.set()
        return antwort

    def tu_einladung(self, daten):
        if not self.halle and not self._besitzer_wort:
            raise Fehler("nicht_besitzer", "Dafür musst du als Besitzer angemeldet sein.")
        rechner = self.verbindung.rechner if self.halle else (self._bereich or {}).get("rechner")
        quelle = selbst.quelle(self.e)
        befehl = f"curl -fsSL {quelle}/releases/latest/download/installieren.sh | bash" if quelle else None
        schluessel = daten.get("schluessel")
        if self.halle and (neu := einladen.finde(schluessel)):      # der Zugang, einmalig; gemerkt erst, wenn er wirklich taugt
            schluessel = einladen.erzeuge(neu)
            einladen.merke(neu)
        elif self.halle and not schluessel:
            if not (alt := einladen.zugang()):
                raise Fehler("zugang_fehlt", "Der Zugang zum Einladen ist noch nicht eingerichtet.", "Einmal anlegen und einfügen.")
            try:
                schluessel = einladen.erzeuge(alt)
            except Fehler as f:
                if f.code in ("zugang_ungueltig", "zugang_rechte"):
                    einladen.vergiss()
                raise
        return {"nachricht": verbinden.schreib_einladung(schluessel, rechner, befehl)}

    def _nur_hier(self):
        if not self.halle:
            raise Fehler("nur_hauptrechner", "Das geht nur am Rechner, der die Spiele bereitstellt.")

    def tu_besitzer_einrichten(self, daten):
        ort = self._projektordner()
        if self.halle or not ort:
            raise Fehler("einrichten", "Hier ist schon ein Besitzer eingerichtet." if self.halle else "Der Ordner NeheNet mit den Freigaben liegt nicht auf diesem Rechner.")
        ort.mkdir(parents=True, exist_ok=True)
        Besitzer(ort).setze_passwort(daten.get("passwort"))
        self.e.setze(freigaben=str(ort))
        self._oeffne_halle()
        self._stelle_bereit()
        self.tu_erneut(daten)

    def tu_leitung_einrichten(self, daten):
        """Einmal mit Passwort; danach geht die Leitung mit Nehe.net an und aus."""
        self._nur_hier()

        def alles():
            verbinden.trage_bediener_ein(self.ts, self.e)
            leitung.richte_einheit_ein(selbst.startbefehl())
        self._hinten(alles)

    def tu_regel(self, daten):
        """Fertiger Text fuer die Zugriffsregel, mit der Adresse dieses Rechners."""
        self._nur_hier()
        if not self._adresse_hier:
            raise Fehler("adresse_fehlt", "Die Adresse dieses Rechners ist noch nicht bekannt.", "Erst Tailscale verbinden.")
        return {"text": verbinden.schreib_regel(self._adresse_hier), "seite": verbinden.REGELSEITE}

    def tu_regel_bestaetigen(self, daten):
        self._nur_hier()
        if not self._adresse_hier:
            raise Fehler("adresse_fehlt", "Die Adresse dieses Rechners ist noch nicht bekannt.", "Erst Tailscale verbinden.")
        self.e.setze(regel_adresse=self._adresse_hier)

    def tu_passwort_setzen(self, daten):
        self._nur_hier()
        if daten.get("alt"):
            self.besitzer.pruefe_passwort(daten["alt"], "hier")
        elif self.ts.als_root(["/usr/bin/true"]).returncode:
            raise Fehler("passwort_abgebrochen", "Ohne das Systempasswort geht das nicht.")
        self.besitzer.setze_passwort(daten.get("neu"))

    def tu_dienst_einschalten(self, daten):
        self._nur_hier()
        self.e.setze(bereitstellen=True)
        self._stelle_nicht_bereit()
        self._stelle_bereit()
        self.tu_erneut(daten)

    def tu_dienst_ausschalten(self, daten):
        self._nur_hier()
        self.e.setze(bereitstellen=False)
        self._stelle_nicht_bereit()
        self.tu_erneut(daten)

    def _editor(self, daten):
        self._nur_hier()
        kennung = daten.get("spiel")
        if kennung not in self.halle.werkbank():
            kennung = self._spiel(daten)
        b, projekt = self.halle.projekt(kennung)
        ed = next((e for e in (b or {}).get("editoren") or [] if e.get("id") == daten.get("editor")), None)
        if not ed:
            raise Fehler("editor_unbekannt", "Diesen Editor gibt es hier nicht.")
        return f"editor-{kennung}-{ed['id']}", projekt, ed

    def tu_editor_starten(self, daten):
        schluessel, projekt, ed = self._editor(daten)
        erstes = str(projekt / ed["start"][0]) if (projekt / ed["start"][0]).is_file() else ed["start"][0]
        befehl = [erstes, *ed["start"][1:]]
        if self._editor_nummer(schluessel):      # der zweite Start holt das offene Fenster nach vorn und endet
            p = spiele.starte_programm(befehl, projekt, f"{schluessel}-vorn")
            threading.Thread(target=p.wait, daemon=True).start()
            return
        p = self.spiele.prozesse[schluessel] = spiele.starte_programm(befehl, projekt, schluessel)
        ablage.schreib_json(ablage.zustand() / f"{schluessel}.json", {"pid": p.pid, "beginn": spiele.beginn(p.pid)})
        threading.Thread(target=self._sieh_editor_zu, args=(daten["spiel"], ed.get("name") or "Der Editor", p), daemon=True).start()

    # Entwicklerseite
    def _projekt(self, daten):
        self._nur_hier()
        b, projekt = self.halle.projekt(daten.get("spiel")) if isinstance(daten.get("spiel"), str) and pruefen.KENNUNG.fullmatch(daten["spiel"]) else (None, None)
        if not projekt:
            raise Fehler("projekt_fehlt", "Dieses Projekt gibt es hier nicht.")
        return daten["spiel"], b, projekt

    def tu_kachel_starten(self, daten):
        kennung, b, projekt = self._projekt(daten)
        k = next((k for k in werkstatt.kacheln(b, projekt) if k["id"] == daten.get("kachel")), None)
        if not k:
            raise Fehler("kachel_unbekannt", "Diese Kachel gibt es nicht mehr.")
        if k["art"] == "editor":
            return self.tu_editor_starten({"spiel": kennung, "editor": k["editor"]})
        if k["art"] == "ordner":
            return self._zeige_ordner(projekt / (k["ordner"] or "."))
        self._starte_werkzeug(kennung, k["id"], k["name"], k["start"], projekt, k["art"] == "lauf")

    def tu_entwicklung_spielen(self, daten):
        """Entwicklungsstand ueber spielen.sh des Projekts."""
        kennung, _, projekt = self._projekt(daten)
        self._starte_werkzeug(kennung, "spielen", "Der Entwicklungsstand", werkstatt.lauf(projekt, "spielen"), projekt, False, einmal=True)

    def tu_gepackt_spielen(self, daten):
        """Neueste gepackte Fassung aus dem Paketordner, zum Testen vor dem Freigeben."""
        kennung, b, _ = self._projekt(daten)
        ordner = freigeben.paketordner(self.halle, kennung)
        if not ordner:
            raise Fehler("paket_fehlt", "Der Paketordner fehlt oder wird gerade neu gepackt.", "Das Spiel packen, dann geht es wieder.")
        if self._editor_nummer(f"kachel-{kennung}-packen"):
            raise Fehler("beschaeftigt", "Das Spiel wird gerade gepackt.", "Warten, bis das Packen fertig ist.")
        self._starte_werkzeug(kennung, "gepackt", "Die gepackte Fassung", [str(pruefen.im_ordner(ordner, b["start"][0])), *b["start"][1:]], ordner, False, einmal=True)

    def _speicher_hier(self):
        self._nur_hier()
        if not self._speicher:
            self._speicher = speicher.Speicher(self.halle.ordner.resolve().parent.parent)
        return self._speicher

    def tu_speicher(self, daten):
        return {"speicher": self._speicher_hier().stand(bool(daten.get("neu")))}

    def tu_speicher_loeschen(self, daten):
        return {"frei_geworden": self._speicher_hier().loesche(str(daten.get("name")), str(daten.get("was")))}

    def tu_packen(self, daten):
        kennung, _, projekt = self._projekt(daten)
        self._starte_werkzeug(kennung, "packen", "Packen", werkstatt.lauf(projekt, "packen"), projekt, True)

    def _starte_werkzeug(self, kennung, was, name, start, projekt, lauf, einmal=False):
        schluessel, erstes = f"kachel-{kennung}-{was}", start and werkstatt.programm(projekt, start[0])
        if not erstes:
            raise Fehler("start_fehlt", f"{name}: Das Programm dafür fehlt.")
        if (lauf or einmal) and self._editor_nummer(schluessel):
            raise Fehler("laeuft_schon", f"{name} läuft schon.")
        p = self.spiele.prozesse[schluessel] = spiele.starte_programm([erstes, *start[1:]], projekt, schluessel)
        ablage.schreib_json(ablage.zustand() / f"{schluessel}.json", {"pid": p.pid, "beginn": spiele.beginn(p.pid)})
        self._laeufe.pop(schluessel, None)
        self._laufend = self._laufend | {("editor", schluessel)}

        def zusehen():
            wert = p.wait() if lauf else spiele.bald_beendet(p)
            if was == "packen" and not wert and (seit := self._packstand(schluessel)["seit"]):
                werkstatt.merke_packdauer(kennung, time.time() - seit)
            if lauf:
                self._laeufe[schluessel] = {"ok": not wert, "text": ("Fertig" if was != "einbauen" else werkstatt.letzte_zeile(ablage.zustand() / f"{schluessel}.txt") or "Fertig") if not wert else werkstatt.letzte_zeile(ablage.zustand() / f"{schluessel}.txt") or f"Code {wert}"}
                self.aendern()
            if wert:
                self.melde(Fehler("werkzeug_ende", f"{name} endete mit einem Fehler (Code {wert}).", werkstatt.letzte_zeile(ablage.zustand() / f"{schluessel}.txt")), kennung)
        threading.Thread(target=zusehen, daemon=True).start()

    def tu_kacheln_ordnen(self, daten):
        """ordnung: Kennungen in neuer Reihenfolge; aus: ausgeblendete. Je nur bei Aenderung."""
        kennung, _, _ = self._projekt(daten)
        for feld, name in (("ordnung", "kacheln"), ("aus", "kacheln_aus")):
            if isinstance(daten.get(feld), list):
                self.e.setze(**{name: {**self.e.hole(name, {}), kennung: [str(k)[:60] for k in daten[feld][:100]]}})

    def _sieh_editor_zu(self, kennung, name, p):
        if wert := spiele.bald_beendet(p):
            self.melde(Fehler("editor_ende", f"{name} ist gleich wieder zugegangen (Code {wert}).", "Das Protokoll beim Editor ansehen."), kennung)

    def tu_editor_beenden(self, daten):
        """Freundlich: Der Editor fragt selbst nach, wenn etwas ungespeichert ist."""
        nummer = self._editor_nummer(self._editor(daten)[0])
        if nummer:
            os.kill(nummer, signal.SIGTERM)


def starte_aus_paket(alle, halle, kennung):
    b, projekt = halle.projekt(kennung)
    if not b:
        raise Fehler("projekt_fehlt", "Das Projekt des Spiels ist nicht zu finden.", "Das Spiel neu packen.")
    return alle.starte(kennung, (projekt / b["paket"]).resolve(), b["start"])

