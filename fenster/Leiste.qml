import QtQuick
import Qt.labs.platform as P
// Symbol in der Leiste, solange nur noch ein Spiel laeuft und das Fenster zu ist.
P.SystemTrayIcon { signal holen(); signal ende(); tooltip: "Nehe.net läuft, bis das Spiel zu ist"; icon.source: Qt.resolvedUrl("symbol.svg"); onActivated: holen()
	menu: P.Menu { P.MenuItem { text: "Nehe.net öffnen"; onTriggered: holen() } P.MenuItem { text: "Beenden und trennen"; onTriggered: ende() } } }
