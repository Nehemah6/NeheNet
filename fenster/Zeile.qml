import QtQuick
// Eine Zeile in einem Dialog: Text links, darunter leise Erklaerung, rechts Knoepfe.
Item {
	id: z
	property string titel
	property string hilfe
	property color hilfeFarbe: Stil.textLeise
	default property alias knoepfe: reihe.data
	width: parent?.width ?? 0; height: Math.max(sp.implicitHeight, Stil.knopf)
	Column { id: sp; anchors { left: parent.left; right: reihe.left; rightMargin: 14; verticalCenter: parent.verticalCenter } spacing: 2
		Schrift { width: parent.width; wrapMode: Text.Wrap; text: z.titel; font.weight: Font.Medium }
		Schrift { width: parent.width; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; visible: text !== ""; text: z.hilfe; font.pixelSize: Stil.klein; color: z.hilfeFarbe } }
	Row { id: reihe; anchors { right: parent.right; verticalCenter: parent.verticalCenter } spacing: 8 }
}
