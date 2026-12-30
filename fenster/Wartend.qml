import QtQuick
// Blinkt gelb, solange ein neues Geraet auf einen Namen wartet; ein Klick fuehrt gleich dorthin.
Knopf {
	id: k
	readonly property var geraete: Prog.besitzer.bereich?.unbekannt ?? []
	property var gesehen: null      // Kennungen; null bis zur ersten Antwort, damit der Start nichts meldet
	signal neu(string name)
	visible: !!Prog.besitzer.angemeldet && geraete.length > 0
	implicitWidth: reihe.implicitWidth + 36; implicitHeight: Stil.kopfHoehe; rand: Stil.warte; text: ""
	Accessible.name: "Neues Gerät wartet auf einen Namen"
	onGeklickt: Prog.zeige("person", { geraet: geraete[0].id, geraetName: geraete[0].name })
	onGeraeteChanged: { if (!Prog.besitzer.bereich) return; const da = geraete.map(g => g.id), frisch = gesehen === null ? null : geraete.find(g => !gesehen.includes(g.id)); gesehen = da; if (frisch) neu(frisch.name) }
	Row { id: reihe; anchors.centerIn: parent; spacing: 10
		SequentialAnimation on opacity { running: k.visible; loops: Animation.Infinite; NumberAnimation { to: 0.25; duration: 450 } NumberAnimation { to: 1; duration: 450 } PauseAnimation { duration: 500 } }
		Rectangle { width: 13; height: 13; radius: 7; anchors.verticalCenter: parent.verticalCenter; color: Stil.warte }
		Schrift { color: Stil.warte; text: k.geraete.length > 1 ? k.geraete.length + " neue Geräte" : "Neues Gerät"; font { weight: Font.Bold; letterSpacing: 0.8; capitalization: Font.AllUppercase } } }
}
