import QtQuick 2.0;
import calamares.slideshow 1.0;
Presentation {
    id: presentation
    Timer { interval: 5000; running: true; repeat: true; onTriggered: presentation.goToNextSlide() }
    Slide { Rectangle { anchors.fill: parent; color: "#0b1226"
        Text { anchors.centerIn: parent; color: "#ff8c24"; font.pixelSize: 34; horizontalAlignment: Text.AlignHCenter
               text: "CAN OS kuruluyor...\nBiraz bekle, bilgisayarın hazırlanıyor." } } }
    Slide { Rectangle { anchors.fill: parent; color: "#0b1226"
        Text { anchors.centerIn: parent; color: "white"; font.pixelSize: 28; horizontalAlignment: Text.AlignHCenter
               text: "Tarayıcı, Oyun Merkezi ve CAN dili\nhazır geliyor.\n\nCAN Asistan: internetsiz Türkçe yardımcı" } } }
}
