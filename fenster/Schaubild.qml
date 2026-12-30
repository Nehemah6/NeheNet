import QtQuick
// Kleines Bild zu einem Schritt: links dein Rechner, dazwischen die private Leitung, rechts der andere. Was dran ist, leuchtet.
// art: nachricht, leitung, warten, passwort, regel, schluessel, einladen
Item {
	id: b
	property string art
	implicitWidth: 300; implicitHeight: 84
	component Teil: Zeichen { property bool an: false; width: 66; height: 66; dicke: 1.5; farbe: an ? Stil.stahlHell : Stil.stahlDunkel }
	Row { anchors.centerIn: parent; spacing: 16; visible: ["leitung", "warten"].includes(b.art)
		Teil { art: "bild"; an: true }
		Row { anchors.verticalCenter: parent.verticalCenter; spacing: 6
			Rectangle { width: 26; height: 3; color: Stil.warte; anchors.verticalCenter: parent.verticalCenter }
			Zeichen { art: b.art === "warten" ? "haken" : "schloss"; width: 36; height: 36; farbe: b.art === "warten" ? Stil.gut : Stil.warte }
			Rectangle { width: 26; height: 3; color: Stil.warte; anchors.verticalCenter: parent.verticalCenter }
			SequentialAnimation on opacity { running: b.visible; loops: Animation.Infinite; NumberAnimation { to: 0.45; duration: 800 } NumberAnimation { to: 1; duration: 800 } } }
		Teil { art: "bild"; an: b.art === "warten" } }
	Row { anchors.centerIn: parent; spacing: 20; visible: ["nachricht", "einladen", "schluessel"].includes(b.art)
		Teil { art: b.art === "schluessel" ? "schluessel" : "brief"; an: true }
		Zeichen { art: "pfeil"; width: 44; height: 44; farbe: Stil.akzent; anchors.verticalCenter: parent.verticalCenter }
		Teil { art: b.art === "einladen" ? "person" : "bild"; an: true } }
	Teil { anchors.centerIn: parent; visible: b.art === "passwort"; art: "schloss"; an: true }
	// Eine Webseite, vereinfacht: grosser Textkasten, unten der Knopf zum Speichern
	Item { anchors.centerIn: parent; visible: b.art === "regel"; width: 190; height: 84
		Rectangle { anchors.fill: parent; color: Stil.feld; border { width: 2; color: Stil.stahlDunkel } }
		Rectangle { width: parent.width; height: 12; color: Stil.stahlDunkel }
		Column { x: 12; y: 21; spacing: 6; Repeater { model: [90, 130, 110, 70]; Rectangle { required property int modelData; width: modelData; height: 4; color: Stil.stahlMittel } } }
		Rectangle { x: 134; y: 62; width: 46; height: 15; color: Stil.akzent; border { width: 1; color: Stil.stahlHell }
			Text { anchors.centerIn: parent; text: "Save"; color: "white"; font.pixelSize: 10; font.bold: true } } }
}
