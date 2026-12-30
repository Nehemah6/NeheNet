import QtQuick
// Zeichen oben rechts, zugleich der Knopf zur Verbindung. Farbe nie allein, der Text steht dabei.
Knopf {
	id: z
	readonly property var v: Prog.verbindung
	readonly property bool einrichten: !!Prog.besitzer.einrichten_jetzt
	implicitWidth: reihe.implicitWidth + 40; implicitHeight: Stil.kopfHoehe; rand: Stil.randFarbe; text: ""
	Accessible.name: "Verbindung: " + t.text
	onGeklickt: if (einrichten) Prog.tutorialStart(); else Prog.zeige("verbindung")
	Row { id: reihe; anchors.centerIn: parent; spacing: 11
		Rectangle { width: 13; height: 13; radius: 7; anchors.verticalCenter: parent.verticalCenter; color: z.einrichten ? Stil.warte : ({ gruen: Stil.gut, gelb: Stil.warte, orange: Stil.achtung, rot: Stil.fehler })[z.v.farbe] ?? Stil.warte
			SequentialAnimation on opacity { running: z.v.lage === "verbinde"; loops: Animation.Infinite; alwaysRunToEnd: true; NumberAnimation { to: 0.3; duration: 500 } NumberAnimation { to: 1; duration: 500 } } }
		Schrift { id: t; text: z.einrichten ? "Jetzt einrichten" : z.v.lage === "hauptrechner" && z.v.farbe !== "gruen" ? "Nicht bereit" : Texte.lagen[z.v.lage] ?? Texte.lagen.verbinde; font { weight: Font.Bold; letterSpacing: 0.8; capitalization: Font.AllUppercase } } }
}
