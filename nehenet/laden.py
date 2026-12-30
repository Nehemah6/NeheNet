"""Laden und Austauschen eines Spiels.

Ablauf: planen (was fehlt), Platz pruefen, alles nach <Spiel>/.nehenet/laden holen (fortsetzbar, je Paket geprueft),
nach .nehenet/neu auslegen, tausch.json schreiben, austauschen. Bis tausch.json liegt, ist am Spiel nichts veraendert;
danach ist alles auf der Platte, und ein abgebrochener Austausch wird beim naechsten Mal zu Ende gefuehrt."""

import collections
import http.client
import os
import shutil
import tarfile
import threading
import time
from pathlib import Path

from . import ablage, pruefen, protokoll
from .fehler import Angehalten, Fehler

RESERVE = 200 * 1000 * 1000
BLOCK = 256 * 1024
VERBINDUNGEN = 4
VERSUCHE = 6            # hintereinander ohne ein einziges neues Byte


def eigen(ordner):
    return Path(ordner) / pruefen.EIGEN


def installiert(ordner):
    """Die Liste der vollstaendig installierten Fassung oder None."""
    try:
        liste = ablage.lies_json(eigen(ordner) / "fassung.json")
        return pruefen.fassung(liste) if liste else None
    except (ValueError, Fehler, OSError):
        return None


class Fortschritt:
    """Stand einer Arbeit, aus mehreren Faeden beschreibbar."""

    def __init__(self, melde=lambda: None):
        self._wache, self._melde, self._zuletzt = threading.Lock(), melde, 0
        self.beginne("pruefen")

    def beginne(self, was, gesamt=0, fertig=0, pakete=None):
        with self._wache:
            self.was, self.gesamt, self.fertig, self.pakete = was, gesamt, fertig, pakete
            self.paket, self.name = (1 if pakete else None), None
            self._werte = collections.deque([(time.monotonic(), fertig)])
        self._melde()

    def weiter(self, n, name=None, paket=None):
        jetzt = time.monotonic()
        with self._wache:
            self.fertig += n
            self.name, self.paket = name or self.name, paket or self.paket
            if jetzt - self._werte[-1][0] > 0.2:
                self._werte.append((jetzt, self.fertig))
                while len(self._werte) > 2 and jetzt - self._werte[0][0] > 6:
                    self._werte.popleft()
            melden = jetzt - self._zuletzt > 0.25
            if melden:
                self._zuletzt = jetzt
        if melden:
            self._melde()

    def tempo(self):
        with self._wache:
            (t0, n0), t1 = self._werte[0], time.monotonic()
            return max(0, (self.fertig - n0) / (t1 - t0)) if t1 - t0 > 1 else None

    def als_dict(self):
        tempo = self.tempo()
        with self._wache:
            return {"was": self.was, "paket": self.paket, "pakete": self.pakete, "name": self.name, "fertig": self.fertig, "gesamt": self.gesamt,
                    "anteil": min(1, self.fertig / self.gesamt) if self.gesamt else None, "tempo": round(tempo) if tempo else None,
                    "restzeit": round((self.gesamt - self.fertig) / tempo) if tempo and tempo > 1000 else None}


