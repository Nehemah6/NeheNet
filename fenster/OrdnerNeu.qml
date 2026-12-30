import QtQuick
// Eingeklappt; legt in „eltern“ einen neuen Ordner an und meldet ihn.
Column {
	id: o
	property bool offen: false
	property string eltern
	property string pfad
	property string fehler
	signal angelegt(string pfad)
	visible: offen; spacing: 8
	function los() { Prog.tun("ordner_anlegen", { eltern: eltern, name: name.text }, a => { if (a.ok) { o.fehler = ""; name.text = ""; o.offen = false; o.angelegt(a.pfad) } else o.fehler = a.text + " " + (a.schritt ?? "") }) }
	Feld { id: name; width: parent.width; einfuegen: false; titel: "Neuer Ordner in " + o.eltern; onFertig: o.los() }
	Knopf { haupt: true; enabled: name.text.trim() !== ""; text: "Anlegen"; onGeklickt: o.los() }
	Schrift { visible: o.fehler !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: Texte.warnzeichen + o.fehler }
}
