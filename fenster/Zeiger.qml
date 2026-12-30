import QtQuick
import QtQuick.Shapes
// Mauszeiger, der im Tutorial auf den Knopf zeigt, der dran ist.
Shape { id: z; width: 30; height: 36; preferredRendererType: Shape.CurveRenderer
	property real hub: 0
	transform: Translate { x: z.hub; y: z.hub }
	SequentialAnimation on hub { loops: Animation.Infinite; running: z.visible; NumberAnimation { to: 7; duration: 600; easing.type: Easing.InOutQuad } NumberAnimation { to: 0; duration: 600; easing.type: Easing.InOutQuad } }
	ShapePath { fillColor: "white"; strokeColor: "#070708"; strokeWidth: 2; joinStyle: ShapePath.RoundJoin; PathSvg { path: "M2 2 L2 27 L8.5 21 L13 32 L18 30 L13.5 19.5 L22.5 19 Z" } } }
