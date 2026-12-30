"""Handgriffe des Besitzers: freigeben, Gepacktes loeschen, sperren, Personen. Aufgerufen vom Fenster, hier oder ueber den Dienst."""

import datetime
import os
import re
import secrets
import shutil
from pathlib import Path

from . import ablage, pruefen
from .fehler import Fehler

NAME = re.compile(r"[^\x00-\x1f\x7f]{1,60}")


def freigeben(halle, daten):
    kennung = daten.get("spiel")
    with ablage.sperre(halle.spiel(kennung)):
        alle = halle.fassungen(kennung)
        fassung = daten.get("fassung") or (alle[0]["fassung"] if alle else None)
        liste = halle.lies(kennung, fassung)
        if not halle.vollstaendig(kennung, liste, genau=True):
            raise Fehler("unvollstaendig", "Dieser Fassung fehlen Pakete oder sie wurden verändert.", "Das Spiel neu packen.")
        neu = daten.get("neu")
        if isinstance(neu, str) and neu.strip() != liste.get("neu"):
            liste["neu"] = neu.strip()[:10000]
            ablage.schreib_json(halle.ordner / kennung / "fassungen" / f"{fassung}.json", liste)
        ablage.schreib(halle.ordner / kennung / "aktuell", fassung + "\n")
        (halle.ordner / kennung / "verlauf.json").unlink(missing_ok=True)
        halle.aufraeumen(kennung)
    return {"fassung": fassung}


def paketordner(halle, kennung):
    """Der Ordner mit dem Ergebnis des Packens oder None. Nur ein echter Unterordner des Projekts, in dem das gepackte Spiel liegt."""
    b, projekt = halle.projekt(kennung)
    if not b or not b.get("paket") or not b.get("start"):
        return None
    ort, haus = Path(projekt) / b["paket"], Path(projekt).resolve()
    if ort.is_symlink() or not ort.is_dir() or haus not in ort.resolve().parents or not (ort / b["start"][0]).is_file():
        return None
    if any(ort.glob("*.uproject")) or (ort / ".git").exists() or (ort / "nehenet.json").exists():
        return None
    return ort.resolve()


def _benutzt(ordner):
    """Laeuft etwas aus diesem Ordner?"""
    for p in Path("/proc").glob("[0-9]*"):
        for was in ("exe", "cwd"):
            try:
                ziel = Path(os.readlink(p / was))
            except OSError:
                continue
            if ziel == ordner or ordner in ziel.parents:
                return True
    return False


def gepackt_loeschen(halle, daten):
    """Die neueste gepackte Fassung samt Paketordner; ist sie freigegeben, nur der Paketordner, laden koennen die anderen weiter. Das Projekt selbst bleibt immer."""
    kennung = daten.get("spiel")
    with ablage.sperre(halle.spiel(kennung)):
        alle = halle.fassungen(kennung)
        if not alle or daten.get("fassung") != alle[0]["fassung"]:
            raise Fehler("fassung_unbekannt", "Diese gepackte Fassung gibt es nicht mehr.")
        ordner, frei = paketordner(halle, kennung), halle.aktuell(kennung) == alle[0]["fassung"]
        if frei and not ordner:
            raise Fehler("freigegeben", "Diese Fassung ist freigegeben.", "Erst unter „Mehr …“ sperren, dann löschen.")
        if ordner and _benutzt(ordner):
            raise Fehler("laeuft_schon", "Das gepackte Spiel läuft gerade.", "Erst beenden, dann löschen.")
        if not frei:
            (halle.ordner / kennung / "fassungen" / f"{alle[0]['fassung']}.json").unlink()
            halle.vergiss_werkbank()
            halle.aufraeumen(kennung)
        if ordner:
            shutil.rmtree(ordner)
    return {"fassung": alle[0]["fassung"]}


