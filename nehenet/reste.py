"""Reste eines alten Installierers fuer ein einzelnes Spiel. Suchen aendert nichts; entfernt wird nur nach Bestaetigung und
nur, was hier steht. Spielstaende (~/.config/Epic/…) werden nie angefasst. Der Name des Spiels steht nur als Pruefsumme da."""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import protokoll
from .fehler import Fehler

SPIEL = "cc7ec0660e0510c49fbbd2d46c6d843fb5396ead10fc43729687b5ea2a7e6276"      # sha256 der Kennung; lief es ueber Nehe.net einmal sauber, werden seine alten Dateien nicht mehr gebraucht
KENNSATZ = re.compile(rb"Installiert (\w+) nach ~/Spiele/\1\b")      # steht im Kopf des alten Installierers
HOSTS = "/etc/hosts"
HOSTS_ZEILE = re.compile(r"^\s*100\.\d+\.\d+\.\d+\s+\S+\s+# (\w+)\s*$")
SED = r"/^[[:space:]]*100\.[0-9.]*[[:space:]][[:space:]]*[^[:space:]]*[[:space:]][[:space:]]*# NAME[[:space:]]*$/d"


def ist_spiel(kennung):
    return hashlib.sha256(str(kennung).encode()).hexdigest() == SPIEL


def _ist_name(name):
    """Ordnername und Vermerk: wie die Kennung, nur gross geschrieben."""
    return name == name.capitalize() and ist_spiel(name.lower())


def _einer(ordner, muster, passt):
    """Der eine Eintrag, dessen Name passt, sonst None."""
    try:
        return next((d for d in sorted(ordner.glob(muster)) if passt(d)), None)
    except OSError:
        return None


def _downloads(heim):
    orte = {heim / "Downloads", heim / "Herunterladen"}
    try:
        m = re.search(r'^XDG_DOWNLOAD_DIR="\$HOME/([^"]+)"', (heim / ".config/user-dirs.dirs").read_text(encoding="utf-8"), re.M)
        if m:
            orte.add(heim / m[1])
    except OSError:
        pass
    return [o for o in orte if o != heim]


def _ist_alter(datei):
    try:
        with open(datei, "rb") as f:
            m = KENNSATZ.search(f.read(4096))
            return bool(m) and _ist_name(m[1].decode("utf-8", "replace"))
    except OSError:
        return False


def _groesse(ordner):
    return sum((Path(w) / n).lstat().st_size for w, _, namen in os.walk(ordner) for n in namen)


def sed(hosts=HOSTS):
    """sed-Befehl, der nur die eine Zeile des alten Installierers entfernt; "" ohne solche Zeile."""
    try:
        zeilen = Path(hosts).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return ""
    name = next((m[1] for z in zeilen if (m := HOSTS_ZEILE.match(z)) and _ist_name(m[1])), None)      # nur Buchstaben und Ziffern
    return SED.replace("NAME", name) if name else ""


def suche(heim=None, hosts=HOSTS):
    """[{id, text, pfad, groesse, passwort}]; dazu intern „ort“ (wird vor der Anzeige entfernt)."""
    heim, funde = Path(heim or Path.home()), []

    def fund(kennung, text, ort, groesse=None, passwort=False):
        zeigen = "~/" + str(Path(ort).relative_to(heim)) if Path(ort).is_relative_to(heim) else str(ort)
        funde.append({"id": kennung, "text": text, "pfad": zeigen, "groesse": groesse, "passwort": passwort, "ort": str(ort)})
    for ordner in [heim, *_downloads(heim)]:
        for datei in sorted(ordner.glob("installieren*.sh")):
            if datei.is_file() and _ist_alter(datei):
                fund(f"installierer:{datei.relative_to(heim)}", "Alter Installierer", datei, datei.lstat().st_size)
    spiel = _einer(heim / "Spiele", "*", lambda d: _ist_name(d.name))
    if spiel and (spiel.is_symlink() or (spiel / f"{spiel.name}.sh").is_file() or (spiel / "quelle.txt").is_file() or (spiel / ".neu").is_dir()):
        fund("ordner", "Alter Spielordner", spiel, 0 if spiel.is_symlink() else _groesse(spiel))
    eintrag = _einer(heim / ".local/share/applications", "*.desktop", lambda d: ist_spiel(d.stem))
    try:
        m = eintrag and re.search(r'^Exec="?([^"\n]+)', eintrag.read_text(encoding="utf-8"), re.M)
        # Zeigt der Eintrag auf ein anderes vorhandenes Spiel (Projektordner des Besitzers), ist er kein Rest
        if m and (ist_spiel(Path(m[1]).parent.name.lower()) and Path(m[1]).parent.parent == heim / "Spiele" or not Path(m[1]).exists()):
            fund("menue", "Alter Eintrag im Startmenü", eintrag, eintrag.stat().st_size)
    except OSError:
        pass
    merker = _einer(heim / ".config", "*_favorit", lambda d: ist_spiel(d.name.removesuffix("_favorit")))
    if merker and merker.is_file() and not (eintrag and eintrag.is_file() and not any(f["id"] == "menue" for f in funde)):
        fund("favorit", "Alter Favorit", merker, merker.stat().st_size)
    try:
        if any((m := HOSTS_ZEILE.match(z)) and _ist_name(m[1]) for z in Path(hosts).read_text(encoding="utf-8").splitlines()):
            fund("hosts", "Alter Eintrag in der Namensliste des Systems", hosts, None, True)
    except (OSError, UnicodeDecodeError):
        pass
    return funde


def entferne(kennungen, tailscale, heim=None, hosts=HOSTS):
    """Sucht neu und entfernt nur, was dabei wieder gefunden wird und bestaetigt ist."""
    fehler = []
    for f in suche(heim, hosts):
        if f["id"] not in kennungen:
            continue
        ort = Path(f["ort"])
        try:
            if f["id"] == "ordner":
                ort.unlink() if ort.is_symlink() else shutil.rmtree(ort)
            elif f["id"] == "hosts":
                e = tailscale.als_root(["/usr/bin/sed", "-i", sed(hosts), str(hosts)])
                if e.returncode:
                    raise OSError(e.stderr.strip()[:200])
            else:
                if f["id"] in ("menue", "favorit") and heim is None:
                    _favorit_weg(ort.stem if f["id"] == "menue" else ort.name.removesuffix("_favorit"))
                ort.unlink()
            protokoll.sag(f"Rest entfernt: {f['pfad']}")
        except (OSError, Fehler) as g:
            protokoll.fehler(f"Rest {f['id']}", g)
            fehler.append(f"{f['pfad']}: {g}")
    if fehler:
        raise Fehler("reste", "Nicht alles ließ sich entfernen: " + "; ".join(fehler), "Noch einmal versuchen.")


def _favorit_weg(name):
    if shutil.which("busctl"):
        subprocess.run(["busctl", "--user", "call", "org.kde.ActivityManager", "/ActivityManager/Resources/Linking",
                        "org.kde.ActivityManager.ResourcesLinking", "UnlinkResourceFromActivity", "sss",
                        "org.kde.plasma.favorites.applications", f"applications:{name}.desktop", ":global"], capture_output=True, timeout=10)
