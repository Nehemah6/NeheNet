import QtQuick
// Liest und schreibt die Zwischenablage. Mit achten: true meldet es jede neue Einladung oder jeden neuen Schluessel, solange das Fenster vorn ist.
Item {
	id: z
	property bool achten: false
	property string zuletzt
	signal gefunden(string text)
	visible: false
	function lies() { ein.clear(); ein.paste(); const t = ein.text; ein.clear(); return t }
	function schreib(t) { ein.text = t; ein.selectAll(); ein.copy(); ein.clear(); zuletzt = t }
	function sieh() { const t = lies(); if (t !== zuletzt) { zuletzt = t; if (t.includes("tskey-")) gefunden(t) } }
	TextEdit { id: ein; textFormat: TextEdit.PlainText }
	Timer { running: z.achten && Qt.application.state === Qt.ApplicationActive; interval: 900; repeat: true; triggeredOnStart: true; onTriggered: z.sieh() }
}
