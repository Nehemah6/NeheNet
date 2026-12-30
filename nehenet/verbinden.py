"""Verbindung zu Nehe.net Schritt fuer Schritt pruefen und einrichten. Jeder Schritt hat eine Frist, eine Meldung
und sagt, was als Naechstes zu tun ist. Das bisherige Netz wird nie abgemeldet, nur gewechselt."""

import contextlib
import getpass
import hashlib
import os
import re
import secrets

from . import ablage, protokoll, reste
from .fehler import Fehler
from .fern import Fern

SCHRITTE = {"programm": "Tailscale ist installiert", "dienst": "Tailscale läuft", "angemeldet": "Angemeldet", "netz": "Im richtigen Netz",
            "rechner": "Rechner gefunden", "adresse": "Adresse bekannt", "spiele": "Spiele erreichbar"}
SCHLUESSEL = re.compile(r"tskey-auth-[A-Za-z0-9]{6,40}-[A-Za-z0-9]{16,80}")
NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62})(?:\.[a-z0-9-]{1,63})*", re.I)
VOLLER_NAME = re.compile(r"\b[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.[a-z0-9-]+\.ts\.net\b", re.I)

PRUEFZAHL = re.compile(r"Pr(?:ü|u\u0308)fzahl\s*:\s*[`*]*([0-9a-f]{6})\b", re.I)


# Einladung
def pruefzahl(schluessel):
    """Damit ein abgeschnittener Schluessel auffaellt, bevor Tailscale ihn ablehnt."""
    return hashlib.sha256(schluessel.encode()).hexdigest()[:6]


def lies_einladung(text):
    """Sucht Schluessel und Rechnernamen aus einer ganzen Nachricht oder einem einzelnen Schluessel.
    Gibt (schluessel oder None, rechner oder None); ein erkennbar kaputter Schluessel ist ein Fehler."""
    text = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", str(text or ""))[:20000]
    rechner = VOLLER_NAME.search(text)
    if not rechner:
        rechner = re.search(r"Rechner(?:name)?\s*:\s*[`*]*(" + NAME.pattern + ")", text, re.I)
        rechner = rechner[1] if rechner else None
    else:
        rechner = rechner[0]
    if (zahl := PRUEFZAHL.search(text)) and (vorn := re.search(r"tskey-auth-", text)) and vorn.start() < zahl.start():
        ganz = re.sub(r"[^A-Za-z0-9-]", "", text[vorn.start():zahl.start()])      # auch mitten im Schluessel umgebrochen
        if SCHLUESSEL.fullmatch(ganz) and pruefzahl(ganz) == zahl[1].lower():
            return ganz, rechner and rechner.lower()
        raise Fehler("schluessel_kopiert", "Der Schlüssel ist nicht vollständig kopiert.", "Die ganze Nachricht noch einmal kopieren und einfügen.")
    if "Einladung zu Nehe.net" in text and "tskey-" in text:
        raise Fehler("schluessel_kopiert", "Das Ende der Nachricht fehlt.", "Die ganze Nachricht noch einmal kopieren und einfügen.")
    m = SCHLUESSEL.search(text)
    if m:
        return m[0], rechner and rechner.lower()
    dicht = re.sub(r"\s", "", text).strip("`*\"'<>„“")
    if dicht.lower().startswith("tskey-") or re.search(r"tskey-", text, re.I):
        if m := SCHLUESSEL.fullmatch(dicht):      # beim Kopieren umgebrochen
            return m[0], rechner and rechner.lower()
        if re.search(r"tskey-(api|client|scim|webhook)-", text):
            raise Fehler("schluessel_art", "Das ist kein Einmalschlüssel, sondern ein anderer Schlüssel von Tailscale.", "Der Gastgeber muss einen „Auth key“ erzeugen. Den falschen am besten gleich löschen.")
        raise Fehler("schluessel_kopiert", "Der Schlüssel ist nicht vollständig kopiert.", "Die ganze Nachricht noch einmal kopieren und einfügen.")
    if not rechner and dicht and " " not in text.strip() and NAME.fullmatch(dicht) and len(dicht) > 30:
        raise Fehler("schluessel_kopiert", "Beim Schlüssel fehlt der Anfang, er beginnt mit tskey-auth-.", "Die ganze Nachricht noch einmal kopieren und einfügen.")
    return None, rechner and rechner.lower()


