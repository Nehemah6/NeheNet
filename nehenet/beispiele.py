"""Erfundene Zustaende zum Ansehen des Fensters, ohne Verbindung und ohne Wirkung."""

import struct
import threading
import time
import zlib

from . import eigenes
from .spiele import sortiert, umgeordnet

LAGEN = ("erster", "neu", "bereit", "laedt", "angehalten", "update", "falsches_netz", "rechner_aus", "fehler", "eng", "freischalten", "tutorial", "besitzer", "entwickler", "packt", "einrichten", "regel")
SYMBOL, BILD = eigenes.pfad("beispielsymbol"), eigenes.pfad("beispielbild")      # nur beim Besitzer da, sonst ein Farbverlauf
GB = 1000 ** 3
MB = 1000 ** 2
SCHRITTE = (("programm", "Tailscale ist installiert"), ("dienst", "Tailscale läuft"), ("angemeldet", "Angemeldet"),
            ("netz", "Im richtigen Netz"), ("rechner", "Rechner gefunden"), ("adresse", "Adresse bekannt"),
            ("spiele", "Spiele erreichbar"))


def _png(farbe, breite=640, hoehe=360):
    """Ein einfacher Farbverlauf als PNG."""
    r, g, b = (int(farbe[i:i + 2], 16) for i in (1, 3, 5))
    zeilen = bytearray()
    for y in range(hoehe):
        hell = 1.25 - y / hoehe
        zeilen += b"\0" + bytes(min(255, int(k * hell)) for k in (r, g, b)) * breite

    def stueck(art, inhalt):
        return struct.pack(">I", len(inhalt)) + art + inhalt + struct.pack(">I", zlib.crc32(art + inhalt))
    return (b"\x89PNG\r\n\x1a\n" + stueck(b"IHDR", struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0))
            + stueck(b"IDAT", zlib.compress(bytes(zeilen))) + stueck(b"IEND", b""))


def _schritte(kaputt=None, code=None, text=None, schritt=None, knopf=None):
    liste, zustand = [], "ok"
    for kennung, name in SCHRITTE:
        hier = kennung == kaputt
        if hier:
            zustand = "fehler"
        liste.append({"id": kennung, "name": name, "zustand": zustand, "code": code if hier else None,
                      "text": text if hier else None, "schritt": schritt if hier else None, "knopf": knopf if hier else None})
        if hier:
            zustand = "offen"
    return liste


def _verbindung(lage="verbunden"):
    v = {"lage": lage, "farbe": "gruen", "text": "Verbunden mit Nehe.net", "netz": {"art": "nehenet", "name": "Nehe.net"},
         "rechner": "rechner.beispiel.ts.net", "schluessel_noetig": False, "zurueck_moeglich": False, "beigetreten": None,
         "naechster_versuch": None, "arbeitet": False, "schritte": _schritte()}
    if lage == "hauptrechner":
        v["text"] = "Dieser Rechner stellt die Spiele bereit"
    elif lage == "getrennt":
        v.update(farbe="rot", text="Nicht verbunden", netz={"art": "keins", "name": None}, rechner=None, schluessel_noetig=True,
                 schritte=_schritte("angemeldet", "nicht_angemeldet", "Dieser Rechner ist bei Tailscale nicht angemeldet.",
                                    "Füge die Einladung oder den Einmalschlüssel ein.",
                                    {"aktion": "eingabe_schluessel", "name": "Schlüssel eingeben", "daten": {}}))
    elif lage == "falsches_netz":
        v.update(farbe="orange", text="Verbunden mit deinem eigenen Netz, nicht mit Nehe.net",
                 netz={"art": "eigenes", "name": "Dein eigenes Netz"}, schluessel_noetig=True,
                 schritte=_schritte("netz", "eigenes_netz", "Du bist mit deinem eigenen Netz verbunden.",
                                    "Wechsle zu Nehe.net. Dein eigenes Netz bleibt erhalten.",
                                    {"aktion": "wechseln", "name": "Zu Nehe.net wechseln", "daten": {}}))
    elif lage == "rechner_aus":
        v.update(farbe="rot", text="Der Rechner mit den Spielen ist aus", naechster_versuch=20,
                 schritte=_schritte("rechner", "rechner_aus", "Alles richtig eingerichtet, nur der andere Rechner ist gerade aus.",
                                    "Es wird von selbst weiter probiert.", {"aktion": "erneut", "name": "Erneut versuchen", "daten": {}}))
    return v


