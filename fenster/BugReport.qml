import QtQuick
// Unten links, immer erreichbar: zeigt den Bericht, von dort wird er fuer Discord kopiert.
Knopf { implicitHeight: 44; rand: Stil.randFarbe; text: "BUG REPORT"; Accessible.name: "Bug Report"; onGeklickt: Prog.zeige("bericht") }
