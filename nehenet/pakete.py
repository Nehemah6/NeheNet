"""Was ein Spiel vom System braucht und selbst nicht mitbringt: Grafiktreiber (Vulkan), Fenster, Ton. Fehlt etwas, installiert pacman es nach dem Klick.
Die Paketnamen stehen nur hier. Nie einen Namen von einem Spiel, vom Hauptrechner oder aus dem Fenster annehmen: Das laeuft als root."""

import re
import subprocess
from pathlib import Path

from . import protokoll
from .fehler import Fehler

BIBLIOTHEKEN = {"libvulkan.so.1": "vulkan-icd-loader", "libX11.so.6": "libx11", "libXcursor.so.1": "libxcursor", "libXi.so.6": "libxi", "libXrandr.so.2": "libxrandr",
                "libwayland-client.so.0": "wayland", "libxkbcommon.so.0": "libxkbcommon", "libpulse.so.0": "libpulse", "libasound.so.2": "alsa-lib"}
# Kerneltreiber der Karte: Anfaenge der Vulkan-Beschreibung, Paket
KARTEN = {"amdgpu": (("radeon", "amd"), "vulkan-radeon"), "radeon": (("radeon", "amd"), "vulkan-radeon"), "nvidia": (("nvidia",), "nvidia-utils"),
          "nouveau": (("nouveau",), "vulkan-nouveau"), "i915": (("intel",), "vulkan-intel"), "xe": (("intel",), "vulkan-intel")}
ERLAUBT = {*BIBLIOTHEKEN.values(), *(p for _, p in KARTEN.values())}


def _bibliotheken():
    """Namen der 64-Bit-Bibliotheken des Systems; None, wenn es sich nicht sagen laesst."""
    for programm in ("ldconfig", "/usr/bin/ldconfig", "/sbin/ldconfig"):
        try:
            e = subprocess.run([programm, "-p"], capture_output=True, text=True, errors="replace", timeout=5, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            continue
        namen = {z.split()[0] for z in e.stdout.splitlines() if "x86-64" in z}
        if namen:
            return namen
    return None


def _treiber(drm="/sys/class/drm"):
    aus = set()
    for karte in Path(drm).glob("card[0-9]*"):
        if re.fullmatch(r"card\d+", karte.name) and (karte / "device/driver").exists():
            aus.add((karte / "device/driver").resolve().name)
    return aus


def _vulkan(orte=("/usr/share/vulkan/icd.d", "/etc/vulkan/icd.d", "/usr/local/share/vulkan/icd.d")):
    return {d.name.lower() for ort in orte for d in Path(ort).glob("*.json")}


def fehlende():
    """Pakete, ohne die ein Spiel nicht startet. Im Zweifel leer: Ein falscher Hinweis ist schlimmer als keiner."""
    namen, aus = _bibliotheken(), []
    if namen:
        aus = [paket for datei, paket in BIBLIOTHEKEN.items() if datei not in namen]
    karten, da = [KARTEN[t] for t in sorted(_treiber()) if t in KARTEN], _vulkan()
    if karten and not any(d.startswith(anfang) for anfang, _ in karten for d in da):      # bei zwei Karten genuegt eine
        aus += [paket for _, paket in karten if paket not in aus]
    return aus


def pruefe():
    fehlt = fehlende()
    if fehlt:
        was = "der Grafiktreiber" if any(p in fehlt for _, p in KARTEN.values()) else "etwas vom System"
        raise Fehler("pakete_fehlen", f"Zum Spielen fehlt auf diesem Rechner noch {was}: {', '.join(fehlt)}.", "Auf „Jetzt installieren“ klicken.", pakete=fehlt)


def installiere(tailscale):
    """Holt, was fehlt; was das ist, wird hier neu festgestellt. Ohne Systemupdate (-y), sonst passten die Pakete nicht mehr zusammen."""
    fehlt = [p for p in fehlende() if p in ERLAUBT]
    if not fehlt:
        return []
    e = tailscale.als_root(["/usr/bin/env", "LC_ALL=C", "/usr/bin/pacman", "-S", "--needed", "--noconfirm", "--noprogressbar", "--", *fehlt], frist=900)
    if e.returncode:
        grund = (e.stderr.strip() or e.stdout.strip())[-600:]
        protokoll.sag(f"pacman: {grund}", "fehler")
        if "unable to lock database" in grund:
            raise Fehler("pacman_belegt", "Auf dem Rechner läuft gerade schon eine Installation oder ein Update.", "Abwarten, dann noch einmal klicken.")
        raise Fehler("pakete", "Das Installieren hat nicht geklappt, wahrscheinlich ist das System nicht auf dem neuesten Stand.",
                     "Im Terminal „sudo pacman -Syu“ ausführen, den Rechner neu starten und noch einmal versuchen.")
    rest = fehlende()
    if rest:
        raise Fehler("pakete", f"Es fehlt immer noch: {', '.join(rest)}.", "Rechner neu starten, dann noch einmal versuchen.")
    protokoll.sag(f"Installiert: {', '.join(fehlt)}")
    return fehlt
