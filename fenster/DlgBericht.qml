import QtQuick
Dialogfeld { id: d; titel: "Bug Report"; breite: 780
	property bool gut: true
	property string meldung
	property bool da: false
	Component.onCompleted: Prog.tun("bericht", {}, a => { feld.text = a.ok ? a.kurz : a.text; d.da = a.ok })
	Zwischenablage { id: ab }
	Schrift { width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; text: "Kopieren und in Discord einfügen. Schlüssel, Adressen und Namen sind schon entfernt." }
	Feld { id: feld; width: parent.width; hoehe: 300; nurLesen: true; mehrzeilig: true; kopieren: false; text: "Wird zusammengestellt …" }
	Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; text: (d.gut ? "" : Texte.warnzeichen) + d.meldung; color: d.gut ? Stil.gut : Stil.fehler }
	knoepfe: [ Knopf { text: "Vollen Bericht speichern"; onGeklickt: Prog.tun("bericht_speichern", {}, a => { d.gut = a.ok; d.meldung = a.ok ? "Gespeichert: " + a.pfad + ". Die Datei lässt sich in Discord hineinziehen." : a.text }) },
		Knopf { haupt: true; enabled: d.da; text: "Für Discord kopieren"; onGeklickt: { ab.schreib(feld.text); d.gut = true; d.meldung = "Kopiert. Jetzt in Discord einfügen." } } ] }
