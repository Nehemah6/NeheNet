"""Bericht fuer Discord: ein Codeblock unter 1.900 Zeichen und ein voller Text. Beide ohne Schluessel, Adressen,
Konten, Rechner- und Benutzernamen."""

import datetime
import os
import platform

from . import FASSUNG, protokoll, pruefen

KURZ = 1890


def system():
    name = "Linux"
    try:
        name = platform.freedesktop_os_release().get("PRETTY_NAME", name)
    except OSError:
        pass
    return f"{name}, Kernel {platform.release()}, Python {platform.python_version()}, {os.environ.get('XDG_CURRENT_DESKTOP', '?')} ({os.environ.get('XDG_SESSION_TYPE', '?')})"


def _sauber(text):
    return protokoll.saeubere(text).replace("```", "'''").replace("\r", "")


def schreibe(stand, tailscale_fassung):
    """stand ist das JSON von /stand. Gibt (kurz, voll)."""
    v = stand["verbindung"]
    haengt = next((s for s in v["schritte"] if s["zustand"] == "fehler"), None)
    kopf = [f"Nehe.net {FASSUNG}, {datetime.datetime.now():%Y-%m-%d %H:%M}"]
    kopf.append(f"Hängt bei: {haengt['name']} [{haengt['code']}] {haengt['text']}" if haengt else f"Verbindung: {v['text']}")
    kopf += [f"Meldung: [{m['code']}] {m['text']}" for m in stand["meldungen"][-3:]]
    kopf += [f"System: {system()}", f"Tailscale: {tailscale_fassung or 'fehlt'}, Netz: {v['netz']['art']}"]
    for s in stand["spiele"]:
        kopf.append(f"{s['name']}: {s['zustand']}, da {s['fassung_da'] or '-'}, neu {s['fassung_neu'] or '-'}" + (f" [{s['fehler']['code']}]" if s["fehler"] else ""))
    zeilen = protokoll.zeilen()
    fehler = [z for z in zeilen if " fehler: " in z or " warnung: " in z]
    kurz = _sauber("\n".join(kopf))[:1100]
    platz, unten = KURZ - len(kurz) - len("```\n\n\nLetzte Fehler:\n\n```"), []
    for z in reversed(fehler):
        z = _sauber(z)[:300]
        if len(z) + 1 > platz:
            break
        platz -= len(z) + 1
        unten.insert(0, z)
    kurz = f"```\n{kurz}" + ("\n\nLetzte Fehler:\n" + "\n".join(unten) if unten else "") + "\n```"
    voll = kopf + ["", "Schritte:"] + [f"  {s['zustand']:7} {s['name']}" + (f": [{s['code']}] {s['text']}" if s["code"] else "") for s in v["schritte"]]
    voll += ["", "Platten:"] + [f"  {p['pfad']}: {pruefen.lesbar(p['frei'])} von {pruefen.lesbar(p['gesamt'])} frei" for p in stand["ordner"]["platten"]]
    voll += ["", "Protokoll:"] + zeilen
    return kurz, _sauber("\n".join(voll)) + "\n"
