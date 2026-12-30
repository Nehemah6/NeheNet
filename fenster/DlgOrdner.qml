import QtQuick
import QtQuick.Dialogs
// zweck: installieren, verlegen (ein Spiel) oder games (alle)
Dialogfeld {
	id: d
	readonly property string zweck: Prog.dialogDaten.zweck ?? "installieren"
	readonly property var s: Prog.spiele.find(x => x.id === Prog.dialogDaten.spiel) ?? null
	property string pfad: Prog.stand?.ordner?.games ?? ""
	property bool eigener: false
	property var pr: null
	titel: zweck === "installieren" ? (s?.name ?? "") + " installieren" : zweck === "games" ? "Alle Spiele verlegen" : (s?.name ?? "") + " verlegen"
	function pruefe() { const o = { pfad: pfad }; if (s) o.spiel = s.id; Prog.tun("ordner_pruefen", o, a => d.pr = a) }
	function los() { const o = zweck === "installieren" ? (eigener ? { spiel: s.id, ordner: pfad } : { spiel: s.id }) : zweck === "games" ? { ordner: pfad } : { spiel: s.id, ordner: pfad }
		Prog.tun(zweck === "games" ? "games_verlegen" : zweck, o, a => { if (a.ok) d.geschlossen(); else d.pr = a }) }
	Component.onCompleted: pruefe()
	Zeile { titel: "Ordner"; hilfe: d.pfad; Knopf { text: "Neuer Ordner"; onGeklickt: neu.offen = !neu.offen } Knopf { text: "Anderen Ordner wählen"; onGeklickt: wahl.open() } }
	OrdnerNeu { id: neu; width: parent.width; pfad: d.pfad; eltern: d.pfad; onAngelegt: p => { d.pfad = p; d.eigener = true; d.pr = null; d.pruefe() } }
	Schrift { width: parent.width; wrapMode: Text.Wrap; color: !d.pr || (d.pr.ok && d.pr.reicht) ? Stil.textLeise : Stil.fehler
		text: (!d.pr || (d.pr.ok && d.pr.reicht) ? "" : Texte.warnzeichen) + (!d.pr ? "Prüft den Platz …" : !d.pr.ok ? d.pr.text + " " + (d.pr.schritt ?? "") : "Benötigt " + Texte.menge(d.pr.noetig) + ", frei " + Texte.menge(d.pr.frei) + (d.pr.reicht ? "" : ". Das reicht nicht, bitte eine andere Platte wählen.")) }
	Schrift { visible: d.zweck !== "installieren"; width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; text: "Erst wird kopiert und geprüft, dann das Alte gelöscht. Neu geladen wird nichts." + (d.zweck === "games" ? " Einzeln verlegte Spiele bleiben, wo sie sind." : "") }
	FolderDialog { id: wahl; onAccepted: { d.pfad = decodeURIComponent(selectedFolder.toString().replace(/^file:\/\//, "")); d.eigener = true; d.pr = null; d.pruefe() } }
	knoepfe: [ Knopf { text: Texte.abbrechen; onGeklickt: d.geschlossen() },
		Knopf { haupt: true; enabled: !!d.pr?.ok && !!d.pr.reicht && (d.zweck === "installieren" || d.eigener); text: d.zweck === "installieren" ? "Installieren" : "Verlegen"; onGeklickt: d.los() } ]
}
