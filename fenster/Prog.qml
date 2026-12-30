pragma Singleton
import QtQuick
// Draht zum Programm (docs/SCHNITTSTELLE.md): haelt den Zustand und stoesst Aktionen an.
QtObject {
	id: p
	property string adresse
	property string wort
	property var stand: null
	property bool weg: false                       // Programm antwortet nicht
	property string dialog: ""                     // offener Dialog, "" = keiner
	property bool tutorialZu: false                // in dieser Sitzung uebersprungen oder fertig
	property bool schluss: false
	property var dialogDaten: ({})
	readonly property var spiele: stand?.spiele ?? []
	readonly property var verbindung: stand?.verbindung ?? {}
	readonly property var besitzer: stand?.besitzer ?? {}
	property int fehlversuche: 0

	function start(datei) {
		const x = new XMLHttpRequest()
		x.onreadystatechange = () => { if (x.readyState !== XMLHttpRequest.DONE) return
			try { const d = JSON.parse(x.responseText); p.adresse = d.adresse; p.wort = d.wort; p.frage(-1) } catch (e) { p.weg = true } }
		x.open("GET", "file://" + datei); x.send()
	}
	function frage(seit) {
		const x = new XMLHttpRequest()
		x.onreadystatechange = () => { if (x.readyState !== XMLHttpRequest.DONE) return
			if (x.status === 200) { p.fehlversuche = 0; p.weg = false; const d = JSON.parse(x.responseText); if (!p.stand || d.nummer !== p.stand.nummer) p.stand = d; p.nochmal.nummer = d.nummer; p.nochmal.interval = 30 }
			else { if (++p.fehlversuche > 4) p.weg = true; p.nochmal.interval = 700 }
			p.nochmal.restart() }
		x.open("GET", p.adresse + "/stand" + (seit >= 0 ? "?seit=" + seit : "")); x.setRequestHeader("X-Nehenet-Wort", p.wort); x.send()
	}
	property Timer nochmal: Timer { property int nummer: -1; interval: 30; onTriggered: p.frage(nummer) }
	function tun(aktion, daten, danach) {
		const x = new XMLHttpRequest()
		x.onreadystatechange = () => { if (x.readyState !== XMLHttpRequest.DONE) return
			let a; try { a = JSON.parse(x.responseText) } catch (e) { a = { ok: false, code: "keine_antwort", text: Texte.keineAntwort, schritt: "" } }
			if (danach) danach(a); else if (!a.ok) p.zeige(a.code === "pakete_fehlen" ? "pakete" : "hinweis", Object.assign({}, daten ?? {}, a)) }
		x.open("POST", p.adresse + "/tun/" + aktion); x.setRequestHeader("X-Nehenet-Wort", p.wort); x.setRequestHeader("Content-Type", "application/json"); x.send(JSON.stringify(daten ?? {}))
	}
	function tutorialStart() { dialog = ""; tutorialZu = false; tun("tutorial_gesehen", { nochmal: true }) }
	property string von: ""                        // „besitzer“, wenn Freigeben oder Person aus dem grossen Fenster heraus aufging; sonst geht danach alles zu
	function zeige(name, daten) { if (name === "freigeben" || name === "person") von = dialog === "besitzer" ? "besitzer" : ""; dialogDaten = daten ?? {}; dialog = name }
	function fehltHier(s) { return s?.zustand === "neu" }      // nicht installiert: grau in Liste und Hintergrund
	function verwaltbar(s) { return !!s?.fassung_da && (s.quelle === "geladen" || !!s.oeffentlich) && ["bereit", "update", "fehler", "angehalten"].includes(s.zustand) }
	// tat laeuft erst, wenn der fragende Dialog schon weg ist: darin nie dessen ids benutzen (d.s.id ist dann null), Werte vorher merken
	function frageNach(titel, text, ja, tat, gefahr) { zeige("frage", { titel: titel, text: text, ja: ja, tat: tat, gefahr: !!gefahr }) }
	// Knopf aus dem Zustand: eingabe_* oeffnet das passende Feld, alles andere ist eine Aktion
	function druecke(knopf, daten) { if (!knopf) return
		if (knopf.aktion.startsWith("eingabe_")) zeige("verbindung", { feld: knopf.aktion.slice(8) }); else tun(knopf.aktion, Object.assign({}, daten ?? {}, knopf.daten ?? {})) }
}
