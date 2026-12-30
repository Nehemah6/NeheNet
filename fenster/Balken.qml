import QtQuick
Rectangle {
	id: b
	property real anteil: 0   // 0 bis 1
	implicitHeight: 10; color: Stil.feld; border { width: 1; color: Stil.linie }
	Accessible.role: Accessible.ProgressBar; Accessible.name: Math.round(anteil * 100) + " %"
	Rectangle { x: 2; y: 2; width: (parent.width - 4) * Math.max(0, Math.min(1, b.anteil)); height: parent.height - 4; Behavior on width { NumberAnimation { duration: 300 } }
		gradient: Gradient { GradientStop { position: 0; color: "#e0303a" } GradientStop { position: 1; color: Stil.blutHell } } }
}
