import QtQuick
import QtQuick.Effects
// Schrift mit Stahlverlauf. Ohne Grafikkarte (Software) schlicht hell.
Item {
	id: s
	property alias text: t.text
	property int groesse: 26
	property real abstand: 1.5
	property bool elide: false
	readonly property bool verlauf: GraphicsInfo.api !== GraphicsInfo.Software && GraphicsInfo.api !== GraphicsInfo.Unknown
	implicitWidth: t.implicitWidth; implicitHeight: t.implicitHeight
	Accessible.role: Accessible.StaticText; Accessible.name: t.text
	Text { id: t; anchors.fill: parent; visible: !s.verlauf; layer.enabled: s.verlauf; layer.smooth: true; color: Stil.stahlHell; elide: s.elide ? Text.ElideRight : Text.ElideNone
		textFormat: Text.PlainText; font { family: Stil.schrift; pixelSize: s.groesse; weight: Font.Black; letterSpacing: s.abstand } }
	Rectangle { id: g; anchors.fill: parent; visible: false; layer.enabled: s.verlauf
		gradient: Gradient { GradientStop { position: 0.15; color: "#f2f4f6" } GradientStop { position: 0.5; color: "#aab0b8" } GradientStop { position: 0.56; color: "#767d87" } GradientStop { position: 0.85; color: "#c9cdd3" } } }
	MultiEffect { anchors.fill: parent; visible: s.verlauf; source: g; maskEnabled: true; maskSource: t; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
}
