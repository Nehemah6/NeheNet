"""Die Spiele auf diesem Rechner: wo sie liegen, starten, verlegen, entfernen.
Gemerkt wird in den Einstellungen unter „spiele“: {id: {pfad, einzeln, platte, name}}."""

import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import ablage, laden, protokoll, pruefen
from .fehler import Angehalten, Fehler


def sortiert(eintraege, reihenfolge):
    """Wie vom Benutzer gezogen; Neues dahinter nach Namen, Apps ohne Spiel immer unten."""
    platz = {k: i for i, k in enumerate(reihenfolge or ())}
    return sorted(eintraege, key=lambda s: (s["quelle"] == "app", platz.get(s["id"], len(platz)), s["name"].lower()))


def umgeordnet(bisher, da, neu):
    """Neue Reihenfolge der gezeigten Eintraege. Was gerade nicht zu sehen ist (andere Ansicht, Rechner aus), behaelt seinen Platz."""
    alle = list(dict.fromkeys([*(bisher or ()), *da]))
    neu = [k for k in dict.fromkeys(neu) if k in da]
    folge = iter(neu)
    return [next(folge) if k in neu else k for k in alle]


def einhaengepunkt(ordner):
    """Die Partition, auf der ein Ordner liegt oder liegen wird."""
    ordner = Path(os.path.abspath(ordner))
    while not ordner.exists() or not os.path.ismount(ordner):
        if ordner.parent == ordner:
            break
        ordner = ordner.parent
    return str(ordner)


def platten():
    """Eingehaengte Partitionen, auf die der Benutzer schreiben darf, fuer die Auswahl."""
    heim = Path.home()
    orte = {einhaengepunkt(heim): (str(heim), "Persönlicher Ordner")}
    try:
        with open("/proc/self/mounts", encoding="utf-8") as f:
            for zeile in f:
                geraet, ort, art = zeile.split()[:3]
                ort = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), ort)
                if geraet.startswith("/dev/") and art not in ("squashfs", "iso9660", "vfat", "swap") and ort not in orte and os.access(ort, os.W_OK):
                    orte[ort] = (ort, Path(ort).name or ort)
    except OSError:
        pass
    liste, gesehen = [], set()
    for pfad, name in orte.values():
        try:
            kennung, (frei, gesamt) = os.stat(pfad).st_dev, pruefen.platz(pfad)
        except OSError:
            continue
        if kennung not in gesehen:
            gesehen.add(kennung)
            liste.append({"pfad": pfad, "name": name, "frei": frei, "gesamt": gesamt})
    return liste


def pruefe_ziel(ordner):
    """Ein Ordner, in den der Benutzer Spiele legen darf."""
    if not isinstance(ordner, str) or not ordner.strip() or "\0" in ordner or "\n" in ordner:
        raise Fehler("ordner", "Bitte einen Ordner wählen.")
    ziel = Path(ordner.strip()).expanduser()
    if not ziel.is_absolute():
        raise Fehler("ordner", "Bitte einen vollständigen Pfad angeben.")
    ziel = Path(os.path.normpath(ziel))
    da = ziel
    while not da.exists():
        da = da.parent
    if not da.is_dir() or not os.access(da, os.W_OK | os.X_OK):
        raise Fehler("ordner_gesperrt", f"In {da} darf dieser Benutzer nicht schreiben.", "Einen anderen Ordner wählen.")
    return ziel


