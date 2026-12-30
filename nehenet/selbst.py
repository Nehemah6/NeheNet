"""Nehe.net haelt sich selbst aktuell. Quelle ist eine Adresse in den Einstellungen („quelle“), etwa https://github.com/<Konto>/<Repo>; ohne sie geschieht nichts.

Dort liegen als Release installieren.sh, fassung.json {"format", "fassung", "sha256", "groesse"} und nehenet.tar.gz.
Auf dem Rechner: <Ordner>/programm/starter.py, <Ordner>/programm/<fassung>/{nehenet,fenster}, dazu „aktuell“ und „vorige“.
Neue Fassungen muessen sich beim ersten Start melden (bestaetige), sonst nimmt starter.py die vorige.

  python3 -m nehenet.selbst bauen <Ordner> [Quelle]   legt die Dateien fuer ein Release an, laedt nichts hoch
  python3 -m nehenet.selbst einrichten <Quelle>       ruft installieren.sh nach dem Entpacken auf"""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.parse
import urllib.request
from pathlib import Path

from . import FASSUNG, ablage, eigenes, protokoll, pruefen
from .fehler import Fehler

HOECHSTENS = 50 * 1000 * 1000
INHALT = ("nehenet", "fenster", "starter.py")      # nie Freigaben/, docs/ oder tests/


def quelle(einstellungen):
    wert = einstellungen.hole("quelle") or eigenes.hole("quelle")
    return wert.rstrip("/") if wert else None


def _ist_erlaubt(adresse):
    t = urllib.parse.urlsplit(adresse)
    return t.scheme == "https" or (t.scheme == "http" and t.hostname == "127.0.0.1")


