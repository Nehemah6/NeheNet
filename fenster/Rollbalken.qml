import QtQuick
// Schmaler Balken am rechten Rand, nur da, wenn nicht alles hineinpasst. In das Flickable oder die Liste setzen: Rollbalken { ziel: … }
Item {
	id: r
	property Flickable ziel
	readonly property real weg: ziel ? ziel.contentHeight - ziel.height : 0      // so weit laesst sich rollen
	parent: ziel; z: 20; width: 8; height: ziel?.height ?? 0; x: (ziel?.width ?? 0) - width; visible: weg > 1
	Rectangle { anchors.fill: parent; color: Stil.feld; opacity: 0.5 }
	Rectangle { id: griff; x: 1; width: 6; height: Math.max(28, r.height * (r.ziel?.visibleArea.heightRatio ?? 1)); color: maus.pressed || maus.containsMouse ? Stil.stahlHell : Stil.stahlMittel
		y: r.weg > 0 ? (r.height - height) * Math.max(0, Math.min(1, (r.ziel.contentY - r.ziel.originY) / r.weg)) : 0 }
	MouseArea { id: maus; anchors { fill: parent; leftMargin: -4 } hoverEnabled: true; preventStealing: true; property real griffY
		function rolle(y) { r.ziel.contentY = r.ziel.originY + r.weg * Math.max(0, Math.min(1, y / Math.max(1, r.height - griff.height))) }
		onPressed: m => { griffY = m.y >= griff.y && m.y <= griff.y + griff.height ? m.y - griff.y : griff.height / 2; rolle(m.y - griffY) }
		onPositionChanged: m => { if (pressed) rolle(m.y - griffY) } }
}