class Spiele:
    def __init__(self, einstellungen):
        self.e = einstellungen
        self.prozesse = {}
        self._wache = threading.RLock()

    # Orte
    def games(self):
        return Path(self.e.hole("games") or Path(self.e.hole("nehenet") or Path.home() / "Nehe.net") / "Bibliothek")

    def alle(self):
        return dict(self.e.hole("spiele", {}))

    def merke(self, kennung, **werte):
        with self._wache:
            alle = self.alle()
            alle[kennung] = {**alle.get(kennung, {}), **werte}
            self.e.setze(spiele=alle)

    def vergiss(self, kennung):
        with self._wache:
            alle = self.alle()
            alle.pop(kennung, None)
            self.e.setze(spiele=alle)

    def ordner(self, kennung):
        eintrag = self.alle().get(kennung)
        return Path(eintrag["pfad"]) if eintrag else None

    def pruefe_platte(self, kennung):
        """Wirft Fehler, wenn die Platte des Spiels nicht eingehaengt ist."""
        eintrag = self.alle().get(kennung) or {}
        platte = eintrag.get("platte")
        if platte and platte != "/" and not os.path.ismount(platte):
            raise Fehler("platte_fehlt", f"Die Platte „{Path(platte).name}“ ist nicht angeschlossen.", "Schließe sie an und suche erneut.")

    def finde_wieder(self):
        """Spiele im Spiele-Ordner, die nicht in den Einstellungen stehen (Einstellungen verloren)."""
        try:
            orte = list(self.games().iterdir())
        except OSError:
            return
        for ort in orte:
            if pruefen.KENNUNG.fullmatch(ort.name) and ort.name not in self.alle():
                liste = laden.installiert(ort)
                if liste and liste["id"] == ort.name:
                    self.merke(ort.name, pfad=str(ort), einzeln=False, platte=einhaengepunkt(ort), name=liste["name"])

    def lege_an(self, kennung, name, oberordner=None):
        """Bestimmt den Ordner beim Installieren. Ein fremder, voller Ordner wird nicht angefasst."""
        eintrag = self.alle().get(kennung)
        if eintrag:
            self.pruefe_platte(kennung)
            if oberordner is None or laden.eigen(eintrag["pfad"]).is_dir():
                Path(eintrag["pfad"]).mkdir(parents=True, exist_ok=True)
                return Path(eintrag["pfad"])
        if not oberordner:
            platte = self.e.hole("games_platte")
            if platte and platte != "/" and not os.path.ismount(platte):
                raise Fehler("platte_fehlt", f"Die Platte „{Path(platte).name}“ mit dem Spiele-Ordner ist nicht angeschlossen.", "Schließe sie an und versuche es erneut.")
        ziel = pruefe_ziel(str(oberordner or self.games())) / pruefen.kennung(kennung)
        if ziel.is_symlink() or (ziel.exists() and not laden.eigen(ziel).is_dir() and any(ziel.iterdir())):
            raise Fehler("ordner_belegt", f"Der Ordner {ziel} ist schon mit etwas anderem belegt.", "Einen anderen Ordner wählen.")
        try:
            laden.eigen(ziel).mkdir(parents=True, exist_ok=True)
        except OSError as f:
            raise Fehler("ordner_gesperrt", f"Der Ordner {ziel} lässt sich nicht anlegen.", "Einen anderen Ordner wählen.") from f
        self.merke(kennung, pfad=str(ziel), einzeln=bool(oberordner) and Path(oberordner) != self.games(), platte=einhaengepunkt(ziel), name=name)
        return ziel

    # Starten
    def laeuft(self, kennung, ordner=None):
        p = self.prozesse.get(kennung)
        if p and p.poll() is None:
            return True
        ordner = ordner or self.ordner(kennung)
        return bool(ordner) and laeuft_in(ordner)

    def starte(self, kennung, ordner=None, start=None):
        """Startet ein Spiel, auch ohne Netz. ordner/start nur beim Paketordner des Besitzers, sonst aus der installierten Liste."""
        if not ordner:
            self.pruefe_platte(kennung)
            ordner = self.ordner(kennung)
            if ordner:
                laden.beende_tausch(ordner, lambda: self.laeuft(kennung))
            liste = ordner and laden.installiert(ordner)
            if not liste:
                raise Fehler("nicht_installiert", "Das Spiel ist nicht vollständig da.", "Installieren oder reparieren.")
            start = liste["start"]
        if self.laeuft(kennung, ordner):
            raise Fehler("laeuft_schon", "Das Spiel läuft schon.")
        programm = pruefen.im_ordner(ordner, start[0])
        if not programm.is_file():
            raise Fehler("start_fehlt", "Das Startprogramm des Spiels fehlt.", "Neben „Spielen“ auf das Zeichen mit den Reglern klicken, dann auf „Reparieren“.")
        if not os.access(programm, os.X_OK):
            programm.chmod(programm.stat().st_mode | 0o755)
        p = self.prozesse[kennung] = _starte([str(programm), *start[1:]], ordner, f"spiel-{kennung}")
        return p

    @staticmethod
    def raeume_eintraege():
        """Spiele stehen nicht mehr selbst im Startmenue; was fruehere Fassungen angelegt haben, geht weg."""
        for d in (ablage.daten() / "applications").glob("nehenet-*.desktop"):
            d.unlink(missing_ok=True)

    # Entfernen
    def entferne(self, kennung, f=None):
        """Loescht nur, was in der Liste steht. Spielstaende und Fremdes bleiben. Gibt True zurueck, wenn der Ordner ganz weg ist."""
        self.pruefe_platte(kennung)
        ordner = self.ordner(kennung)
        if not ordner:
            return True
        if self.laeuft(kennung):
            raise Fehler("spiel_laeuft", "Das Spiel läuft noch.", "Das Spiel beenden, dann noch einmal versuchen.")
        if ordner.is_dir():
            laden.beende_tausch(ordner)
            dateien = pruefen.dateien(laden.installiert(ordner))
            if f:
                f.beginne("loeschen", len(dateien))
            for pfad in dateien:
                laden.loesche_datei(ordner, pfad)
                if f:
                    f.weiter(1)
            shutil.rmtree(laden.eigen(ordner), ignore_errors=True)
            try:
                ordner.rmdir()
            except OSError:
                pass
        self.vergiss(kennung)
        return not ordner.exists()

    # Verlegen
    def verlege(self, kennung, oberordner, f=None, halt=None, einzeln=True):
        """Kopieren, vergleichen, umstellen, erst dann das Alte loeschen. Auf derselben Platte genuegt Umbenennen."""
        f, halt = f or laden.Fortschritt(), halt or threading.Event()
        self.pruefe_platte(kennung)
        alt = self.ordner(kennung)
        if not alt or not alt.is_dir():
            raise Fehler("nicht_installiert", "Das Spiel ist nicht da.")
        ziel = pruefe_ziel(str(oberordner)) / kennung
        if ziel == alt or (ziel.exists() and ziel.samefile(alt)):
            self.merke(kennung, einzeln=einzeln)
            return ziel
        if ziel.resolve().is_relative_to(alt.resolve()):
            raise Fehler("ordner", "Das Ziel liegt im Spielordner selbst.", "Einen anderen Ordner wählen.")
        if ziel.is_symlink() or (ziel.exists() and (not ziel.is_dir() or any(ziel.iterdir()))):
            raise Fehler("ordner_belegt", f"Der Ordner {ziel} ist schon belegt.", "Einen anderen Ordner wählen.")
        if self.laeuft(kennung):
            raise Fehler("spiel_laeuft", "Das Spiel läuft noch.", "Das Spiel beenden, dann noch einmal versuchen.")
        laden.beende_tausch(alt)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        if ziel.exists():
            ziel.rmdir()
        if os.stat(ziel.parent).st_dev == os.stat(alt).st_dev:
            try:
                os.rename(alt, ziel)
                self._zieh_um(kennung, ziel, einzeln)
                return ziel
            except OSError:      # etwa verschiedene btrfs-Unterbaende: dann eben kopieren
                pass
        neben = ziel.with_name(ziel.name + ".umzug")
        shutil.rmtree(neben, ignore_errors=True)
        try:
            kopiere_geprueft(alt, neben, f, halt)
            os.rename(neben, ziel)
        except BaseException:
            shutil.rmtree(neben, ignore_errors=True)
            raise
        self._zieh_um(kennung, ziel, einzeln, alt)
        f.beginne("loeschen")
        self.raeume_altes()
        return ziel

    def _zieh_um(self, kennung, ziel, einzeln, alt=None):
        if alt:
            self.e.setze(alte_orte=[*self.e.hole("alte_orte", []), str(alt)])
        self.merke(kennung, pfad=str(ziel), einzeln=einzeln, platte=einhaengepunkt(ziel))

    def raeume_altes(self):
        """Loescht verlassene Ordner nach einem Umzug, auch wenn beim letzten Mal dazwischen Schluss war."""
        benutzt, bleibt = {e["pfad"] for e in self.alle().values()}, []
        for ort in self.e.hole("alte_orte", []):
            if ort not in benutzt and laden.eigen(ort).is_dir():
                shutil.rmtree(ort, ignore_errors=True)
                if Path(ort).exists():
                    bleibt.append(ort)
        self.e.setze(alte_orte=bleibt or None)


