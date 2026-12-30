import QtQuick
import QtQuick.Window
// Schraege Striche unten rechts: hier laesst sich das Fenster groesser und kleiner ziehen.
Item {
	id: g
	width: 38; height: 38; visible: Window.visibility === Window.Windowed
	readonly property bool drauf: maus.containsMouse || maus.pressed
	Item { anchors { fill: parent; margins: 4 } clip: true
		Repeater { model: 3
			Item { required property int index; readonly property real lang: 11 + index * 10
				x: 30 - lang / 2; y: 30 - lang / 2
				Rectangle { anchors.centerIn: parent; anchors.verticalCenterOffset: 1; width: lang * 1.42; height: 3; rotation: -45; antialiasing: true; color: "black"; readonly property real lang: parent.lang }
				Rectangle { anchors.centerIn: parent; width: lang * 1.42; height: 3; rotation: -45; antialiasing: true; color: g.drauf ? "white" : Stil.stahlHell; opacity: g.drauf ? 1 : 0.8; readonly property real lang: parent.lang } } } }
	MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.SizeFDiagCursor; onPressed: g.Window.window.startSystemResize(Qt.RightEdge | Qt.BottomEdge) }
}
