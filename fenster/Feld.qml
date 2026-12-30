import QtQuick
// Textfeld mit "Kopieren" und/oder "Einfuegen", damit alles ueber Discord geht. geheim: verdeckt mit "Zeigen".
Column {
	id: f
	property string titel
	property alias text: ein.text
	property bool geheim: false
	property bool nurLesen: false
	property bool mehrzeilig: false
	property int hoehe: 190                   // nur mehrzeilig
	property bool kopieren: nurLesen
	property bool einfuegen: !nurLesen
	property bool offen: false
	signal fertig()
	spacing: 6
	function hole() { ein.selectAll(); ein.paste() }
	Schrift { text: f.titel; visible: text !== ""; font.pixelSize: Stil.klein; color: Stil.textLeise }
	Row { spacing: 8; width: parent.width
		Rectangle { id: rahmen
			width: parent.width - (knoepfe.width > 0 ? knoepfe.width + 8 : 0); height: f.mehrzeilig ? f.hoehe : Stil.knopf; color: Stil.feld; clip: true
			border { width: ein.activeFocus ? 2 : 1; color: ein.activeFocus ? "white" : Stil.linie }
			Flickable { id: rolle; anchors { fill: parent; margins: 10 } contentWidth: width; contentHeight: ein.implicitHeight; interactive: f.mehrzeilig
				Rollbalken { ziel: rolle; visible: f.mehrzeilig && weg > 1 }
				TextEdit { id: ein; width: rolle.width - (f.mehrzeilig ? 14 : 0); readOnly: f.nurLesen; selectByMouse: true; activeFocusOnTab: true; textFormat: TextEdit.PlainText
					color: f.geheim && !f.offen ? "transparent" : Stil.text; selectionColor: Stil.akzent; wrapMode: f.mehrzeilig ? TextEdit.Wrap : TextEdit.NoWrap
					font { family: f.mehrzeilig ? Stil.schriftFest : Stil.schrift; pixelSize: f.mehrzeilig ? Stil.klein : Stil.normal }
					Accessible.name: f.titel; Accessible.passwordEdit: f.geheim
					Keys.onReturnPressed: e => { if (f.mehrzeilig) e.accepted = false; else f.fertig() } } }
			Schrift { visible: f.geheim && !f.offen; anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter } text: "•".repeat(Math.min(32, ein.length)) } }
		Row { id: knoepfe; spacing: 8
			Knopf { visible: f.geheim; text: f.offen ? Texte.verbergen : Texte.zeigen; onGeklickt: f.offen = !f.offen }
			Knopf { visible: f.einfuegen; text: Texte.einfuegen; onGeklickt: f.hole() }
			Knopf { id: kop; visible: f.kopieren; property bool eben: false; text: eben ? Texte.kopiert : Texte.kopieren
				onGeklickt: { ein.selectAll(); ein.copy(); ein.deselect(); eben = true; zurueck.restart() } Timer { id: zurueck; interval: 1600; onTriggered: kop.eben = false } } } }
}
