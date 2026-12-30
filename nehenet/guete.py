"""Wie gut die Verbindung zwischen zwei Rechnern ist: Ping, Weg und Tempo. Gemessen wird nur, solange das Fenster dazu offen ist, nie nebenher."""

import re
import statistics
import time

ANTWORT = re.compile(r"^pong from .* via (.+?) in ([\d.]+)(ms|s)\s*$", re.M)
ANZAHL = 3
STUFEN = ((30, "sehr gut"), (80, "gut"), (150, "mäßig"))


def lies(ausgabe):
    """Aus „tailscale ping“: {"ping", "von", "bis": ms, "verloren": Anzahl, "weg": "direkt" | "umweg", "server": Ort des Zwischenservers, "ueber": Adresse im Heimnetz oder Internet}, None ohne Antwort."""
    antworten = ANTWORT.findall(ausgabe)
    if not antworten:
        return None
    ueber = antworten[-1][0]
    zeiten = [float(zahl) * (1000 if einheit == "s" else 1) for _, zahl, einheit in antworten]
    server = re.match(r"DERP\((\w+)\)", ueber)
    return {"ping": round(statistics.median(zeiten)), "von": round(min(zeiten)), "bis": round(max(zeiten)), "verloren": max(0, ANZAHL - len(zeiten)),
            "weg": "umweg" if ueber.startswith(("DERP", "peer-relay")) else "direkt", "server": server and server[1],
            "ueber": None if ueber.startswith(("DERP", "peer-relay")) else ueber.rsplit(":", 1)[0].strip("[]")}


def urteil(ping, weg):
    wort = next((w for grenze, w in STUFEN if ping <= grenze), "langsam")
    return "mäßig" if weg == "umweg" and wort != "langsam" else wort      # ueber einen Zwischenserver laedt es langsamer, auch bei gutem Ping


def geraet(stand, kennung=None, name=None):
    """Eintrag eines anderen Geraets: nach Kennung (Hauptrechner) oder nach Rechnername (alle anderen)."""
    for p in (stand.get("Peer") or {}).values():
        if p.get("ID") == kennung if kennung else name and (p.get("DNSName") or "").rstrip(".") == name.rstrip("."):
            return p
    return None


def _uebertragen(vorher, nachher):
    """Bytes in der staerkeren Richtung; am Hauptrechner ist das der Upload."""
    return max(0, *((nachher.get(k) or 0) - (vorher.get(k) or 0) for k in ("RxBytes", "TxBytes")))


def miss(ts, kennung=None, name=None):
    """Einmal messen, dauert zwei bis drei Sekunden: {"online", "ping", "weg", "urteil", "tempo", "gesendet", …}.
    tempo: Bytes je Sekunde waehrend der Messung; gesendet: Bytes dorthin, seit Tailscale laeuft."""
    nichts = {"online": False, "ping": None, "weg": None, "urteil": None, "tempo": None, "gesendet": None, "ip": None, "eigene_ip": None}
    stand = ts.stand()
    vorher = geraet(stand, kennung, name)
    beginn = time.monotonic()
    ip = next(iter((vorher or {}).get("TailscaleIPs") or []), None)
    nichts.update(ip=ip, eigene_ip=next(iter((stand.get("Self") or {}).get("TailscaleIPs") or []), None))
    if not ip or not vorher.get("Online"):
        return nichts
    w = lies(ts.rufe("ping", f"--c={ANZAHL}", "--timeout=2s", "--until-direct=false", ip, frist=12).stdout)
    if not w:
        return {**nichts, "online": True, "urteil": "keine Antwort"}
    dauer, nachher = time.monotonic() - beginn, geraet(ts.stand(), kennung, name) or vorher
    return {**nichts, "online": True, **w, "urteil": urteil(w["ping"], w["weg"]), "tempo": round(_uebertragen(vorher, nachher) / max(dauer, 0.1)),
            "gesendet": nachher.get("TxBytes")}