def _spiel(kennung, name, farbe, zustand="bereit", **mehr):
    knopf = {"neu": ("installieren", "Installieren"), "laedt": ("anhalten", "Anhalten"), "angehalten": ("fortsetzen", "Fortsetzen"),
             "update": ("aktualisieren", "Aktualisieren"), "bereit": ("spielen", "Spielen"), "fehler": ("reparieren", "Reparieren")}.get(zustand, ("editor_starten", "Öffnen"))
    da = None if zustand in ("neu", "laedt", "angehalten") else "202612290900" if zustand == "update" else "202612301200"
    s = {"id": kennung, "name": name, "farbe": farbe, "bild": "echt" if kennung == "nordwind" and (BILD and BILD.is_file()) else None, "symbol": "echtes_symbol" if kennung == "nordwind" and (SYMBOL and SYMBOL.is_file()) else None, "zustand": zustand,
         "knopf": {"aktion": knopf[0], "name": knopf[1], "aktiv": True},
         "nebenknopf": {"aktion": "spielen", "name": "Spielen", "aktiv": True} if zustand == "update" else None,
         "fassung_da": da, "fassung_neu": "202612301200",
         "neu": "Neue Karte im Norden.\nTrupps lassen sich umbenennen.\nBehoben: Absturz beim Laden alter Spielstände.",
         "groesse": 7 * GB, "zu_laden": 0 if zustand == "bereit" else 750 * MB if zustand == "update" else 7 * GB,
         "ordner": f"/home/beispiel/Nehe.net/Bibliothek/{kennung}", "einzeln": False, "quelle": "geladen", "freigegeben": True,
         "spielstaende": f"~/.config/Epic/{name}/Saved", "fortschritt": None, "fehler": None, "editoren": [], "werkstatt": None, "version_da": da and ("0.1.0" if zustand == "update" else "0.1.1"),
         "version_neu": "0.1.1", "frei": 412 * GB, "fehlt": 0}
    s.update(mehr)
    return s


def _fortschritt(anteil, tempo):
    gesamt = 7 * GB
    paket = min(28, int(anteil * 28) + 1)
    return {"was": "laden", "paket": paket, "pakete": 28, "name": f"Modelle {paket:02}", "fertig": int(anteil * gesamt), "gesamt": gesamt,
            "anteil": anteil, "tempo": tempo, "restzeit": int((1 - anteil) * gesamt / tempo) if tempo else None}