def spiel_loeschen(halle, daten):
    """Freigabe, alle gepackten Fassungen und der Paketordner. Projekt, Spielstaende und das bei anderen Installierte bleiben."""
    kennung = daten.get("spiel")
    with ablage.sperre(halle.spiel(kennung)):
        ordner = paketordner(halle, kennung)
        if ordner and _benutzt(ordner):
            raise Fehler("laeuft_schon", "Das gepackte Spiel läuft gerade.", "Erst beenden, dann löschen.")
        (halle.ordner / kennung / "aktuell").unlink(missing_ok=True)      # zuerst: Ab hier laedt niemand mehr
        for datei in (halle.ordner / kennung / "fassungen").glob("[!.]*.json"):
            datei.unlink()
        halle.vergiss_werkbank()
        halle.aufraeumen(kennung)
        if ordner:
            shutil.rmtree(ordner)
    with ablage.sperre(halle.ordner):
        alle = halle.personen()
        for p in alle:
            p["spiele"] = [s for s in p["spiele"] if s != kennung]
        ablage.schreib_json(halle.ordner / "personen.json", {"format": 1, "personen": alle}, 0o600)
    return {}


def sperren(halle, daten):
    with ablage.sperre(halle.spiel(daten.get("spiel"))):
        (halle.ordner / daten["spiel"] / "aktuell").unlink(missing_ok=True)
    return {}


def person_speichern(halle, daten):
    with ablage.sperre(halle.ordner):
        alle = halle.personen()
        person = next((p for p in alle if p["id"] == daten.get("id")), None)
        if daten.get("id") and not person:
            raise Fehler("person_unbekannt", "Diese Person gibt es nicht mehr.")
        if not person:
            person = {"id": "p" + secrets.token_hex(4), "name": "", "geraete": [], "spiele": []}
            alle.append(person)
        if "name" in daten or not person["name"]:
            name = daten.get("name")
            if not isinstance(name, str) or not NAME.fullmatch(name.strip()):
                raise Fehler("name", "Bitte einen Namen eingeben.")
            person["name"] = name.strip()
        if "spiele" in daten:
            person["spiele"] = sorted({pruefen.kennung(s) for s in daten["spiele"] or []})
        if "geraete" in daten:
            kennungen = daten["geraete"] or []
            if not all(isinstance(g, str) and re.fullmatch(r"[A-Za-z0-9]{1,64}", g) for g in kennungen):
                raise Fehler("geraet", "Ungültige Gerätekennung.")
            namen = {u["id"]: u["name"] for u in ablage.lies_json(halle.ordner / "unbekannt.json", [])}
            namen |= {g["id"]: g["name"] for p in alle for g in p["geraete"]}
            for p in alle:      # ein Geraet gehoert zu genau einer Person
                p["geraete"] = [g for g in p["geraete"] if g["id"] not in kennungen]
            person["geraete"] = [{"id": g, "name": namen.get(g, g)} for g in dict.fromkeys(kennungen)]
        ablage.schreib_json(halle.ordner / "personen.json", {"format": 1, "personen": alle}, 0o600)
    return {"id": person["id"]}


def person_loeschen(halle, daten):
    with ablage.sperre(halle.ordner):
        bleiben = [p for p in halle.personen() if p["id"] != daten.get("id")]
        ablage.schreib_json(halle.ordner / "personen.json", {"format": 1, "personen": bleiben}, 0o600)
    return {}


def geraet_ausblenden(halle, daten):
    """Ein Geraet ohne Namen nicht mehr als neu melden; „aus“: false holt es zurueck. Sehen durfte es ohnehin nichts."""
    with ablage.sperre(halle.ordner):
        liste = ablage.lies_json(halle.ordner / "unbekannt.json", [])
        for u in liste:
            if u["id"] == daten.get("id"):
                u["aus"] = daten.get("aus") is not False
        ablage.schreib_json(halle.ordner / "unbekannt.json", liste, 0o600)
    return {}


def merke_unbekannt(halle, geraet, name, kennzeichen):
    """Vom Dienst: ein Geraet ohne Namen hat angeklopft."""
    with ablage.sperre(halle.ordner):
        alle = ablage.lies_json(halle.ordner / "unbekannt.json", [])
        aus = any(u["id"] == geraet and u.get("aus") for u in alle)
        liste = [u for u in alle if u["id"] != geraet]
        liste.append({"id": geraet, "name": name[:60], "zuletzt": datetime.datetime.now().replace(microsecond=0).isoformat(), "kennzeichen": kennzeichen, **({"aus": True} if aus else {})})
        ablage.schreib_json(halle.ordner / "unbekannt.json", liste[-50:], 0o600)


