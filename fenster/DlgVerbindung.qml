import QtQuick
Dialogfeld {
	id: d
	readonly property var v: Prog.verbindung
	property bool schluessel: Prog.dialogDaten.feld === "schluessel" || !!v.schluessel_noetig
	property bool rechner: Prog.dialogDaten.feld === "rechner"
	property var antwort: null
	readonly property var haengt: (v.schritte ?? []).find(x => x.zustand === "fehler") ?? null
	property bool einzelheiten: false
	readonly property bool alle: einzelheiten || v.lage === "getrennt"
	readonly property bool fertigHier: v.lage === "unbekannt"      // hier ist alles getan, der Gastgeber ist dran
	property bool hing: false
	readonly property var geraete: { const l = []; for (const p of Prog.besitzer.bereich?.personen ?? []) for (const g of p.geraete ?? []) l.push({ id: g.id, name: p.name + (p.geraete.length > 1 ? " (" + g.name + ")" : "") }); return l }
	Component.onCompleted: hing = !["verbunden", "hauptrechner"].includes(v.lage) || !!haengt
	readonly property bool gut: ["verbunden", "hauptrechner"].includes(v.lage) && !haengt
	onGutChanged: if (gut && hing && !v.beigetreten) zu.restart(); else zu.stop()
	readonly property bool drin: d.v.netz?.art === "nehenet" && d.v.lage !== "hauptrechner"      // schon angemeldet: keine Einladung noetig
	readonly property bool stockt: !gut && !fertigHier      // nur dann braucht es Einzelheiten und einen neuen Versuch
	Timer { id: zu; interval: 1800; onTriggered: if (!d.v.beigetreten) d.geschlossen() }      // klappt es jetzt, geht das Fenster von selbst weg
	titel: v.text ?? Texte.lagen.verbinde; breite: 880
	function verbinde() { const t = einmal.text; einmal.text = ""; antwort = null; Prog.tun("verbinden", { text: t }, a => { d.antwort = a.ok ? null : a; if (a.ok) d.schluessel = false }) }
	Schrift { visible: d.v.lage === "hauptrechner" && !d.haengt; text: "Alles in Ordnung. Die Verbindung besteht nur, solange Nehe.net offen ist." + (Prog.besitzer.regel?.adresse ? " Deine IP ist " + Prog.besitzer.regel.adresse + "." : ""); width: parent.width; wrapMode: Text.Wrap }
	Schrift { visible: !!d.v.beigetreten && !d.v.arbeitet; width: parent.width; wrapMode: Text.Wrap; color: Stil.gut
		text: d.v.beigetreten === "schon_dabei" ? "✓ Einladung angenommen. Dieser Rechner war schon dabei, Name und Freigaben bleiben." : "✓ Einladung angenommen." }
	Guete { visible: d.v.lage === "verbunden" }
	Repeater { model: d.v.lage === "hauptrechner" && !d.haengt ? d.geraete.length : 0
		Guete { required property int index; geraet: d.geraete[index]?.id ?? ""; name: d.geraete[index]?.name ?? "" } }
	Schrift { visible: d.fertigHier; text: "Auf diesem Rechner ist alles fertig. Der Gastgeber muss ihm noch einen Namen geben, danach geht es von selbst weiter. Du kannst dieses Fenster schließen."; width: parent.width; wrapMode: Text.Wrap }
	Schrift { width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; visible: d.v.naechster_versuch !== null && d.v.naechster_versuch !== undefined; text: "Nächster Versuch in " + d.v.naechster_versuch + " Sekunden, ganz von selbst." }
	Column { width: parent.width; spacing: 10
		Repeater { model: d.alle ? d.v.schritte?.length ?? 0 : d.haengt && !d.fertigHier ? 1 : 0
			Row { id: r; required property int index; readonly property var s: (d.alle ? d.v.schritte?.[index] : d.haengt) ?? {}; width: parent.width; spacing: 12
				Schrift { width: 22; topPadding: 9; horizontalAlignment: Text.AlignHCenter; font.weight: Font.Bold; text: ({ ok: "✓", fehler: "⚠", laeuft: "…", offen: "·" })[r.s.zustand] ?? "·"; color: ({ ok: Stil.gut, fehler: Stil.fehler, laeuft: Stil.warte })[r.s.zustand] ?? Stil.textLeise }
				Zeile { width: parent.width - 34; titel: r.s.name ?? ""; hilfe: [r.s.text, r.s.schritt].filter(x => x).join(" "); opacity: r.s.zustand === "offen" ? 0.6 : 1
					Knopf { visible: !!r.s.knopf && r.s.knopf.aktion !== "erneut"; haupt: true; text: r.s.knopf?.name ?? ""; enabled: !d.v.arbeitet; onGeklickt: { const k = r.s.knopf; if (k.aktion === "eingabe_schluessel") d.schluessel = true; else if (k.aktion === "eingabe_rechner") d.rechner = true; else Prog.druecke(k) } } } } } }
	Feld { id: name; visible: d.rechner; width: parent.width; titel: "Name des Rechners, von dem die Spiele kommen"; text: d.v.rechner ?? ""; onFertig: Prog.tun("rechner_setzen", { rechner: text }) }
	Knopf { visible: d.rechner; text: "Namen übernehmen"; onGeklickt: Prog.tun("rechner_setzen", { rechner: name.text }) }
	Feld { id: einmal; visible: d.schluessel; width: parent.width; mehrzeilig: true; hoehe: 130; einfuegen: false; titel: "Die ganze Nachricht mit der Einladung"; onFertig: d.verbinde() }
	Row { visible: d.schluessel; spacing: 10
		Knopf { haupt: true; enabled: !d.v.arbeitet; text: Texte.einfuegen; onGeklickt: einmal.hole() }
		Knopf { haupt: true; enabled: !d.v.arbeitet; text: "Verbinden"; onGeklickt: { if (einmal.text === "") einmal.hole(); d.verbinde() } } }
	Schrift { visible: !!d.antwort; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: d.antwort ? Texte.warnzeichen + d.antwort.text + " " + (d.antwort.schritt ?? "") : "" }
	knoepfe: [ Knopf { visible: !!d.v.zurueck_moeglich && !d.schluessel; text: "Zurück in mein Netz"; onGeklickt: Prog.tun("zurueck_wechseln") },
		Knopf { visible: d.stockt && d.v.lage !== "getrennt"; text: d.einzelheiten ? "Weniger" : "Einzelheiten"; onGeklickt: d.einzelheiten = !d.einzelheiten },
		Knopf { visible: d.drin && !d.schluessel && !d.v.arbeitet; text: "Abmelden"; onGeklickt: Prog.frageNach("Von Nehe.net abmelden?", "Installierte Spiele bleiben und lassen sich weiter spielen. Zum Wiederkommen brauchst du eine neue Einladung.", "Abmelden", () => Prog.tun("abmelden"), true) },
		Knopf { visible: !d.drin && !d.schluessel && d.v.lage !== "hauptrechner"; text: "Mit Einladung beitreten"; onGeklickt: d.schluessel = true },
		Knopf { visible: d.stockt; text: d.v.arbeitet ? "Prüft …" : "Erneut versuchen"; enabled: !d.v.arbeitet; onGeklickt: Prog.tun("erneut") },
		Knopf { visible: !d.schluessel && (d.v.lage !== "verbunden" || !!d.v.beigetreten); text: "OK"; haupt: true; onGeklickt: d.geschlossen() } ]
}
