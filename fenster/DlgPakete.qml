import QtQuick
// Dem Rechner fehlt etwas, ohne das ein Spiel nicht startet. Ein Klick installiert es, das Passwort fragt das System ab.
Dialogfeld {
	id: d
	readonly property var f: Prog.dialogDaten
	property bool laeuft
	property string fehler
	titel: "Es fehlt noch etwas"; breite: 600
	function spiele(trotzdem) { Prog.tun("spielen", { spiel: f.spiel, trotzdem: trotzdem }); geschlossen() }
	Schrift { width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: d.f.text ?? "" }
	Schrift { width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; text: d.laeuft ? "Wird installiert … Das Passwortfenster kann hinter anderen Fenstern liegen." : "Das System fragt nach deinem Passwort, danach startet das Spiel." }
	Schrift { visible: d.fehler !== ""; width: parent.width; wrapMode: Text.Wrap; color: Stil.fehler; text: Texte.warnzeichen + d.fehler }
	knoepfe: [ Knopf { text: Texte.abbrechen; onGeklickt: d.geschlossen() },
		Knopf { visible: !d.laeuft; text: "Trotzdem starten"; onGeklickt: d.spiele(true) },
		Knopf { haupt: true; enabled: !d.laeuft; text: d.laeuft ? "Installiert …" : "Jetzt installieren"
			onGeklickt: { d.laeuft = true; d.fehler = ""; Prog.tun("pakete_installieren", {}, a => { if (!d) return; d.laeuft = false; if (a.ok) d.spiele(false); else d.fehler = a.text + " " + (a.schritt ?? "") }) } } ]
}
