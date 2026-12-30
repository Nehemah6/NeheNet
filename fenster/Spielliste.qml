import QtQuick
Rectangle {
	id: l
	property string gewaehlt
	property bool entwickler: false
	readonly property var eintraege: entwickler ? Prog.spiele : Prog.spiele.filter(s => s.quelle !== "projekt" && s.quelle !== "app" && s.oeffentlich !== false)   // Spielseite: nur Freigegebenes, auch beim Besitzer
	signal waehle(string id)
	readonly property bool rollt: liste.contentHeight > liste.height + 1
	property int zieht: -1                        // Eintrag, der gerade gezogen wird, und wo er hinkaeme
	property int ziel: -1
	// Platz fuer die Mitte y des gezogenen Eintrags, getauscht wird ab halber Ueberdeckung; Apps ohne Spiel bleiben unter sich
	function platz(von, y) { const app = eintraege[von]?.quelle === "app"; let n = 0
		for (let i = 0; i < eintraege.length; i++) { if (i === von) continue
			const a = eintraege[i].quelle === "app", d = liste.itemAtIndex(i)
			if (a !== app ? app : d ? d.y + d.height / 2 + (i < von ? 32 : -32) < y : i < von) n++ }
		return n }
	function ordne(von, nach) { const ids = eintraege.map(s => s.id), ich = ids.splice(von, 1)[0]; ids.splice(nach, 0, ich)
		waehle(gewaehlt)
		const neu = ids.map(k => eintraege.find(s => s.id === k)); Prog.stand = Object.assign({}, Prog.stand, { spiele: Prog.spiele.map(s => ids.includes(s.id) ? neu.shift() : s) })   // gleich zeigen, nicht erst nach der Antwort
		Prog.tun("spiele_ordnen", { ordnung: ids }) }
	color: Stil.leiste
	Rectangle { anchors.right: parent.right; width: 2; height: parent.height; color: Stil.linie }
	Stahlschrift { x: 24; y: 18; text: "Nehe.net"; groesse: 27 }
	Rectangle { x: 22; y: 60; width: parent.width - 44; height: 3; color: Stil.akzent }
	ListView { id: liste; anchors { fill: parent; topMargin: 82; leftMargin: 10; rightMargin: l.rollt ? 12 : 3; bottomMargin: 80 } clip: true; spacing: 6; model: l.eintraege.length; boundsBehavior: Flickable.StopAtBounds
		cacheBuffer: 20000      // alle Eintraege bleiben bestehen, sonst risse das Ziehen ab, wenn der gezogene aus dem Bild rollt
		property real gerollt: 0      // seit Beginn des Ziehens
		property real zugY: 0         // Oberkante des gezogenen Eintrags im Inhalt
		Rollbalken { ziel: liste }
		Timer { running: l.zieht >= 0; repeat: true; interval: 16      // am Rand rollt die Liste beim Ziehen mit
			onTriggered: { const o = liste.zugY - liste.contentY, max = Math.max(0, liste.contentHeight - liste.height), n = Math.max(0, Math.min(max, liste.contentY + (o < 24 ? -7 : o + 64 > liste.height - 24 ? 7 : 0)))
				if (n !== liste.contentY) { liste.gerollt += n - liste.contentY; liste.contentY = n } } }
		delegate: Item { id: e
			required property int index
			readonly property var s: l.eintraege[index] ?? {}
			readonly property bool an: s.id === l.gewaehlt
			readonly property bool fehlt: !l.entwickler && Prog.fehltHier(s)
			readonly property bool trenner: s.quelle === "app" && index > 0 && l.eintraege[index - 1].quelle !== "app"
			readonly property int oben: trenner ? 18 : 0
			width: liste.width - 8; height: 64 + oben; z: maus.drag.active ? 10 : 0
			activeFocusOnTab: true; Accessible.role: Accessible.ListItem; Accessible.name: (s.name ?? "") + ", " + zust.text
			Keys.onReturnPressed: l.waehle(s.id); Keys.onSpacePressed: l.waehle(s.id)
			Rectangle { visible: e.trenner; x: 12; y: 6; width: parent.width - 24; height: 1; color: Stil.linie }
			// Beim Ziehen ruecken die anderen auf und machen die Luecke frei
			readonly property int ruecken: l.zieht < 0 || index === l.zieht ? 0 : index > l.zieht && index <= l.ziel ? -70 : index < l.zieht && index >= l.ziel ? 70 : 0
			Item { id: platte; y: e.oben + e.ruecken; width: e.width; height: 64; opacity: maus.drag.active ? 0.85 : 1
				Behavior on y { enabled: l.zieht >= 0 && !maus.drag.active; NumberAnimation { duration: 120 } }
				// Wo der gezogene Eintrag wirklich steht: mit dem Gerollten und nie ueber die Liste hinaus
				readonly property real steht: maus.drag.active ? Math.max(-e.y, Math.min(liste.contentHeight - e.y - 64, y + liste.gerollt)) : y
				transform: Translate { y: platte.steht - platte.y }
				onStehtChanged: if (maus.drag.active) { l.zieht = e.index; liste.zugY = e.y + steht; l.ziel = l.platz(e.index, e.y + steht + 32) }
				readonly property bool drauf: maus.containsMouse
				Glut { an: platte.drauf }
				Kante { anchors.fill: parent; opacity: e.an || platte.drauf || e.activeFocus ? 1 : 0; visible: opacity > 0; Behavior on opacity { NumberAnimation { duration: 140 } }
					property real hell: maus.pressed ? 0.8 : platte.drauf ? 1.35 : 1; Behavior on hell { NumberAnimation { duration: 140 } }
					rand: e.activeFocus ? "white" : platte.drauf ? Stil.stahlHell : e.an ? Stil.akzent : Stil.stahlDunkel; oben: Qt.lighter(e.an ? "#3a0c10" : Stil.plattenOben, hell); unten: Qt.lighter(e.an ? "#1c0507" : Stil.plattenUnten, hell) }
				Symbol { x: 12; anchors.verticalCenter: parent.verticalCenter; bild: e.s.symbol ?? ""; name: e.s.name ?? ""; grau: e.fehlt }
				Schrift { x: 66; y: 11; width: parent.width - 74; elide: Text.ElideRight; text: e.s.name ?? ""; color: e.fehlt ? Stil.textLeise : Stil.text; opacity: e.fehlt ? 0.7 : 1; font { weight: Font.Bold; pixelSize: 15 } }
				Schrift { id: zust; x: 66; y: 34; width: parent.width - 74; elide: Text.ElideRight; font.pixelSize: Stil.klein - 1; color: ["fehler", "platte_fehlt"].includes(e.s.zustand) && !l.entwickler ? Stil.fehler : Stil.textLeise
					text: l.entwickler ? (e.s.quelle === "app" ? "Werkzeug" : e.s.quelle === "paketordner" ? Texte.nummer(e.s.version_gepackt, e.s.fassung_gepackt, true) + " gepackt" : e.s.quelle === "projekt" ? "nicht gepackt" : Texte.zustaende[e.s.zustand] ?? "")
						: (["fehler", "platte_fehlt"].includes(e.s.zustand) ? Texte.warnzeichen : "") + (Texte.zustaende[e.s.zustand] ?? "") + (e.s.fortschritt?.anteil > 0 ? ", " + Math.floor(e.s.fortschritt.anteil * 100) + " %" : "") }
				MouseArea { id: maus; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; drag { target: platte; axis: Drag.YAxis; threshold: 12 } preventStealing: true
					function zurueck() { l.zieht = -1; l.ziel = -1; liste.gerollt = 0; platte.y = Qt.binding(() => e.oben + e.ruecken) }
					onClicked: l.waehle(e.s.id)
					onReleased: { const von = l.zieht, nach = l.ziel; zurueck(); if (von >= 0 && nach !== von) l.ordne(von, nach) }
					onCanceled: zurueck() } } } }
}
