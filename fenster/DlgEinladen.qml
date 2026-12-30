import QtQuick
// Mit eingerichtetem Zugang steht die Nachricht sofort da. Beim ersten Mal wird der Zugang angelegt; ein fertiger Einmalschluessel geht im selben Feld auch.
Dialogfeld {
	id: d
	titel: "Person einladen"; breite: 780
	readonly property bool fertig: nachricht.text !== ""
	property bool einrichten: !Prog.besitzer.einladen_selbst
	property bool laeuft: false
	property string fehler
	property bool kopiert: false
	function hole(t) { laeuft = true; fehler = ""; Prog.tun("einladung", t ? { schluessel: t } : {}, a => { if (!d) return; d.laeuft = false
		if (a.ok) { k.text = ""; nachricht.text = a.nachricht; return }
		d.fehler = a.text + " " + (a.schritt ?? ""); if (["zugang_ungueltig", "zugang_rechte", "zugang_fehlt"].includes(a.code)) d.einrichten = true }) }
	Component.onCompleted: if (!einrichten) hole("")
	Zwischenablage { id: ab; achten: d.einrichten && !d.fertig && !d.laeuft; onGefunden: t => { if (!Prog.besitzer.hier) k.text = t; else if (/tskey-client-/.test(t)) k.text = t.match(/tskey-client-[A-Za-z0-9-]+/)[0] } }      // eine alte Einladung in der Zwischenablage ergaebe eine Nachricht mit verbrauchtem Schluessel
	Schaubild { anchors.horizontalCenter: parent.horizontalCenter; art: d.fertig || !d.einrichten ? "einladen" : "schluessel" }
	Schrift { visible: d.laeuft; text: "Einladung wird erstellt …"; color: Stil.textLeise }
	Schrift { visible: d.einrichten && !d.fertig; width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.25; textFormat: Text.StyledText
		text: Prog.besitzer.hier ? "<b>Nur dieses eine Mal:</b> Nehe.net braucht einen Zugang, der Einladungen ausstellen darf.<br>1. Seite öffnen, dort auf <b>Credential</b> und <b>OAuth</b> klicken, dann weiter.<br>2. Bei <b>Auth Keys</b> nur <b>Write</b> ankreuzen und <b>tag:spieler</b> wählen.<br>3. <b>Generate credential</b> klicken und das <b>Client secret</b> kopieren. Nehe.net setzt es selbst ein."
			: "Auf der Tailscale-Seite einen Einmalschlüssel mit dem Kennzeichen „tag:spieler“ erzeugen und kopieren. Von selbst geht das nur am Hauptrechner." }
	Knopf { visible: d.einrichten && !d.fertig; haupt: true; text: "Tailscale-Seite öffnen"; onGeklickt: Qt.openUrlExternally("https://console.tailscale.com/admin/settings/" + (Prog.besitzer.hier ? "trust-credentials" : "keys")) }
	Feld { id: k; visible: d.einrichten && !d.fertig; width: parent.width; geheim: true; titel: Prog.besitzer.hier ? "Client secret (beginnt mit tskey-client-)" : "Einmalschlüssel"; onTextChanged: { d.fehler = ""; if (!d.laeuft && text.trim().length > 20) d.hole(text) } }
	Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: d.fehler ? Texte.warnzeichen + d.fehler : "" }
	Feld { id: nachricht; visible: d.fertig; width: parent.width; nurLesen: true; mehrzeilig: true; geheim: true; titel: "Privat schicken, nie in einen Kanal. Gilt einmal und einen Tag." }
	Schrift { visible: d.kopiert; width: parent.width; wrapMode: Text.Wrap; color: Stil.gut; text: "✓ Kopiert. Jetzt im privaten Chat oder in einer Mail mit Strg+V einfügen." }
	knoepfe: [ Knopf { visible: !d.fertig && !d.laeuft && !d.einrichten; haupt: true; text: "Erneut versuchen"; onGeklickt: d.hole("") },
		Knopf { haupt: true; visible: d.fertig; text: "Kopieren und Discord öffnen"; onGeklickt: { ab.schreib(nachricht.text); d.kopiert = true; Qt.openUrlExternally("discord://-/channels/@me") } } ]
}
