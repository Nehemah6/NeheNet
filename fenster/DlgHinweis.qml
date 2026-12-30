import QtQuick
Dialogfeld { id: d; titel: "Das hat nicht geklappt"; breite: 560
	Schrift { width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: (Prog.dialogDaten.text ?? "") + "\n" + (Prog.dialogDaten.schritt ?? "") }
	knoepfe: [ Knopf { haupt: true; text: "Gut"; onGeklickt: d.geschlossen() } ] }
