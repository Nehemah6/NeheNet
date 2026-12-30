pragma Singleton
import QtQuick
// Alle festen Texte des Fensters. Meldungen zu Verbindung und Laden kommen fertig aus der Technik.
QtObject {
	readonly property string warnzeichen: "⚠ "
	// Ein kurzer Satz je Schritt im Tutorial
	readonly property var tutorial: ({
		nachricht: "Kopiere die ganze Nachricht aus Discord. Nehe.net erkennt sie dann von selbst.",
		verbinden: "Das wird eure private Leitung, sonst kommt niemand hinein. Dein System fragt gleich nach deinem Passwort.",
		arbeitet: "Gib dein Passwort ein, wenn dein System danach fragt. Dann kurz warten.",
		unbekannt: "Die Leitung steht. Sag in Discord Bescheid, dann wirst du freigeschaltet. Hier geht es von selbst weiter.",
		aus: "Alles ist richtig, nur der andere Rechner ist gerade aus. Es geht von selbst weiter.",
		warte: "Einen Moment, die Verbindung wird geprüft …",
		installieren: "Hier lädst du das Spiel herunter. Danach steht an derselben Stelle „Spielen“.",
		passwort: "Von diesem Rechner kommen die Spiele. Lege ein Passwort fest, damit nur du sie freigeben kannst.",
		leitung_hier: "Damit die anderen dich erreichen, solange Nehe.net offen ist. Dein System fragt nach deinem Passwort.",
		regel: "Diese Regel lässt andere nur an Nehe.net und Koop heran, an nichts sonst. Ersetze damit den ganzen Text auf der Seite und speichere. Steht sie schon dort, klicke gleich auf „Ist gespeichert“.",
		regel_neu: "Dieser Rechner hat eine neue Adresse. Ersetze die Regel auf der Seite durch die neue und speichere.",
		einladen: "Alles bereit. Zum Einladen schickst du eine fertige Nachricht über Discord."
	})
	readonly property string kopieren: "Kopieren"
	readonly property string kopiert: "Kopiert"
	readonly property string einfuegen: "Einfügen"
	readonly property string zeigen: "Zeigen"
	readonly property string verbergen: "Verbergen"
	readonly property string schliessen: "Schließen"
	readonly property string abbrechen: "Abbrechen"
	readonly property string keineAntwort: "Nehe.net antwortet nicht. Bitte das Fenster schließen und neu öffnen."
	readonly property string wasIstNeu: "Was ist neu"
	readonly property string wozu: "Wozu"
	readonly property string keineSpiele: "Noch keine Spiele"
	readonly property string keineSpieleHilfe: "Sobald du verbunden und freigeschaltet bist, stehen sie hier."
	readonly property string nichtsFrei: "Noch nichts freigegeben"
	readonly property string nichtsFreiHilfe: "Hier steht ein Spiel, sobald du es auf der Entwicklerseite freigibst."
	readonly property string nurFuerMich: "nur für dich"
	readonly property var lagen: ({ verbinde: "Verbinde …", verbunden: "Verbunden", unbekannt: "Nicht freigeschaltet", falsches_netz: "Falsches Netz", rechner_aus: "Rechner ist aus", getrennt: "Nicht verbunden", hauptrechner: "Hauptrechner" })
	readonly property var arbeiten: ({ pruefen: "Prüft", laden: "Lädt", entpacken: "Entpackt", tauschen: "Richtet ein", kopieren: "Kopiert", vergleichen: "Vergleicht", loeschen: "Räumt auf" })
	readonly property var zustaende: ({ neu: "Nicht installiert", wartet: "Wartet", laedt: "Lädt", angehalten: "Angehalten", update: "Update bereit", bereit: "Bereit", laeuft: "Läuft", prueft: "Prüft", verlegt: "Zieht um", entfernt: "Wird entfernt", platte_fehlt: "Platte fehlt", fehler: "Problem", nur_editoren: "Nur Editoren", app: "Werkzeug" })
	readonly property var monate: ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]

	// Version des Spiels, ohne sie das Packdatum
	function nummer(version, f, kurz) { if (version) return version; const m = /^(\d{4})(\d\d)(\d\d)/.exec(f ?? ""); return kurz && m ? Number(m[3]) + "." + Number(m[2]) + "." : (m ? "Fassung vom " : "") + fassung(f) }
	function menge(b) { if (b === null || b === undefined) return "?"; const k = b >= 1e9 ? [b / 1e9, 1, "GB"] : b >= 1e6 ? [b / 1e6, 0, "MB"] : [Math.ceil(b / 1e3), 0, "KB"]; return k[0].toFixed(k[1]).replace(".", ",") + " " + k[2] }
	function tempo(b) { return (b / 1e6).toFixed(1).replace(".", ",") + " MB/s" }
	function rest(s) { return s < 60 ? "noch unter 1 Minute" : s < 3600 ? "noch " + Math.round(s / 60) + (Math.round(s / 60) === 1 ? " Minute" : " Minuten") : "noch " + Math.floor(s / 3600) + " Std. " + Math.round(s % 3600 / 60) + " Min." }
	function dauer(s) { return s < 60 ? "unter 1 Minute" : s < 3600 ? Math.floor(s / 60) + (s < 120 ? " Minute" : " Minuten") : Math.floor(s / 3600) + " Std. " + Math.floor(s % 3600 / 60) + " Min." }
	function fassung(f) { const m = /^(\d{4})(\d\d)(\d\d)(\d\d)(\d\d)$/.exec(f ?? ""); return m ? Number(m[3]) + ". " + monate[Number(m[2]) - 1] + ", " + m[4] + ":" + m[5] : (f ?? "keine") }
}