def laeuft_in(ordner):
    """Laeuft ein Programm, das in diesem Ordner liegt? (Linux, ueber /proc)"""
    vorn = os.path.realpath(ordner) + os.sep
    try:
        nummern = [n for n in os.listdir("/proc") if n.isdigit()]
    except OSError:
        return False
    for n in nummern:
        try:
            if os.readlink(f"/proc/{n}/exe").startswith(vorn):
                return True
        except OSError:
            pass
    return False


def _starte(befehl, ordner, name):
    ablage.zustand().mkdir(parents=True, exist_ok=True)
    try:
        with open(ablage.zustand() / f"{name}.txt", "wb") as aus:
            return subprocess.Popen(befehl, cwd=ordner, stdin=subprocess.DEVNULL, stdout=aus, stderr=subprocess.STDOUT, start_new_session=True,
                                    env={k: v for k, v in os.environ.items() if not k.startswith(("PYTHONPATH", "PYTHONDONTWRITE", "NEHENET_", "QML_XHR"))})
    except OSError as f:
        protokoll.fehler(name, f)
        raise Fehler("start", "Das lässt sich nicht starten.", "Reparieren, sonst Bericht kopieren und schicken.") from f


starte_programm = _starte      # auch fuer Editoren


def beginn(pid):
    """Startzeit eines Prozesses, damit eine wiederverwendete Nummer nicht verwechselt wird; None, wenn er nicht (mehr) laeuft."""
    try:
        teile = Path(f"/proc/{int(pid)}/stat").read_text().rpartition(")")[2].split()
        return None if teile[0] == "Z" else teile[19]
    except (OSError, ValueError, TypeError, IndexError):
        return None


