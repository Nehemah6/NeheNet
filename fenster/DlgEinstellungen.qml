import QtQuick
Dialogfeld {
	id: d
	titel: "Einstellungen von Nehe.net"
	Zeile { titel: "Ordner aller Spiele"; hilfe: Prog.stand?.ordner?.games ?? ""; Knopf { text: "Verlegen"; onGeklickt: Prog.zeige("ordner", { zweck: "games" }) } }
	Zeile { titel: "Tutorial"; hilfe: "Zeigt noch einmal, wo man klickt."; Knopf { text: "Starten"; onGeklickt: Prog.tutorialStart() } }
	Zeile { visible: (Prog.stand?.reste?.length ?? 0) > 0; titel: "Reste des alten Installierers"; hilfe: "Gehen von selbst weg, sobald das neue Spiel einmal lief."; Knopf { text: "Ansehen"; onGeklickt: Prog.zeige("reste") } }
	Zeile { titel: "Fassung"; hilfe: (Prog.stand?.programm?.fassung ?? "") + (Prog.stand?.programm?.text ? ", " + Prog.stand.programm.text : "") }
	Zeile { titel: "Besitzer"; hilfe: Prog.besitzer.angemeldet ? "Du bist als Besitzer angemeldet." : ""
		Knopf { visible: !!Prog.besitzer.einrichten_moeglich; text: "Als Besitzer einrichten"; onGeklickt: Prog.zeige("anmelden", { einrichten: true }) }
		Knopf { visible: !Prog.besitzer.einrichten_moeglich; text: Prog.besitzer.angemeldet ? "Abmelden" : "Anmelden"; onGeklickt: Prog.besitzer.angemeldet ? Prog.tun("besitzer_abmelden") : Prog.zeige("anmelden") } }
	Zeile { titel: "Nehe.net entfernen"; hilfe: "Du wirst gefragt, ob die Spiele bleiben."; Knopf { gefahr: true; text: "Entfernen"; onGeklickt: Prog.zeige("frage", { titel: "Nehe.net entfernen?", text: "Sollen die installierten Spiele bleiben? Spielstände bleiben in jedem Fall.", ja: "Spiele behalten", tat: () => Prog.tun("nehenet_deinstallieren", { spiele_behalten: true }), gefahr: true, auch: "Alles entfernen", auchTat: () => Prog.tun("nehenet_deinstallieren", { spiele_behalten: false }) }) } }
}
