import QtQuick
Dialogfeld {
	id: d
	readonly property var s: Prog.spiele.find(x => x.id === Prog.dialogDaten.spiel) ?? null
	readonly property bool da: !!s?.fassung_da
	readonly property bool frei: da && (s.quelle === "geladen" || !!s.oeffentlich) && ["bereit", "update", "fehler", "angehalten"].includes(s.zustand)
	titel: "Einstellungen"
	Schrift { visible: d.da; text: d.s?.name ?? ""; font { pixelSize: Stil.gross; weight: Font.DemiBold } }
	Zeile { visible: d.da; titel: "Ordner"; hilfe: d.s?.ordner ?? ""
		Knopf { text: "Öffnen"; onGeklickt: Prog.tun("ordner_oeffnen", { spiel: d.s.id }) }
		Knopf { visible: d.frei; text: "Verlegen"; onGeklickt: Prog.zeige("ordner", { spiel: d.s.id, zweck: "verlegen" }) } }
	Zeile { visible: d.frei; titel: "Reparieren"; hilfe: "Prüft alle Dateien und lädt nur, was beschädigt ist oder fehlt."; Knopf { text: "Reparieren"; onGeklickt: { Prog.tun("reparieren", { spiel: d.s.id }); d.geschlossen() } } }
	Zeile { visible: d.frei && d.s.quelle === "geladen"; titel: "Deinstallieren"; hilfe: "Deine Spielstände bleiben erhalten."; Knopf { gefahr: true; text: "Deinstallieren"; onGeklickt: Prog.frageNach(d.s.name + " deinstallieren?", "Das Spiel wird gelöscht, deine Spielstände bleiben. Zum Spielen müsstest du es wieder ganz herunterladen.", "Deinstallieren", () => Prog.tun("deinstallieren", { spiel: d.s.id }), true) } }
	Rectangle { visible: d.da; width: parent.width; height: 1; color: Stil.linie }
	Schrift { text: "Nehe.net"; font { pixelSize: Stil.gross; weight: Font.DemiBold } }
	Zeile { titel: "Ordner aller Spiele"; hilfe: Prog.stand?.ordner?.games ?? ""; Knopf { text: "Verlegen"; onGeklickt: Prog.zeige("ordner", { zweck: "games" }) } }
	Zeile { titel: "Tutorial"; hilfe: "Zeigt noch einmal, wo man klickt."; Knopf { text: "Starten"; onGeklickt: Prog.tutorialStart() } }
	Zeile { visible: (Prog.stand?.reste?.length ?? 0) > 0; titel: "Reste des alten Installierers"; hilfe: "Gehen von selbst weg, sobald das neue Spiel einmal lief."; Knopf { text: "Ansehen"; onGeklickt: Prog.zeige("reste") } }
	Zeile { titel: "Fassung"; hilfe: (Prog.stand?.programm?.fassung ?? "") + (Prog.stand?.programm?.text ? ", " + Prog.stand.programm.text : "") }
	Zeile { titel: "Besitzer"; hilfe: Prog.besitzer.angemeldet ? "Du bist als Besitzer angemeldet." : ""
		Knopf { visible: !!Prog.besitzer.einrichten_moeglich; text: "Als Besitzer einrichten"; onGeklickt: Prog.zeige("anmelden", { einrichten: true }) }
		Knopf { visible: !Prog.besitzer.einrichten_moeglich; text: Prog.besitzer.angemeldet ? "Abmelden" : "Anmelden"; onGeklickt: Prog.besitzer.angemeldet ? Prog.tun("besitzer_abmelden") : Prog.zeige("anmelden") } }
	Zeile { titel: "Nehe.net entfernen"; hilfe: "Du wirst gefragt, ob die Spiele bleiben."; Knopf { gefahr: true; text: "Entfernen"; onGeklickt: Prog.zeige("frage", { titel: "Nehe.net entfernen?", text: "Sollen die installierten Spiele bleiben? Spielstände bleiben in jedem Fall.", ja: "Spiele behalten", tat: () => Prog.tun("nehenet_deinstallieren", { spiele_behalten: true }), gefahr: true, auch: "Alles entfernen", auchTat: () => Prog.tun("nehenet_deinstallieren", { spiele_behalten: false }) }) } }
}