def schreib_einladung(schluessel, rechner, befehl):
    """Fertige private Nachricht fuer Discord. Wird nur zurueckgegeben, nirgends abgelegt."""
    schluessel, _ = lies_einladung(schluessel)
    if not schluessel:
        raise Fehler("schluessel_fehlt", "Das ist kein Einmalschlüssel, er beginnt mit tskey-auth-.", "Auf der Tailscale-Seite einen neuen erzeugen und kopieren.")
    if not rechner:
        raise Fehler("rechner_fehlt", "Der eigene Rechnername ist nicht bekannt.", "Erst Tailscale auf diesem Rechner anmelden.")
    # reiner Text: Discord wandelt Sternchen, Backticks und "1." um, beim Kopieren fehlen sie dann
    start = f"Schritt 1: Diesen Befehl im Terminal ausführen:\n\n{befehl}\n\n" if befehl else "Schritt 1: Nehe.net öffnen.\n\n"
    return (f"Einladung zu Nehe.net\n\n{start}Schritt 2: Diese ganze Nachricht kopieren und in Nehe.net einfügen.\n\n"
            f"Rechner:\n{rechner}\n\nSchlüssel:\n{schluessel}\n\nPrüfzahl: {pruefzahl(schluessel)}\n\nDer Schlüssel gilt einmal und nur kurz. Bitte nicht weitergeben.")


REGELSEITE = "https://console.tailscale.com/admin/acls/file"


def schreib_regel(adresse):
    """Zugriffsregel fuer Tailscale: Mitspieler erreichen nur Nehe.net und Koop, und nur diesen Rechner."""
    return f"""{{
  "tagOwners": {{
    "tag:spieler": ["autogroup:admin"]
  }},
  "hosts": {{
    "hauptrechner": "{adresse}"
  }},
  "grants": [
    // deine eigenen Geräte untereinander: alles
    {{"src": ["autogroup:member"], "dst": ["autogroup:self"], "ip": ["*"]}},
    // Mitspieler: nur Nehe.net und Koop, nur auf dem Hauptrechner
    {{"src": ["tag:spieler"], "dst": ["hauptrechner"], "ip": ["tcp:47610", "tcp:47623"]}},
    // Koop, wenn ein Mitspieler Gastgeber ist
    {{"src": ["autogroup:member"], "dst": ["tag:spieler"], "ip": ["tcp:47623"]}}
  ]
}}
"""


# Pruefen
class Ergebnis:
    def __init__(self):
        self.schritte = [{"id": k, "name": n, "zustand": "offen", "code": None, "text": None, "schritt": None, "knopf": None} for k, n in SCHRITTE.items()]
        self.lage, self.farbe, self.text = "verbinde", "gelb", "Verbinde …"
        self.netz = {"art": "keins", "name": None}
        self.schluessel_noetig, self.adresse, self.rechner, self.geraet = False, None, None, None

    def __getitem__(self, kennung):
        return next(s for s in self.schritte if s["id"] == kennung)

    def gut(self, kennung):
        self[kennung].update(zustand="ok", code=None, text=None, schritt=None, knopf=None)

    def schlecht(self, kennung, f, knopf=None, lage="getrennt", farbe="rot", text="Nicht verbunden"):
        self[kennung].update(zustand="fehler", code=f.code, text=f.text, schritt=f.schritt,
                             knopf={"aktion": knopf[0], "name": knopf[1], "daten": {}} if knopf else None)
        self.lage, self.farbe, self.text = lage, farbe, text
        return self


