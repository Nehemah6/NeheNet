import QtQuick
Dialogfeld {
	id: d
	readonly property var b: Prog.besitzer.bereich ?? {}
	titel: "Freunde und Verteilen"; breite: 900
	component Kopf: Schrift { font { pixelSize: Stil.gross; weight: Font.DemiBold } }
	Zeile { titel: d.b.dienst?.laeuft ? "Bereitstellen ist an" : "Bereitstellen ist aus"; hilfe: d.b.dienst?.text ?? (d.b.dienst?.laeuft ? "Freigeschaltete Personen können laden, solange Nehe.net hier offen ist." : "Niemand kann gerade laden."); hilfeFarbe: d.b.dienst?.text ? Stil.achtung : Stil.textLeise
		Knopf { visible: !!Prog.besitzer.hier; haupt: !d.b.dienst?.laeuft; text: d.b.dienst?.laeuft ? "Ausschalten" : "Einschalten"; onGeklickt: { if (!d.b.dienst?.laeuft) Prog.tun("dienst_einschalten"); else Prog.frageNach("Bereitstellen ausschalten?", "Dann kann niemand mehr laden, auch nicht dein zweiter Rechner, bis du es wieder einschaltest.", "Ausschalten", () => Prog.tun("dienst_ausschalten"), true) } } }
	Kopf { text: "Spiele" }
	Repeater { model: d.b.spiele?.length ?? 0
		Zeile { id: z; required property int index; readonly property var s: d.b.spiele?.[index] ?? {}; readonly property bool gleich: s.gepackt === s.freigegeben
			titel: s.name ?? ""; hilfe: "Gepackt: " + Texte.nummer(s.version, s.gepackt) + "\nFreigegeben: " + (s.freigegeben ? Texte.nummer(s.version_frei, s.freigegeben) : "noch nicht") + (gleich ? "" : "\nDie anderen laden " + (s.freigegeben ? Texte.menge(s.laden_update) : Texte.menge(s.laden_neu)))
			Knopf { visible: !!z.s.freigegeben; text: "Sperren"; onGeklickt: { const id = z.s.id; Prog.frageNach(z.s.name + " sperren?", "Niemand außer dir sieht das Spiel dann noch. Schon Geladenes bleibt bei den anderen spielbar.", "Sperren", () => Prog.tun("sperren", { spiel: id }), true) } }
			Knopf { haupt: true; enabled: !z.gleich; text: z.gleich ? "Freigegeben" : "Freigeben"; onGeklickt: Prog.zeige("freigeben", { spiel: z.s.id }) } } }
	Kopf { visible: (d.b.unbekannt?.length ?? 0) > 0; text: "Neue Geräte" }
	Repeater { model: d.b.unbekannt?.length ?? 0
		Zeile { id: u; required property int index; readonly property var g: d.b.unbekannt?.[index] ?? {}; titel: g.name ?? ""; hilfe: "Sieht noch nichts." + ((g.kennzeichen?.length ?? 0) ? "" : " Achtung: ohne Kennzeichen, gehört also zu deinem eigenen Konto."); hilfeFarbe: (g.kennzeichen?.length ?? 0) ? Stil.textLeise : Stil.achtung
			Knopf { haupt: true; text: "Wer ist das?"; onGeklickt: Prog.zeige("person", { geraet: u.g.id, geraetName: u.g.name }) } } }
	Repeater { model: d.b.ausgeblendet?.length ?? 0
		Zeile { id: aus; required property int index; readonly property var g: d.b.ausgeblendet?.[index] ?? {}; titel: g.name ?? ""; hilfe: "Ausgeblendetes Gerät, sieht nichts."
			Knopf { text: "Wieder zeigen"; onGeklickt: Prog.tun("geraet_ausblenden", { id: aus.g.id, aus: false }) } } }
	Zeile { titel: "Personen"; hilfe: (d.b.personen?.length ?? 0) ? "" : "Noch niemand eingeladen."; Knopf { text: "Person einladen"; onGeklickt: Prog.zeige("einladen") } }
	Repeater { model: d.b.personen?.length ?? 0
		Zeile { id: p; required property int index; readonly property var g: d.b.personen?.[index] ?? {}; titel: g.name ?? ""; hilfe: "Sieht: " + ((g.spiele ?? []).map(i => d.b.spiele?.find(s => s.id === i)?.name ?? i).join(", ") || "nichts") + "\nGeräte: " + ((g.geraete ?? []).map(x => x.name).join(", ") || "keine")
			Knopf { text: "Ändern"; onGeklickt: Prog.zeige("person", { id: p.g.id }) } } }
	Kopf { visible: (d.b.angemeldete?.length ?? 0) > 0; text: "Als Besitzer angemeldet" }
	Repeater { model: d.b.angemeldete?.length ?? 0
		Zeile { id: a; required property int index; readonly property var g: d.b.angemeldete?.[index] ?? {}; titel: g.name ?? ""; Knopf { text: "Abmelden"; onGeklickt: Prog.tun("geraet_widerrufen", { id: a.g.id }) } } }
}
