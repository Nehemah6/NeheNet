import QtQuick
// Abschnitt: Stahlschrift mit blutrotem Strich darunter.
Item { property alias text: t.text; implicitHeight: 32; Stahlschrift { id: t; groesse: 17; y: 0 } Rectangle { y: 28; width: parent.width; height: 2; color: Stil.akzent } }