EINRICHTFEHLER = {
    90: ("kein_pacman", "Auf diesem System geht das Installieren nicht von hier aus.", "Tailscale von Hand installieren: tailscale.com/download"),
    91: ("installieren", "Tailscale ließ sich nicht installieren.", "Erst das System aktualisieren (sudo pacman -Syu), dann noch einmal."),
    92: ("einschalten", "Tailscale ließ sich nicht einschalten.", "Rechner neu starten, dann erneut versuchen.")}
NOCHMAL = ("erneut", "Erneut versuchen")
SCHLUESSELFELD = ("eingabe_schluessel", "Schlüssel eingeben")


def finde(stand, rechner):
    """Den Rechner des Besitzers unter den Geraeten finden. Ein kurzer Name genuegt nur, wenn er eindeutig ist."""
    rechner = rechner.lower().rstrip(".")
    alle = [p for p in (stand.get("Peer") or {}).values()]
    if "." in rechner:
        return next((p for p in alle if p.get("DNSName", "").lower().rstrip(".") == rechner), None)
    treffer = [p for p in alle if p.get("DNSName", "").lower().split(".")[0] == rechner or p.get("HostName", "").lower() == rechner]
    return treffer[0] if len(treffer) == 1 else None


def welches_netz(stand, rechner):
    """(art, name): nehenet, eigenes oder fremdes."""
    netz = stand.get("CurrentTailnet") or {}
    endung = (netz.get("MagicDNSSuffix") or stand.get("MagicDNSSuffix") or "").lower().rstrip(".")
    if rechner and (finde(stand, rechner) or ("." in rechner and endung and rechner.lower().rstrip(".").endswith("." + endung))):
        return "nehenet", "Nehe.net"
    ich = stand.get("Self") or {}
    konto = ((stand.get("User") or {}).get(str(ich.get("UserID"))) or {}).get("LoginName", "")
    andere = {p.get("UserID") for p in (stand.get("Peer") or {}).values() if not p.get("ShareeNode")}
    if not ich.get("Tags") and (netz.get("Name") == konto or andere <= {ich.get("UserID")}):
        return "eigenes", "Dein eigenes Netz"
    return "fremdes", netz.get("Name") or endung or "Fremdes Netz"


