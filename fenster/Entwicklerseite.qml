import QtQuick
// Nur fuer den Besitzer: alles Starten, Freunde und Verteilen zu einem Projekt.
Item {
	id: e
	property var s: null
	property bool alleZeigen: false
	readonly property var w: s?.werkstatt ?? null
	readonly property var b: Prog.besitzer.bereich ?? {}
	readonly property var v: b.spiele?.find(x => x.id === s?.id) ?? null
	readonly property var kacheln: (w?.kacheln ?? []).filter(k => alleZeigen || !k.versteckt)
	readonly property int versteckt: (w?.kacheln ?? []).filter(k => k.versteckt).length
	readonly property bool gleich: !!v && v.gepackt === v.freigegeben
	readonly property bool aus: !!Prog.besitzer.hier && b.dienst?.laeuft === false
	readonly property bool regelGut: !Prog.besitzer.hier || (!!Prog.besitzer.regel?.adresse && Prog.besitzer.regel.adresse === Prog.besitzer.regel.bestaetigt)
	Item { id: kopf; width: parent.width; height: Math.max(130, Math.min(190, e.height * 0.235)); clip: true
		Stahlschrift { x: Stil.rand; anchors { bottom: parent.bottom; bottomMargin: 14 } width: parent.width - 60; elide: true; text: e.s?.name ?? ""; groesse: 46; abstand: 2 }
		Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Stil.linie } }
	Flickable { id: oben; anchors { left: parent.left; right: parent.right; top: kopf.bottom; bottom: unten.top; leftMargin: Stil.rand; rightMargin: Stil.rand - 14; topMargin: 20; bottomMargin: 14 } clip: true; contentHeight: teil.height; boundsBehavior: Flickable.StopAtBounds
		Rollbalken { ziel: oben }
		Column { id: teil; width: oben.width - 14; spacing: 14
			Item { width: parent.width; height: 32; Ueberschrift { width: parent.width; text: "Starten" }
				Knopf { visible: e.versteckt > 0; anchors.right: parent.right; height: 25; groesse: Stil.klein; text: e.alleZeigen ? "Ausgeblendete verbergen" : e.versteckt + " ausgeblendet, zeigen"; onGeklickt: e.alleZeigen = !e.alleZeigen } }
			// Beim Ziehen ruecken die anderen gleich zur Seite; gemerkt wird die Reihenfolge erst, wenn die Kachel liegt
			Item { id: feld; width: parent.width; height: Math.max(0, Math.ceil(e.kacheln.length / spalten) * 114 - 16); readonly property int spalten: Math.max(2, Math.floor((width + 16) / 226)); readonly property real breit: Math.floor((width - (spalten - 1) * 16) / spalten)
				property int zieht: -1
				property int ziel: -1
				property bool gleitet: false
				readonly property string ordnung: e.kacheln.map(k => k.id).join(" ")
				onOrdnungChanged: ruhe()
				function ruhe() { gleitet = false; zieht = -1; ziel = -1 }
				function platz(i) { return zieht < 0 || i === zieht ? i : i > zieht && i <= ziel ? i - 1 : i < zieht && i >= ziel ? i + 1 : i }
				function xVon(i) { return i % spalten * (breit + 16) }
				function yVon(i) { return Math.floor(i / spalten) * 114 }
				// Rund um die Luecke ruecken die Kacheln der Reihe zusammen, sie bleibt halb offen
				readonly property bool offen: zieht >= 0 && !liegt.running
				readonly property real eng: Math.round(breit * 0.22)
				function ruecken(i) { return !offen || Math.floor(i / spalten) !== Math.floor(ziel / spalten) || i === ziel ? 0 : i < ziel ? eng : -eng }
				// Umgesprungen wird erst, wenn die Mitte der gezogenen Kachel ueber die Mitte der naechsten geht
				function sucheZiel(mx, my) { const letzte = e.kacheln.length - 1, zeilen = Math.floor(letzte / spalten), mitte = s => xVon(s) + breit / 2
					let ze = Math.floor(ziel / spalten), sp = ziel % spalten; const vorher = ze
					while (ze < zeilen && my > (ze + 1) * 114 + 24) ze++
					while (ze > 0 && my < (ze - 1) * 114 + 74) ze--
					if (ze !== vorher) sp = Math.max(0, Math.min(spalten - 1, Math.floor((mx + 8) / (breit + 16))))
					else { while (sp < spalten - 1 && mx > mitte(sp + 1) - eng) sp++
						while (sp > 0 && mx < mitte(sp - 1) + eng) sp-- }
					ziel = Math.min(letzte, ze * spalten + sp) }
				function merke() { const ids = e.kacheln.map(k => k.id), ich = ids.splice(zieht, 1)[0]; ids.splice(ziel, 0, ich)
					Prog.tun("kacheln_ordnen", { spiel: e.s.id, ordnung: ids.concat(e.w.kacheln.filter(k => !ids.includes(k.id)).map(k => k.id)) }, a => { if (!a.ok) { feld.ruhe(); Prog.zeige("hinweis", a) } }) }
				Timer { id: liegt; interval: 160; onTriggered: if (feld.zieht >= 0 && feld.ziel !== feld.zieht) feld.merke(); else feld.ruhe() }
				// Balken in der Mitte der Luecke: hier landet die Kachel
				Rectangle { visible: feld.offen; readonly property int sp: Math.max(0, feld.ziel) % feld.spalten
					x: feld.xVon(Math.max(0, feld.ziel)) + (feld.breit - width) / 2 + (sp === 0 ? -feld.eng / 2 : sp === feld.spalten - 1 || feld.ziel === e.kacheln.length - 1 ? feld.eng / 2 : 0); y: feld.yVon(Math.max(0, feld.ziel)) + 8; width: 5; height: 82; radius: 2; color: Stil.akzent
					Rectangle { z: -1; anchors { fill: parent; margins: -5 } radius: 7; color: Stil.akzent; opacity: 0.25 } }
				Repeater { model: e.kacheln.length
					Kachel { id: kachel; required property int index; property bool gelegt: false; readonly property int platz: gelegt && feld.zieht === index ? feld.ziel : feld.platz(index)
						d: e.kacheln[index] ?? {}; x: feld.xVon(platz) + (feld.zieht === index ? 0 : feld.ruecken(platz)); y: feld.yVon(platz); width: feld.breit; height: 98; opacity: d.fehlt || d.versteckt ? 0.7 : 1
						Behavior on x { enabled: feld.gleitet && feld.zieht !== kachel.index; NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
						Behavior on y { enabled: feld.gleitet && feld.zieht !== kachel.index; NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
						onGeklickt: { if (d.art === "seite") Prog.zeige(d.id); else if (d.art === "editor" && d.laeuft) Prog.zeige("editor", { spiel: e.s.id, editor: d.editor }); else Prog.tun("kachel_starten", { spiel: e.s.id, kachel: d.id }) }
						onAusblenden: { const aus = e.w.kacheln.filter(k => k.versteckt).map(k => k.id); Prog.tun("kacheln_ordnen", { spiel: e.s.id, aus: d.versteckt ? aus.filter(i => i !== d.id) : aus.concat([d.id]) }) }
						onGezogen: (mx, my) => { if (liegt.running) return; gelegt = false; if (feld.zieht !== index) { feld.ziel = index; feld.zieht = index; feld.gleitet = true }
							feld.sucheZiel(mx, my) }
						onAbgelegt: { if (feld.zieht !== index) { gleiteNach(x, y); return } liegt.restart(); gleiteNach(feld.xVon(feld.ziel), feld.yVon(feld.ziel)); gelegt = true }
						Connections { target: feld; function onZiehtChanged() { if (feld.zieht < 0) kachel.gelegt = false } } } } }
			Schrift { visible: !e.w; width: parent.width; wrapMode: Text.Wrap; color: Stil.textLeise; text: "Werkzeuge starten nur an dem Rechner, auf dem die Projekte liegen." } } }
	Item { id: unten; anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: Stil.rand; rightMargin: Stil.rand; bottomMargin: 40 } height: 184
		readonly property real halb: (width - 30) / 2
		Item { width: unten.halb; height: parent.height
			Ueberschrift { width: parent.width; text: "Freunde" }
			ListView { id: freunde; y: 38; width: parent.width; height: 92; clip: true; spacing: 2; boundsBehavior: Flickable.StopAtBounds
				model: (e.b.unbekannt ?? []).map(g => ({ neu: true, g: g })).concat((e.b.personen ?? []).map(g => ({ neu: false, g: g })))
				delegate: Item { required property var modelData; readonly property var g: modelData.g; width: freunde.width - 12; height: 30
					Glut { an: fm.containsMouse }
					Kante { anchors.fill: parent; schnitt: 7; visible: fm.containsMouse; rand: Stil.stahlHell }
					Rectangle { x: 4; width: 13; height: 13; radius: 7; anchors.verticalCenter: parent.verticalCenter; color: !modelData.neu && g.online ? Stil.gut : Stil.warte
						SequentialAnimation on opacity { running: modelData.neu; loops: Animation.Infinite; NumberAnimation { to: 0.25; duration: 450 } NumberAnimation { to: 1; duration: 450 } PauseAnimation { duration: 500 } } }
					Schrift { id: n; x: 28; width: 130; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; font.weight: Font.Bold; text: modelData.neu ? "Neues Gerät" : g.name }
					Schrift { x: 166; width: parent.width - 170; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: Stil.klein; color: Stil.textLeise
						text: { if (modelData.neu) return g.name + ", wartet auf einen Namen"; const an = g.online === undefined ? "" : g.online ? "online, " : "offline, "; if (!g.spiele?.includes(e.s?.id)) return an + "darf dieses Spiel nicht sehen"; const f = g.hat?.[e.s.id]; const x = e.v?.fassungen?.find(y => y.fassung === f); return an + (f ? "hat " + Texte.nummer(x?.version, f) : "noch nicht installiert") } }
					MouseArea { id: fm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: Prog.zeige("person", modelData.neu ? { geraet: g.id, geraetName: g.name } : { id: g.id }) } }
				Rollbalken { ziel: freunde }
				Schrift { visible: freunde.count === 0; y: 6; width: freunde.width - 12; wrapMode: Text.Wrap; color: e.aus ? Stil.achtung : Stil.textLeise; text: e.aus ? "Bereitstellen ist aus: Niemand kann laden." : "Noch niemand eingeladen" } }
			Row { anchors.bottom: parent.bottom; spacing: 12; readonly property real je: Math.min(150, (unten.halb - 24 - mehr.width) / 2)
				Knopf { visible: e.aus; haupt: true; text: "Bereitstellen einschalten"; onGeklickt: Prog.tun("dienst_einschalten") }
				Knopf { visible: !e.aus; width: parent.je; enabled: Prog.besitzer.hier ? true : !!Prog.besitzer.angemeldet; text: "Einladen"; onGeklickt: e.regelGut ? Prog.zeige("einladen") : Prog.tutorialStart() }
				Knopf { id: mehr; text: "Mehr …"; onGeklickt: Prog.zeige("besitzer") } } }
		Item { x: unten.halb + 30; width: unten.halb; height: parent.height
			Ueberschrift { width: parent.width; text: "Verteilen" }
			Schrift { y: 40; width: parent.width; wrapMode: Text.Wrap; maximumLineCount: e.w?.packen?.laeuft ? 1 : 2; elide: Text.ElideRight; font.pixelSize: Stil.klein; color: e.w?.packen?.ergebnis?.ok === false ? Stil.fehler : Stil.textLeise
				text: e.w?.packen?.laeuft ? packt.text : e.w?.packen?.ergebnis?.ok === false ? Texte.warnzeichen + "Packen gescheitert: " + e.w.packen.ergebnis.text
					: !e.v ? "Noch nicht gepackt" : "Gepackt " + Texte.nummer(e.v.version, e.v.gepackt) + (e.v.version ? " (" + Texte.fassung(e.v.gepackt) + ")" : "") + (e.w?.version && e.w.version !== e.v.version ? " · im Projekt " + e.w.version : "") + (e.gleich ? " · alle haben das" : e.v.freigegeben ? " · freigegeben " + Texte.nummer(e.v.version_frei, e.v.freigegeben) + " · Update " + Texte.menge(e.v.laden_update) : " · noch nicht freigegeben") + " · " + Texte.menge(e.v.groesse) }
			// Anteil aus der Dauer der letzten Laeufe; ohne sie nur die vergangene Zeit
			Balken { id: packt; y: 68; width: parent.width; visible: !!p?.laeuft && !p.wartet && p.dauer > 0; anteil: visible ? Math.min(0.97, vergangen / p.dauer) : 0
				readonly property var p: e.w?.packen
				property real jetzt: 0
				readonly property real vergangen: p?.seit ? Math.max(0, jetzt - p.seit) : 0
				readonly property string text: p?.wartet ? "Wartet in der Schlange … " + (p.zeile ?? "") : !(p?.dauer > 0) ? "Packt seit " + Texte.dauer(vergangen) : vergangen < p.dauer ? "Packt, " + Texte.rest(p.dauer - vergangen) : "Packt seit " + Texte.dauer(vergangen) + ", länger als sonst"
				Timer { running: !!packt.p?.laeuft; interval: 1000; repeat: true; triggeredOnStart: true; onTriggered: packt.jetzt = Date.now() / 1000 } }
			Column { anchors.bottom: parent.bottom; spacing: 6; width: parent.width - spielen.width - 26
				Row { width: parent.width; spacing: 6
					Knopf { width: parent.width - (weg.visible ? weg.width + 6 : 0); visible: !!e.w?.packen; enabled: !e.w?.packen?.laeuft; text: e.w?.packen?.laeuft ? "Packt …" : "Packen"; onGeklickt: Prog.frageNach(e.s.name + " packen?", "Das dauert lange und läuft im Hintergrund durch die Warteschlange. Freigegeben wird dabei nichts.", "Packen", () => Prog.tun("packen", { spiel: e.s.id })) }
					Knopf { id: weg; visible: !!e.v; text: "Löschen"; enabled: !e.w?.packen?.laeuft; onGeklickt: Prog.zeige("loeschen", { spiel: e.s.id }) } }
				Row { width: parent.width; spacing: 6; visible: !!e.v
					Knopf { id: probe; visible: !!e.v?.paketordner && !!e.w; enabled: !e.w?.gepackt?.laeuft && !e.w?.packen?.laeuft; text: e.w?.gepackt?.laeuft ? "Läuft" : "Testen"; onGeklickt: Prog.tun("gepackt_spielen", { spiel: e.s.id }) }
					Knopf { width: parent.width - (probe.visible ? probe.width + 6 : 0); enabled: !e.gleich; text: e.gleich ? "Freigegeben" : "Freigeben"; onGeklickt: Prog.zeige("freigeben", { spiel: e.s.id }) } } }
			Hauptknopf { id: spielen; width: Math.min(Stil.hauptknopfBreit, unten.halb - 166); anchors { right: parent.right; bottom: parent.bottom } visible: !!e.w?.spielen; aktiv: !e.w?.spielen?.laeuft; dreieck: aktiv; text: e.w?.spielen?.laeuft ? "Läuft" : "Spielen"; onGeklickt: Prog.tun("entwicklung_spielen", { spiel: e.s.id }) }
			Schrift { visible: spielen.visible; anchors { horizontalCenter: spielen.horizontalCenter; top: spielen.bottom; topMargin: 4 } font.pixelSize: Stil.klein; color: Stil.textLeise; text: "Entwicklungsstand" } } }
}
