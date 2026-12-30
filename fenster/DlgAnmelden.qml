import QtQuick
Dialogfeld {
	id: d
	readonly property bool neu: !!Prog.dialogDaten.einrichten
	property string fehler
	property bool bleiben: false
	titel: neu ? "Als Besitzer einrichten" : "Als Besitzer anmelden"; breite: 600
	function los() { const w = pw.text; if (neu && w !== pw2.text) { fehler = "Die beiden Eingaben sind verschieden."; return }
		pw.text = ""; pw2.text = ""; Prog.tun(neu ? "besitzer_einrichten" : "besitzer_anmelden", neu ? { passwort: w } : { passwort: w, bleiben: bleiben }, a => { if (a.ok) Prog.zeige("besitzer"); else d.fehler = a.text + (a.schritt ? " " + a.schritt : "") }) }
	Schrift { visible: d.neu; width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: "Dieser Rechner stellt dann die Spiele bereit. Das Passwort legst du selbst fest, gespeichert wird nur ein Prüfwert." }
	Feld { id: pw; width: parent.width; geheim: true; einfuegen: false; titel: "Passwort"; onFertig: if (!d.neu) d.los() }
	Feld { id: pw2; visible: d.neu; width: parent.width; geheim: true; einfuegen: false; titel: "Passwort wiederholen"; onFertig: d.los() }
	Knopf { visible: !d.neu; text: (d.bleiben ? "✓  " : "") + "Auf diesem Gerät angemeldet bleiben"; onGeklickt: d.bleiben = !d.bleiben }
	Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: d.fehler ? Texte.warnzeichen + d.fehler : "" }
	knoepfe: [ Knopf { text: Texte.abbrechen; onGeklickt: d.geschlossen() }, Knopf { haupt: true; enabled: pw.text !== "" && !(Prog.besitzer.warten > 0); text: Prog.besitzer.warten > 0 ? "Warten: " + Prog.besitzer.warten + " s" : d.neu ? "Einrichten" : "Anmelden"; onGeklickt: d.los() } ]
}