class _NurSicher(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _ist_erlaubt(newurl):
            raise Fehler("quelle", "Die Quelle von Nehe.net leitet auf eine unsichere Adresse um.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _hole(adresse, hoechstens, frist, gelesen=None):
    if not _ist_erlaubt(adresse):
        raise Fehler("quelle", "Die Quelle von Nehe.net muss mit https beginnen.")
    with urllib.request.build_opener(_NurSicher).open(urllib.request.Request(adresse, headers={"User-Agent": "nehenet"}), timeout=frist) as r:
        stuecke, n = [], 0
        while block := r.read(65536):
            n += len(block)
            if n > hoechstens:
                raise Fehler("quelle", "Die Datei von GitHub ist zu groß.")
            stuecke.append(block)
            if gelesen:
                gelesen(n)
        return b"".join(stuecke)


def zahlen(fassung):
    return tuple(int(t) for t in fassung.split("."))


def programmordner():
    """<Ordner>/programm, wenn diese Fassung von dort laeuft, sonst None (Projektordner)."""
    oben = ablage.PROGRAMM.parent
    return oben if (oben / "aktuell").is_file() and (oben / "starter.py").is_file() else None


def zielordner():
    """Wohin neue Fassungen gehoeren und woher neu gestartet wird: der gemerkte Ort. Nach einem Umzug laeuft diese Fassung bis zum Neustart noch vom alten."""
    hier = programmordner()
    if not hier:
        return None
    try:
        dort = Path((ablage.konfig() / "programm").read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return hier
    return dort if dort.is_absolute() and (dort / "starter.py").is_file() and (dort / "aktuell").is_file() else hier


def altes_programm(gemerkt):
    """Der verlassene Ordner nach einem Umzug: der gemerkte oder der, in den installieren.sh legt. None, solange noch von dort gelaufen wird."""
    hier, ziel = programmordner(), zielordner()
    if not hier or not hier.samefile(ziel):
        return None
    for ort in (gemerkt, ablage.daten() / "nehenet" / "programm"):
        if ort and (Path(ort) / "starter.py").is_file() and (Path(ort) / "aktuell").is_file() and not Path(ort).samefile(hier):
            return Path(ort)
    return None


def suche_neue(adresse):
    """Angaben zur neuesten Fassung oder None, wenn diese schon aktuell ist."""
    try:
        neu = json.loads(_hole(f"{adresse}/releases/latest/download/fassung.json", 10000, 6))
        if neu["format"] != 1 or not re.fullmatch(r"\d{1,4}(\.\d{1,4}){2}", neu["fassung"]) or not pruefen.SUMME.fullmatch(neu["sha256"]):
            raise ValueError
    except OSError as f:
        raise Fehler("github", "GitHub ist gerade nicht zu erreichen.", "Nehe.net läuft mit der vorhandenen Fassung weiter.") from f
    except (ValueError, KeyError, TypeError):
        raise Fehler("quelle", "Die Angaben zur neuen Fassung sind nicht lesbar.") from None
    return neu if zahlen(neu["fassung"]) > zahlen(FASSUNG) else None


def lade(adresse, neu, ordner, gelesen=None):
    """Holt, prueft und legt die neue Fassung neben die alte. Gestartet wird sie beim naechsten Mal."""
    ordner = Path(ordner)
    ziel, schlecht = ordner / neu["fassung"], ordner / neu["fassung"] / ".schlecht"
    if schlecht.exists():
        return False      # startete schon einmal nicht
    if not (ziel / "nehenet" / "__init__.py").is_file():
        try:
            roh = _hole(f"{adresse}/releases/latest/download/nehenet.tar.gz", HOECHSTENS, 30, gelesen)
        except OSError as f:
            raise Fehler("github", "Die neue Fassung ließ sich nicht laden.", "Nehe.net läuft mit der vorhandenen Fassung weiter.") from f
        if hashlib.sha256(roh).hexdigest() != neu["sha256"]:
            raise Fehler("quelle", "Die neue Fassung kam beschädigt an.", "Beim nächsten Öffnen wird es noch einmal versucht.")
        neben = ordner / ".neu"
        shutil.rmtree(neben, ignore_errors=True)
        neben.mkdir(parents=True)
        entpacke(roh, neben)
        shutil.rmtree(ziel, ignore_errors=True)
        neben.rename(ziel)
    aktuell = (ordner / "aktuell").read_text(encoding="utf-8").strip()
    if aktuell != neu["fassung"]:
        ablage.schreib(ordner / "vorige", aktuell + "\n")
        ablage.schreib(ordner / "aktuell", neu["fassung"] + "\n")
    protokoll.sag(f"Nehe.net {neu['fassung']} liegt bereit")
    return True


def entpacke(roh, ziel):
    with tarfile.open(fileobj=io.BytesIO(roh), mode="r:gz") as tar:
        for m in tar:
            if m.isdir():
                continue
            pfad = pruefen.pfad(m.name)
            if not m.isreg() or pfad.split("/")[0] not in INHALT:
                raise Fehler("quelle", f"Unerwarteter Inhalt in der neuen Fassung: {pfad}")
            (ziel / pfad).parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as von:
                (ziel / pfad).write_bytes(von.read())


def bestaetige():
    """Diese Fassung laeuft: Marke setzen, starter.py nachziehen, aeltere Fassungen bis auf die vorige loeschen."""
    ordner = programmordner()
    if not ordner:
        return
    genannt = (ordner / "aktuell").read_text(encoding="utf-8").strip()
    if genannt != ablage.PROGRAMM.name and (not (ordner / genannt / "nehenet").is_dir() or zahlen(genannt) < zahlen(FASSUNG)):
        ablage.schreib(ordner / "aktuell", ablage.PROGRAMM.name + "\n")
        (ablage.PROGRAMM / ".schlecht").unlink(missing_ok=True)
    if (ablage.PROGRAMM / ".laeuft").exists():
        return
    (ablage.PROGRAMM / ".laeuft").touch()
    if (ablage.PROGRAMM / "starter.py").is_file():
        ablage.schreib(ordner / "starter.py", (ablage.PROGRAMM / "starter.py").read_bytes())
    try:
        vorige = (ordner / "vorige").read_text(encoding="utf-8").strip()
    except OSError:
        vorige = None
    for o in ordner.iterdir():
        if o.is_dir() and re.fullmatch(r"\d+\.\d+\.\d+", o.name) and o.name not in (vorige, ablage.PROGRAMM.name) and zahlen(o.name) < zahlen(FASSUNG):
            shutil.rmtree(o, ignore_errors=True)


def ziehe_um(nach):
    """Kopiert programm/ in den gewaehlten Ordner. Das Alte raeumt der naechste Start weg. Gibt den neuen Ort zurueck."""
    alt = programmordner()
    if not alt:
        return None
    neu = Path(nach) / "programm"
    if neu.exists() and alt.samefile(neu):
        return neu
    if neu.exists() and not (neu / "starter.py").is_file():
        raise Fehler("ordner_belegt", f"{neu} ist schon mit etwas anderem belegt.", "Einen anderen Ordner wählen.")
    shutil.copytree(alt, neu, dirs_exist_ok=True)
    return neu


def startbefehl():
    return [sys.executable, str((programmordner() or ablage.PROGRAMM) / "starter.py")]


def merke_ort(ordner):
    """Startmenue-Eintrag und die Stelle, an der installieren.sh nachsieht."""
    ablage.schreib(ablage.konfig() / "programm", f"{ordner}\n")
    _schreib_eintrag(ordner / "starter.py", ordner / FASSUNG / "fenster" / "symbol.svg")


def _schreib_eintrag(starter, symbol):
    from .spiele import schreib_eintrag
    fest = ablage.daten() / "icons/hicolor/scalable/apps/nehenet.svg"      # nicht im Ordner der Fassung, der beim Update verschwindet
    if symbol.is_file() and (not fest.is_file() or fest.read_bytes() != symbol.read_bytes()):
        ablage.schreib(fest, symbol.read_bytes())
    schreib_eintrag(ablage.daten() / "applications" / "nehenet.desktop", "Nehe.net", [sys.executable, str(starter)], fest, "Game",
                    "Spiele installieren, aktualisieren und spielen")


def erneuere_eintrag():
    """Name und Symbol im Startmenue nachziehen, aber nur im eigenen Eintrag."""
    starter = (programmordner() or ablage.PROGRAMM) / "starter.py"
    try:
        alt = re.search(r'"([^"]*/starter\.py)"', (ablage.daten() / "applications" / "nehenet.desktop").read_text(encoding="utf-8"))
        if alt and Path(alt[1]).samefile(starter):
            _schreib_eintrag(Path(alt[1]), ablage.PROGRAMM / "fenster" / "symbol.svg")
    except OSError:
        pass


def setze_favorit(einstellungen):
    """Einmal je Rechner in die Favoriten von KDE; wer ihn herausnimmt, bekommt ihn nicht wieder."""
    if einstellungen.hole("favorit") or not (ablage.daten() / "applications" / "nehenet.desktop").is_file() or os.environ.get("NEHENET_KONFIG") or not shutil.which("busctl"):
        return
    e = subprocess.run(["busctl", "--user", "call", "org.kde.ActivityManager", "/ActivityManager/Resources/Linking", "org.kde.ActivityManager.ResourcesLinking",
                        "LinkResourceToActivity", "sss", "org.kde.plasma.favorites.applications", "applications:nehenet.desktop", ":global"], capture_output=True, timeout=10)
    if e.returncode == 0:
        einstellungen.setze(favorit=True)


def einrichten(quelle_):
    """Legt die entpackte Fassung als installiertes Programm ab. Den endgueltigen Ordner waehlt man danach im Fenster."""
    ordner = ablage.daten() / "nehenet" / "programm"
    ziel = ordner / FASSUNG
    shutil.rmtree(ziel, ignore_errors=True)
    shutil.copytree(ablage.PROGRAMM, ziel, ignore=shutil.ignore_patterns("__pycache__"))
    ablage.schreib(ordner / "starter.py", (ziel / "starter.py").read_bytes())
    ablage.schreib(ordner / "aktuell", FASSUNG + "\n")
    e = ablage.Einstellungen()
    e.setze(quelle=quelle_)
    merke_ort(ordner)
    try:
        setze_favorit(e)      # gleich beim Installieren, nicht erst beim ersten Oeffnen
    except (OSError, subprocess.SubprocessError):
        pass


def baue(ziel, quelle_=None):
    ziel = Path(ziel)
    ziel.mkdir(parents=True, exist_ok=True)

    def nimm(info):
        if "__pycache__" in info.name or Path(info.name).name.startswith("."):
            return None
        info.uid = info.gid = info.mtime = 0
        info.uname = info.gname = ""
        return info
    with tarfile.open(ziel / "nehenet.tar.gz", "w:gz") as tar:
        for name in INHALT:
            if (ablage.PROGRAMM / name).exists():
                tar.add(ablage.PROGRAMM / name, name, filter=nimm)
    skript = (ablage.PROGRAMM / "installieren.sh").read_text(encoding="utf-8")
    if quelle_:
        skript = skript.replace('QUELLE=""', f'QUELLE="{quelle_.rstrip("/")}"', 1)
    ablage.schreib(ziel / "installieren.sh", skript, 0o755)
    datei = ziel / "nehenet.tar.gz"
    ablage.schreib_json(ziel / "fassung.json", {"format": 1, "fassung": FASSUNG, "sha256": pruefen.summe(datei), "groesse": datei.stat().st_size})


if __name__ == "__main__":
    if len(sys.argv) in (3, 4) and sys.argv[1] == "bauen":
        baue(*sys.argv[2:])
    elif len(sys.argv) == 3 and sys.argv[1] == "einrichten":
        einrichten(sys.argv[2])
    else:
        sys.exit(__doc__)
