import QtQuick
// Oben zwischen Verbindung und Zahnrad: sieht nach einer neuen Fassung von Nehe.net und startet es neu. Blutrot, wenn eine bereitliegt.
Knopf {
	id: n
	property bool laedtJemand: false
	property bool dabei: false
	readonly property var p: Prog.stand?.programm ?? {}
	readonly property bool neu: p.zustand === "neustart"
	readonly property string wort: dabei ? (p.zustand === "laedt" ? "Lädt " + Math.round((p.anteil ?? 0) * 100) + " %" : "Startet neu …") : neu ? "Aktualisieren und neu starten" : "Neu starten"
	width: Stil.kopfHoehe; height: Stil.kopfHoehe; zeichen: "neustart"; zeichenGroesse: Stil.neustartSymbol; rand: Stil.randFarbe; haupt: neu; enabled: !dabei; opacity: 1; Accessible.name: wort
	function los() { dabei = true; Prog.tun("neu_starten", { suchen: true }, a => { if (!a.ok) { n.dabei = false; Prog.zeige("hinweis", a) } }) }
	onGeklickt: if (laedtJemand) Prog.frageNach("Trotzdem neu starten?", "Gerade lädt jemand ein Spiel von dir. Das Laden stockt kurz und geht danach von selbst weiter.", "Neu starten", los); else los()
	Kante { visible: n.drauf || n.dabei; anchors { top: parent.bottom; topMargin: 6; horizontalCenter: parent.horizontalCenter } width: t.implicitWidth + 24; height: 30; schnitt: 7; oben: Stil.flaeche; unten: Stil.flaeche; rand: Stil.linie
		Schrift { id: t; anchors.centerIn: parent; font.pixelSize: Stil.klein; text: n.wort } }
}
