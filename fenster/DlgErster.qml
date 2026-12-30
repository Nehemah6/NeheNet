import QtQuick
import QtQuick.Dialogs
Dialogfeld {
	id: d
	property string pfad: Prog.stand?.ordner?.vorschlag ?? ""
	property string fehler
	titel: "Willkommen bei Nehe.net"
	Schrift { width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: "Wohin soll Nehe.net? Es legt dort seinen eigenen Ordner „Nehe.net“ an, die Spiele kommen in „Bibliothek“ darin. Jedes Spiel lässt sich später auch einzeln auf eine andere Platte legen." }
	Zeile { titel: "Wird angelegt"; hilfe: d.pfad; Knopf { text: "Neuer Ordner"; onGeklickt: neu.offen = !neu.offen } Knopf { text: "Anderen Ordner wählen"; onGeklickt: wahl.open() } }
	OrdnerNeu { id: neu; width: parent.width; pfad: d.pfad; eltern: d.pfad.replace(/\/Nehe\.net$/, ""); onAngelegt: p => d.pfad = p + "/Nehe.net" }
	Column { width: parent.width; spacing: 4; Repeater { model: Prog.stand?.ordner?.platten?.length ?? 0
		Schrift { required property int index; readonly property var p: Prog.stand?.ordner?.platten[index] ?? {}; color: Stil.textLeise; font.pixelSize: Stil.klein; text: p.name + ": " + Texte.menge(p.frei) + " frei" } } }
	Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: d.fehler ? Texte.warnzeichen + d.fehler : "" }
	FolderDialog { id: wahl; onAccepted: d.pfad = decodeURIComponent(selectedFolder.toString().replace(/^file:\/\//, "")).replace(/\/+$/, "").replace(/\/Nehe\.net$/, "") + "/Nehe.net" }
	knoepfe: [ Knopf { haupt: true; text: "Weiter"; onGeklickt: Prog.tun("ordner_waehlen", { pfad: d.pfad }, a => { if (a.ok) d.geschlossen(); else d.fehler = a.text + " " + (a.schritt ?? "") }) } ]
}