def _bereich():
    def fassung(name, tag, frei, neu):
        return {"fassung": name, "version": {"202612301200": "0.1.1", "202612290900": "0.1.0"}.get(name), "erstellt": tag, "neu": neu, "groesse": 7 * GB, "freigegeben": frei, "vollstaendig": True}
    return {
        "spiele": [
            {"id": "nordwind", "name": "Nordwind", "gepackt": "202612301200", "freigegeben": "202612290900", "version": "0.1.1", "version_frei": "0.1.0",
             "laden_update": 750 * MB, "laden_neu": 7 * GB, "neu": "", "groesse": 7 * GB, "paketordner": True, "erstellt": "2026-12-30T12:00:00",
             "fassungen": [fassung("202612301200", "2026-12-30T12:00:00", False, ""),
                           fassung("202612290900", "2026-12-29T09:00:00", True, "Neue Karte im Norden.")]},
            {"id": "hafenstadt", "name": "Hafenstadt", "gepackt": "202612251800", "freigegeben": None, "version": None, "version_frei": None, "laden_update": 60 * GB,
             "laden_neu": 60 * GB, "neu": "", "groesse": 60 * GB, "paketordner": True, "erstellt": "2026-12-25T18:00:00", "fassungen": [fassung("202612251800", "2026-12-25T18:00:00", False, "")]}],
        "personen": [{"id": "p1", "name": "Alex", "geraete": [{"id": "nBeispiel1", "name": "laptop"}], "spiele": ["nordwind"], "hat": {"nordwind": "202612290900"}, "online": True},
                     {"id": "p2", "name": "Robin", "geraete": [{"id": "nBeispiel3", "name": "desktop"}], "spiele": [], "hat": {}, "online": False}],
        "unbekannt": [{"id": "nBeispiel2", "name": "steamdeck", "zuletzt": "2026-12-30T11:40:00", "kennzeichen": ["tag:spieler"]}],
        "ausgeblendet": [{"id": "nBeispiel4", "name": "altes-geraet", "zuletzt": "2026-12-29T09:00:00", "kennzeichen": ["tag:spieler"]}],
        "angemeldete": [{"id": "g1", "name": "zweitrechner", "seit": "2026-12-28T10:00:00", "zuletzt": "2026-12-30T09:12:00", "bleibt": True}],
        "passwort_gesetzt": True, "rechner": "rechner.beispiel.ts.net", "dienst": {"laeuft": True, "an": True, "text": None}}


def _werkstatt():
    def k(kennung, name, text, **mehr):
        return {"id": kennung, "name": name, "text": text, "art": "programm", "editor": None, "fehlt": False, "versteckt": False, "symbol": None, "laeuft": False, "ergebnis": None, **mehr}
    return {"version": "0.1.7", "kacheln": [k("unreal", "Unreal", "Projekt öffnen"), k("editor-karten", "Karteneditor", "Gefechtskarten", art="editor", editor="karten", laeuft=True),
                        k("weltkarte", "Weltkarte", "Spiel dort starten", fehlt=True), k("bauen", "Bauen", "Code übersetzen", art="lauf", ergebnis={"ok": True, "text": "Fertig"}),
                        k("einbauen", "Einbauen", "Neues ins Spiel bringen", art="lauf"), k("werkbank", "Werkbank", "Modelle und Klänge"), k("speicher", "Speicher", "Platz schaffen", art="seite"), k("ordner", "Ordner", "Projektordner", art="ordner"), k("alt", "Altes", "selten", versteckt=True)],
            "spielen": {"laeuft": False, "ergebnis": None, "zeile": None}, "packen": {"laeuft": False, "ergebnis": None, "zeile": None, "wartet": False, "seit": None, "dauer": None}, "gepackt": {"laeuft": False}}


