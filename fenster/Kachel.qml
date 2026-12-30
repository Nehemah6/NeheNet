import QtQuick
// Eine Kachel der Entwicklerseite. Ziehen ordnet um, Rechtsklick blendet aus.
Item {
	id: k
	property var d: ({})
	signal geklickt()
	signal gezogen(real x, real y)      // waehrend des Ziehens: Mitte der Kachel
	signal abgelegt()
	// Die Kachel gehoert ab jetzt an einen anderen Platz: sichtbar bleibt sie, wo sie ist, und gleitet dann hin
	function gleiteNach(nx, ny) { const vx = k.x + platte.x - nx, vy = k.y + platte.y - ny; platte.x = vx; platte.y = vy; heimX.restart(); heimY.restart() }
	signal ausblenden()
	readonly property string text: d.name ?? ""
	z: maus.drag.active || heimX.running ? 10 : 0
	NumberAnimation { id: heimX; target: platte; property: "x"; to: 0; duration: 150; easing.type: Easing.OutCubic }
	NumberAnimation { id: heimY; target: platte; property: "y"; to: 0; duration: 150; easing.type: Easing.OutCubic }
	opacity: d.fehlt ? 0.5 : 1
	activeFocusOnTab: true; Accessible.role: Accessible.Button; Accessible.name: text + ", " + unten.text
	Keys.onReturnPressed: geklickt(); Keys.onSpacePressed: geklickt()
	readonly property bool drauf: maus.containsMouse && !d.fehlt
	Item { id: platte; width: k.width; height: k.height; opacity: maus.drag.active ? 0.85 : 1
		onXChanged: melde(); onYChanged: melde()
		function melde() { if (maus.drag.active) k.gezogen(k.x + x + k.width / 2, k.y + y + k.height / 2) }
		scale: maus.pressed ? 0.97 : 1; Behavior on scale { NumberAnimation { duration: 90 } }
		Glut { an: k.drauf }
		Kante { anchors.fill: parent; property real hell: maus.pressed ? 0.8 : k.drauf ? 1.35 : 1; Behavior on hell { NumberAnimation { duration: 140 } } oben: Qt.lighter(Stil.plattenOben, hell); unten: Qt.lighter(Stil.plattenUnten, hell); rand: k.activeFocus ? "white" : k.d.laeuft ? Stil.gut : k.drauf ? Stil.stahlHell : Stil.linie }
		Kante { id: kasten; x: 14; y: 14; width: 42; height: 42; schnitt: 9; oben: Stil.grund; unten: Stil.grund; rand: Stil.akzent
			Image { id: bild; anchors { fill: parent; margins: 6 } source: k.d.symbol ? Prog.adresse + k.d.symbol : ""; fillMode: Image.PreserveAspectFit; sourceSize { width: 96; height: 96 } }
			Schrift { visible: bild.status !== Image.Ready; anchors.centerIn: parent; text: k.text.charAt(0).toUpperCase(); font { pixelSize: 20; weight: Font.Black } } }
		Schrift { anchors { left: kasten.right; leftMargin: 11; right: parent.right; rightMargin: 8; verticalCenter: kasten.verticalCenter } text: k.text; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; font { pixelSize: 14; weight: Font.Bold } }
		Schrift { id: unten; x: 16; y: 66; width: parent.width - 30; elide: Text.ElideRight; font.pixelSize: Stil.klein; color: k.d.fehlt || k.d.ergebnis?.ok === false ? Stil.fehler : k.d.laeuft ? Stil.gut : Stil.textLeise
			text: k.d.fehlt ? Texte.warnzeichen + "fehlt" : k.d.laeuft ? "läuft" : k.d.ergebnis ? (k.d.ergebnis.ok ? "✓ " + (k.d.ergebnis.text === "Fertig" ? "fertig" : k.d.ergebnis.text) : Texte.warnzeichen + k.d.ergebnis.text) : k.d.text ?? "" }
		MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.LeftButton | Qt.RightButton; cursorShape: k.d.fehlt ? Qt.ArrowCursor : Qt.PointingHandCursor; drag.target: platte; drag.threshold: 12
			onClicked: m => { if (m.button === Qt.RightButton) k.ausblenden(); else if (!k.d.fehlt) k.geklickt() }
			property bool gezerrt: false
			drag.onActiveChanged: if (drag.active) gezerrt = true
			preventStealing: true
			onReleased: ende(); onCanceled: ende()
			function ende() { if (gezerrt) { gezerrt = false; k.abgelegt() } } } }
}
