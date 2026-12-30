pragma Singleton
import QtQuick
// Alles zum Aussehen an einer Stelle: Schwarz, Stahl und Blutrot. Farben, Groessen, Schrift, Abstaende.
QtObject {
	// Farben
	readonly property color blutHell: "#b3121a"
	readonly property color blutDunkel: "#5c0509"
	readonly property color akzent: "#c4161f"
	readonly property color stahlHell: "#e3e6ea"
	readonly property color stahlMittel: "#8d949e"
	readonly property color stahlDunkel: "#5d636c"
	readonly property color grund: "#070708"
	readonly property color leiste: "#b8060607"       // laesst das Hintergrundbild durch
	// Schleier ueber dem Hintergrundbild, siehe Hintergrund.qml: hoeher = dunkler
	readonly property var schleierSpiel: [0.25, 0.05, 0.7, 0.94, 1]
	readonly property var schleierArbeit: [0.35, 0.7, 0.8, 0.86, 0.9]
	readonly property color flaeche: "#0f1114"        // Dialoge
	readonly property color plattenOben: "#24272d"    // Knoepfe, Kacheln: Verlauf von oben nach unten
	readonly property color plattenUnten: "#0b0c0e"
	readonly property color feld: "#060607"
	readonly property color linie: "#5d636c"
	readonly property color text: "#f4f1ec"
	readonly property color textLeise: "#b4b7bc"
	readonly property color gut: "#6fce7f"
	readonly property color warte: "#f0c65a"
	readonly property color achtung: "#f0a04a"
	readonly property color fehler: "#ff8a7a"         // immer zusammen mit dem Warnzeichen, Rot ist sonst Schmuck
	// Kopfzeile oben rechts: Zahnrad, Verbindungsanzeige, Umschalter
	readonly property int kopfHoehe: 52
	readonly property int zahnradSymbol: 38           // Schriftgroesse des Zeichens, sichtbar sind etwa drei Viertel
	readonly property int neustartSymbol: 34          // sichtbar so gross wie das Zahnrad
	readonly property int randStaerke: 2
	readonly property color randFarbe: "#8d949e"      // Helligkeit der Umrandung, fuer alle gleich
	// Tutorial
	readonly property int tutorialBreit: 410
	readonly property color tutorialDunkel: "#d9040405"
	// Schrift
	readonly property string schrift: "Noto Sans"
	readonly property string schriftFest: "monospace"
	readonly property int klein: 14
	readonly property int normal: 15
	readonly property int gross: 20
	readonly property int titel: 62
	// Bewegung
	readonly property bool effekte: true              // Schein, Blenden; false = alles ruhig
	property bool lebt: true                          // stellt Haupt.qml ein: nur vorn und ohne laufendes Spiel bewegt sich etwas von selbst
	// Masse
	readonly property int abstand: 12
	readonly property int rand: 30
	readonly property int schnitt: 11                 // abgeschraegte Ecken
	readonly property int knopf: 42
	readonly property int hauptknopfBreit: 274
	readonly property int hauptknopfHoch: 90
	property int leisteBreit: leisteNormal            // stellt Haupt.qml ein, der Trennbalken laesst sich ziehen
	readonly property int leisteNormal: 230
	readonly property int leisteMin: 215
	readonly property int trennerGriff: 20            // so breit laesst sich der Trennbalken greifen, mittig auf der Linie
	readonly property real leisteAnteil: 1 / 4        // hoechstens so viel vom Fenster
	readonly property int seiteMin: 860               // so viel braucht die rechte Seite mindestens
	// Mitwachsen: Auf grossen Fenstern werden Schrift und Knoepfe groesser, aber langsamer als das Fenster
	readonly property int grundBreite: 1280
	readonly property int grundHoehe: 800
	readonly property real wachstum: 0.55             // 0 = nie, 1 = genau wie das Fenster
	function faktor(b, h) { const x = Math.min(b / grundBreite, h / grundHoehe); return x <= 1 ? Math.max(0.8, x) : 1 + (x - 1) * wachstum }
}
