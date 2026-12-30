import QtQuick
// Nur fuer den Besitzer: was auf beiden Rechnern Platz braucht und was davon weg kann.
Dialogfeld {
	id: d
	property var s: null
	property string fehler
	readonly property var gepackt: Prog.besitzer.bereich?.spiele ?? []
	titel: "Speicher"; breite: 900
	function hole(neu) { Prog.tun("speicher", { neu: !!neu }, a => { if (a.ok) { d.s = a.speicher; d.fehler = "" } else d.fehler = a.text; if (a.ok && a.speicher.laeuft) nochmal.restart() }) }
	function weg(name, was, titel, text) { Prog.frageNach(titel, text + " Rückgängig machen lässt es sich nicht.", "Löschen", () => Prog.tun("speicher_loeschen", { name: name, was: was }, a => { if (a.ok) Prog.zeige("speicher"); else Prog.zeige("hinweis", a) }), true) }
	function summe(l) { return (l ?? []).reduce((n, x) => n + x.groesse, 0) }
	function teile(l) { return (l ?? []).filter(x => x.groesse > 5e7).map(x => x.name + " " + Texte.menge(x.groesse)).join(" · ") }
	readonly property var warum: ({ testbilder: "Gelöscht werden nur die Bilder der Tests.", zwischen: "Unreal legt sie beim nächsten Bauen und Starten neu an, das dauert dann länger.", ablage: "Gelöscht werden Protokolle, Testbilder und Arbeitskopien der Werkbank." })
	Component.onCompleted: hole(false)
	Timer { id: nochmal; interval: 700; onTriggered: d.hole(false) }
	component Kopf: Schrift { font { pixelSize: Stil.gross; weight: Font.DemiBold } }
	Schrift { visible: d.fehler !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: Texte.warnzeichen + d.fehler }
	Zeile { titel: "Dieser Rechner"; hilfe: !d.s ? "Sieht nach …" : (d.s.frei !== null ? Texte.menge(d.s.frei) + " von " + Texte.menge(d.s.gesamt) + " frei" : "") + (d.s.laeuft ? " · misst noch …" : "")
		Knopf { text: "Neu messen"; enabled: !!d.s && !d.s.laeuft; onGeklickt: d.hole(true) } }
	Repeater { model: d.s?.projekte?.length ?? 0
		Zeile { id: eintrag; required property int index; readonly property var p: d.s?.projekte?.[index] ?? ({})
			titel: (p.name ?? "").replace("!", "") + "  " + Texte.menge(p.groesse); hilfe: p.art === "werkzeug" ? "Werkzeug, bleibt" : (p.weg?.length ?? 0) ? "Kann weg: " + p.weg.map(w => w.name + " " + Texte.menge(w.groesse)).join(" · ") : "Nichts zu löschen"
			Repeater { model: eintrag.p?.weg?.length ?? 0
				Knopf { id: kn; required property int index; readonly property var w: eintrag.p?.weg?.[index] ?? ({}); text: kn.w?.was === "ablage" ? "Leeren" : kn.w?.name ?? ""; onGeklickt: d.weg(eintrag.p.name, kn.w.was, kn.w.name + " löschen?", (kn.w.was === "ablage" ? "" : eintrag.p.name + ": ") + d.warum[kn.w.was] + " Frei werden rund " + Texte.menge(kn.w.groesse) + ".") } } } }
	Schrift { visible: d.gepackt.length > 0; width: parent.width; wrapMode: Text.Wrap; font.pixelSize: Stil.klein; color: Stil.textLeise; text: "Gepackte Fassungen löschst du beim Spiel unter „Verteilen“." }
	Kopf { text: "Zweiter Rechner" }
	Schrift { visible: !!d.s && (!d.s.drueben || !d.s.drueben.da); width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; text: d.s?.drueben?.text ?? "Sieht nach …" }
	Zeile { visible: !!d.s?.drueben?.da; titel: "Löschbar  " + Texte.menge(d.summe(d.s?.drueben?.loeschbar)); hilfe: d.teile(d.s?.drueben?.loeschbar) + "\nKommt bei Bedarf von selbst wieder. Frei: " + Texte.menge(d.s?.drueben?.frei)
		Knopf { text: "Leeren"; enabled: d.summe(d.s?.drueben?.loeschbar) > 5e7; onGeklickt: d.weg("drueben", "loeschbar", "„Löschbar“ leeren?", "Auf dem zweiten Rechner verschwinden die Kopien der Spiele, Protokolle, Versuche und der Zwischenspeicher. Die Werkbank bringt hin, was er wieder braucht.") } }
	Zeile { visible: !!d.s?.drueben?.da; titel: "Werkzeuge  " + Texte.menge(d.summe(d.s?.drueben?.werkzeuge)); hilfe: d.teile(d.s?.drueben?.werkzeuge) + "\nBleiben, sie kommen nicht von selbst zurück." }
}
