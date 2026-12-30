import QtQuick
Dialogfeld {
	id: d
	titel: "Person einladen"; breite: 780
	property string fehler
	property bool kopiert: false
	Zwischenablage { id: ab; achten: nachricht.text === ""; onGefunden: t => k.text = t }
	Schaubild { anchors.horizontalCenter: parent.horizontalCenter; art: nachricht.text ? "einladen" : "schluessel" }
	Schrift { visible: nachricht.text === ""; width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: "1. Auf der Tailscale-Seite einen Einmalschlüssel erzeugen: nur einmal gültig, kurze Laufzeit und unbedingt mit dem Kennzeichen „tag:spieler“. Ohne Kennzeichen käme das Gerät an deine anderen Rechner heran. Den fertigen Schlüssel dort kopieren, Nehe.net setzt ihn selbst ein." }
	Knopf { visible: nachricht.text === ""; haupt: true; text: "Tailscale-Seite öffnen"; onGeklickt: Qt.openUrlExternally("https://console.tailscale.com/admin/settings/keys") }
	Feld { id: k; width: parent.width; geheim: true; titel: "2. Schlüssel hier einfügen"; onTextChanged: { nachricht.text = ""; d.kopiert = false; d.fehler = ""; if (text.trim().length > 20) Prog.tun("einladung", { schluessel: text }, a => { if (a.ok) nachricht.text = a.nachricht; else d.fehler = a.text + " " + (a.schritt ?? "") }) } }
	Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: d.fehler ? Texte.warnzeichen + d.fehler : "" }
	Feld { id: nachricht; visible: text !== ""; width: parent.width; nurLesen: true; mehrzeilig: true; geheim: true; titel: "3. Als private Nachricht schicken, nie in einen Kanal" }
	Schrift { visible: d.kopiert; width: parent.width; wrapMode: Text.Wrap; color: Stil.gut; text: "✓ Kopiert. Jetzt in Discord im privaten Chat mit Strg+V einfügen." }
	knoepfe: [ Knopf { haupt: true; visible: nachricht.text !== ""; text: "Kopieren und Discord öffnen"; onGeklickt: { ab.schreib(nachricht.text); d.kopiert = true; Qt.openUrlExternally("discord://-/channels/@me") } } ]
}
