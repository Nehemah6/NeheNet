import QtQuick
// Wie gut die Verbindung ist. geraet: am Hauptrechner die Kennung eines Geraets, dort mit Einzelheiten; bei allen anderen nur Lampe und Ping.
Row {
	id: g
	property string geraet
	property string name
	readonly property bool voll: geraet !== ""
	property var m: null
	spacing: 10
	property bool laeuft: false
	function miss() { if (laeuft || !visible) return; laeuft = true; Prog.tun("guete", voll ? { geraet: geraet } : {}, a => { if (!g) return; g.laeuft = false; g.m = a.ok ? a.guete : { online: false }; nochmal.restart() }) }
	Timer { id: nochmal; interval: 1000; onTriggered: g.miss() }      // nur solange das Fenster offen ist
	Component.onCompleted: miss()
	onVisibleChanged: miss()
	Rectangle { width: 13; height: 13; radius: 7; y: 4; color: !g.m ? Stil.warte : !g.m.online ? Stil.stahlDunkel : g.m.ping === null || (g.voll && g.m.urteil === "langsam") ? Stil.warte : Stil.gut }
	Column { spacing: 2
		Row { spacing: 10
			Schrift { visible: g.name !== ""; font.weight: Font.Bold; text: g.name }
			Schrift { text: { const m = g.m; if (!m) return "Messe …"; if (!m.online) return "offline"; if (m.ping === null || m.ping === undefined) return "online, aber keine Antwort"
				const ping = "Ping " + (m.ping < 1 ? "unter 1" : m.ping) + " ms"; return g.voll ? m.urteil + "  ·  " + ping : ping } } }
		Schrift { visible: !g.voll && !!g.m?.ip; font.pixelSize: Stil.klein; color: Stil.textLeise; text: "Deine IP " + (g.m?.eigene_ip ?? "unbekannt") + "  ·  Spiele kommen von " + (g.m?.ip ?? "") }
		Schrift { visible: g.voll && text !== ""; width: Math.min(implicitWidth, (g.parent?.width ?? 600) - 24); wrapMode: Text.Wrap; font.pixelSize: Stil.klein; color: Stil.textLeise
			text: { const m = g.m; if (!g.voll || !m?.online || m.ping === null || m.ping === undefined) return g.voll && m?.ip ? "IP " + m.ip : ""
				return ["IP " + m.ip, m.weg === "umweg" ? "über einen Zwischenserver" + (m.server ? " (" + m.server + ")" : "") + ", das bremst" : "direkt verbunden" + (m.ueber ? " über " + m.ueber : ""), m.bis - m.von > 5 ? "schwankt von " + m.von + " bis " + m.bis + " ms" : "gleichmäßig",
					m.verloren ? m.verloren + " von 3 Antworten fehlen" : "nichts verloren", m.tempo > 1e5 ? "gerade " + Texte.tempo(m.tempo) : "", m.gesendet > 1e6 ? Texte.menge(m.gesendet) + " geschickt" : ""].filter(x => x).join("  ·  ") } } }
}
