"""Textfassung: dasselbe Programm im Terminal, falls das Fenster nicht geht. Bedient dieselben Aktionen wie das Fenster (docs/SCHNITTSTELLE.md)."""

import getpass
import sys
import threading

from .fehler import Fehler

EINHEITEN = ("B", "KB", "MB", "GB", "TB")


def groesse(n):
    if n is None:
        return "?"
    stufe = 0
    while n >= 1000 and stufe < len(EINHEITEN) - 1:
        n, stufe = n / 1000, stufe + 1
    return f"{n:.1f} {EINHEITEN[stufe]}".replace(".", ",")


def zeile(spiel):
    """Name, Zustand und Verlauf eines Spiels in einer Zeile."""
    f = spiel.get("fortschritt")
    teile = [spiel["name"]]
    if f and f.get("anteil") is not None:
        teile.append(f"{f['anteil'] * 100:.0f} %, {groesse(f.get('fertig'))} von {groesse(f.get('gesamt'))}")
    elif spiel["zustand"] in ("neu", "update") and spiel.get("zu_laden"):
        teile.append(f"{'neu' if spiel['zustand'] == 'neu' else 'Update da'}, {groesse(spiel['zu_laden'])}")
    else:
        teile.append({"bereit": "bereit", "laeuft": "läuft", "wartet": "wartet", "angehalten": "angehalten", "platte_fehlt": "Platte fehlt", "fehler": "Fehler", "nur_editoren": "nur Editoren", "app": "Werkzeug"}.get(spiel["zustand"], spiel["zustand"]))
    if spiel.get("fehler"):
        teile.append(" ".join(t for t in (spiel["fehler"].get("text"), spiel["fehler"].get("schritt")) if t))
    return ": ".join(teile[:2]) + (f". {teile[2]}" if len(teile) > 2 else "")


def auswahl(stand):
    """Was jetzt geht: Liste aus (Beschriftung, Aktion, Daten). Eingaben haben die Aktion „eingabe“."""
    punkte = []
    if stand["erster_start"]:
        punkte.append(("Ordner für Nehe.net anlegen", "eingabe", "ordner"))
    v = stand["verbindung"]
    for schritt in v["schritte"]:
        k = schritt.get("knopf")
        if k and schritt["zustand"] == "fehler":
            punkte.append((k["name"], "eingabe" if k["aktion"].startswith("eingabe_") else k["aktion"], k["aktion"][8:] if k["aktion"].startswith("eingabe_") else k.get("daten") or {}))
    for s in stand["spiele"]:
        for k in (s.get("knopf"), s.get("nebenknopf")):
            if k and k.get("aktiv", True):
                punkte.append((f"{s['name']}: {k['name']}", k["aktion"], {"spiel": s["id"]}))
        if s["quelle"] == "geladen" and s["zustand"] in ("bereit", "update", "fehler") and s.get("fassung_da"):
            punkte.append((f"{s['name']}: Reparieren", "reparieren", {"spiel": s["id"]}))
    if not any(p[1:] == ("eingabe", "schluessel") for p in punkte) and v["lage"] not in ("verbunden", "hauptrechner"):
        punkte.append(("Einladung oder Schlüssel eingeben", "eingabe", "schluessel"))
    return punkte


def eingabe(kern, feld, stand):
    if feld == "ordner":
        vorschlag = stand["ordner"]["vorschlag"]
        return kern.tun("ordner_waehlen", {"pfad": input(f"Ordner [{vorschlag}]: ").strip() or vorschlag})
    if feld == "rechner":
        return kern.tun("rechner_setzen", {"rechner": input("Name des Rechners: ").strip()})
    # der Schluessel erscheint nicht auf dem Bildschirm und nicht im Verlauf der Shell
    return kern.tun("verbinden", {"text": getpass.getpass("Schlüssel einfügen (bleibt unsichtbar): "), "rechner": input("Name des Rechners: ").strip() or stand["verbindung"]["rechner"]})


def zeige(stand, punkte):
    print(f"\n== Nehe.net: {stand['verbindung']['text']}")
    for schritt in stand["verbindung"]["schritte"]:
        if schritt["zustand"] == "fehler" and schritt.get("text"):
            print("  ", schritt["text"], schritt.get("schritt") or "")
    for m in stand["meldungen"]:
        print("  ", m.get("text") or "", m.get("schritt") or "")
    for s in stand["spiele"]:
        print("  ", zeile(s))
    for i, (name, _, _) in enumerate(punkte, 1):
        print(f"{i:3} {name}")
    print("  Eingabetaste: neu anzeigen, b: Bericht, q: beenden")


def verlauf(kern, halt):
    """Schreibt waehrend der Eingabe nur, was sich lohnt: Verbindung gewechselt oder ein Spiel fertig."""
    vorher, nummer = None, -1
    while not halt.is_set() and not kern.ende.is_set():
        s = kern.warte(nummer, 2) or kern.stand()
        nummer = s["nummer"]
        jetzt = {"": s["verbindung"]["text"], **{x["name"]: x["zustand"] for x in s["spiele"]}}
        if vorher is not None:
            for name, wert in jetzt.items():
                if vorher.get(name) != wert and (not name or wert in ("bereit", "fehler", "neu")):
                    print(f"\n   [{name + ': ' if name else ''}{wert}]", flush=True)
        vorher = jetzt


def laufe(kern):
    halt = threading.Event()
    threading.Thread(target=verlauf, args=(kern, halt), daemon=True).start()
    try:
        while not kern.ende.is_set():
            stand = kern.stand()
            punkte = auswahl(stand)
            zeige(stand, punkte)
            wahl = input("> ").strip().lower()
            if wahl == "q":
                break
            try:
                if wahl == "b":
                    print(kern.tun("bericht", {}).get("kurz", ""))
                elif wahl.isdigit() and 0 < int(wahl) <= len(punkte):
                    _, aktion, daten = punkte[int(wahl) - 1]
                    eingabe(kern, daten, stand) if aktion == "eingabe" else kern.tun(aktion, daten)
            except Fehler as f:
                print("  ", f.text, f.schritt or "")
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        halt.set()
    return 0


def geht():
    return sys.stdin.isatty() and sys.stdout.isatty()