def pruefe(tailscale, rechner, anschluss=47610, melde=lambda e: None, fern=Fern):
    """Geht die Schritte der Reihe nach durch und haelt beim ersten Kreuz an."""
    e = Ergebnis()

    def beginne(kennung):
        e[kennung]["zustand"] = "laeuft"
        melde(e)
    beginne("programm")
    if not tailscale.ort():
        return e.schlecht("programm", Fehler("tailscale_fehlt", "Tailscale ist nicht installiert.", "Auf „Installieren“ klicken und das Passwort dieses Rechners eingeben."),
                          ("tailscale_installieren", "Installieren"))
    e.gut("programm")

    beginne("dienst")
    try:
        stand = tailscale.stand()
    except Fehler as f:
        return e.schlecht("dienst", f, NOCHMAL if f.code == "tailscale_haengt" else ("tailscale_einschalten", "Einschalten"))
    e.gut("dienst")
    ich = stand.get("Self") or {}
    protokoll.verbirg(ich.get("HostName"), *(p.get("HostName") for p in (stand.get("Peer") or {}).values()), rechner and rechner.split(".")[0],
                      (stand.get("CurrentTailnet") or {}).get("Name"),
                      *(u.get(k) for u in (stand.get("User") or {}).values() for k in ("DisplayName", "LoginName")))

    beginne("angemeldet")
    lage = stand.get("BackendState")
    if lage in ("NeedsLogin", "NoState"):
        e.schluessel_noetig = True
        return e.schlecht("angemeldet", Fehler("nicht_angemeldet", "Dieser Rechner ist bei Tailscale nicht angemeldet.", "Füge die Einladung oder den Einmalschlüssel ein."), SCHLUESSELFELD)
    if lage == "NeedsMachineAuth":
        return e.schlecht("angemeldet", Fehler("nicht_zugelassen", "Angemeldet, aber der Gastgeber muss dieses Gerät noch zulassen.", "Bescheid geben: auf der Tailscale-Seite unter „Machines“ zulassen."), NOCHMAL)
    if lage == "Stopped":
        return e.schlecht("angemeldet", Fehler("ausgeschaltet", "Tailscale ist angemeldet, aber ausgeschaltet.", "Auf „Verbinden“ klicken."), ("tailscale_verbinden", "Verbinden"))
    if lage != "Running":
        return e.schlecht("angemeldet", Fehler("startet", "Tailscale startet noch.", "Es wird gleich von selbst weiter probiert."), NOCHMAL, "verbinde", "gelb", "Verbinde …")
    e.gut("angemeldet")
    if ich.get("Online") is False:
        return e.schlecht("netz", Fehler("kein_internet", "Tailscale erreicht seinen Server nicht, vermutlich fehlt das Internet.", "Internetverbindung prüfen."), NOCHMAL)

    beginne("netz")
    e.netz = dict(zip(("art", "name"), welches_netz(stand, rechner)))
    if not rechner:
        return e.schlecht("netz", Fehler("rechner_unbekannt", "Es ist noch nicht bekannt, welcher Rechner die Spiele hat.", "Füge die Einladung ein oder gib den Rechnernamen ein."),
                          ("eingabe_rechner", "Rechnernamen eingeben"))
    if e.netz["art"] != "nehenet":
        e.schluessel_noetig = True
        eigenes = e.netz["art"] == "eigenes"
        name = "deinem eigenen Netz" if eigenes else f"dem Netz „{e.netz['name']}“"
        return e.schlecht("netz", Fehler(e.netz["art"] + "_netz", f"Du bist mit {name} verbunden.", "Wechsle zu Nehe.net. Das jetzige Netz bleibt erhalten, du kannst zurück."),
                          ("wechseln", "Zu Nehe.net wechseln"), "falsches_netz", "orange", f"Verbunden mit {name}, nicht mit Nehe.net")
    e.gut("netz")

    beginne("rechner")
    da = finde(stand, rechner)
    if not da:
        return e.schlecht("rechner", Fehler("rechner_fehlt", "Im Netz ist der Rechner mit den Spielen nicht zu sehen.", "Rechnernamen vergleichen. Stimmt er, muss der Gastgeber die Zugriffsregel bei Tailscale prüfen."),
                          ("eingabe_rechner", "Rechnernamen prüfen"))
    e.rechner = da.get("DNSName", "").rstrip(".") or rechner
    if da.get("Online") is False:
        return e.schlecht("rechner", Fehler("rechner_aus", "Alles richtig eingerichtet, nur der andere Rechner ist gerade aus.", "Es wird von selbst weiter probiert."), NOCHMAL,
                          "rechner_aus", "rot", "Der Rechner mit den Spielen ist aus")
    e.gut("rechner")

    beginne("adresse")
    adressen = [a for a in da.get("TailscaleIPs") or [] if "." in a]
    try:
        e.adresse = adressen[0] if adressen else tailscale.adresse(e.rechner)
    except Fehler as f:
        return e.schlecht("adresse", f, NOCHMAL)
    if not e.adresse:
        return e.schlecht("adresse", Fehler("adresse_fehlt", "Tailscale kennt keine Adresse für den Rechner.", "Kurz warten, dann erneut versuchen."), NOCHMAL)
    e.gut("adresse")

    beginne("spiele")
    try:
        wer = fern(e.adresse, anschluss).json("/wer", frist=6)
        if wer.get("dienst") != "nehenet":
            raise Fehler("antwort", "Der andere Rechner antwortet, aber nicht mit Nehe.net.", "Rechnernamen prüfen.")
    except Fehler as f:
        if f.code == "nicht_erreichbar":
            f = Fehler("nicht_erreichbar", "Der Rechner ist im Netz, antwortet aber nicht.", "Der Gastgeber prüft, ob Nehe.net dort bereitstellt und ob die Zugriffsregel den Anschluss 47610 erlaubt.")
        return e.schlecht("spiele", f, NOCHMAL)
    e.geraet = wer.get("geraet")
    if not wer.get("bekannt"):
        return e.schlecht("spiele", Fehler("nicht_freigeschaltet", "Verbunden, aber dieses Gerät ist noch nicht freigeschaltet.", "Der Gastgeber gibt ihm unter „Freunde“ einen Namen."),
                          NOCHMAL, "unbekannt", "orange", "Verbunden, wartet auf Freischaltung")
    e.gut("spiele")
    e.lage, e.farbe, e.text = "verbunden", "gruen", "Verbunden mit Nehe.net"
    return e


