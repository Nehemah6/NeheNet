import QtQuick
import QtQuick.Shapes
// Einfache Strichzeichen, 24 x 24 gezeichnet und auf jede Groesse skaliert.
Item {
	id: z
	property string art
	property color farbe: Stil.stahlHell
	property real dicke: 2
	implicitWidth: 24; implicitHeight: 24
	readonly property var wege: ({
		pfeile: "M20 5 V10 H15 M4 19 V14 H9 M19.4 10 A8 8 0 0 0 5.2 8.2 M4.6 14 A8 8 0 0 0 18.8 15.8",
		regler: "M3 6 H11 M17 6 H21 M17 6 A3 3 0 1 1 11 6 A3 3 0 1 1 17 6 M3 12 H4 M10 12 H21 M10 12 A3 3 0 1 1 4 12 A3 3 0 1 1 10 12 M3 18 H12 M18 18 H21 M18 18 A3 3 0 1 1 12 18 A3 3 0 1 1 18 18",
		neustart: "M19.5 4 V9.2 H14.3 M19 9 A8 8 0 1 0 20 12.6",
		gamepad: "M7.5 6.5 H16.5 C20 6.5 22 10 22 14 C22 18 19 18.5 17 16 L16 15 H8 L7 16 C5 18.5 2 18 2 14 C2 10 4 6.5 7.5 6.5 Z M8 9 V13 M6 11 H10 M15 12.4 V12.5 M17.6 10 V10.1",
		code: "M8 6 L2.5 12 L8 18 M16 6 L21.5 12 L16 18 M13.6 4.5 L10.4 19.5",
		brief: "M2.5 5.5 H21.5 V18.5 H2.5 Z M3 6 L12 13 L21 6",
		bild: "M2 4 H22 V17 H2 Z M12 17 V21 M7 21 H17",
		schloss: "M5 11 H19 V21 H5 Z M8 11 V7.5 A4 4 0 0 1 16 7.5 V11 M12 15 V17.5",
		pfeil: "M3 12 H20 M14 6 L20 12 L14 18",
		schluessel: "M11 12 A4 4 0 1 1 3 12 A4 4 0 1 1 11 12 Z M11 12 H21.5 V16 M17.5 12 V15",
		person: "M16 8 A4 4 0 1 1 8 8 A4 4 0 1 1 16 8 Z M4 21 C4 16 8 14.5 12 14.5 C16 14.5 20 16 20 21",
		haken: "M4 12.5 L9.5 18 L20 6.5"
	})
	Shape { width: 24; height: 24; anchors.centerIn: parent; scale: Math.min(z.width, z.height) / 24; preferredRendererType: Shape.CurveRenderer
		ShapePath { strokeColor: z.farbe; strokeWidth: z.dicke; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathSvg { path: z.wege[z.art] ?? "" } } }
}
