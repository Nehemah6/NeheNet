import QtQuick
Dialogfeld {
	id: d
	readonly property var f: Prog.dialogDaten
	titel: f.titel ?? ""; breite: 560
	Schrift { width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: d.f.text ?? "" }
	knoepfe: [ Knopf { text: Texte.abbrechen; onGeklickt: d.geschlossen() },
		Knopf { visible: !!d.f.auch; gefahr: true; text: d.f.auch ?? ""; onGeklickt: { const t = d.f.auchTat; d.geschlossen(); t() } },
		Knopf { haupt: !d.f.gefahr; gefahr: !!d.f.gefahr; text: d.f.ja ?? ""; onGeklickt: { const t = d.f.tat; d.geschlossen(); t() } } ]
}
