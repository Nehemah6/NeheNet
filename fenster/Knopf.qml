import QtQuick
// Kantiger Knopf mit Tastatur, Fokusrahmen und Zustand "gesperrt". haupt: blutrot. zeichen: Bild statt oder vor dem Text.
Item {
	id: k
	property string text
	property string zeichen
	property bool haupt: false
	property bool gefahr: false
	property int groesse: Stil.normal
	property int zeichenGroesse: 24
	property color rand: Stil.linie
	readonly property bool drauf: enabled && maus.containsMouse
	signal geklickt()
	implicitWidth: inhalt.implicitWidth + 36; implicitHeight: Stil.knopf
	opacity: enabled ? 1 : 0.45
	activeFocusOnTab: true
	Accessible.role: Accessible.Button; Accessible.name: text; Accessible.onPressAction: geklickt()
	Keys.onReturnPressed: geklickt(); Keys.onEnterPressed: geklickt(); Keys.onSpacePressed: geklickt()
	scale: maus.pressed ? 0.97 : 1; Behavior on scale { NumberAnimation { duration: 90 } }
	Glut { an: k.drauf }
	Kante { anchors.fill: parent; property real hell: maus.pressed ? 0.8 : k.drauf ? 1.35 : 1; Behavior on hell { NumberAnimation { duration: 140 } }
		oben: Qt.lighter(k.haupt ? Stil.blutHell : Stil.plattenOben, hell); unten: Qt.lighter(k.haupt ? Stil.blutDunkel : Stil.plattenUnten, hell)
		rand: k.activeFocus ? "white" : k.haupt ? Stil.stahlHell : k.gefahr ? Stil.akzent : k.drauf ? Stil.stahlHell : k.rand }
	Row { id: inhalt; anchors.centerIn: parent; spacing: 8
		Zeichen { visible: k.zeichen !== ""; art: k.zeichen; width: k.zeichenGroesse; height: k.zeichenGroesse; anchors.verticalCenter: parent.verticalCenter }
		Schrift { visible: k.zeichen === "" && text !== ""; text: k.text; font { pixelSize: k.groesse; weight: Font.Bold } } }
	MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { k.forceActiveFocus(); k.geklickt() } }
}
