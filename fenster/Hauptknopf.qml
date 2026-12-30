import QtQuick
import QtQuick.Shapes
// Der eine grosse Knopf unten rechts: blutrot im Stahlrahmen mit Nieten, bei allen Spielen gleich.
Item {
	id: k
	property string text
	property bool dreieck: false
	property bool aktiv: true
	readonly property bool haupt: true
	enabled: aktiv
	signal geklickt()
	implicitWidth: Stil.hauptknopfBreit; implicitHeight: Stil.hauptknopfHoch
	activeFocusOnTab: true
	Accessible.role: Accessible.Button; Accessible.name: text; Accessible.onPressAction: geklickt()
	Keys.onReturnPressed: geklickt(); Keys.onEnterPressed: geklickt(); Keys.onSpacePressed: geklickt()
	readonly property bool drauf: aktiv && maus.containsMouse
	property real hell: maus.pressed ? 0.8 : drauf ? 1.35 : 1; Behavior on hell { NumberAnimation { duration: 140 } }
	scale: maus.pressed ? 0.97 : 1; Behavior on scale { NumberAnimation { duration: 90 } }
	property real atem: 0.3                  // der Schein geht langsam auf und ab
	SequentialAnimation on atem { running: k.aktiv && k.visible && Stil.effekte; paused: running && !Stil.lebt; loops: Animation.Infinite; NumberAnimation { to: 0.6; duration: 1900; easing.type: Easing.InOutSine } NumberAnimation { to: 0.3; duration: 1900; easing.type: Easing.InOutSine } }
	Glut { blur: 38; spread: 2; staerke: !k.aktiv ? 0 : k.drauf ? 1 : 0.6; color: Qt.alpha(Stil.blutHell, k.drauf ? 1 : k.atem) }
	Kante { anchors.fill: parent; dicke: k.activeFocus ? 2 : 0; rand: "white"; schnitt: 18; oben: Stil.stahlHell; unten: Stil.stahlMittel }
	Kante { anchors { fill: parent; margins: 6 } schnitt: 15; rand: Stil.grund; oben: k.aktiv ? Qt.lighter(Stil.blutHell, k.hell) : "#33363b"; unten: k.aktiv ? Qt.lighter(Stil.blutDunkel, k.hell) : "#17181b" }
	component Niete: Rectangle { width: 9; height: 9; radius: 5; gradient: Gradient { GradientStop { position: 0; color: Stil.stahlHell } GradientStop { position: 1; color: Stil.stahlDunkel } } border { width: 1; color: Stil.grund } }
	Niete { anchors { right: parent.right; top: parent.top; margins: 10 } }
	Niete { anchors { left: parent.left; bottom: parent.bottom; margins: 10 } }
	Row { anchors.centerIn: parent; spacing: 12; opacity: k.aktiv ? 1 : 0.6
		Shape { visible: k.dreieck; width: 26; height: 32; anchors.verticalCenter: parent.verticalCenter; preferredRendererType: Shape.CurveRenderer
			ShapePath { strokeWidth: -1; fillColor: Stil.text; PathSvg { path: "M0 0 L26 16 L0 32 Z" } } }
		Schrift { anchors.verticalCenter: parent.verticalCenter; text: k.text; font { pixelSize: text.length > 14 ? 19 : text.length > 9 ? 23 : 29; weight: Font.Black; letterSpacing: 1.2; capitalization: Font.AllUppercase } } }
	MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { k.forceActiveFocus(); k.geklickt() } }
}
