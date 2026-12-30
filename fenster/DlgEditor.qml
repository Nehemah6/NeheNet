import QtQuick
Dialogfeld {
	id: d
	readonly property var o: ({ spiel: Prog.dialogDaten.spiel, editor: Prog.dialogDaten.editor })
	readonly property var e: Prog.spiele.find(s => s.id === o.spiel)?.editoren?.find(x => x.id === o.editor) ?? {}
	titel: e.name ?? "Editor"; breite: 600
	Zeile { titel: d.e.laeuft ? "Läuft" : "Läuft nicht"; hilfe: d.e.ordner ?? ""
		Knopf { visible: !!d.e.ordner; text: "Ordner öffnen"; onGeklickt: Prog.tun("ordner_oeffnen", d.o) } }
	Feld { visible: !!d.e.protokoll; width: parent.width; nurLesen: true; mehrzeilig: true; titel: "Protokoll"; text: d.e.protokoll ?? "" }
	knoepfe: [ Knopf { visible: !!d.e.laeuft; text: "Beenden"; onGeklickt: Prog.tun("editor_beenden", d.o) }, Knopf { haupt: true; text: d.e.laeuft ? "Nach vorn holen" : "Öffnen"; onGeklickt: Prog.tun("editor_starten", d.o) } ]
}
