import QtQuick
import QtQuick.Shapes
// Kantige Platte: links oben und rechts unten abgeschraegt.
Shape {
	id: k
	property real schnitt: Stil.schnitt
	property real dicke: Stil.randStaerke
	property color rand: Stil.randFarbe
	property color oben: Stil.plattenOben
	property color unten: Stil.plattenUnten
	property bool gestrichelt: false
	preferredRendererType: Shape.CurveRenderer
	ShapePath { strokeColor: k.dicke > 0 ? k.rand : "transparent"; strokeWidth: k.dicke > 0 ? k.dicke : -1; strokeStyle: k.gestrichelt ? ShapePath.DashLine : ShapePath.SolidLine; dashPattern: [4, 4]; joinStyle: ShapePath.MiterJoin
		fillGradient: LinearGradient { x1: 0; y1: 0; x2: 0; y2: Math.max(1, k.height); GradientStop { position: 0; color: k.oben } GradientStop { position: 1; color: k.unten } }
		readonly property real r: k.dicke / 2
		startX: k.schnitt; startY: r
		PathLine { x: k.width - k.dicke / 2; y: k.dicke / 2 } PathLine { x: k.width - k.dicke / 2; y: k.height - k.schnitt }
		PathLine { x: k.width - k.schnitt; y: k.height - k.dicke / 2 } PathLine { x: k.dicke / 2; y: k.height - k.dicke / 2 }
		PathLine { x: k.dicke / 2; y: k.schnitt } PathLine { x: k.schnitt; y: k.dicke / 2 } }
}
