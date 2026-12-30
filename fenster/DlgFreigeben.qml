import QtQuick
Dialogfeld {
	id: d
	readonly property var s: Prog.besitzer.bereich?.spiele?.find(x => x.id === Prog.dialogDaten.spiel) ?? {}
	titel: (s.name ?? "") + " freigeben?"
	Schrift { width: parent.width; wrapMode: Text.Wrap; lineHeight: 1.2; text: "Alle, die das Spiel sehen dürfen, bekommen " + Texte.nummer(d.s.version, d.s.gepackt) + ". Zu laden sind " + Texte.menge(d.s.freigegeben ? d.s.laden_update : d.s.laden_neu) + "." }
	Zeile { visible: !!Prog.besitzer.hier && Prog.besitzer.bereich?.dienst?.laeuft === false; titel: "Bereitstellen ist aus"; hilfe: "Freigeben geht, aber noch kann niemand laden."; hilfeFarbe: Stil.achtung; Knopf { text: "Einschalten"; onGeklickt: Prog.tun("dienst_einschalten") } }
	Feld { id: neu; width: parent.width; mehrzeilig: true; einfuegen: false; titel: Texte.wasIstNeu; Component.onCompleted: text = d.s.neu ?? "" }
	knoepfe: [ Knopf { text: Texte.abbrechen; onGeklickt: Prog.zeige("besitzer") }, Knopf { haupt: true; text: "Freigeben"; onGeklickt: Prog.tun("freigeben", { spiel: d.s.id, fassung: d.s.gepackt, neu: neu.text }, a => Prog.zeige(a.ok ? "besitzer" : "hinweis", a)) } ]
}
