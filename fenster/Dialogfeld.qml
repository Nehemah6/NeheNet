import QtQuick
// Fenster im Fenster: abgedunkelter Hintergrund, Titel, rollbarer Inhalt, Knopfreihe. Esc schliesst.
Rectangle {
	id: d
	property string titel
	property int breite: 720
	default property alias inhalt: spalte.data
	property alias knoepfe: reihe.data
	signal geschlossen()
	anchors.fill: parent; color: "#cc040405"; focus: true
	opacity: Stil.effekte ? 0 : 1; Component.onCompleted: opacity = 1; Behavior on opacity { NumberAnimation { duration: 130 } }
	Keys.onEscapePressed: geschlossen()
	MouseArea { anchors.fill: parent; onClicked: d.geschlossen(); onWheel: {} }
	Kante { anchors { centerIn: parent; horizontalCenterOffset: Stil.leisteBreit / 2 } width: Math.min(d.breite, parent.width - Stil.leisteBreit - 40); height: Math.min(kopf.height + spalte.implicitHeight + fuss.height + 80, parent.height - 60); schnitt: 18; oben: "#1a1c20"; unten: Stil.grund; rand: Stil.stahlMittel
		MouseArea { anchors.fill: parent }
		Item { id: kopf; x: 28; y: 22; width: parent.width - 56; height: 42
			Stahlschrift { text: d.titel; groesse: 21; abstand: 0.6; width: parent.width - 54; elide: true }
			Rectangle { y: 40; width: parent.width; height: 2; color: Stil.akzent }
			Knopf { anchors.right: parent.right; y: -6; width: 40; height: 38; text: "✕"; Accessible.name: Texte.schliessen; onGeklickt: d.geschlossen() } }
		Flickable { id: rolle; x: 28; anchors { top: kopf.bottom; topMargin: 14; bottom: fuss.top; bottomMargin: 14 } width: parent.width - 42; contentHeight: spalte.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
			Rollbalken { ziel: rolle }
			Column { id: spalte; width: rolle.width - 14; spacing: 16 } }
		Item { id: fuss; x: 28; width: parent.width - 56; anchors { bottom: parent.bottom; bottomMargin: 20 } height: reihe.visibleChildren.length ? Stil.knopf : 0
			Row { id: reihe; anchors.right: parent.right; spacing: 10 } } }
}
