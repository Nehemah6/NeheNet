import QtQuick
// Loeschen eines gepackten Spiels: nur das Gepackte oder alles auf einmal. Das Projekt bleibt immer.
Dialogfeld {
	id: d
	readonly property var v: Prog.besitzer.bereich?.spiele?.find(x => x.id === Prog.dialogDaten.spiel) ?? null
	readonly property bool gleich: !!v && v.gepackt === v.freigegeben
	property string fehler
	titel: (v?.name ?? "") + " löschen"
	function los(aktion, daten) { fehler = ""; Prog.tun(aktion, daten, a => { if (!d) return; if (a.ok) d.geschlossen(); else d.fehler = a.text + " " + (a.schritt ?? "") }) }
	Schrift { width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; text: "Dein Projekt bleibt in jedem Fall, neu packen geht jederzeit. Rückgängig machen lässt sich das Löschen nicht." }
	Zeile { visible: !!d.v && (!d.gleich || d.v.paketordner); titel: d.gleich ? "Nur den Paketordner im Projekt" : "Nur das neu Gepackte"
		hilfe: d.gleich ? "Schafft Platz. Freunde können das Spiel weiter laden." : d.v?.freigegeben ? "Die freigegebene Fassung " + Texte.nummer(d.v.version_frei, d.v.freigegeben) + " bleibt." : "Es ist noch nicht freigegeben, bei Freunden ändert sich nichts."
		Knopf { text: "Löschen"; onGeklickt: d.los("gepackt_loeschen", { spiel: d.v.id, fassung: d.v.gepackt }) } }
	Zeile { visible: !!d.v; titel: "Ganz löschen"
		hilfe: "Freigabe, alles Gepackte und das hier installierte Spiel. Freunde sehen es nicht mehr, was sie schon installiert haben, bleibt spielbar. Spielstände bleiben."
		Knopf { gefahr: true; text: "Ganz löschen"; onGeklickt: d.los("spiel_loeschen", { spiel: d.v.id }) } }
	Schrift { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: d.fehler ? Texte.warnzeichen + d.fehler : "" }
	knoepfe: [ Knopf { text: Texte.abbrechen; onGeklickt: d.geschlossen() } ]
}
