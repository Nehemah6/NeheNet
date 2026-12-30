#!/bin/bash
# Oeffnet Nehe.net und installiert es vorher, wenn es noch nicht da ist. Mehr nicht; Tailscale, Ordner und Spiele macht das Fenster.
#   curl -fsSL <Adresse>/releases/latest/download/installieren.sh | bash
QUELLE=""      # traegt „python3 -m nehenet.selbst bauen“ ein

haupt() {
	QUELLE="${NEHENET_QUELLE:-$QUELLE}"
	local merker="${NEHENET_KONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/nehenet}/programm" ort fehlt=() p
	halt() { printf '\n%s\n' "$@" >&2; exit 1; }
	# Nach drei falschen Passwoertern nimmt das System 10 Minuten lang auch das richtige nicht an und sagt es nicht
	gesperrt() { [ "$(LC_ALL=C faillock --user "$(id -un)" 2>/dev/null | grep -c ' V *$')" -lt 3 ] || halt "Das System nimmt gerade kein Passwort an, auch nicht das richtige: Es gab zu viele falsche Versuche." "10 Minuten warten oder den Rechner neu starten, dann denselben Befehl noch einmal." "Beim Tippen des Passworts ist nichts zu sehen, das ist normal."; }
	for p in python3 curl tar sha256sum; do command -v $p >/dev/null || fehlt+=($p); done
	command -v qml6 >/dev/null || fehlt+=(qt6-declarative)
	if [ ${#fehlt[@]} -gt 0 ]; then
		fehlt=("${fehlt[@]/#python3/python}"); fehlt=("${fehlt[@]/#sha256sum/coreutils}")
		local ja=n      # die Eingabe kommt vom Terminal, stdin ist dieses Skript
		if command -v sudo >/dev/null && command -v pacman >/dev/null && { : </dev/tty; } 2>/dev/null; then
			printf '\nFuer Nehe.net fehlt noch: %s\nJetzt installieren? Dafuer fragt das System nach deinem Passwort (beim Tippen ist nichts zu sehen). [J/n] ' "${fehlt[*]}" >/dev/tty
			read -r ja </dev/tty || ja=n
		fi
		case "$ja" in ""|[jJyY]*) sudo pacman -S --needed --noconfirm "${fehlt[@]}" </dev/tty || { gesperrt; halt "Das Installieren hat nicht geklappt. Erst das System aktualisieren:  sudo pacman -Syu" "Danach denselben Befehl noch einmal starten."; } ;;
			*) halt "Es fehlt noch: ${fehlt[*]}" "Installieren mit:  sudo pacman -S --needed ${fehlt[*]}" "Danach denselben Befehl noch einmal starten." ;;
		esac
	fi
	python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || halt "Nehe.net braucht Python 3.12 oder neuer. Bitte erst das System aktualisieren:  sudo pacman -Syu"

	ort=$(cat "$merker" 2>/dev/null)
	if [ ! -f "$ort/starter.py" ]; then
		[ -n "$QUELLE" ] || halt "Hier ist keine Adresse eingetragen. Bitte den Befehl aus der Einladung nehmen."
		echo "Nehe.net wird geladen ..."
		local d soll; d=$(mktemp -d) || halt "Es laesst sich kein Zwischenordner anlegen."
		trap 'rm -rf "$d"' EXIT
		local a="$QUELLE/releases/latest/download"
		curl -fsSL --connect-timeout 10 --max-time 30 "$a/fassung.json" -o "$d/fassung.json" && curl -fL --connect-timeout 10 --speed-limit 1000 --speed-time 30 --progress-bar "$a/nehenet.tar.gz" -o "$d/n.tar.gz" \
			|| halt "Nehe.net laesst sich nicht laden. Internetverbindung pruefen, dann denselben Befehl noch einmal starten."
		soll=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["sha256"])' "$d/fassung.json" 2>/dev/null)
		[ -n "$soll" ] && echo "$soll  $d/n.tar.gz" | sha256sum -c --quiet - >/dev/null 2>&1 || halt "Die Datei kam beschaedigt an. Denselben Befehl noch einmal starten."
		mkdir "$d/p" && tar -xzf "$d/n.tar.gz" -C "$d/p" && (cd "$d/p" && python3 -m nehenet.selbst einrichten "$QUELLE") || halt "Das Einrichten hat nicht geklappt, siehe oben."
		ort=$(cat "$merker" 2>/dev/null)
		rm -rf "$d"
		echo "Fertig. Nehe.net steht jetzt auch im Startmenue."
	fi
	[ "$NEHENET_NICHT_OEFFNEN" = 1 ] && return
	setsid python3 "$ort/starter.py" </dev/null >/dev/null 2>&1 &
	sleep 2; kill -0 $! 2>/dev/null || wait $! || halt "Nehe.net liess sich nicht oeffnen. Zum Nachsehen:  python3 '$ort/starter.py'"
	echo "Nehe.net ist offen, dieses Fenster kann zu."
}
haupt "$@"; exit
