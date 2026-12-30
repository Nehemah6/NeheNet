import QtQuick
import QtQuick.Effects
// Weicher roter Schein hinter allem Anklickbaren, sobald die Maus darauf ist. Zusammen mit heller Flaeche und hellem Rand der eine Effekt fuer alles.
RectangularShadow {
	property bool an: false
	property real staerke: an ? 0.6 : 0
	anchors.fill: parent; z: -1; radius: 10; blur: 22; spread: 1; color: Stil.akzent
	opacity: Stil.effekte ? staerke : 0; visible: opacity > 0.01
	Behavior on opacity { NumberAnimation { duration: 180 } }
}