# Einrichten, alles ueber das Passwortfenster des Systems
# Ein Durchlauf mit einer Passwortabfrage: installieren, einschalten, anmelden, den Benutzer als Bediener eintragen (danach
# gehen „up“ und „down“ ohne Passwort) und die Zeile des alten Installierers aus /etc/hosts nehmen.
_ANMELDEN = r'''
T="$1"; F="$2"; W="$3"; EIN="$4"; HOSTS="$5"; SED="$6"
ende() { rm -f "$F"; exit "$1"; }
if [ ! -x "$T" ]; then
	[ -x /usr/bin/pacman ] || ende 90
	/usr/bin/pacman -S --needed --noconfirm tailscale >&2 || ende 91
	EIN=1
fi
if [ "$EIN" = 1 ]; then
	/usr/bin/systemctl enable --now tailscaled >&2 || ende 92
	for i in 1 2 3 4 5 6 7 8 9 10; do timeout 3 "$T" status --json 2>/dev/null | grep -q BackendState && break; sleep 1; done
fi
liste() { timeout 10 "$T" switch --list 2>/dev/null; }
echo "== vorher"; V=$(liste); printf '%s\n' "$V"
timeout 90 "$T" login --auth-key="file:$F" 2>&1; R=$?
rm -f "$F"
if [ $R -ne 0 ]; then
	A=$(printf '%s\n' "$V" | awk '$NF ~ /\*$/ {print $1; exit}')
	[ -n "$A" ] && timeout 20 "$T" switch "$A" >/dev/null 2>&1
else
	timeout 20 "$T" set --operator="$W" >&2 && echo "== bediener"
	[ -n "$HOSTS" ] && /usr/bin/sed -i "$SED" "$HOSTS"
fi
echo "== nachher"; liste
[ $R -lt 90 ] || R=1
exit $R
'''

# Hauptrechner: kein Schluessel, nur einschalten und Bediener eintragen
_BEDIENER = r'''
T="$1"; W="$2"
/usr/bin/systemctl enable --now tailscaled || exit 92
timeout 20 "$T" set --operator="$W"
'''


def profile(text):
    """Ausgabe von „tailscale switch --list“: [(kennung, aktiv)]"""
    zeilen = [z.split() for z in text.strip().splitlines()]
    return [(z[0], z[-1].endswith("*")) for z in zeilen if len(z) >= 2 and z[0] != "ID" and re.fullmatch(r"[A-Za-z0-9]{2,20}", z[0])]


