import QtQuick
// Person anlegen oder aendern; mit geraet: ein neues Geraet zuordnen
Dialogfeld {
	id: d
	readonly property var b: Prog.besitzer.bereich ?? {}
	property string ziel: Prog.dialogDaten.id ?? ""
	readonly property var alt: b.personen?.find(x => x.id === ziel) ?? null
	readonly property string geraet: Prog.dialogDaten.geraet ?? ""
	property var darf: []
	titel: geraet ? "Wer ist „" + Prog.dialogDaten.geraetName + "“?" : alt?.name ?? "Person"
	function fuelle() { name.text = alt?.name ?? ""; darf = (alt?.spiele ?? []).slice() }
	Component.onCompleted: fuelle()
	function sichere() { const o = { name: name.text.trim(), spiele: darf }; if (ziel) o.id = ziel; if (geraet) o.geraete = (alt?.geraete ?? []).map(x => x.id).concat([geraet]); Prog.tun("person_speichern", o, a => Prog.zeige(a.ok ? Prog.von : "hinweis", a)) }
	Flow { visible: d.geraet !== "" && (d.b.personen?.length ?? 0) > 0; width: parent.width; spacing: 8
		Repeater { model: d.b.personen?.length ?? 0; Knopf { required property int index; readonly property var p: d.b.personen?.[index] ?? {}; haupt: d.ziel === p.id; text: p.name ?? ""; onGeklickt: { d.ziel = d.ziel === p.id ? "" : p.id; d.fuelle() } } } }
	Repeater { model: d.geraet === "" && Prog.besitzer.hier ? d.alt?.geraete?.length ?? 0 : 0
		Guete { required property int index; geraet: d.alt?.geraete?.[index]?.id ?? ""; name: d.alt?.geraete?.[index]?.name ?? "" } }
	Feld { id: name; width: parent.width; einfuegen: false; titel: "Name" }
	Schrift { text: "Darf sehen"; color: Stil.textLeise; font.pixelSize: Stil.klein }
	Flow { width: parent.width; spacing: 8
		Repeater { model: d.b.spiele?.length ?? 0; Knopf { required property int index; readonly property var s: d.b.spiele?.[index] ?? {}; readonly property bool an: d.darf.includes(s.id); haupt: an; text: (an ? "✓  " : "") + (s.name ?? ""); onGeklickt: d.darf = an ? d.darf.filter(x => x !== s.id) : d.darf.concat([s.id]) } } }
	knoepfe: [ Knopf { visible: d.geraet !== ""; text: "Ausblenden"; onGeklickt: Prog.tun("geraet_ausblenden", { id: d.geraet, aus: true }, a => Prog.zeige(a.ok ? Prog.von : "hinweis", a)) },
		Knopf { visible: !!d.alt && !d.geraet; gefahr: true; text: "Entfernen"; onGeklickt: { const id = d.ziel; Prog.frageNach(d.alt.name + " entfernen?", "Die Person sieht dann keine Spiele mehr. Schon Geladenes bleibt bei ihr. Öffnet sie Nehe.net wieder, erscheint ihr Rechner als „Neues Gerät“.", "Entfernen", () => Prog.tun("person_loeschen", { id: id }), true) } },
		Knopf { text: Texte.abbrechen; onGeklickt: Prog.zeige(Prog.von) }, Knopf { haupt: true; enabled: name.text.trim() !== ""; text: "Speichern"; onGeklickt: d.sichere() } ]
}
