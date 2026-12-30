import QtQuick
import QtQuick.Effects
// Symbol eines Spiels, ganz und nicht beschnitten; ohne Bild der Anfangsbuchstabe auf Stahl.
Item {
	id: y
	property string bild
	property string name
	property bool grau: false
	readonly property bool echt: GraphicsInfo.api !== GraphicsInfo.Software      // ohne Grafikkarte gibt es keine Effekte, dann nur blass
	opacity: grau ? 0.45 : 1; layer.enabled: grau && echt; layer.effect: MultiEffect { saturation: -1 }
	implicitWidth: 44; implicitHeight: 48
	Image { id: i; anchors.fill: parent; source: y.bild ? Prog.adresse + y.bild : ""; fillMode: Image.PreserveAspectFit; sourceSize { width: 144; height: 144 } asynchronous: true; mipmap: true }
	Kante { visible: i.status !== Image.Ready; anchors { fill: parent; topMargin: 2; bottomMargin: 2 } schnitt: 8; dicke: 0; oben: Stil.stahlHell; unten: Stil.stahlDunkel
		Schrift { anchors.centerIn: parent; text: y.name.charAt(0).toUpperCase(); color: Stil.grund; font { pixelSize: 25; weight: Font.Black } } }
}