def schreib_eintrag(datei, name, befehl, symbol, kategorie, kommentar=""):
    def wort(w):
        w = str(w)
        for z in '\\"`$':
            w = w.replace(z, "\\" + z)
        return '"' + w.replace("%", "%%") + '"'

    def zeile(w):
        return re.sub(r"[\x00-\x1f]", " ", str(w)).replace("\\", "\\\\")
    exec_ = " ".join(wort(w) for w in befehl).replace("\\", "\\\\")      # Desktop-Dateien entwerten zweimal
    inhalt = (f"[Desktop Entry]\nType=Application\nName={zeile(name)}\n" + (f"Comment={zeile(kommentar)}\n" if kommentar else "")
              + f"Exec={exec_}\nIcon={zeile(symbol)}\nCategories={kategorie.strip(';')};\nTerminal=false\n")
    try:
        if datei.read_text(encoding="utf-8") == inhalt:
            return
    except OSError:
        pass
    ablage.schreib(datei, inhalt)
    if shutil.which("kbuildsycoca6") and not os.environ.get("NEHENET_KONFIG"):
        subprocess.Popen(["kbuildsycoca6"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def kopiere_geprueft(alt, neu, f, halt):
    """Kopiert einen ganzen Ordner und liest danach jede Datei am Ziel noch einmal nach."""
    dateien, ordner = [], []
    for wurzel, unter, namen in os.walk(alt):
        hier = Path(wurzel).relative_to(alt)
        ordner.append(hier)
        for n in namen + [u for u in unter if (Path(wurzel) / u).is_symlink()]:
            voll = Path(wurzel) / n
            dateien.append((hier / n, voll.lstat().st_size if not voll.is_symlink() else 0))
    gesamt = sum(g for _, g in dateien)
    frei = pruefen.platz(neu)[0]
    if frei < gesamt + laden.RESERVE:
        raise Fehler("platz", f"Am neuen Ort ist zu wenig Platz: {pruefen.lesbar(gesamt)} nötig, {pruefen.lesbar(frei)} frei.", "Einen anderen Ordner wählen.")
    for o in ordner:
        (neu / o).mkdir(parents=True, exist_ok=True)
    summen = {}
    f.beginne("kopieren", gesamt)
    for pfad, _ in dateien:
        if (alt / pfad).is_symlink():
            os.symlink(os.readlink(alt / pfad), neu / pfad)
            continue
        h = hashlib.sha256()
        with open(alt / pfad, "rb") as von, open(neu / pfad, "wb") as nach:
            while block := von.read(pruefen.BLOCK):
                if halt.is_set():
                    raise Angehalten
                h.update(block)
                nach.write(block)
                f.weiter(len(block), pfad.name)
            nach.flush()
            os.fsync(nach.fileno())
            if hasattr(os, "posix_fadvise"):      # damit das Nachlesen von der Platte kommt, nicht aus dem Speicher
                os.posix_fadvise(nach.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        shutil.copystat(alt / pfad, neu / pfad)
        summen[pfad] = h.hexdigest()
    f.beginne("vergleichen", gesamt)
    for pfad, summe in summen.items():
        if pruefen.summe(neu / pfad, halt, lambda n, p=pfad: f.weiter(n, p.name)) != summe:
            raise Fehler("kopie_falsch", f"Beim Kopieren ging etwas schief ({pfad.name}). Das Spiel bleibt, wo es war.", "Die Zielplatte prüfen, dann noch einmal versuchen.")


def bald_beendet(prozess, sekunden=6):
    """Rueckgabewert, wenn ein Programm gleich nach dem Start mit Fehler endet, sonst None."""
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if prozess.poll() is not None:
            return prozess.returncode or None
        time.sleep(0.2)
    return None
