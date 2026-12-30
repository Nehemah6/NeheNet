import QtQuick
// Verwaltung eines Spiels: Regler neben dem Kreispfeil auf der Spielseite. Was Nehe.net selbst betrifft, steht in DlgEinstellungen.qml.
Dialogfeld {
	id: d
	readonly property var s: Prog.spiele.find(x => x.id === Prog.dialogDaten.spiel) ?? null
	readonly property bool frei: Prog.verwaltbar(s)
	titel: (s?.name ?? "") + " verwalten"
	Zeile { titel: "Ordner"; hilfe: d.s?.ordner ?? ""
		Knopf { text: "Öffnen"; onGeklickt: Prog.tun("ordner_oeffnen", { spiel: d.s.id }) }
		Knopf { visible: d.frei; text: "Verlegen"; onGeklickt: Prog.zeige("ordner", { spiel: d.s.id, zweck: "verlegen" }) } }
	Zeile { visible: d.frei; titel: "Reparieren"; hilfe: "Prüft alle Dateien und lädt nur, was beschädigt ist oder fehlt."; Knopf { text: "Reparieren"; onGeklickt: { Prog.tun("reparieren", { spiel: d.s.id }); d.geschlossen() } } }
	Zeile { visible: d.frei && d.s.quelle === "geladen"; titel: "Deinstallieren"; hilfe: "Löscht das Spiel. Deine Spielstände bleiben erhalten."; Knopf { gefahr: true; text: "Deinstallieren"; onGeklickt: { const id = d.s.id; Prog.frageNach(d.s.name + " deinstallieren?", "Das Spiel wird gelöscht, deine Spielstände bleiben. Zum Spielen müsstest du es wieder ganz herunterladen.", "Deinstallieren", () => Prog.tun("deinstallieren", { spiel: id }), true) } } }
}