def deute(ausgabe):
    """Macht aus der Meldung von Tailscale eine, mit der man etwas anfangen kann."""
    a = ausgabe.lower()
    if re.search(r"already (been )?used|not reusable|used up|single.use", a):
        return Fehler("schluessel_verbraucht", "Dieser Schlüssel wurde schon benutzt.", "Vom Gastgeber einen neuen geben lassen, jeder gilt nur einmal.")
    if "expired" in a:
        return Fehler("schluessel_abgelaufen", "Dieser Schlüssel ist abgelaufen.", "Vom Gastgeber einen neuen geben lassen.")
    if re.search(r"requested tags|tags? .*(not permitted|invalid)", a):
        return Fehler("schluessel_kennzeichen", "Das Kennzeichen am Schlüssel ist bei Tailscale nicht erlaubt.", "Der Gastgeber muss es in der Zugriffsregel unter „tagOwners“ eintragen.")
    if re.search(r"invalid key|not valid|does not exist|unable to validate|key not found|invalid auth", a):
        return Fehler("schluessel_falsch", "Diese Einladung gilt nicht mehr. Meist wurde sie schon einmal benutzt, jede gilt nur einmal.", "Vom Gastgeber eine neue geben lassen.")
    if re.search(r"no such host|dial tcp|timeout|timed out|deadline|unreachable|connection refused", a) or not a.strip():
        return Fehler("anmelden_netz", "Tailscale hat beim Anmelden seinen Server nicht erreicht.", "Internetverbindung prüfen, dann mit demselben Schlüssel erneut versuchen.")
    return Fehler("anmelden", "Tailscale hat die Anmeldung abgelehnt.", "Bericht kopieren und schicken.")


