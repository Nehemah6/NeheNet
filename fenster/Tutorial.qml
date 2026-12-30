import QtQuick
// Alles abgedunkelt bis auf das, was dran ist: kleines Bild, ein kurzer Satz, ein Knopf. Weiter geht es von selbst, sobald die Pruefung stimmt.
Item {
	id: t
	property Item ziel                    // Hauptknopf der Spielseite
	property var spiel: null
	property bool entwickler: false
	property string nachricht             // Einladung, nur hier im Speicher
	property string fehler
	property bool regelOffen: false
	readonly property var v: Prog.verbindung
	readonly property var b: Prog.besitzer
	readonly property bool besitzer: !!b.hier || !!b.einrichten_jetzt
	readonly property bool neueAdresse: !!b.hier && !!b.regel?.adresse && !!b.regel.bestaetigt && b.regel.adresse !== b.regel.bestaetigt      // Rechner neu installiert
	readonly property bool an: !!Prog.stand && !Prog.stand.erster_start && (!!Prog.stand.tutorial || !!b.einrichten_jetzt || neueAdresse) && !Prog.tutorialZu
	readonly property var haengt: (v.schritte ?? []).find(s => s.zustand === "fehler") ?? null
	readonly property string schritt: !an ? "" : besitzer
		? (!b.hier ? "passwort" : haengt?.knopf && haengt.knopf.aktion !== "erneut" ? "leitung_hier" : !b.regel?.adresse ? "warte" : b.regel.bestaetigt !== b.regel.adresse ? "regel" : Prog.stand.tutorial ? "einladen" : "")
		: v.arbeitet ? "arbeitet" : v.lage === "verbunden" ? (spiel?.zustand === "neu" ? "installieren" : "fertig") : v.lage === "unbekannt" ? "unbekannt" : v.lage === "rechner_aus" ? "aus" : v.lage === "verbinde" ? "warte"
		: nachricht !== "" ? "verbinden" : v.schluessel_noetig || haengt?.knopf?.aktion === "eingabe_rechner" || haengt?.id === "programm" || haengt?.id === "dienst" ? "nachricht" : haengt ? "haengt" : "warte"
	readonly property bool sichtbar: schritt !== "" && schritt !== "fertig" && Prog.dialog === ""
	readonly property var reihe: besitzer ? ["passwort", "leitung_hier", "regel", "einladen"] : ["nachricht", "verbinden", "installieren"]
	readonly property int stelle: Math.max(0, reihe.indexOf(({ arbeitet: "verbinden", unbekannt: "verbinden", aus: "verbinden", haengt: "verbinden", warte: besitzer ? "leitung_hier" : "nachricht" })[schritt] ?? schritt))
	onSchrittChanged: { fehler = ""; if (schritt === "fertig" && spiel) ende() }
	onSpielChanged: if (an && !besitzer && spiel && spiel.zustand !== "neu" && v.lage === "verbunden") ende()
	function ende() { nachricht = ""; Prog.tutorialZu = true; if (Prog.stand.tutorial) Prog.tun("tutorial_gesehen") }
	function melde(a) { fehler = a.ok ? "" : a.text + (a.schritt ? " " + a.schritt : "") }
	function los() {
		if (schritt === "nachricht") { const x = ab.lies(); if (x.includes("tskey-")) nimm(x); else fehler = "In der Zwischenablage ist keine Einladung. Erst die Nachricht in Discord kopieren." }
		else if (schritt === "verbinden") { const x = nachricht; nachricht = ""; Prog.tun("verbinden", { text: x }, melde) }
		else if (schritt === "leitung_hier" || schritt === "haengt") Prog.tun(haengt?.knopf?.aktion ?? "erneut", haengt?.knopf?.daten ?? {}, melde)
		else if (schritt === "passwort") { if (pw.text !== pw2.text) fehler = "Die beiden Eingaben sind verschieden."; else { const x = pw.text; pw.text = ""; pw2.text = ""; Prog.tun("besitzer_einrichten", { passwort: x }, melde) } }
		else if (schritt === "regel") Prog.tun("regel", {}, a => { melde(a); if (a.ok) { ab.schreib(a.text); Qt.openUrlExternally(a.seite); regelOffen = true } })
		else if (schritt === "einladen") { ende(); Prog.zeige("einladen") } }
	function nimm(x) { Prog.tun("einladung_lesen", { text: x }, a => { if (a.ok && a.schluessel_da) { t.fehler = ""; t.nachricht = x } else t.fehler = a.ok ? "Darin steht kein Schlüssel. Kopiere die ganze Nachricht." : a.text + " " + (a.schritt ?? "") }) }
	visible: sichtbar
	Zwischenablage { id: ab; achten: t.sichtbar && t.schritt === "nachricht"; onGefunden: x => t.nimm(x) }

	// Abdunkeln, mit Loch um den Hauptknopf
	readonly property bool loch: schritt === "installieren" && !!ziel
	readonly property rect l: { if (!loch) return Qt.rect(0, 0, 0, 0); t.width; t.height; ziel.width; const p = ziel.mapToItem(t, 0, 0); return Qt.rect(p.x - 10, p.y - 10, ziel.width + 20, ziel.height + 20) }
	component Dunkel: Rectangle { color: Stil.tutorialDunkel; MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: {} } }
	Dunkel { visible: !t.loch; anchors.fill: parent }
	Item { visible: t.loch; anchors.fill: parent
		Dunkel { width: parent.width; height: t.l.y } Dunkel { y: t.l.y + t.l.height; width: parent.width; height: parent.height - y }
		Dunkel { y: t.l.y; width: t.l.x; height: t.l.height } Dunkel { x: t.l.x + t.l.width; y: t.l.y; width: parent.width - x; height: t.l.height }
		Kante { x: t.l.x; y: t.l.y; width: t.l.width; height: t.l.height; schnitt: 24; oben: "transparent"; unten: "transparent"; rand: Stil.akzent; dicke: 3 }
		MouseArea { x: t.l.x; y: t.l.y; width: t.l.width; height: t.l.height; cursorShape: Qt.PointingHandCursor; onClicked: if (t.ziel.aktiv) { Prog.tun("tutorial_gesehen"); Prog.tutorialZu = true; t.ziel.geklickt() } }
		Schrift { width: 340; x: t.l.x + t.l.width - width; y: t.l.y - height - 16; horizontalAlignment: Text.AlignRight; wrapMode: Text.Wrap; lineHeight: 1.15; font.pixelSize: 17; text: Texte.tutorial.installieren }
		Zeiger { x: t.l.x + t.l.width - 60; y: t.l.y + t.l.height - 40 } }

	Kante { id: karte; visible: !t.loch; x: Stil.leisteBreit + (parent.width - Stil.leisteBreit - width) / 2; y: (parent.height - height) / 2 - 10; width: Stil.tutorialBreit; height: inhalt.implicitHeight + 48; schnitt: 18; oben: "#1a1c20"; unten: Stil.grund; rand: Stil.akzent; dicke: 3
		Column { id: inhalt; x: 26; y: 24; width: parent.width - 52; spacing: 16
			Schaubild { width: parent.width; art: ({ passwort: "passwort", nachricht: "nachricht", verbinden: "leitung", arbeitet: "leitung", haengt: "leitung", leitung_hier: "leitung", warte: "leitung", aus: "leitung", unbekannt: "warten", regel: "regel", einladen: "einladen" })[t.schritt] ?? "leitung" }
			Schrift { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; lineHeight: 1.2; font.pixelSize: 16
				text: t.schritt === "haengt" ? (t.haengt?.text ?? "") + " " + (t.haengt?.schritt ?? "") : t.schritt === "regel" && t.neueAdresse ? Texte.tutorial.regel_neu : Texte.tutorial[t.schritt] ?? "" }
			Feld { id: pw; visible: t.schritt === "passwort"; width: parent.width; geheim: true; einfuegen: false; titel: "Passwort, mindestens 8 Zeichen" }
			Feld { id: pw2; visible: t.schritt === "passwort"; width: parent.width; geheim: true; einfuegen: false; titel: "Passwort wiederholen"; onFertig: t.los() }
			Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; color: Stil.fehler; text: t.fehler ? Texte.warnzeichen + t.fehler : "" }
			Item { visible: knopf.text !== ""; width: parent.width; height: 52
				Knopf { id: knopf; anchors.horizontalCenter: parent.horizontalCenter; height: 50; width: Math.max(210, implicitWidth); haupt: true; groesse: 18; enabled: !t.v.arbeitet && (t.schritt !== "passwort" || pw.text.length >= 8)
					text: ({ nachricht: "Einfügen", verbinden: "Verbinden", passwort: "Festlegen", leitung_hier: t.haengt?.knopf?.name ?? "Weiter", haengt: t.haengt?.knopf?.name ?? "Erneut versuchen", regel: t.regelOffen ? "Noch einmal öffnen" : "Kopieren und Seite öffnen", einladen: "Jemanden einladen" })[t.schritt] ?? ""
					onGeklickt: t.los() }
				Zeiger { anchors { left: knopf.right; leftMargin: -30; top: knopf.top; topMargin: 26 } visible: knopf.enabled && t.schritt !== "regel" } }
			Knopf { id: gespeichert; visible: t.schritt === "regel"; anchors.horizontalCenter: parent.horizontalCenter; width: 210; text: "Ist gespeichert"; onGeklickt: Prog.tun("regel_bestaetigen", {}, a => { t.melde(a); if (a.ok) t.regelOffen = false }) } } }
	Item { anchors { left: parent.left; leftMargin: Stil.leisteBreit; right: parent.right; bottom: parent.bottom; bottomMargin: 22 } height: 40
		Row { anchors.centerIn: parent; spacing: 14; Repeater { model: t.reihe.length; Rectangle { required property int index; width: 13; height: 13; rotation: 45; color: index === t.stelle ? Stil.akzent : index < t.stelle ? Stil.stahlHell : Stil.stahlDunkel } } }
		Knopf { visible: !t.loch; anchors { right: parent.right; rightMargin: Stil.rand; verticalCenter: parent.verticalCenter } text: "Überspringen"; onGeklickt: t.ende() }
		Knopf { visible: t.loch; anchors { left: parent.left; leftMargin: Stil.rand; verticalCenter: parent.verticalCenter } text: "Überspringen"; onGeklickt: t.ende() } }
}