class Lader:
    def __init__(self, fern, ordner, fortschritt=None, laeuft=lambda: False):
        self.fern, self.ordner, self.f, self.laeuft = fern, Path(ordner), fortschritt or Fortschritt(), laeuft
        self.halt, self._abbruch, self._offen, self._wache = threading.Event(), None, set(), threading.Lock()
        self.laden, self.neu = eigen(ordner) / "laden", eigen(ordner) / "neu"

    def anhalten(self):
        self.halt.set()
        self._trenne()

    def _trenne(self):
        with self._wache:
            for v in self._offen:
                try:
                    v.sock and v.sock.shutdown(2)
                except OSError:
                    pass

    def _weiter(self):
        if self.halt.is_set():
            raise Angehalten

    # 1. Planen
    def plane(self, liste, genau=False):
        """Pfade, die fehlen oder nicht stimmen. genau rechnet jede Datei nach (Reparieren)."""
        alt, soll = pruefen.dateien(installiert(self.ordner)), pruefen.dateien(liste)
        zu_rechnen, fehlt = [], set()
        for pfad, d in soll.items():
            datei = pruefen.im_ordner(self.ordner, pfad)
            if datei.is_symlink() or not datei.is_file() or datei.stat().st_size != d["groesse"]:
                fehlt.add(pfad)
            elif genau or alt.get(pfad, {}).get("sha256") != d["sha256"]:
                zu_rechnen.append(pfad)
        self.f.beginne("pruefen", sum(soll[p]["groesse"] for p in zu_rechnen))
        for pfad in zu_rechnen:
            self._weiter()
            if pruefen.summe(self.ordner / pfad, self.halt, lambda n, p=pfad: self.f.weiter(n, Path(p).name)) != soll[pfad]["sha256"]:
                fehlt.add(pfad)
        return fehlt

    def _hole_zurueck(self, liste):
        """War beim Auslegen Schluss, sind fertige grosse Pakete schon nach neu/ gewandert: wieder zu den geladenen legen."""
        if self.neu.is_dir():
            for p in liste["pakete"]:
                for d in p["dateien"] if p["art"] == "datei" else ():
                    datei = self.neu / d["pfad"]
                    if datei.is_file() and datei.stat().st_size == d["groesse"] and not (self.laden / p["sha256"]).exists() \
                            and pruefen.summe(datei, self.halt) == p["sha256"]:
                        os.replace(datei, self.laden / p["sha256"])
            shutil.rmtree(self.neu)

    def _da(self, p):
        """Schon geladene Bytes eines Pakets."""
        for name in (p["sha256"], p["sha256"] + ".teil"):
            try:
                return min((self.laden / name).stat().st_size, p["groesse"])
            except FileNotFoundError:
                pass
        return 0

    # 2. Holen
    def hole(self, liste, genau=False):
        """Alles von Anfang bis Ende. Gibt True zurueck, wenn sich etwas geaendert hat."""
        pruefen.fassung(liste)
        beende_tausch(self.ordner, self.laeuft)
        self.laden.mkdir(parents=True, exist_ok=True)
        self._hole_zurueck(liste)
        fehlt = self.plane(liste, genau)
        pakete = [p for p in liste["pakete"] if any(d["pfad"] in fehlt for d in p["dateien"])]
        gebraucht = {p["sha256"] for p in pakete}
        for datei in self.laden.iterdir():
            if datei.name.removesuffix(".teil") not in gebraucht:
                datei.unlink()
        self._pruefe_platz(pakete, fehlt)
        self.f.beginne("laden", sum(p["groesse"] for p in pakete), sum(self._da(p) for p in pakete), len(pakete))
        self._hole_alle([p for p in pakete if not (self.laden / p["sha256"]).is_file()], len(pakete))
        self._weiter()
        self._lege_aus(pakete, fehlt)
        if self.laeuft():
            raise Fehler("spiel_laeuft", "Alles ist geladen, aber das Spiel läuft noch.", "Das Spiel beenden, dann „Aktualisieren“ klicken.")
        self._weiter()
        self.f.beginne("tauschen")
        alt = pruefen.dateien(installiert(self.ordner))
        os.sync()
        ablage.schreib_json(eigen(self.ordner) / "tausch.json", {"liste": liste, "weg": sorted(set(alt) - set(pruefen.dateien(liste)))})
        beende_tausch(self.ordner)
        return bool(fehlt)

    def _pruefe_platz(self, pakete, fehlt):
        noetig = RESERVE + sum(p["groesse"] - self._da(p) for p in pakete)
        noetig += sum(d["groesse"] for p in pakete if p["art"] == "buendel" for d in p["dateien"] if d["pfad"] in fehlt)
        noetig += sum(p["groesse"] * (sum(d["pfad"] in fehlt for d in p["dateien"]) - 1) for p in pakete if p["art"] == "datei")
        frei = pruefen.platz(self.ordner)[0]
        if pakete and frei < noetig:
            raise Fehler("platz", f"Auf der Platte ist zu wenig Platz: {pruefen.lesbar(noetig)} nötig, {pruefen.lesbar(frei)} frei.",
                         "Schaffe Platz oder wähle einen anderen Ordner.", noetig=noetig, frei=frei)

    def _hole_alle(self, offen, gesamtzahl):
        """Beginnt mit einer Verbindung und nimmt nur dann weitere dazu, wenn es dadurch schneller wird."""
        warte, wache, fehler = collections.deque(offen), threading.Lock(), []
        fertig, faeden, erlaubt = [gesamtzahl - len(offen)], [], [1]

        def arbeite(nummer):
            while not self.halt.is_set() and not fehler and nummer < erlaubt[0]:
                with wache:
                    if not warte:
                        return
                    p = warte.popleft()
                    dran = min(gesamtzahl, fertig[0] + 1)
                try:
                    self._hole_paket(p, dran)
                    with wache:
                        fertig[0] += 1
                except BaseException as f:
                    fehler.append(f)
                    self._abbruch = f
                    self._trenne()

        def starte():
            f = threading.Thread(target=arbeite, args=(len(faeden),), daemon=True)
            faeden.append(f)
            f.start()
        self._abbruch = None
        if warte:
            starte()
        tempo_vorher, seit, stand = 0, time.monotonic(), self.f.fertig
        while any(f.is_alive() for f in faeden):
            next(f for f in faeden if f.is_alive()).join(0.2)
            jetzt = time.monotonic()
            if jetzt - seit >= 5 and tempo_vorher is not None:
                tempo = (self.f.fertig - stand) / (jetzt - seit)
                if tempo < tempo_vorher * 1.15:
                    erlaubt[0] = max(1, erlaubt[0] - 1)      # die letzte brachte nichts: laeuft aus
                    tempo_vorher = None
                elif erlaubt[0] < VERBINDUNGEN and warte:
                    tempo_vorher = tempo
                    erlaubt[0] += 1
                    starte()
                seit, stand = jetzt, self.f.fertig
        if self.halt.is_set():
            raise Angehalten
        if fehler:
            raise fehler[0]

    def _hole_paket(self, p, dran):
        summe, teil = p["sha256"], self.laden / (p["sha256"] + ".teil")
        leer, falsch = 0, 0
        while True:
            self._weiter()
            if self._abbruch:
                raise self._abbruch
            von = teil.stat().st_size if teil.exists() else 0
            if von > p["groesse"]:
                self.f.weiter(-p["groesse"])
                teil.unlink()
                von = 0
            grund = None
            if von < p["groesse"]:
                try:
                    self._hole_stueck(p, teil, von, dran)
                except (OSError, http.client.HTTPException) as f:
                    if isinstance(f, OSError) and f.errno in (28, 122, 5, 30):      # voll, Kontingent, Lesefehler, nur lesbar
                        raise Fehler("platte", "Auf die Platte lässt sich nicht schreiben.", "Platz und Platte prüfen, dann fortsetzen.") from f
                    grund = f
            da = teil.stat().st_size if teil.exists() else 0
            if da == p["groesse"]:
                if not da:
                    teil.touch()
                if pruefen.summe(teil, self.halt) == summe:
                    with open(teil, "rb") as f:
                        os.fsync(f.fileno())
                    os.replace(teil, self.laden / summe)
                    return
                falsch += 1
                protokoll.sag(f"Paket {p['name']}: Prüfsumme falsch, Versuch {falsch}", "warnung")
                teil.unlink()
                self.f.weiter(-da)
                if falsch >= 2:
                    raise Fehler("beschaedigt", f"Das Paket „{p['name']}“ kommt beschädigt an.", "Später noch einmal versuchen, sonst dem Gastgeber Bescheid geben.")
                continue
            leer = 0 if da > von else leer + 1
            if leer >= VERSUCHE:
                from .fern import nicht_da
                raise nicht_da(grund)
            if self.halt.wait(min(8, 0.5 * 2 ** leer) if grund else 0.2):
                raise Angehalten

    def _hole_stueck(self, p, teil, von, dran):
        verbindung, antwort = self.fern.paket(p["sha256"], von)
        with self._wache:
            self._offen.add(verbindung)
        try:
            if antwort.status in (400, 403, 404):
                raise Fehler("liste_alt", "Diese Fassung wird nicht mehr angeboten.", "Es wird nach der neuen gesehen.")
            if antwort.status == 416 or (von and antwort.status == 206 and not (antwort.headers.get("Content-Range") or "").startswith(f"bytes {von}-")):
                teil.unlink(missing_ok=True)
                self.f.weiter(-von)
                return
            if antwort.status not in (200, 206):
                raise http.client.HTTPException(f"Status {antwort.status}")
            if von and antwort.status == 200:      # kann nicht fortsetzen
                self.f.weiter(-von)
                von = 0
            with open(teil, "ab" if von else "wb") as f:
                rest = p["groesse"] - von
                while rest:
                    self._weiter()
                    block = antwort.read1(min(BLOCK, rest))
                    if not block:
                        break
                    f.write(block)
                    rest -= len(block)
                    self.f.weiter(len(block), p["name"], dran)
        finally:
            with self._wache:
                self._offen.discard(verbindung)
            verbindung.close()

    # 3. Auslegen
    def _lege_aus(self, pakete, fehlt):
        self.f.beginne("entpacken", sum(d["groesse"] for p in pakete for d in p["dateien"] if d["pfad"] in fehlt), 0, len(pakete))
        self.neu.mkdir(parents=True, exist_ok=True)
        for nr, p in enumerate(pakete, 1):
            self._weiter()
            quelle, wollen = self.laden / p["sha256"], [d for d in p["dateien"] if d["pfad"] in fehlt]
            for d in wollen:
                (self.neu / d["pfad"]).parent.mkdir(parents=True, exist_ok=True)
            if p["art"] == "datei":
                for d in wollen[1:]:
                    shutil.copyfile(quelle, self.neu / d["pfad"])
                    self.f.weiter(d["groesse"], p["name"], nr)
                os.replace(quelle, self.neu / wollen[0]["pfad"])
                self.f.weiter(wollen[0]["groesse"], p["name"], nr)
            else:
                self._entpacke(quelle, {d["pfad"]: d for d in wollen}, {d["pfad"] for d in p["dateien"]}, p["name"], nr)

    def _entpacke(self, quelle, wollen, erlaubt, name, nr):
        """Nimmt aus dem Buendel nur gewoehnliche Dateien, die in der Liste stehen, und prueft jede."""
        def falsch(was):
            return Fehler("buendel_falsch", f"Das Paket „{name}“ ist nicht in Ordnung: {was}", "Dem Gastgeber Bescheid geben, es wurde nichts verändert.")
        offen = dict(wollen)
        try:
            with tarfile.open(quelle, "r:") as tar:
                for m in tar:
                    self._weiter()
                    if not m.isreg() or m.name not in erlaubt:
                        raise falsch(f"unerwarteter Eintrag {m.name!r}")
                    d = offen.pop(m.name, None)
                    if not d:
                        continue
                    if m.size != d["groesse"]:
                        raise falsch(f"Größe von {m.name!r}")
                    ziel = self.neu / d["pfad"]
                    with tar.extractfile(m) as von, open(ziel, "wb") as nach:
                        shutil.copyfileobj(von, nach, BLOCK)
                    if pruefen.summe(ziel, self.halt) != d["sha256"]:
                        raise falsch(f"Inhalt von {m.name!r}")
                    self.f.weiter(d["groesse"], name, nr)
        except tarfile.TarError as f:
            raise falsch(str(f)) from None
        if offen:
            raise falsch(f"{len(offen)} Dateien fehlen darin")


