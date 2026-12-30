import QtQuick
import QtQuick.Effects
// Bild des gewaehlten Spiels ueber das ganze Fenster, auch hinter der Liste; darueber ein Schleier, damit Text lesbar bleibt.
Item {
	id: h
	property var s: null
	property bool grau: false
	property var schleier: Stil.schleierSpiel      // Deckkraft bei 0, 35, 70, 88 und 100 % der Hoehe
	function dunkel(i) { return Qt.alpha(Stil.grund, schleier[i]) }
	Rectangle { anchors.fill: parent; visible: !!h.s && bild.status !== Image.Ready; gradient: Gradient { GradientStop { position: 0; color: Qt.darker(h.grau ? Stil.stahlDunkel : h.s?.farbe ?? Stil.stahlDunkel, 1.6) } GradientStop { position: 1; color: Stil.grund } } }
	Image { id: bild; anchors.fill: parent; source: h.s?.bild ? Prog.adresse + h.s.bild : ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; layer.enabled: h.grau && GraphicsInfo.api !== GraphicsInfo.Software; layer.effect: MultiEffect { saturation: -1; brightness: -0.08 } opacity: status === Image.Ready ? (h.grau ? 0.7 : 1) : 0; Behavior on opacity { NumberAnimation { duration: 250 } } }
	Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: h.dunkel(0) } GradientStop { position: 0.35; color: h.dunkel(1) } GradientStop { position: 0.7; color: h.dunkel(2) } GradientStop { position: 0.88; color: h.dunkel(3) } GradientStop { position: 1; color: h.dunkel(4) } } }
}