class Beispiel:
    """Verhaelt sich nach aussen wie kern.Kern."""

    def __init__(self, lage, wort=""):
        self.wort, self._nummer, self._bedingung = wort, 1, threading.Condition()
        self.ende, self.reihenfolge = threading.Event(), None
        self.kacheln = []
        self._setze(lage)

    def _setze(self, lage):
        if lage not in LAGEN:
            raise ValueError(f"Lage unbekannt, es gibt: {', '.join(LAGEN)}")
        self.ansicht = None
        self.lage, self._seit = lage, time.monotonic()

    def _anteil(self):
        return (0.12 + (time.monotonic() - self._seit) / 120) % 1

    def stand(self):
        lage = self.lage
        spiele = [_spiel("nordwind", "Nordwind", "#8a5a2b"),
                  _spiel("hafenstadt", "Hafenstadt", "#3a6a8a", "neu", groesse=60 * GB, zu_laden=60 * GB, neu="Erste Fassung.")]
        s, v, meldungen, reste, besitzer = spiele[0], _verbindung(), [], [], None
        if lage in ("erster", "neu"):
            v, spiele = _verbindung("getrennt"), []
            reste = [{"id": "installierer", "text": "Alter Installierer", "pfad": "~/Downloads/installieren.sh", "groesse": 4069, "passwort": False},
                     {"id": "hosts", "text": "Eintrag des alten Installierers", "pfad": "/etc/hosts", "groesse": None, "passwort": True}]
        elif lage in ("laedt", "angehalten"):
            spiele[0] = _spiel("nordwind", "Nordwind", "#8a5a2b", lage)
            spiele[0]["fortschritt"] = _fortschritt(self._anteil(), 11 * MB) if lage == "laedt" else _fortschritt(0.42, None)
        elif lage == "update":
            spiele[0] = _spiel("nordwind", "Nordwind", "#8a5a2b", "update")
        elif lage in ("falsches_netz", "rechner_aus"):
            v = _verbindung(lage)
            spiele[1]["knopf"]["aktiv"] = False
        elif lage == "fehler":
            f = {"code": "platz", "text": "Auf der Platte ist zu wenig Platz: 7,2 GB nötig, 3,1 GB frei.",
                 "schritt": "Schaffe Platz oder wähle einen anderen Ordner."}
            spiele[0] = _spiel("nordwind", "Nordwind", "#8a5a2b", "fehler", fehler=f,
                               knopf={"aktion": "aktualisieren", "name": "Erneut versuchen", "aktiv": True})
            spiele[1].update(zustand="platte_fehlt", ordner="/run/media/beispiel/Spiele/hafenstadt", einzeln=True, fassung_da="202612251800",
                             knopf={"aktion": "erneut", "name": "Erneut suchen", "aktiv": True},
                             fehler={"code": "platte_fehlt", "text": "Die Platte „Spiele“ ist nicht angeschlossen.",
                                     "schritt": "Schließe sie an und suche erneut."})
            meldungen = [{"id": "m1", "art": "fehler", "spiel": "nordwind", "knopf": None, **f}]
        elif lage == "eng":
            spiele[0] = _spiel("nordwind", "Nordwind", "#8a5a2b", "update", frei=GB // 2, fehlt=450 * MB)
        elif lage == "freischalten":
            v, spiele = _verbindung(), []
            v.update(lage="unbekannt", farbe="orange", text="Verbunden, wartet auf Freischaltung")
        elif lage == "tutorial":
            spiele = [_spiel("nordwind", "Nordwind", "#8a5a2b", "neu")]
        elif lage == "einrichten":
            v, spiele = _verbindung("getrennt"), []
            besitzer = {"hier": False, "angemeldet": False, "einrichten_moeglich": True, "warten": 0, "bereich": None, "regel": None, "einrichten_jetzt": True}
        elif lage in ("besitzer", "entwickler", "packt", "regel"):
            v = _verbindung("hauptrechner")
            s.update(quelle="paketordner", freigegeben=lage != "regel", oeffentlich=lage != "regel", fassung_gepackt="202612301200", version_gepackt="0.1.1", fassung_da="202612290900", version_da="0.1.0", fassung_neu="202612290900", ordner="/home/beispiel/Nehe.net/Bibliothek/nordwind",
                     editoren=[{"id": "karten", "name": "Karteneditor", "bild": None, "laeuft": False,
                                "ordner": "/home/beispiel/Projekte/Nordwind/Karten", "protokoll": None}])
            s["werkstatt"] = _werkstatt()
            for kennung, name, quelle in (("hafenstadt", "Hafenstadt", "projekt"), ("werkhalle", "Werkhalle", "projekt"), ("oberflaechen", "Skizzen", "app")):
                spiele = [x for x in spiele if x["id"] != kennung] + [_spiel(kennung, name, "#3a6a8a", quelle=quelle, zustand="app" if quelle == "app" else "nur_editoren", knopf=None, fassung_da=None, version_da=None, werkstatt=_werkstatt())]
            if lage == "packt":
                for x in spiele:
                    if x["werkstatt"]:
                        x["werkstatt"]["packen"].update(laeuft=True, seit=time.time() - 400, dauer=1000)
            besitzer = {"hier": True, "angemeldet": True, "einrichten_moeglich": False, "warten": 0, "bereich": _bereich(), "einrichten_jetzt": False, "einladen_selbst": lage != "regel",
                        "regel": {"adresse": "100.64.0.1", "bestaetigt": None if lage == "regel" else "100.64.0.1"}}
        for eintrag in spiele:
            if eintrag.get("werkstatt") and self.kacheln:
                eintrag["werkstatt"]["kacheln"].sort(key=lambda k: self.kacheln.index(k["id"]) if k["id"] in self.kacheln else 99)
            for art in ("bild", "symbol"):
                if eintrag[art]:
                    eintrag[art] = f"/bild/{eintrag[art]}?wort={self.wort}"
        return {
            "format": 1, "nummer": self._nummer, "beispiel": lage, "erster_start": lage == "erster", "nach_vorn": 0, "auswahl": None,
            "tutorial": lage in ("neu", "freischalten", "tutorial", "einrichten", "regel"), "nachsehen": {"laeuft": False, "fertig": self._nummer}, "offenhalten": {"spiel": False, "laedt_jemand": False},
            "leiste": None, "ansicht": self.ansicht or ("entwickler" if lage in ("entwickler", "packt") else "spiel"),
            "programm": {"fassung": "0.1.0", "zustand": "aktuell", "neue_fassung": None, "anteil": None, "text": None},
            "ordner": {"nehenet": None if lage == "erster" else "/home/beispiel/Nehe.net", "games": "/home/beispiel/Nehe.net/Bibliothek",
                       "vorschlag": "/home/beispiel/Nehe.net",
                       "platten": [{"pfad": "/home/beispiel", "name": "Persönlicher Ordner", "frei": 27 * GB, "gesamt": 96 * GB},
                                   {"pfad": "/run/media/beispiel/Spiele", "name": "Spiele", "frei": 1500 * GB, "gesamt": 3500 * GB}]},
            "verbindung": v, "spiele": sortiert(spiele, self.reihenfolge), "meldungen": meldungen, "reste": reste,
            "besitzer": besitzer or {"hier": False, "angemeldet": False, "einrichten_moeglich": False, "warten": 0, "bereich": None, "regel": None, "einrichten_jetzt": False}}

    def warte(self, seit, frist=10):
        ende = time.monotonic() + (min(frist, 0.25) if self.lage == "laedt" else frist)
        with self._bedingung:
            while self._nummer <= seit and not self.ende.is_set() and time.monotonic() < ende:
                self._bedingung.wait(max(0.01, ende - time.monotonic()))
            if self.lage == "laedt":
                self._nummer += 1

    def tun(self, aktion, daten):
        neu = {"installieren": "laedt", "aktualisieren": "laedt", "fortsetzen": "laedt", "anhalten": "angehalten",
               "verbinden": "bereit", "wechseln": "bereit"}.get(aktion)
        antwort = {"ok": True}
        if aktion == "beispiel":
            neu = daten.get("lage")
            if neu not in LAGEN:
                return {"ok": False, "code": "unbekannt", "text": f"Es gibt: {', '.join(LAGEN)}", "schritt": None}
        elif aktion == "beenden":
            self.ende.set()
        elif aktion == "kacheln_ordnen":
            self.kacheln = daten.get("ordnung") or self.kacheln
        elif aktion == "speicher":
            weg = lambda **g: [{"was": w, "name": {"testbilder": "Testbilder", "zwischen": "Zwischenstände", "ablage": "Protokolle und Ablage"}[w], "groesse": n * MB} for w, n in g.items()]
            antwort["speicher"] = {"laeuft": False, "frei": 1470 * GB, "gesamt": 3500 * GB, "projekte": [
                {"name": "Engine", "art": "werkzeug", "groesse": 167 * GB, "weg": []}, {"name": "Hafenstadt", "art": "projekt", "groesse": 69 * GB, "weg": weg(testbilder=310, zwischen=3200)},
                {"name": "Nordwind", "art": "projekt", "groesse": 58 * GB, "weg": weg(zwischen=2580)}, {"name": "Ablage", "art": "ablage", "groesse": 10 * GB, "weg": weg(ablage=9900)}],
                "drueben": {"da": True, "text": None, "frei": 519 * GB, "loeschbar": [{"name": "Spiele", "groesse": 30 * GB}, {"name": "Zwischenspeicher", "groesse": 18 * GB}],
                            "werkzeuge": [{"name": "Bilderzeuger", "groesse": 75 * GB}, {"name": "Unreal", "groesse": 89 * GB}]}}
        elif aktion == "guete":
            an = daten.get("geraet") != "nBeispiel3"
            antwort["guete"] = {"online": an, "ping": 24 if an else None, "weg": "direkt" if an else None, "urteil": "sehr gut" if an else None, "tempo": 11 * MB if an else None,
                                "von": 19, "bis": 31, "verloren": 0, "server": None, "gesendet": 7 * GB, "ip": "100.64.0.1", "eigene_ip": "100.64.0.2", "ueber": "192.0.2.7"}
        elif aktion == "spielen" and self.lage == "erster" and not daten.get("trotzdem"):
            return {"ok": False, "code": "pakete_fehlen", "text": "Zum Spielen fehlt auf diesem Rechner noch der Grafiktreiber: vulkan-radeon.", "schritt": "Auf „Jetzt installieren“ klicken.", "pakete": ["vulkan-radeon"]}
        elif aktion == "bericht":
            antwort.update(kurz="```\nNehe.net 0.1.0: Beispielbericht\nHängt bei: Rechner gefunden\n```", voll="Beispielbericht\n")
        elif aktion == "bericht_speichern":
            antwort["pfad"] = "~/Nehe.net-Bericht.txt"
        elif aktion == "einladung":
            antwort["nachricht"] = "Einladung zu Nehe.net\nRechner: rechner.beispiel.ts.net\nSchlüssel: (Beispiel)"
        elif aktion == "einladung_lesen":
            antwort.update(rechner="rechner.beispiel.ts.net", schluessel_da=True)
        elif aktion == "ansicht":
            self.ansicht = daten.get("ansicht")
        elif aktion == "spiele_ordnen":
            self.reihenfolge = umgeordnet(self.reihenfolge, [s["id"] for s in self.stand()["spiele"]], daten.get("ordnung") or [])
        elif aktion == "ordner_anlegen":
            antwort["pfad"] = f"{daten.get('eltern')}/{daten.get('name')}"
        elif aktion == "regel":
            antwort.update(text="{}", seite="https://example.com")
        elif aktion == "ordner_pruefen":
            antwort.update(pfad=daten.get("pfad"), frei=27 * GB, noetig=7 * GB, reicht=True)
        with self._bedingung:
            if neu:
                self._setze(neu)
            self._nummer += 1
            self._bedingung.notify_all()
        return antwort

    def bild(self, kennung):
        if kennung == "echtes_symbol":
            return SYMBOL.read_bytes() if (SYMBOL and SYMBOL.is_file()) else None
        if kennung == "echt":
            return BILD.read_bytes() if (BILD and BILD.is_file()) else None
        try:
            farbe = "#" + kennung[1:]
            int(farbe[1:], 16)
            return _png(farbe) if kennung[0] == "b" else _png(farbe, 128, 128)
        except (ValueError, IndexError):
            return None

    def fenster_da(self):
        pass

    def schliessen(self):
        self.ende.set()