# 4. Austauschen
def tausch_offen(ordner):
    return (eigen(ordner) / "tausch.json").is_file()


def beende_tausch(ordner, laeuft=lambda: False):
    """Fuehrt einen begonnenen Austausch zu Ende; beliebig oft wiederholbar. Ohne tausch.json geschieht nichts."""
    ordner = Path(ordner)
    hier = eigen(ordner)
    if not tausch_offen(ordner):
        return
    if laeuft():
        raise Fehler("spiel_laeuft", "Das Spiel läuft noch.", "Das Spiel beenden, dann noch einmal versuchen.")
    tausch = ablage.lies_json(hier / "tausch.json")
    liste = pruefen.fassung(tausch["liste"])
    soll = pruefen.dateien(liste)
    for pfad in tausch["weg"]:
        if pfad not in soll:
            loesche_datei(ordner, pfad)
    for pfad, d in soll.items():
        neu = hier / "neu" / pfad
        ziel = pruefen.im_ordner(ordner, pfad)
        if neu.is_file():
            ziel.parent.mkdir(parents=True, exist_ok=True)
            if ziel.is_dir() and not ziel.is_symlink():
                raise Fehler("ordner_im_weg", f"Im Spielordner liegt ein fremder Ordner, wo eine Datei hingehört: {pfad}", "Den Ordner wegräumen und reparieren.")
            neu.chmod(0o755 if d.get("ausfuehrbar") else 0o644)
            os.replace(neu, ziel)
    unvollstaendig = [p for p, d in soll.items() if not (ordner / p).is_file() or (ordner / p).stat().st_size != d["groesse"]]
    if unvollstaendig:      # jemand hat waehrenddessen geloescht: Liste weglassen, dann holt der naechste Lauf das Fehlende
        (hier / "tausch.json").unlink()
        raise Fehler("unvollstaendig", f"Es fehlen {len(unvollstaendig)} Dateien.", "Reparieren klicken.")
    ablage.schreib_json(hier / "fassung.json", liste)
    (hier / "tausch.json").unlink()
    shutil.rmtree(hier / "neu", ignore_errors=True)
    shutil.rmtree(hier / "laden", ignore_errors=True)


def loesche_datei(ordner, pfad):
    """Eine Datei des Spiels und danach leer gewordene Ordner. Fremdes bleibt."""
    datei = pruefen.im_ordner(ordner, pfad)
    if datei.is_file() or datei.is_symlink():
        datei.unlink()
    oben = datei.parent
    while oben != Path(ordner):
        try:
            oben.rmdir()
        except OSError:
            break
        oben = oben.parent
