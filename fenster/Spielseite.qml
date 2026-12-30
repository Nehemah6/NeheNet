import QtQuick
// Spielseite: Name links unten, der eine Hauptknopf rechts unten, darueber Fortschritt und "Was ist neu". s ist der Eintrag aus /stand.
Item {
	id: sp
	property var s: null
	property alias hauptknopf: haupt
	readonly property var f: s?.fortschritt ?? null
	readonly property bool laden: !!s && ["neu", "update", "angehalten", "fehler"].includes(s.zustand) && (s.zu_laden > 0 || s.zustand === "neu")
	readonly property bool eng: laden && s.fehlt > 0
	function druecke() { const s = sp.s; if (s.knopf.aktion === "installieren") Prog.zeige("ordner", { spiel: s.id, zweck: "installieren" }); else Prog.druecke(s.knopf, { spiel: s.id }) }
	Item { visible: !!sp.s; anchors { fill: parent; leftMargin: Stil.rand; rightMargin: Stil.rand; bottomMargin: 42 }
		Hauptknopf { id: haupt; anchors { right: parent.right; bottom: parent.bottom } visible: !!sp.s?.knopf; aktiv: sp.s?.knopf?.aktiv ?? false; text: sp.s?.knopf?.name ?? ""; dreieck: sp.s?.knopf?.aktion === "spielen" && aktiv; onGeklickt: sp.druecke() }
		Knopf { id: sehen; readonly property var n: Prog.stand?.nachsehen ?? {}; property bool aktuell: false; property int vorher: -1
			anchors { right: haupt.left; rightMargin: 19; verticalCenter: haupt.verticalCenter } width: 66; height: 66; zeichen: "pfeile"; zeichenGroesse: 40; Accessible.name: "Nach Updates sehen"
			enabled: !n.laeuft; onGeklickt: { vorher = n.fertig ?? 0; Prog.tun("nachsehen") }
			onNChanged: if (vorher >= 0 && !n.laeuft && n.fertig > vorher) { vorher = -1; aktuell = true; zeit.restart() }
			Timer { id: zeit; interval: 3500; onTriggered: sehen.aktuell = false }
			RotationAnimation on rotation { running: !!sehen.n.laeuft; from: 0; to: -360; duration: 1100; loops: Animation.Infinite; onStopped: sehen.rotation = 0 }
			Schrift { visible: sehen.aktuell && sp.s?.zustand !== "update"; anchors { bottom: parent.top; bottomMargin: 8; horizontalCenter: parent.horizontalCenter } font.pixelSize: Stil.klein; text: Prog.verbindung.farbe === "gruen" ? "Alles aktuell" : "Keine Verbindung zu den Spielen" } }
		Knopf { id: regler; visible: !!sp.s?.fassung_da; anchors { right: sehen.left; rightMargin: 12; verticalCenter: sehen.verticalCenter } width: 46; height: 46; zeichen: "regler"; zeichenGroesse: 28
			Accessible.name: "Spiel verwalten"; onGeklickt: Prog.zeige("spiel", { spiel: sp.s.id }) }
		Knopf { visible: !!sp.s?.nebenknopf; anchors { right: haupt.right; bottom: haupt.top; bottomMargin: 12 } width: haupt.width; enabled: sp.s?.nebenknopf?.aktiv ?? false; text: (sp.s?.nebenknopf?.name ?? "") + (sp.s?.nebenknopf?.aktiv ? " (vorige Fassung)" : ""); onGeklickt: Prog.druecke(sp.s.nebenknopf, { spiel: sp.s.id }) }
		Column { anchors { left: parent.left; right: regler.visible ? regler.left : sehen.left; rightMargin: 24; bottom: parent.bottom; bottomMargin: 2 } spacing: 6
			Column { visible: neu.text !== ""; width: parent.width; spacing: 4; bottomPadding: 10
				Schrift { text: Texte.wasIstNeu; font.weight: Font.Bold; style: Text.Outline; styleColor: Stil.grund }
				Flickable { id: rolle; width: Math.min(parent.width, 640); height: Math.min(neu.implicitHeight, sp.height * 0.2); contentHeight: neu.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
					Rollbalken { ziel: rolle }
					Schrift { id: neu; width: rolle.width - 14; wrapMode: Text.Wrap; lineHeight: 1.15; style: Text.Outline; styleColor: Stil.grund; text: sp.s?.neu ?? "" } } }
			Stahlschrift { width: parent.width; elide: true; text: sp.s?.name ?? ""; groesse: Math.min(Stil.titel, parent.width * 1.28 / Math.max(6, text.length)); abstand: 2 }
			Schrift { visible: !sp.f; width: parent.width; elide: Text.ElideRight; color: Stil.textLeise
				text: { const s = sp.s; if (!s) return ""; const t = []
					if (s.fassung_da ?? s.fassung_neu) t.push(Texte.nummer(s.fassung_da ? s.version_da : s.version_neu, s.fassung_da ?? s.fassung_neu))
					if (s.zustand === "update") t.push("neu: " + Texte.nummer(s.version_neu, s.fassung_neu))
					if (s.freigegeben === false) t.push(Texte.nurFuerMich); else if (s.zustand === "bereit" && Prog.verbindung.farbe === "gruen") t.push("gleicher Stand wie alle")
					return t.join("  ·  ") } }
			Schrift { visible: sp.laden && !sp.f && !sp.s?.fehler; width: parent.width; wrapMode: Text.Wrap; color: sp.eng ? Stil.fehler : Stil.text; font.weight: Font.Bold
				text: !sp.laden ? "" : sp.eng ? Texte.warnzeichen + "Zu wenig Platz: " + Texte.menge(sp.s.zu_laden || sp.s.groesse) + " nötig, " + Texte.menge(sp.s.frei) + " frei, es fehlen " + Texte.menge(sp.s.fehlt)
					: (sp.s.zustand === "update" ? "Update " : "") + Texte.menge(sp.s.zu_laden || sp.s.groesse) + (sp.s.frei !== null ? ", frei " + Texte.menge(sp.s.frei) : "") }
			Knopf { visible: sp.eng; text: "Anderen Ordner wählen"; onGeklickt: Prog.zeige("ordner", { spiel: sp.s.id, zweck: sp.s.fassung_da ? "verlegen" : "installieren" }) }
			Column { visible: !!sp.f; width: parent.width; spacing: 6
				Item { width: parent.width; height: 20
					Schrift { font.weight: Font.Bold; text: sp.f ? (Texte.arbeiten[sp.f.was] ?? "") + " " + Texte.menge(sp.f.fertig) + " von " + Texte.menge(sp.f.gesamt) : "" }
					Schrift { anchors.right: parent.right; color: Stil.textLeise; text: !sp.f ? "" : [sp.f.tempo ? Texte.tempo(sp.f.tempo) : "", sp.f.restzeit ? Texte.rest(sp.f.restzeit) : ""].filter(x => x).join(", ") } }
				Balken { width: parent.width; anteil: sp.f?.anteil ?? 0 }
				Schrift { width: parent.width; elide: Text.ElideRight; font.pixelSize: Stil.klein; color: Stil.textLeise; text: sp.f?.pakete ? "Paket " + sp.f.paket + " von " + sp.f.pakete + (sp.f.name ? ": " + sp.f.name : "") : (sp.f?.name ?? "") } }
			Schrift { visible: !!sp.s?.fehler; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: sp.s?.fehler ? Texte.warnzeichen + sp.s.fehler.text + " " + (sp.s.fehler.schritt ?? "") : "" } } }
	Column { visible: !sp.s; anchors.centerIn: parent; spacing: 12
		Stahlschrift { anchors.horizontalCenter: parent.horizontalCenter; text: Prog.besitzer.hier ? Texte.nichtsFrei : Texte.keineSpiele; groesse: 28 }
		Schrift { anchors.horizontalCenter: parent.horizontalCenter; text: Prog.besitzer.hier ? Texte.nichtsFreiHilfe : Texte.keineSpieleHilfe; color: Stil.textLeise }
		Knopf { anchors.horizontalCenter: parent.horizontalCenter; text: Prog.besitzer.angemeldet && Prog.besitzer.hier ? "Zur Entwicklerseite" : "Verbindung ansehen"; onGeklickt: Prog.besitzer.angemeldet && Prog.besitzer.hier ? Prog.tun("ansicht", { ansicht: "entwickler" }) : Prog.zeige("verbindung") } }
}
