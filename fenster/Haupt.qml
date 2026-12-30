import QtQuick
// Start: nehenet fenster/Haupt.qml -- <Zugangsdatei>
Window {
	id: w
	width: 1280; height: 800; minimumWidth: 900; minimumHeight: 600; title: "Nehe.net"; color: Stil.grund
	property string gewaehlt
	readonly property bool entwickler: !!Prog.besitzer.angemeldet && Prog.stand?.ansicht === "entwickler"
	readonly property var spiel: leiste.eintraege.find(s => s.id === gewaehlt) ?? leiste.eintraege[0] ?? null
	property int zaehler: -1
	property real leisteWunsch: Stil.leisteNormal  // gezogene Breite der Liste; in kleinen Fenstern gilt weniger
	function leisteGrenze(b) { return Math.round(Math.max(Stil.leisteMin, Math.min(b, alles.width * Stil.leisteAnteil, alles.width - Stil.seiteMin))) }
	Binding { target: Stil; property: "lebt"; value: w.active && w.visible && !w.halten.spiel }
	Binding { target: Stil; property: "leisteBreit"; value: w.leisteGrenze(w.leisteWunsch) }
	property bool ruht: false                      // Fenster zu, ein Spiel laeuft noch: Nehe.net und die Leitung bleiben
	readonly property var halten: Prog.stand?.offenhalten ?? {}
	readonly property var meldungen: (Prog.stand?.meldungen ?? []).filter(m => !(spiel?.fehler && m.spiel === spiel.id))   // steht schon beim Spiel
	property string vorwahl                        // zuletzt befolgte Auswahl des Programms, danach entscheidet der Klick
	// Name und Kennung vor dem Zeigen setzen, dann ordnet KDE das Fenster nehenet.desktop zu (nicht „QML Runtime“)
	Component.onCompleted: { Application.name = "Nehe.net"; Application.displayName = "Nehe.net"; Application.domain = ""; const a = Qt.application.arguments; Prog.start(a[a.indexOf("--") + 1])
		// Einmal setzen, nicht binden: Sonst zoege beim Ziehen an einer Seite die Hoehe von selbst mit und das Fenster zuckte
		const b = Math.round(Math.max(1100, Math.min(1920, Screen.desktopAvailableWidth * 0.62))); width = b; height = Math.round(b * 0.625); visible = true }
	onClosing: c => {
		if (halten.spiel) { c.accepted = false; ruhen() }
		else if (halten.laedt_jemand && !Prog.schluss) { c.accepted = false; Prog.frageNach("Trotzdem schließen?", "Gerade lädt jemand ein Spiel von dir. Schließt du, geht es dort erst weiter, wenn Nehe.net wieder offen ist.", "Schließen", () => { Prog.schluss = true; w.close() }, true) } }
	function ruhen() { ruht = true; tray.active = true; hide() }
	function holen() { ruht = false; tray.active = false; show(); raise(); requestActivate() }
	onHaltenChanged: if (ruht && !halten.spiel) schluss.restart(); else schluss.stop()
	Timer { id: schluss; interval: 4000; onTriggered: if (w.ruht) { if (w.halten.laedt_jemand) restart(); else Prog.tun("beenden") } }
	Loader { id: tray; active: false; source: "Leiste.qml"; onLoaded: item.visible = true }
	Connections { target: tray.item; ignoreUnknownSignals: true; function onHolen() { w.holen() } function onEnde() { Prog.tun("beenden") } }
	Connections { target: Prog; function onStandChanged() {
		if (w.zaehler < 0 && Prog.stand.leiste) w.leisteWunsch = Prog.stand.leiste
		const n = Prog.stand.nach_vorn; if (w.zaehler >= 0 && n > w.zaehler) w.holen(); w.zaehler = n
		const v = (Prog.stand.auswahl ?? "") + n; if (Prog.stand.auswahl && v !== w.vorwahl) w.gewaehlt = Prog.stand.auswahl; w.vorwahl = v
		if (Prog.dialog === "" && Prog.stand.erster_start) Prog.zeige("erster") } }

	Item { id: alles; readonly property real f: Stil.faktor(w.width, w.height); width: w.width / f; height: w.height / f; scale: f; transformOrigin: Item.TopLeft
		Item { id: buehne; anchors.fill: parent; enabled: Prog.dialog === "" && !tutorial.sichtbar
			Hintergrund { anchors.fill: parent; s: w.spiel; grau: !w.entwickler && Prog.fehltHier(w.spiel); schleier: w.entwickler ? Stil.schleierArbeit : Stil.schleierSpiel }
			Spielliste { id: leiste; width: Stil.leisteBreit; height: parent.height; entwickler: w.entwickler; gewaehlt: w.spiel?.id ?? ""; onWaehle: id => w.gewaehlt = id }
			Spielseite { id: seite; visible: !w.entwickler; anchors { left: leiste.right; right: parent.right; top: parent.top; bottom: parent.bottom } s: visible ? w.spiel : null }
			Entwicklerseite { visible: w.entwickler; anchors { left: leiste.right; right: parent.right; top: parent.top; bottom: parent.bottom } s: visible ? w.spiel : null }
			// Trennbalken: ziehen aendert die Breite der Liste, Doppelklick stellt sie zurueck
			MouseArea { id: trenner; width: Stil.trennerGriff; x: Stil.leisteBreit - 1 - width / 2; height: parent.height; hoverEnabled: true; preventStealing: true; cursorShape: Qt.SplitHCursor
				property real griff
				function merke() { Prog.tun("leiste", { breite: Stil.leisteBreit }) }
				onPressed: m => griff = mapToItem(buehne, m.x, 0).x - Stil.leisteBreit
				onPositionChanged: m => { if (pressed) w.leisteWunsch = w.leisteGrenze(mapToItem(buehne, m.x, 0).x - griff) }
				onReleased: merke()
				onDoubleClicked: { w.leisteWunsch = Stil.leisteNormal; merke() }
				Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 4; height: parent.height; color: Stil.akzent; visible: trenner.containsMouse || trenner.pressed } }
			Row { anchors { right: parent.right; rightMargin: Stil.rand; top: parent.top; topMargin: 22 } spacing: 15
				Row { visible: !!Prog.besitzer.angemeldet; spacing: 4
					Knopf { width: 56; height: Stil.kopfHoehe; zeichen: "gamepad"; zeichenGroesse: 36; rand: Stil.randFarbe; haupt: !w.entwickler; Accessible.name: "Spielseite"; onGeklickt: Prog.tun("ansicht", { ansicht: "spiel" }) }
					Knopf { width: 56; height: Stil.kopfHoehe; zeichen: "code"; zeichenGroesse: 34; rand: Stil.randFarbe; haupt: w.entwickler; Accessible.name: "Entwicklerseite"; onGeklickt: Prog.tun("ansicht", { ansicht: "entwickler" }) } }
				Wartend { onNeu: name => { if (!w.active) { w.alert(0); Prog.tun("geraet_melden", { name: name }) } } }
				Verbindungszeichen {}
				Neustart { laedtJemand: !!w.halten.laedt_jemand }
				Knopf { width: Stil.kopfHoehe; height: Stil.kopfHoehe; groesse: Stil.zahnradSymbol; rand: Stil.randFarbe; text: "⚙"; Accessible.name: "Einstellungen"; onGeklickt: Prog.zeige("einstellungen") } }
			Column { anchors { left: leiste.right; right: parent.right; top: parent.top; leftMargin: Stil.rand; rightMargin: Stil.rand; topMargin: 92 } spacing: 8
				component Meldung: Kante { id: m; property string text; property bool schlimm: false; default property alias knoepfe: mk.data; width: parent.width; height: Math.max(58, mt.implicitHeight + 24); oben: Stil.flaeche; unten: Stil.flaeche; rand: schlimm ? Stil.fehler : Stil.linie
					Schrift { id: mt; anchors { left: parent.left; leftMargin: 18; right: mk.left; rightMargin: 12; verticalCenter: parent.verticalCenter } wrapMode: Text.Wrap; text: (m.schlimm ? Texte.warnzeichen : "") + m.text }
					Row { id: mk; anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter } spacing: 8 } }
				Repeater { model: Math.min(3, w.meldungen.length)
					Meldung { required property int index; readonly property var d: w.meldungen[index] ?? {}; schlimm: d.art === "fehler"; text: (d.text ?? "") + " " + (d.schritt ?? "")
						Knopf { visible: !!parent.parent.d?.knopf; text: parent.parent.d?.knopf?.name ?? ""; onGeklickt: Prog.druecke(parent.parent.d.knopf, { spiel: parent.parent.d.spiel }) }
						Knopf { width: 44; text: "✕"; Accessible.name: "Meldung schließen"; onGeklickt: Prog.tun("meldung_weg", { id: parent.parent.d.id }) } } }
				Meldung { visible: Prog.stand?.programm?.zustand === "neustart"; text: "Eine neue Fassung von Nehe.net liegt bereit."; Knopf { haupt: true; text: "Neu starten"; onGeklickt: Prog.tun("neu_starten") } } }
			Schrift { anchors { right: parent.right; rightMargin: Stil.rand + 18; bottom: parent.bottom; bottomMargin: 10 } font.pixelSize: 12; color: Stil.textLeise; text: Prog.stand?.programm?.fassung ?? "" }
		}
		Loader { id: dl; anchors.fill: parent; focus: true; active: Prog.dialog !== ""
			source: ({ verbindung: "DlgVerbindung.qml", einstellungen: "DlgEinstellungen.qml", spiel: "DlgSpiel.qml", ordner: "DlgOrdner.qml", erster: "DlgErster.qml", frage: "DlgFrage.qml", hinweis: "DlgHinweis.qml", bericht: "DlgBericht.qml", besitzer: "DlgBesitzer.qml", freigeben: "DlgFreigeben.qml", person: "DlgPerson.qml", einladen: "DlgEinladen.qml", editor: "DlgEditor.qml", anmelden: "DlgAnmelden.qml", reste: "DlgReste.qml", speicher: "DlgSpeicher.qml", loeschen: "DlgLoeschen.qml", pakete: "DlgPakete.qml" })[Prog.dialog] ?? ""
			onLoaded: item.forceActiveFocus() }
		Connections { target: dl.item; ignoreUnknownSignals: true; function onGeschlossen() { Prog.dialog = "" } }
		Tutorial { id: tutorial; anchors.fill: parent; ziel: seite.hauptknopf; spiel: w.spiel; entwickler: w.entwickler }
		BugReport { x: 14; width: Stil.leisteBreit - 30; anchors { bottom: parent.bottom; bottomMargin: 20 } }
		Griff { anchors { right: parent.right; bottom: parent.bottom } }
		Rectangle { visible: Prog.weg; anchors.fill: parent; color: "#e6070708"; Schrift { anchors.centerIn: parent; width: parent.width * 0.6; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 18; text: Texte.keineAntwort } }
	}
}