def geraet_streichen(halle, geraet):
    """Aus Person, wartenden Geraeten und Staenden; die Person bleibt mit Namen und Spielen. Gibt ihre Kennung oder None."""
    with ablage.sperre(halle.ordner):
        alle, liste = halle.personen(), ablage.lies_json(halle.ordner / "unbekannt.json", [])
        person = next((p for p in alle if any(g["id"] == geraet for g in p["geraete"])), None)
        if person:
            person["geraete"] = [g for g in person["geraete"] if g["id"] != geraet]
            ablage.schreib_json(halle.ordner / "personen.json", {"format": 1, "personen": alle}, 0o600)
        if any(u["id"] == geraet for u in liste):
            ablage.schreib_json(halle.ordner / "unbekannt.json", [u for u in liste if u["id"] != geraet], 0o600)
        staende = ablage.lies_json(halle.ordner / "staende.json", {}) or {}
        if staende.pop(geraet, None) is not None:
            ablage.schreib_json(halle.ordner / "staende.json", staende, 0o600)
    return person and person["id"]


def geraet_zurueck(halle, geraet, kennung):
    with ablage.sperre(halle.ordner):
        alle = halle.personen()
        person = next((p for p in alle if p["id"] == kennung), None)
        if person and not any(g["id"] == geraet["id"] for p in alle for g in p["geraete"]):
            person["geraete"].append({"id": geraet["id"], "name": geraet["name"]})
            ablage.schreib_json(halle.ordner / "personen.json", {"format": 1, "personen": alle}, 0o600)


def merke_stand(halle, geraet, da):
    with ablage.sperre(halle.ordner):
        alle = ablage.lies_json(halle.ordner / "staende.json", {}) or {}
        if alle.get(geraet) != da:
            alle[geraet] = da
            ablage.schreib_json(halle.ordner / "staende.json", alle, 0o600)


def _personen(halle):
    """Dazu je Person, welche Fassung sie von jedem Spiel hat (die aelteste ihrer Geraete)."""
    staende = ablage.lies_json(halle.ordner / "staende.json", {}) or {}
    aus = []
    for p in halle.personen():
        hat = {}
        for g in p["geraete"]:
            for spiel, fassung in staende.get(g["id"], {}).items():
                hat[spiel] = min(fassung, hat.get(spiel, fassung))
        aus.append({**p, "hat": hat})
    return aus


def bereich(halle):
    """Der Teil „Nur für dich“ ohne Anmeldungen und Dienst (die kommen von besitzer.py und dienst.py dazu)."""
    spiele = []
    for kennung in halle.spiele():
        fassungen, frei = halle.fassungen(kennung), halle.aktuell(kennung)
        if not fassungen:
            continue
        neueste, offen = fassungen[0], next((f for f in fassungen if f["fassung"] == frei), None)
        hat = {p["sha256"] for p in offen["pakete"]} if offen else set()
        spiele.append({
            "id": kennung, "name": neueste["name"], "gepackt": neueste["fassung"], "freigegeben": frei, "version": neueste.get("version"),
            "version_frei": (offen or {}).get("version"), "neu": neueste.get("neu", ""),
            "laden_update": sum(p["groesse"] for p in neueste["pakete"] if p["sha256"] not in hat),
            "laden_neu": sum(p["groesse"] for p in neueste["pakete"]), "groesse": neueste["groesse"], "paketordner": bool(paketordner(halle, kennung)), "erstellt": neueste["erstellt"],
            "fassungen": [{"fassung": f["fassung"], "version": f.get("version"), "erstellt": f["erstellt"], "neu": f.get("neu", ""), "groesse": f["groesse"],
                           "freigegeben": f["fassung"] == frei, "vollstaendig": halle.vollstaendig(kennung, f)} for f in fassungen]})
    return {"spiele": spiele, "personen": _personen(halle), "unbekannt": halle.unbekannte(), "ausgeblendet": halle.unbekannte(True)}


AKTIONEN = {"freigeben": freigeben, "gepackt_loeschen": gepackt_loeschen, "spiel_loeschen": spiel_loeschen, "sperren": sperren, "person_speichern": person_speichern, "person_loeschen": person_loeschen, "geraet_ausblenden": geraet_ausblenden}
