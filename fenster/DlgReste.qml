import QtQuick
Dialogfeld {
	id: d
	titel: "Reste des alten Installierers"
	readonly property var r: Prog.stand?.reste ?? []
	Schrift { width: parent.width; wrapMode: Text.Wrap; text: "Das hier wird entfernt. Deine Spielstände bleiben." }
	Repeater { model: d.r.length; Zeile { required property int index; readonly property var e: d.r[index] ?? {}; titel: e.text ?? ""; hilfe: (e.pfad ?? "") + (e.groesse ? ", " + Texte.menge(e.groesse) : "") + (e.passwort ? ", braucht dein Passwort" : "") } }
	knoepfe: [ Knopf { text: "Später"; onGeklickt: d.geschlossen() }, Knopf { gefahr: true; enabled: d.r.length > 0; text: "Entfernen"; onGeklickt: { const ids = d.r.map(x => x.id); d.geschlossen(); Prog.tun("reste_entfernen", { ids: ids }) } } ]
}