def melde_an(tailscale, schluessel, einstellungen, hosts=None):
    """Meldet mit einem Einmalschluessel an, als weiteres Netz neben dem bisherigen. Der Schluessel steht nur in einer
    Datei 0600 im fluechtigen Ordner, die sofort nach dem Anmelden weg ist, auch bei Abbruch."""
    if not SCHLUESSEL.fullmatch(schluessel or ""):
        raise Fehler("schluessel_kopiert", "Der Schlüssel ist nicht vollständig kopiert.", "Die ganze Nachricht noch einmal kopieren und einfügen.")
    ort, einschalten = tailscale.ort(), False
    if ort:
        try:
            tailscale.stand()
        except Fehler as f:
            einschalten = f.code == "dienst_aus"
    datei = ablage.lauf() / f"anmeldung-{secrets.token_hex(8)}"
    try:
        nr = os.open(datei, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(nr, "w") as f:
            f.write(schluessel)
        e = tailscale.als_root(["/bin/sh", "-c", _ANMELDEN, "nehenet", os.path.realpath(ort or "/usr/bin/tailscale"), str(datei), getpass.getuser(),
                               "1" if einschalten else "", hosts or "", reste.sed(hosts) if hosts else ""], frist=900)
    finally:
        with contextlib.suppress(FileNotFoundError):
            datei.unlink()
    vorher, _, rest = e.stdout.partition("== nachher")
    vorher = vorher.replace("== vorher", "")
    if e.returncode in EINRICHTFEHLER:
        protokoll.sag(f"Einrichten: {e.stderr.strip()[-400:]}", "fehler")
        raise Fehler(*EINRICHTFEHLER[e.returncode])
    if e.returncode:
        f = deute(vorher + e.stderr)
        protokoll.sag(f"Anmelden: [{f.code}] {(vorher + e.stderr).strip()[-400:]}", "fehler")
        raise f
    alt = next((k for k, aktiv in profile(vorher) if aktiv), None)
    neu = next((k for k, aktiv in profile(rest) if aktiv), None)
    namen = netze(vorher) | netze(rest)
    if alt == neu:
        alt = einstellungen.hole("profil_vorher")
    elif namen.get(alt) == namen.get(neu):      # dasselbe Netz mit einer frueheren Einladung, kein eigenes zum Zurueckwechseln
        alt = None
    frueher = einstellungen.hole("profil_nehenet")
    if frueher and neu and frueher != neu and frueher in namen and namen[frueher] == namen.get(neu):      # nur das selbst angelegte, nie ein eigenes des Benutzers
        try:
            if (e := tailscale.rufe("switch", "remove", frueher, frist=15)).returncode:
                protokoll.sag(f"Altes Profil bleibt: {(e.stdout + e.stderr).strip()[-200:]}")
        except Fehler as f:
            protokoll.sag(f"Altes Profil bleibt: {f.code}")
    einstellungen.setze(profil_nehenet=neu, profil_vorher=alt,
                        bediener=True if "== bediener" in vorher else None)


def netze(text):
    """Ausgabe von „tailscale switch --list“: {kennung: netz}"""
    zeilen = [z.split() for z in text.strip().splitlines()]
    return {z[0]: z[1] for z in zeilen if len(z) >= 3 and z[0] != "ID"}


def melde_ab(tailscale, einstellungen):
    """Meldet dieses Geraet ganz ab, danach braucht es eine neue Einladung. War vorher ein eigenes Netz an, gilt es wieder."""
    liste = tailscale.rufe("switch", "--list").stdout
    netz, aktiv = netze(liste), next((k for k, an in profile(liste) if an), None)
    if tailscale.rufe("logout", frist=30).returncode:
        _root(tailscale, ["timeout", "30", os.path.realpath(tailscale.ort()), "logout"], "abmelden", "Das Abmelden hat nicht geklappt.", "Noch einmal versuchen.")
    vorher = einstellungen.hole("profil_vorher")
    einstellungen.setze(profil_nehenet=None, profil_vorher=None, bediener=None)
    if vorher in netz and vorher != aktiv and netz[vorher] != netz.get(aktiv):
        if tailscale.rufe("switch", vorher, frist=30).returncode:
            wechsle(tailscale, vorher)
    protokoll.sag("Abgemeldet")


def trage_bediener_ein(tailscale, einstellungen):
    """Danach oeffnet und schliesst Nehe.net die Leitung ohne Passwort."""
    if not tailscale.ort():
        raise Fehler("tailscale_fehlt", "Tailscale ist nicht installiert.", "Auf „Installieren“ klicken.")
    _root(tailscale, ["/bin/sh", "-c", _BEDIENER, "nehenet", os.path.realpath(tailscale.ort()), getpass.getuser()], "bediener",
          "Die Verbindung ließ sich nicht einrichten.", "Erneut versuchen oder den Bericht schicken.")
    einstellungen.setze(bediener=True)


def wechsle(tailscale, kennung):
    if not kennung or not re.fullmatch(r"[A-Za-z0-9]{2,20}", kennung):
        raise Fehler("schluessel_noetig", "Dieser Rechner war noch nicht bei Nehe.net angemeldet.", "Füge die Einladung oder den Einmalschlüssel ein.")
    _root(tailscale, ["timeout", "30", os.path.realpath(tailscale.ort()), "switch", kennung], "wechseln", "Das Wechseln hat nicht geklappt.",
          "Mit einem neuen Schlüssel noch einmal anmelden.")


def _root(tailscale, befehl, code, text, schritt, frist=120):
    e = tailscale.als_root(befehl, frist)
    if e.returncode:
        protokoll.sag(f"{code}: {(e.stdout + e.stderr).strip()[-400:]}", "fehler")
        raise Fehler(code, text, schritt)


def installiere(tailscale):
    if not os.path.exists("/usr/bin/pacman"):
        raise Fehler("kein_pacman", "Auf diesem System geht das Installieren nicht von hier aus.", "Tailscale von Hand installieren: tailscale.com/download")
    _root(tailscale, ["/usr/bin/pacman", "-S", "--needed", "--noconfirm", "tailscale"], "installieren",
          "Tailscale ließ sich nicht installieren.", "Erst das System aktualisieren (sudo pacman -Syu), dann noch einmal.", 600)
    schalte_ein(tailscale)


def schalte_ein(tailscale):
    _root(tailscale, ["/usr/bin/systemctl", "enable", "--now", "tailscaled"], "einschalten", "Tailscale ließ sich nicht einschalten.", "Rechner neu starten, dann erneut versuchen.")


def verbinde(tailscale):
    _root(tailscale, ["timeout", "60", os.path.realpath(tailscale.ort()), "up"], "verbinden", "Tailscale ließ sich nicht verbinden.", "Erneut versuchen oder den Bericht schicken.")
