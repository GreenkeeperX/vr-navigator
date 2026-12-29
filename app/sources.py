"""Netzabrufe: eine Stelle für alle Quellen (QuestStoreDB, Steam, gg.deals).

Übernommen aus dem eShopKompass: ehrliche Kennung, nur öffentliche Ziele, Grenzen für
Antwortgröße und Zeit. Alle Abrufe laufen über `fetch(url)`, damit Tests eine Attrappe
einsetzen können.
"""
import http.cookiejar
import ipaddress
import os
import socket
import urllib.error
import urllib.parse
import urllib.request
import zlib

VERSION = "0.11.99"

# Nur redaktionelle Hinweise zur Bedienung. Keine Laufzeitdaten übernehmen.
NEUIGKEITEN = [
    ("0.11.99", "29.12.2026", [
        "Fehlende Spielerzahlen kommen jetzt auch aus der Datenbank von LaunchBox: unter „Einlesen“ die Datei herunterladen und auswählen. Diese Zahlen stehen violett da, weil LaunchBox nicht sagt, ob sie online oder an einem Gerät gelten.",
        "„Quellen im Vergleich“ steht jetzt in der Karte „Abgleich“ direkt unter „Quellen“ statt im Status.",
        "Zu erledigen, „Recherche: Spielerzahl“: Echte Widersprüche zählen getrennt. Spiele, zu denen nur die Zahl fehlt, sind als freiwillig gekennzeichnet.",
    ]),
    ("0.11.98", "29.12.2026", [
        "Die Karte „Benachrichtigungen“ ist jetzt in allen Tools gleich aufgebaut: Adresse, Kanal und Token stehen am PC in einer Reihe, Überschriften und Haken sind überall gleich groß.",
    ]),
    ("0.11.97", "29.12.2026", [
        "Benachrichtigungen: Adresse und Token von ntfy trägst du nur noch einmal ein. Mit der gemeinsamen Geräteliste gelten sie für alle Tools, die das schon können. Kanal und Auswahl bleiben je Tool, und ein Haken lässt dem VR-Navigator seinen eigenen Zugang. Ändern kann den gemeinsamen Zugang nur ein freigeschaltetes Gerät.",
        "Eine neue Adresse von ntfy verlangt jetzt auch das Token neu.",
        "Die Haken unter „Was gemeldet wird“ reagieren nur noch auf Klicks auf Haken und Text, nicht mehr auf die leere Fläche daneben.",
    ]),
    ("0.11.96", "29.12.2026", [
        "Die Anzeige „healthy“ oder „unhealthy“ in Portainer prüft jetzt alles, was im Hintergrund läuft: Abgleich, Sicherung, Benachrichtigungen und das Vorrechnen der Ansichten. Bisher war es nur der Zeitplan des Abgleichs. Fällt etwas davon aus, nennt /healthz den Namen.",
    ]),
    ("0.11.95", "28.12.2026", [
        "Benachrichtigungen: Gemeldet wird nur noch, was sich nicht von selbst erledigt. Der Abgleich meldet sich, wenn zwei Tage lang keiner vollständig durchlief, nicht mehr nach jedem Abbruch, eine Quelle erst nach einer Woche ohne Daten statt nach drei Tagen.",
        "Zu wenig Speicherplatz gilt jetzt ab 1 GB statt 500 MB als Problem, auch in der Statuskarte.",
    ]),
    ("0.11.94", "28.12.2026", [
        "Einstellungen: Neue Karte „Benachrichtigungen“. Der VR-Navigator meldet Störungen auf Wunsch über deinen eigenen ntfy-Server aufs Handy: Sicherung fehlt, Speicher fast voll, Abgleich abgebrochen oder eine Quelle liefert seit drei Tagen nichts mehr. Du wählst, was davon gemeldet wird. Jede Störung kommt einmal, nachts bleibt es still. Aus, bis du es einrichtest.",
    ]),
    ("0.11.93", "28.12.2026", [
        "Retro-Spiele, bei denen eine Quelle zwei oder mehr Spieler nennt und IGDB nur Einzelspieler führt, zählen jetzt als Mehrspieler, auch im Filter. Der Tooltip nennt den Widerspruch.",
        "Nennt eine Quelle eine Online-Zahl und eine andere nur die Zahl an einem Gerät, zeigt die Sammlung jetzt beide.",
        "Recherche „Spielerzahl“: Der Auftrag enthält jetzt alle Mehrspieler-Spiele ohne Zahl, zuerst Widersprüche, dann VR, PC und Konsolen.",
    ]),
    ("0.11.92", "28.12.2026", [
        "Status, „Quellen im Vergleich“: Neue Tabelle, bei wie vielen Mehrspieler-Spielen die Spielerzahl fehlt, getrennt nach VR, PC und Konsolen. Darunter steht dasselbe für Genre, Erscheinungsjahr, Spielzeit, Wertung und Beschreibung.",
    ]),
    ("0.11.91", "28.12.2026", [
        "Zu erledigen: „Recherche: Spielerzahl“ sammelt Spiele, bei denen sich die Quellen widersprechen oder nur eine Zahl für ein Gerät vorliegt. Auftrag kopieren, Antwort unter Einlesen mit Vorschau übernehmen. Von zwei Websites belegte Zahlen gelten als bestätigt, sonst bleiben sie violett.",
        "Status, „Quellen im Vergleich“: Dort steht danach auch, auf welchen Websites die Recherche fündig wurde und ob sie sich als neue Quelle eignen.",
    ]),
    ("0.11.90", "28.12.2026", [
        "Spielerzahl: Eine 1 für ein Gerät (DekuDeals „Offline: 1“) zählt nicht mehr als Höchstzahl, wenn es einen Online-Modus gibt. „max. Spieler“ zeigt dann ein normales „2+“, der Tooltip nennt die Zahl an einem Gerät. Violett bleibt für echte Widersprüche.",
        "Einzelheiten: Zahlen von DekuDeals stehen bei ihrer Art, lokal oder online.",
        "Einstellungen, Status: „Quellen im Vergleich“ zählt je Angabe (Mehrspieler, Spielerzahl, Jahr), wie oft eine Quelle von den anderen abweicht und wie oft sie allein gegen mehrere steht. Auffällige Quellen sind violett, Beispiele stehen im Tooltip.",
    ]),
    ("0.11.89", "28.12.2026", [
        "Spielerzahl ohne Widerspruch: Nennt eine Quelle Mehrspieler und eine andere höchstens 1 Spieler, zeigt „max. Spieler“ jetzt „2+“ in Violett statt „1“. Der Tooltip nennt beide Angaben, der Filter „ab 2 Spieler“ findet das Spiel wieder.",
        "Die Höchstzahl ist nie mehr kleiner als die Zahl einer einzelnen Art, etwa beim Koop.",
        "Einstellungen, Status: Zeile „Widerspruch Spielerzahl“ mit der Zahl der betroffenen Spiele, die Namen im Tooltip.",
    ]),
    ("0.11.88", "23.12.2026", [
        "Einstellungen in der Gast-Ansicht: Der Hinweis heißt jetzt „Du befindest dich in der Gast-Ansicht.“ und steht nicht mehr fett.",
    ]),
    ("0.11.87", "23.12.2026", [
        "Legende: „?“ steht jetzt in jeder Ansicht am selben Platz oben in der Kopfzeile, wie im eShopKompass. Vorher saß es je nach Liste woanders und fehlte in den PC-Wünschen, der Sammlung und den Einstellungen.",
        "Die Legende öffnet als Fenster und erklärt auch die Zeichen von Mein Stand und die Marken der Sammlung.",
        "Schneller: Jede Antwort des Servers kommt rund 40 ms früher an, und auch kleinere Antworten kommen gepackt.",
    ]),
    ("0.11.86", "23.12.2026", [
        "Schneller geöffnet: Die Liste unter „Jetzt, Mitspieler“ lädt erst, wenn du den Reiter öffnest, statt bei jedem Öffnen der Seite mit.",
        "Nach einem Update lädt der Browser nur noch die geänderten Teile der Oberfläche, nicht alle.",
    ]),
    ("0.11.85", "23.12.2026", [
        "Sammlung: Die Spalten Preis und Wo erscheinen nur noch, solange der Filter „Preis“ wirkt, auch für Gäste. Sonst sieht die Sammlung aus wie vorher.",
        "„Günstig zum Mitspielen“ wählt jetzt auch den Filter „Mehrspieler“ mit an. Spiele, die laut Steam nur für Einzelspieler sind, stehen nicht mehr darin, ebenso wenig Spiele, die nur an einem Rechner zu mehreren gehen.",
        "Jetzt, Reiter Mitspieler: dieselben Spalten und Funktionen wie der Reiter PC. Jeder Titel lässt sich aufklappen, dazu Sortieren über Auswahl und Spaltenköpfe, Auswahl nach Laden, „alle aufklappen“ und alle vier Ansichten.",
        "Jetzt, Reiter PC: „Sortieren“ nach Rabatt oder Wertung wirkt jetzt auch dort.",
        "VR-Titel: Hinter dem PC-Preis steht nicht mehr „Keyshop“ oder „Händler“, das sagt schon die Spalte „Wo“.",
        "Preise für die Sammlung kommen in fester Reihenfolge: zuerst deine Wünsche, dann die Mehrspielerspiele, danach nach und nach alle übrigen PC-Spiele mit Steam-ID (jedes etwa einmal in der Woche).",
        "Kopfzeile: Die Knöpfe stehen in Pokédex, eShopKompass und VR-Navigator jetzt gleich: Version, Auge oder „Gast“, dann die übrigen, überall mit demselben Abstand.",
        "Einstellungen in der Gast-Ansicht: „Gast-Ansicht beenden“ steht als eigener Knopf unter dem Hinweis statt am Ende des Satzes.",
    ]),
    ("0.11.84", "23.12.2026", [
        "Neu in der Kopfzeile, neben der Version: das Auge „Als Gast anzeigen“ (nur an freigeschalteten Geräten, solange der Gast-Modus an ist). Ein Klick zeigt das ganze Tool so, wie Gäste es sehen, ein Klick auf „Gast“ an derselben Stelle führt zurück.",
    ]),
    ("0.11.83", "23.12.2026", [
        "Jetzt: Der neue Reiter „Mitspieler“ zeigt knapp die Mehrspielerspiele deiner Sammlung, die gerade höchstens 10 % über dem Tief liegen. Gut zu wissen, wenn Mitspieler das Spiel noch kaufen müssen. Ein Klick auf „Wo“ öffnet den Preisverlauf.",
        "Sammlung: Die Schnellwahl „Günstig zum Mitspielen“ zeigt die Mehrspielerspiele nah am Tief, die günstigsten zuerst. Preis und Laden stehen dann als Spalten da, sonst bleibt deine Sammlung, wie sie ist.",
        "Gäste sehen in der Sammlung bei Mehrspielerspielen zusätzlich die Spalten Preis und Wo und den Preis in den Einzelheiten.",
        "Die Preise kommen von gg.deals und IsThereAnyDeal, nach deinen Wünschen und höchstens alle 20 Stunden. Dazu gehören PC-Spiele mit Steam-ID, die online, im Koop, über LAN oder als MMO gespielt werden.",
    ]),
    ("0.11.82", "23.12.2026", [
        "Jetzt und Wunschliste: „alle aufklappen“ und „alle zuklappen“ wie in der Sammlung. Aufgeklappt bleiben alle angezeigten Titel offen, einzelne lassen sich wieder zuklappen; im Reiter VR gehen die Gruppen mit.",
    ]),
    ("0.11.81", "23.12.2026", [
        "Einheitliche Schriftgrößen: Der Link „Preisverlauf“ und der Hinweis auf das Hauptspiel eines DLC haben dieselben Stufen wie ihre Nachbarn. Der eShop-Kompass nutzt ab 1.7.79 dieselben Stufen.",
    ]),
    ("0.11.80", "23.12.2026", [
        "Die Symbole „alle aufklappen“ und „alle zuklappen“ werden grau, wenn sie nichts ändern würden: aufklappen, wenn schon alles offen ist, zuklappen, wenn nichts offen ist.",
        "VR-Wunschliste: Der Knopf „+ Titel“ ist weg. Neue Wünsche kommen wie gewohnt über deine Wunschlisten bei Meta und gg.deals.",
    ]),
    ("0.11.79", "23.12.2026", [
        "Sammlung: Der Knopf „Filter“ hat jetzt ein Regler-Symbol statt einer hellen Füllung. Offen bekommen Rahmen und Symbol einen Hauch Türkis.",
    ]),
    ("0.11.78", "23.12.2026", [
        "Sammlung: Mischungen und Filter klappen unter dem neuen Knopf „Filter“ in der Suchleiste zu. Am Handy starten sie zugeklappt, am PC offen; jedes Gerät merkt sich deine Wahl.",
        "Die Zahl am Knopf zeigt, wie viele Filter gerade wirken. Gewählte Genres und Mehrspieler-Arten bleiben auch zugeklappt als Marken stehen.",
        "Die Leiste über Sammlung und Wunschliste ist aufgeräumt: Die Ansichten stehen überall ganz rechts, davor als Symbole „alle aufklappen“, „alle zuklappen“ und in der Sammlung „herunterladen“.",
    ]),
    ("0.11.77", "23.12.2026", [
        "Jetzt: Über der Tabelle steht nur noch die Zahl der Wünsche nah am Tief, die Erklärung klappt darunter auf wie bei den PC-Wünschen. So steht die Tabelle in Jetzt und Wunschliste gleich hoch, und am Handy rückt sie zwei Zeilen nach oben.",
    ]),
    ("0.11.76", "23.12.2026", [
        "Jetzt und Wunschliste: Die Tabelle beginnt jetzt in jedem Reiter gleich weit unter der Zeile darüber und springt beim Wechsel nicht mehr.",
        "Gleich benannte Spalten sind überall gleich breit: „Preis“ unter „Jetzt, Alle“ und „Wo“ bei den VR-Wünschen.",
    ]),
    ("0.11.75", "22.12.2026", [
        "Einstellungen: Der Zustand steht als farbige Marke hinter Status und Abgleich, auch zugeklappt und in allen drei Tools gleich.",
        "Gast-Modus: Geräte und Tools stehen am PC nebeneinander, die Tools heißen dort wie in ihrer eigenen Kopfzeile.",
        "„Ruhende Server und Sperren“ und „Letzte Läufe“ sind Tabellen statt loser Zeilen.",
    ]),
    ("0.11.74", "22.12.2026", [
        "Öffnest du die Tools über https, meldet sich ein neues Gerät jetzt auch unter ihren IP-Adressen (http) mit an. Bisher hieß es dort „gerade nicht erreichbar“.",
    ]),
    ("0.11.73", "22.12.2026", [
        "Im Kasten „Gast-Modus“ haben die Listen der Geräte und der Tools jetzt sichtbaren Abstand zueinander.",
        "„Weiteres Gerät freischalten“ ist dort nicht mehr hell gefüllt; so sehen nur noch Hauptknöpfe aus.",
    ]),
    ("0.11.72", "22.12.2026", [
        "Teilen sich die Tools eine Geräteliste, schaltest du den Gast-Modus jetzt für jedes Tool einzeln an und aus, und zwar von jedem Tool aus. Die Geräte gelten weiter überall.",
        "Neu im Kasten „Gast-Modus“: „Wie ging das noch mal?“ erklärt in wenigen Sätzen, was bei einem neuen Gerät, einer neuen Adresse, einem neuen Tool oder ohne freigeschaltetes Gerät zu tun ist.",
    ]),
    ("0.11.71", "22.12.2026", [
        "Gast-Modus: Pokédex, eShopKompass und VR-Navigator können sich jetzt eine Geräteliste teilen. Ein Gerät schaltest du dann einmal frei, und es gilt in allen Tools, auch unter ihrer IP-Adresse; entfernen genauso.",
        "Dafür braucht es einmal einen gemeinsamen Ordner im Stack, die Zeilen stehen in der README unter „Ein Gerät, alle Tools“. Ohne ihn bleibt alles wie bisher.",
    ]),
    ("0.11.70", "22.12.2026", [
        "Die Einstellungen eines Gasts sind jetzt aufgebaut wie deine: Jede Karte klappt ganz ein, sagt auch zugeklappt das Wichtigste und merkt sich ihren Stand.",
        "Ein Klick auf „Gast“ in der Kopfzeile führt direkt zum Feld für den Code. Bei der Ansicht ist markiert, welche Farben gerade gelten.",
    ]),
    ("0.11.69", "22.12.2026", [
        "Einstellungen neu geordnet, bald gleich in allen drei Tools: Status, Zu erledigen, Einlesen, Abgleich, Sicherung, Gast-Modus. Jede Karte lässt sich ganz einklappen und nennt auch zugeklappt das Wichtigste; das merkt sich der Browser.",
        "„Betrieb“ heißt „Status“ und steht oben: Gesamtstatus mit Gründen, belegter und freier Platz in einer Zeile. Ist der Bildspeicher voll, führt der Hinweis direkt zur Obergrenze.",
        "Die Listen unter „Zu erledigen“ sind zu und zeigen ihre Zahl. Die Sprungleiste nennt, wie viel offen ist und welche Quellen ein Problem haben.",
        "Quellen, ruhende Server und letzte Läufe stehen zusammen beim Abgleich; Quellen mit Problem zuerst.",
    ]),
    ("0.11.68", "22.12.2026", [
        "Gast-Modus: Ist die Liste der freigeschalteten Geräte beschädigt, bleibt das Tool jetzt gesperrt. Vorher durfte dann jeder wieder ändern. Hinein geht es mit dem Startcode.",
    ]),
    ("0.11.67", "22.12.2026", [
        "Gast-Modus: Weitere Geräte lassen sich per QR-Code oder Link freischalten. „Weiteres Gerät freischalten“ zeigt beides neben dem Code; am Handy genügt die Kamera.",
    ]),
    ("0.11.66", "22.12.2026", [
        "Gast-Modus: Eingeschaltet können nur noch freigeschaltete Geräte etwas ändern. Alle anderen sehen Wunschlisten, Preise und Sammlung, suchen, filtern und lassen sich Spiele vorschlagen wie bisher.",
        "Konten, Schlüssel, Herkunft der Käufe, „Zu erledigen“, Protokolle und Sicherung bekommen Gäste nicht zu sehen.",
        "Einschalten: Einstellungen, Kasten „Gast-Modus“, mit dem Startcode aus dem Protokoll des Containers. Ohne Einschalten bleibt alles wie vorher.",
    ]),
    ("0.11.65", "22.12.2026", [
        "Antworten auf Aufträge lassen sich in beliebiger Reihenfolge einlesen: Behandelt eine Meinung eine Fassung schon, fragt das Tool nicht erneut, wenn deren Kennung erst danach dazukommt.",
    ]),
    ("0.11.64", "22.12.2026", [
        "Plakat: Der Name steht in einer Zeile und endet bei Bedarf mit „…“. So sind alle Streifen gleich niedrig, und vom Bild bleibt mehr sichtbar.",
        "Plakat in Jetzt und Wunschliste: Laden und Art (VR, PC) stehen oben rechts im Bild statt im Streifen.",
        "Zu erledigen, Meinung fehlt: „Auftrag kopieren“ steht neben „herunterladen“ wie bei den anderen Listen.",
        "Wird zu einem gekauften Crossbuy-Titel eine Steam-Fassung gefunden, fragt das Tool nicht mehr erneut nach der Meinung.",
    ]),
    ("0.11.63", "22.12.2026", [
        "Plakat: Das Bild ist genau so groß wie in den Kacheln und springt beim Umschalten nicht mehr. Der Streifen verdeckt etwas weniger davon.",
        "Plakat: Der Rabatt ist auch im hellen Design gut lesbar.",
        "Einstellungen, Abgleich je Quelle: Bei den Bildern steht, wie viele schon lokal liegen, wie viele noch fehlen und wie viele Läufe das etwa dauert.",
    ]),
    ("0.11.62", "22.12.2026", [
        "Kacheln: Die Wertung steht wieder unter dem Bild bei den Angaben. Im Plakat bleibt sie unten rechts.",
    ]),
    ("0.11.61", "22.12.2026", [
        "Meinungen nennen immer ein Ergebnis zu Fassung und Mehrspieler: Der Auftrag verlangt es, und ohne Spielerzahlen steht dort eine begründete Schätzung („Geschätzt:“). Neu ist „Mehrspieler nur mit Freunden“ für Spiele ohne offene Lobbys.",
        "Die Vorschau beim Einlesen nennt Meinungen ohne klares Ergebnis, bevor du sie übernimmst.",
        "Zeigt der deutsche Steam-Store ein Spiel nicht, fragt das Tool den US-Store, statt dich zu fragen. Solche Titel tragen die Marke „Steam: nicht in DE“.",
        "Kacheln und Plakat: Die Zusatzangaben und die Wertung im Bild haben wieder einen dichteren Grund, der Streifen unter dem Namen deckt minimal mehr.",
    ]),
    ("0.11.60", "22.12.2026", [
        "„Auftrag kopieren“ sieht unter „Meinung fehlt“ jetzt so aus wie bei allen anderen Listen unter „Zu erledigen“.",
    ]),
    ("0.11.59", "22.12.2026", [
        "Plakat: Der Streifen unter dem Namen und die Zusatzangaben oben rechts sind durchsichtiger, vom Bild ist mehr zu sehen.",
        "Kacheln und Plakat zeigen die Wertung in ihrer Farbe unten rechts, auch in „Jetzt“ und auf der Wunschliste.",
        "Kacheln der Sammlung zeigen die Zusatzangaben (Mein Stand, VR, Geheimtipp, Switch 2 …) jetzt auch, oben rechts im Bild. Prüfhinweise wie „Steam-ID prüfen“ bleiben in Liste, Vorschau und Plakat.",
    ]),
    ("0.11.58", "22.12.2026", [
        "Gekauft nur bei Meta: Das Tool sucht jetzt auch für diese Titel die Steam-Fassung und nimmt nur Spiele, die laut Steam VR können.",
        "Quest-Fassungen unter etwas anderem Namen („Definitive Edition“, „DX“, „and“ statt „&“) findet die Suche; unsichere stehen als Vorschlag unter „Ohne Meta-ID“, mit „dieses“ und „keine“.",
        "Eine Recherche-Antwort darf eine fehlende Fassung auch dann nachtragen, wenn das Tool gerade nicht danach fragt. Ältere Meinungen zu diesem Titel kommen danach wieder in den Auftrag.",
        "Reißt die Verbindung zum Server kurz ab (WLAN, VPN), lädt die Oberfläche ihre Daten bis zu zweimal neu, statt gleich „Sammlung nicht lesbar“ zu zeigen.",
    ]),
    ("0.11.57", "22.12.2026", [
        "„Steam-ID prüfen“ zeigt beide Seiten: links deinen Titel mit der Seite im Meta Store, rechts den Namen und die Seite bei Steam. Auch „Derselbe Titel?“, „Steam-Fassung finden“ und „Ohne Meta-ID“ verlinken das Gegenstück.",
        "Eine Steam-ID aus einer Recherche fragt das Tool nicht noch einmal ab, nur weil das Spiel bei Steam anders heißt.",
        "Gleiche Spiele mit „VR“ mitten im Namen („Star Ride VR 2“ und „Star Ride 2“) erkennt das Tool jetzt als Paar, und die Suche nach der Quest-Fassung findet sie.",
    ]),
    ("0.11.56", "22.12.2026", [
        "Einlesen: Eine gewählte Datei prüft das Tool sofort, ohne Klick auf „Vorschau“. Solange es rechnet, steht dort „prüft …“, und die Vorschau ist schneller da.",
        "Eingefügter Text im Importfeld geht nicht mehr verloren, wenn sich die Seite neu zeichnet.",
        "Spiele ohne VR verlassen die VR-Liste, sobald Steam und die Meta-Suche keine VR-Fassung kennen; in der PC-Sammlung bleiben sie. Unter „Ohne Meta-ID“ geht das auch von Hand mit „kein VR-Spiel“.",
        "Gelöschte VR-Titel legen Sharenite und Playnite nicht wieder an.",
        "Die Recherche „Genre“ entfällt. Genres kommen nur noch aus Quellen, die das Tool selbst abruft; was dort fehlt, bleibt ohne Genre.",
        "„Steam-ID prüfen“ fragt nach Spielen, die bei Steam noch nicht erschienen sind, erst nach dem Erscheinen.",
    ]),
    ("0.11.55", "22.12.2026", [
        "Steam-Fassungen unter leicht anderem Namen („… VR“, andere Ausgabe) erkennt das Tool jetzt selbst oder schlägt sie unter „Zu erledigen“, „Steam-Fassung finden“ vor.",
        "Noch nicht erschienene Spiele bei Steam gelten nicht mehr als kostenlos; statt 0 € steht dort „kommt noch“.",
        "„Besitz: Quellen widersprechen sich“: „gehört mir“ blendet die Meldung aus, „gehört mir nicht“ nimmt den Besitz dauerhaft heraus. Jede Zeile hat jetzt auch einen Link zu gg.deals.",
        "In diesen Listen verschwindet eine erledigte Zeile sofort, statt erst nach einigen Sekunden.",
        "Taucht eine Steam-Fassung erst nach der Recherche auf, kommt die Meinung zu diesem Spiel noch einmal in den Auftrag.",
    ]),
    ("0.11.54", "22.12.2026", [
        "„Besitz: Quellen widersprechen sich“: Je Spiel führen Links direkt zur Seite bei Steam, Meta und gg.deals, oben stehen Steam-Lizenzen, Meta-Bestellungen und gg.deals-Sammlung.",
        "„geprüft“ blendet eine Meldung zum Besitz aus, einzeln oder für alle; am Besitz ändert sich nichts.",
        "„Nur aus der alten Tabelle“ zeigt je Spiel Preise, Wertung, Kaufempfehlung und das Fazit der Recherche, dazu „wünschen“ und „kein Interesse“.",
    ]),
    ("0.11.53", "22.12.2026", [
        "Playnite-Export als Abgleich: Die Vorschau zeigt gegenüber dem vorigen Export, was neu ist, was fehlt, was den Launcher gewechselt hat und welche Angaben anders sind.",
        "Ein Export löscht nichts mehr und füllt nur Lücken. Was fehlt, steht unter „Zu erledigen“, „Playnite: nicht mehr im Export“, mit „behalten“ und „entfernen“.",
        "Fehlt ein Launcher ganz oder zum größten Teil, weil er in Playnite nicht verbunden war, gibt es nur einen Hinweis.",
        "Wechselt ein Spiel den Launcher oder die Kennung, ziehen Mein Stand, Recherchen und Entscheidungen mit.",
        "Prüfbericht je Launcher unter „Datei oder Text einlesen“: Playnite gegen dein Steam-Konto und deine gg.deals-Sammlung.",
        "Steam-Konto: Der Abgleich fragt jetzt auch nach Spielen, die Steam in der Abfrage sonst weglässt (vor allem kleine Spiele).",
    ]),
    ("0.11.52", "22.12.2026", [
        "Plakat: so groß wie die Kacheln, und der Name steht auf einem festen, dunklen Streifen (höchstens zwei Zeilen, ganz in der Hoverkarte).",
        "Steam-Spiele, die im Playnite-Export anders heißen als heute bei Steam, erkennt das Tool jetzt auch über Steam-Konto, Erscheinungstag und Entwickler. Sie bekommen damit wieder Wertung, Genres und Bilder von Steam und stehen nicht mehr doppelt aus gg.deals da.",
        "Was unklar bleibt, steht unter „Zu erledigen“, „Steam-ID der Sammlung“, mit „passt“, „falsch“ und Auftrag zum Kopieren.",
        "Genres: Die Schlagwörter von Steam bestätigen Genres und füllen Lücken. Für den Rest gibt es die neue Recherche „Genre“.",
        "„VR per Mod: ähnlicher Name“ hat jetzt auch einen Auftrag zum Kopieren.",
        "Folge-Recherchen (Meinungen, UEVR, VR-Mods) nennen das letzte Ergebnis mit Tag und Quellen und lassen es zuerst prüfen. Bei VR-Mods kommt „nein“ oder „unklar“ nach einem bis drei Jahren wieder.",
        "Spiele mit einer Nummer, die Steam nicht kennt und die nach itch.io aussieht, stehen als vermutet unter itch statt unter Steam.",
    ]),
    ("0.11.51", "21.12.2026", [
        "Kacheln: Passen nicht alle Genres in die Zeile, steht „+n weitere“ da (die übrigen im Tooltip); aufgeklappt stehen alle.",
        "Hoverkarte: alle Genres, nicht nur so viele, wie in eine Zeile passen.",
        "Plakat: Zusatzangaben wie Switch 2, GameShare, ohne Deutsch, VR, Geheimtipp und Mein Stand stehen oben rechts im Bild, wie im eShopKompass.",
    ]),
    ("0.11.50", "21.12.2026", [
        "Abgleich je Quelle: Neben dem letzten Versuch steht bei einem Problem, wann die Quelle zuletzt erfolgreich war. So siehst du, seit wann Daten fehlen.",
        "Meinungen und UEVR werden seltener neu recherchiert, je nach Alter des Spiels: jünger als zwei Jahre nach einem Jahr, bis fünf Jahre nach zwei, danach nach drei Jahren. Ein neueres UEVR-Profil zählt weiter sofort.",
        "Die Aufträge für Lenkrad und UEVR nennen Jahr und Laden des Spiels. Ein begründetes „nein“ beim Lenkrad und ein als Schätzung erklärtes „spielbar“ beim UEVR schließen die Aufgabe ab.",
        "Titel, die nur „Meta“ und eine Nummer hießen, bekommen ihren echten Namen, sobald ein Import oder QuestStoreDB ihn nennt.",
        "Auch bestätigte Steam-IDs werden einmal auf VR geprüft. Zeigt Steam die App ohne VR, steht sie unter „Steam-ID prüfen“.",
    ]),
    ("0.11.49", "21.12.2026", [
        "Spiele nur im Meta Store haben jetzt Bilder von IGDB, in der Sammlung und in der Wunschliste.",
        "DLC der PC-Wunschliste stehen unter den Spielen unter „DLC“, in Kacheln und Plakat ohne eigene Kachel, mit dem erkannten Hauptspiel und dessen Titelbild.",
        "Kacheln und Plakat: Ein Klick auf die Kopfzeile über einem aufgeklappten Spiel klappt es zu, statt die Ansicht neu zu sortieren.",
        "Marken wie „Keyshop“, „Meta“ oder „egal“ haben dieselbe Größe wie „VR“ und „PC“ daneben und sitzen mittig im Rahmen, auch in Firefox.",
        "Bilder erscheinen sofort statt erst nach dem Laden; fehlen mehrere Bilder, zeichnet die Ansicht nur einmal neu.",
    ]),
    ("0.11.48", "17.12.2026", [
        "Doppelte Einträge der Sammlung werden zusammengefasst: „&“ und „and“, zwei Steam-Kennungen desselben Spiels und Fassungen wie „GOTY“, „Enhanced Edition“, sofern IGDB sie als Fassung führt. Remakes bleiben eigene Spiele.",
        "Titelbild von Steam ist jetzt das Kopfbild der Spielseite, nicht mehr die erste Spielszene.",
        "Bilder erscheinen erst, wenn ihr Format feststeht, und springen nicht mehr, auch nicht beim Wechsel der Reiter oder in der Hoverkarte.",
        "Speicherplatz zählt immer nur einmal zugleich, auch wenn die Einstellungen während des Abgleichs neu zeichnen.",
    ]),
    ("0.11.47", "17.12.2026", [
        "Neu unter „Konten und Schlüssel“: SteamGridDB. Mit Schlüssel bekommen Spiele ganz ohne Bild ein Titelbild, nur bei genau gleichem Namen (violett).",
        "Je Spiel höchstens sechs Bilder: Titelbild und fünf Szenen. Das spart Platz; ältere Bilder darüber räumt der Bildspeicher weg.",
        "Betrieb: Der Speicherplatz steht wie im Pokédex mit Balken und lässt sich Stufe für Stufe aufklappen, die Bilder nach Quelle und Art.",
        "Eingerückte Klappzeilen sind nicht mehr fett.",
        "Die IGDB-Suche über andere Namen aus 0.11.46 ist wieder weg; dafür gibt es SteamGridDB.",
    ]),
    ("0.11.46", "17.12.2026", [
        "Mehr PC-Spiele mit Bild: Bei einer Steam-Zuordnung, die nicht passt, sucht IGDB jetzt über den Namen (Bilder violett).",
        "GOG-Spiele bekommen Spielszenen direkt von GOG.",
        "Die IGDB-Suche vergleicht auch andere Namen eines Spiels, etwa den Originaltitel; Spiele ohne Treffer werden dafür einmal neu gesucht.",
    ]),
    ("0.11.45", "17.12.2026", [
        "Switch-Spiele zeigen in den Einzelheiten jetzt Bild, Szenen und „Trailer suchen“.",
        "Bilder in anderem Format, etwa Hüllen oder 4:3-Szenen, stehen ganz vor einer unscharfen Fassung desselben Bilds statt beschnitten oder zwischen Balken.",
        "Im Plakat stehen Plattform-Zeichen und Name mittig zueinander und enger beisammen.",
    ]),
    ("0.11.44", "17.12.2026", [
        "Video-Links wieder mit „▷“ wie vorher.",
        "Switch-Spiele zeigen das schärfere Titelbild des eShops, sobald der eShopKompass 1.7.47 läuft.",
        "PS4- und PS5-Spiele aus dem ROM-Ordner bekommen Bilder von IGDB.",
    ]),
    ("0.11.43", "17.12.2026", [
        "Switch- und Switch-2-Spiele ohne Bild zeigen das Konsolen-Zeichen des eShopKompass statt des Handheld-Zeichens.",
        "Video-Links wie „Trailer suchen“ und „Gameplay ansehen“ haben ein rotes Abspiel-Dreieck.",
    ]),
    ("0.11.42", "17.12.2026", [
        "Switch-Spiele zeigen in den Einzelheiten Titelbild und Szenen des eShops wie im eShopKompass, mit Blättern und Großansicht.",
        "Dazu sucht „Trailer suchen“ das Video auf YouTube.",
        "Lädt das erste Bild eines Spiels nicht, zeigen Liste, Vorschau und Kacheln gleich das nächste statt des Platzhalters, nicht erst die Einzelheiten.",
    ]),
    ("0.11.41", "17.12.2026", [
        "Switch-Spiele aus dem eShopKompass zeigen das Titelbild von Nintendo, sobald der eShopKompass 1.7.38 oder neuer läuft. Es wird wie die anderen Bilder nach und nach lokal gespeichert.",
    ]),
    ("0.11.40", "16.12.2026", [
        "Einzelheiten eines PC-Wunschs: „Spielinfos von …“ steht im Tooltip der Zeile ganz unten statt in ihr.",
    ]),
    ("0.11.39", "16.12.2026", [
        "Das Bild in den Einzelheiten von Jetzt und Wunschliste erscheint auch in der Liste, nicht nur in Vorschau, Kacheln und Plakat.",
    ]),
    ("0.11.38", "16.12.2026", [
        "Einzelheiten eines VR-Wunschs wie beim PC-Wunsch: links die Angaben (in Vorschau, Kacheln und Plakat mit Bild davor), rechts die Beschreibung und darunter die Preiskarten, auch in der Liste.",
    ]),
    ("0.11.37", "16.12.2026", [
        "Das Bild in den Einzelheiten von Jetzt und Wunschliste steht beim PC-Wunsch links neben den Angaben, beim VR-Wunsch rechts unter der Beschreibung, statt viel Platz darüber zu belegen.",
    ]),
    ("0.11.36", "16.12.2026", [
        "Jetzt und Wunschliste zeigen in Vorschau, Kacheln und Plakat das Spielbild oben links in den Einzelheiten, mit Großansicht und Link zum Video; die Liste bleibt kompakt.",
        "Die Einzelheiten kommen ohne die Überschrift „Medien · …“ und ohne Zeile zum Video aus; Name und Zahl der Videos stehen im Tooltip.",
        "Kaufst du einen PC-Wunsch, übernimmt die Sammlung seine Spielinfos, statt sie neu abzurufen; Bilder bleiben nach dem Wegfallen noch eine Woche.",
    ]),
    ("0.11.35", "16.12.2026", [
        "Im Reiter VR der Sammlung zeigen Großansicht und Mein Stand immer die VR-Fassung, auch bei Spielen, die es zusätzlich am PC gibt.",
    ]),
    ("0.11.34", "16.12.2026", [
        "Jetzt und Wunschliste haben dieselben vier Ansichten wie die Sammlung: Liste, Vorschau, Kacheln und Plakat, je Seite gemerkt.",
        "Kacheln und Plakat zeigen den Preis und den Abstand zum Tief; aufgeklappt steht darunter die Zeile der Tabelle mit den Einzelheiten.",
        "Hoverkarten gibt es jetzt auch in Jetzt und Wunschliste und wieder im Reiter VR der Sammlung.",
        "Switch-Spiele zeigen ohne Bild „Switch“, Switch-2-Spiele „Switch 2“.",
        "Die Bilder deiner Wünsche werden wie die der Sammlung lokal gespeichert.",
    ]),
    ("0.11.33", "16.12.2026", [
        "Spiele, die IGDB schon vor den Bildern zugeordnet hatte, bekommen ihre Bilder im nächsten Abgleich auf einmal statt nach und nach über viele Läufe.",
    ]),
    ("0.11.32", "16.12.2026", [
        "Spiele ohne Bild zeigen in Vorschau, Kacheln und Plakat ein Zeichen ihrer Plattform statt eines grauen Kastens.",
        "In den Einzelheiten und der Hoverkarte fällt der Bildbereich ohne Bild ganz weg; ein Trailer steht dann bei den Angaben.",
        "Bilder, die es bei der Quelle nicht gibt, erscheinen gar nicht erst: kein kurzes Aufblitzen der Blätter-Knöpfe, kein Springen beim Aufklappen.",
        "Beim Neuzeichnen bleiben schon geladene Bilder stehen, die Vorschau flackert nicht mehr.",
    ]),
    ("0.11.31", "16.12.2026", [
        "Die VR-Reiter in Wunschliste und Jetzt zeigen wieder ihre Titel. Seit 0.11.27 stand dort nur „[object Object]“.",
        "Während eines Abgleichs lädt die Sammlung sofort. Sie zeigt dann den Stand von höchstens zwei Minuten vorher, nach dem Abgleich wieder alles frisch.",
        "Was du am PC kaufst, nimmt das Tool wie gg.deals von selbst von der Wunschliste. Die Meta-Wunschliste bleibt davon unberührt.",
        "Meta-Links führen direkt zur Spielseite im Meta Store statt auf die Startseite.",
    ]),
    ("0.11.30", "16.12.2026", [
        "„Meinung fehlt“ nennt am PC gekaufte Titel nur noch, wenn es eine Quest-Fassung gibt. Ohne sie ist kein Zweitkauf möglich, und eine Recherche bringt nichts.",
    ]),
    ("0.11.29", "16.12.2026", [
        "Ein Spiel zeigt im Reiter VR dieselben Angaben wie unter PC: Genre, Spielerzahl, Jahr, Firmen, Spielzeit und Spielfläche kommen aus einer Rechnung. Fehlt der Sammlung etwas, füllt es der VR-Titel.",
        "Entscheidungen in den Einzelheiten antworten wieder so schnell wie vor dem Umbau.",
    ]),
    ("0.11.28", "16.12.2026", [
        "Für jedes Spiel steht fest, ob der VR-Titel oder die Sammlung Steam-Details, IGDB und Spielerzahl abruft. Die andere Seite bekommt sie noch im selben Abgleich. Das spart Abrufe, auch wenn beide Seiten gleichzeitig veralten.",
        "Spiele nur auf der Quest und VR-Spiele ohne Steam-ID bekommen Genre, Beschreibung und Jahr vom VR-Titel.",
    ]),
    ("0.11.27", "16.12.2026", [
        "Jedes Spiel steht nur noch einmal in der Sammlung. VR-Titel nur für die Quest und Pakete sind jetzt eigene Spiele der Sammlung, statt nur in der Oberfläche nachgebaut zu werden.",
        "Spiele aus der gg.deals-Sammlung, die nur unter anderem Namen dasselbe VR-Spiel waren, erscheinen nicht mehr doppelt. Die Marke VR fällt bei Spielen weg, die nur den Namen mit einem VR-Spiel teilen, aber selbst keins sind.",
    ]),
    ("0.11.26", "16.12.2026", [
        "Ist ein VR-Titel dasselbe Spiel wie ein Steam-Spiel der Sammlung, holt der Abgleich Steam-Details, IGDB und die Spielerzahl nur noch einmal und gibt sie an die andere Seite weiter. Das spart Abrufe, und beide zeigen dieselben Angaben.",
    ]),
    ("0.11.25", "16.12.2026", [
        "Ob ein VR-Titel und ein Spiel der Sammlung dasselbe Spiel sind, entscheidet jetzt der Server, nach denselben Regeln: gleiche Steam-ID, aus dem VR-Titel entstanden oder gleicher Name ohne andere Steam-ID. Echte Varianten bleiben getrennt.",
        "Mein Stand eines verbundenen VR-Titels zieht ans Spiel und steht damit auch in der Sicherung nur noch einmal.",
        "In den Einzelheiten eines PC-Spiels steht „auch VR-Titel“. Sind es doch verschiedene Spiele, trennst du sie dort mit einem Klick.",
    ]),
    ("0.11.24", "16.12.2026", [
        "Kacheln und Plakat: Die Kopfzeile über dem aufgeklappten Spiel ist farblich abgesetzt, die Texte halten wie in der Liste Abstand zum Rand.",
        "Bei den beliebten Mods klappt „+n weitere“ die übrigen jetzt auf, wie bei VR per Mod. Ein Pfeil zeigt, dass sich beides aufklappen lässt.",
        "Der Rahmen beim Überfahren eines Ansicht-Schalters ist auch neben der gewählten Ansicht vollständig.",
    ]),
    ("0.11.23", "16.12.2026", [
        "Ein VR-Titel und dasselbe Spiel in der Sammlung PC teilen jetzt „Mein Stand“: Backlog, angefangen, Favorit oder ignoriert gelten für beide. Gab es schon einen Stand, gilt der des PC-Spiels.",
    ]),
    ("0.11.22", "16.12.2026", [
        "„alle aufklappen“ in der Sammlung geht wieder bei jeder Größe: Es klappt die angezeigten Spiele auf, „weitere zeigen“ öffnet die nächsten gleich mit.",
        "Im Reiter „Alle“ stehen VR-Titel, die die Sammlung PC schon führt, nicht mehr doppelt. Übrig bleiben die nur bei Meta gekauften, mit „Meta“ als Launcher statt „VR“.",
        "Kacheln und Plakat: keine Kopfzeile mehr über den Bildern, dafür eine über dem aufgeklappten Spiel.",
        "Hoverkarte jetzt auch in der Liste und in der Vorschau über dem Namen, leicht getönt wie im Pokédex. Die Beschreibung füllt ihre Zeilen ganz aus.",
        "Die Großansicht eines Bilds steht mittig und wird nicht mehr rechts abgeschnitten. Der gewählte Ansicht-Schalter hat einen vollständigen Rahmen.",
        "VR per Mod kompakter: je Weg eine Zeile mit Stand, Plattform und Fehlern; Steuerung, Version und Quelle im Tooltip; ab drei Ports der Rest unter „+n weitere“. Bei Mods zwei beliebte, die übrigen im Tooltip.",
    ]),
    ("0.11.21", "16.12.2026", [
        "Bei Steam-Spielen, deren Steam-Daten noch nicht gelesen sind, speichert der Abgleich keine Ersatzbilder mehr. Er wartet, ob Steam Bilder hat; bis dahin kommen sie direkt von der Quelle.",
        "Ersatzbilder, die nicht mehr gebraucht werden, weil Steam jetzt Bilder liefert, räumt der Abgleich nach und nach weg.",
    ]),
    ("0.11.20", "16.12.2026", [
        "Für gespeicherte Bilder gibt es keine feste Grenze von 4000 MB mehr: Der Abgleich speichert, solange auf dem Datenträger mehr als 10 GB frei bleiben.",
        "Eine eigene Obergrenze in GB kannst du in der Statuskarte „Betrieb“ eintragen; leer heißt keine.",
        "Ist der Bildspeicher voll, steht ein Hinweis über den Ansichten und in „Betrieb“. Die übrigen Bilder kommen dann weiter direkt von der Quelle.",
        "Der Abgleich speichert jetzt bis zu 1000 Bilder je Lauf statt 400, mit denselben Pausen.",
    ]),
    ("0.11.19", "16.12.2026", [
        "Spielbilder werden jetzt nach und nach auf deinem Server gespeichert: zuerst das erste Bild jedes Spiels, dann die weiteren, zuletzt die großen für die Großansicht.",
        "Gespeicherte Bilder laden schneller und auch, wenn die Quelle sie später entfernt. Noch nicht gespeicherte kommen wie bisher direkt von der Quelle.",
        "Die Statuskarte „Betrieb“ zeigt, wie viele Bilder gespeichert sind und wie viel Platz sie brauchen.",
    ]),
    ("0.11.18", "16.12.2026", [
        "Die Ansicht der Sammlung wählst du jetzt mit vier kleinen Zeichen statt Wörtern.",
        "In Vorschau, Kacheln und Plakat zeigt eine Karte beim Überfahren mit der Maus ein großes Bild, die Angaben der Spalten, Genres, Mein Stand und den Anfang der Beschreibung.",
        "Kacheln und Plakat haben die Kopfzeile zum Sortieren, sie bleibt beim Scrollen oben.",
        "Aufgeklappte Spiele mit Bild: Mein Stand und die weiteren Genres stehen wieder ab der Spalte Genre, Bild und Angaben links davon.",
        "Zufallsspiel und „Überrasch mich“ zeigen Karten mit Bild, Angaben und Genres; das Zufallsspiel groß mit Mein Stand.",
        "„eigenen Clip eintragen“ ist so unauffällig wie die Links daneben.",
    ]),
    ("0.11.17", "16.12.2026", [
        "Spiele ohne Bild von Steam zeigen jetzt Bilder aus IGDB, bei Retro-Spielen Bildschirmfotos von libretro und bei Wii, GameCube, DS und 3DS die Hülle von GameTDB.",
        "Die Quelle steht am Bild. Ist das Spiel dort nur über den Namen zugeordnet, ist die Beschriftung violett.",
        "Steam geht weiter vor. VR-Titel ohne Steam-Fassung bekommen weiter kein Bild.",
    ]),
    ("0.11.16", "16.12.2026", [
        "Die Sammlung hat oben rechts vier Ansichten: Liste wie bisher, Vorschau mit kleinem Bild vor dem Namen, Kacheln mit Bild und den wichtigsten Angaben, Plakat mit großen Bildern.",
        "Ein Klick auf eine Kachel klappt die Einzelheiten darunter auf. Die gewählte Ansicht bleibt beim nächsten Besuch.",
    ]),
    ("0.11.15", "16.12.2026", [
        "Aufgeklappte Spiele mit Bild zeigen jetzt drei Spalten: links Spielszene und Video, in der Mitte die Angaben, rechts Mein Stand und Beschreibung. So steht alles nebeneinander, statt nach unten zu rutschen.",
        "Am Handy steht das Bild zuerst, darunter Angaben und Mein Stand.",
    ]),
    ("0.11.14", "15.12.2026", [
        "Die Spielszene steht jetzt immer direkt unter den Angaben, egal wie lang Mein Stand und Beschreibung daneben sind.",
        "Bis zu acht Spielszenen von der Steam-Seite lassen sich mit den Pfeilen durchblättern; ein Klick auf das Bild zeigt es groß, auch dort mit Blättern und Pfeiltasten.",
        "„eigenen Clip eintragen“ steht jetzt klein in der Linkzeile unten; das Formular erscheint erst nach dem Klick.",
    ]),
    ("0.11.13", "15.12.2026", [
        "Aufgeklappte Spiele der Sammlung zeigen eine Spielszene von der Steam-Seite, klar als Steam-Fassung gekennzeichnet, auch in einer gemeinsamen Steam-/GOG-Zeile.",
        "„Gameplay ansehen“ oder „Trailer ansehen“ führt zum Video der Steam-Seite; ohne Video bleibt der Link zu Spielbildern und Trailern im Laden.",
        "Auf Wunsch trägst du je Spiel einen eigenen Clip mit Startzeit ein, etwa einen YouTube-Link mit „&t=95“; Länge und Anbieter stehen daneben.",
        "Das Zufallsspiel zeigt dieselben Medien mit einem größeren Bild.",
    ]),
    ("0.11.12", "15.12.2026", [
        "Neue Quelle für „VR per Mod“: die VRMods-List mit rund 250 VR-Mods, viele davon nicht im Flat2VR Index.",
        "Die Einzelheiten nennen bei diesen Mods Ersteller, Steuerung, Perspektive und den Komfort laut Liste.",
        "Weniger falsche Vorschläge unter „VR per Mod: ähnlicher Name“: Neuauflagen mit gleichem Namen und Automaten-Ports werden nicht mehr vorgeschlagen.",
    ]),
    ("0.11.11", "15.12.2026", [
        "Source-Ports aus dem Flat2VR Index gelten jetzt auch für Retro- und Konsolenspiele deiner Sammlung, etwa ein VR-Port, der ein N64-ROM verlangt.",
        "Verlangt ein Port die Dateien einer Konsole, zeigt ihn die PC-Fassung desselben Spiels nicht mehr an.",
        "Nennt der Index kein System, steht der Port als Vorschlag unter „Zu erledigen“.",
    ]),
    ("0.11.10", "15.12.2026", [
        "Sind alle VR-Titel bei den Spielerzahlen aktuell, holt der Abgleich mit dem Rest dieses Kontingents „Aktiv“ für weitere Spiele deiner PC-Sammlung.",
        "Dabei kommen gut bewertete Mehrspieler-Spiele zuerst dran (Steam ab 85 % bei mindestens 50 Rezensionen).",
    ]),
    ("0.11.9", "15.12.2026", [
        "VR-Ports und UEVR-Profile mit ähnlichem Namen (Remake, Definitive Edition, ein anderes Jahr) stehen unter „Zu erledigen“, „VR per Mod: ähnlicher Name“, mit „passt“ und „falsch“.",
        "Ein Spiel, das du in mehreren Launchern hast, bekommt seinen VR-Port jetzt auch dann, wenn beide Fassungen gleich heißen.",
    ]),
    ("0.11.8", "15.12.2026", [
        "„Was ist neu?“ markiert alle Versionen, die seit deinem letzten „Verstanden“ dazugekommen sind, mit „neu für dich“.",
        "Meta-Titel ohne Steam-Angabe zeigen die Spielfläche aus der Recherche (Feld Komfort), violett gekennzeichnet.",
        "Der Auftrag für die Recherche fragt die Spielfläche laut Store und die Mindestfläche ausdrücklich ab.",
    ]),
    ("0.11.7", "15.12.2026", [
        "VR-Platzbedarf: Die Einzelheiten nennen die Spielfläche (im Sitzen, im Stehen, Roomscale) und eine Mindestfläche, wo PCGamingWiki oder Steam sie angeben.",
        "Neuer Filter „Spielfläche“ in der Sammlung, etwa für Spiele, die im Sitzen gehen oder ohne Roomscale auskommen.",
        "Aus dem Text der Steam-Seite Gelesenes steht violett. Die Angaben füllen sich mit den nächsten Abgleichen.",
    ]),
    ("0.11.6", "15.12.2026", [
        "Die Version steht wie im Pokédex als Marke rechts oben; farbig, solange du die Neuerungen noch nicht gesehen hast.",
        "Nach einem Update nennt der Hinweis gleich die Punkte der neuen Version. „Alle Versionen“ zeigt die ganze Geschichte ab 0.1.0.",
        "Auf schmalen Bildschirmen stehen Name, Version, Suche und Thema in der ersten Zeile, Stand und Aktualisieren darunter.",
    ]),
    ("0.11.5", "14.12.2026", [
        "Zu erledigen: neuer Auftrag „UEVR: Qualität prüfen“ für PC-Spiele mit UEVR-Profil. Die Antwort zeigt erst eine Vorschau.",
        "Ist ein Profil laut Recherche gut oder mit Abstrichen spielbar, steht „VR per Mod“; Steuerung und Probleme stehen in den Einzelheiten.",
    ]),
    ("0.11.4", "14.12.2026", [
        "Schnellsuche: Strg+K (am Mac ⌘K) oder / öffnet von überall eine Suche über Sammlung und beide Wunschlisten. Enter führt zu den Einzelheiten.",
        "Die Lupe oben rechts öffnet sie ebenfalls. Die Legende „?“ erklärt die Tasten.",
    ]),
    ("0.11.3", "14.12.2026", [
        "Die README ist kurz. Einrichten, Ansichten und alle Versionen stehen in den Dateien unter docs/ im Repository.",
        "Scheitert das Vorrechnen der Ansichten, steht der Fehler einmal im Protokoll, statt still unterzugehen.",
    ]),
    ("0.11.2", "14.12.2026", [
        "Die letzte Karte der Einstellungen, „Betrieb“, zeigt den Zustand auf einen Blick: Speicher, Sicherungen, ruhende Quellen, letzte Abgleiche und Sperren.",
        "Ein Leistungstest misst mit einer erfundenen Sammlung in deiner Größe, ohne deine Daten anzufassen.",
    ]),
    ("0.11.1", "14.12.2026", [
        "Entscheidungen in der Sammlung („DE fehlt“ ignorieren, „Liste gilt“, „dieselbe Fassung“) sind deutlich schneller. Nur die betroffenen Zeilen werden neu geladen.",
        "Beschreibungen laden erst beim Aufklappen. Eine unveränderte Sammlung lädt der Browser nicht erneut.",
    ]),
    ("0.11.0", "14.12.2026", [
        "Deine Entscheidungen in der Sammlung stehen in einer eigenen Datei. Importe und Abgleiche können sie nicht mehr überschreiben.",
        "Sperrt eine Quelle den Abruf, ruht nur dieser Server 24 Stunden. Ein abgebrochener Abgleich setzt beim Zwischenstand fort.",
        "Das Tool sichert täglich, prüft die Sicherung monatlich und spielt sie auf Wunsch feldweise mit Vorschau ein.",
    ]),
    ("0.10.35", "14.12.2026", [
        "Bei Spielen mit mehreren Launchern zeigen die Einzelheiten abweichende Spielerzahlen und Spielmodi der jeweiligen Fassung.",
        "Mit aktivem LAN-Filter zählt jede passende Fassung. Die Sammlung zeigt an, welche LAN-Spielerzahl zu welchem Launcher gehört.",
    ]),
    ("0.10.34", "14.12.2026", [
        "Die Sammlung nutzt auch ausdrücklich eingetragenen Einzelspieler aus Playnite als Ersatzangabe. Die Quelle steht an der Spielerzahl.",
    ]),
    ("0.10.33", "14.12.2026", [
        "Bei unbekannter Spielerzahl und unbekanntem Spielmodus bleibt „max. Spieler“ leer. Ein belegter Einzelspielermodus erscheint als 1.",
    ]),
    ("0.10.32", "14.12.2026", [
        "Docker und Portainer können jetzt den Betriebszustand des VR-Navigators anzeigen. Dazu prüft der Dienst den Datenordner und einen aktivierten Zeitplan.",
    ]),
    ("0.10.31", "14.12.2026", [
        "Ein Klick auf die Versionsnummer in der Kopfzeile öffnet „Was ist neu?“.",
        "Nach einem Update weist die Startseite auf die neue Version hin. Mit „Gelesen“ blendest du den Hinweis in diesem Browser aus.",
    ]),
    ("0.10.30", "13.12.2026", ["Oberfläche intern nach Zuständigkeit aufgeteilt, sonst keine sichtbare Änderung"]),
    ("0.10.29", "13.12.2026", [
        "Unter Sammlung → Alle kannst du Plattformen kombinieren, die Spielerzahl bis zehn filtern und ein Zufallsspiel aus den Treffern ziehen.",
        "Übereinstimmende PC-Spiele aus mehreren Launchern stehen in einer Zeile. Die Spieldetails führen zu den verfügbaren Launchern.",
        "In „Jetzt“ und auf der Wunschliste zählt für den Vergleich mit Meta das günstigste verfügbare PC-Angebot einschließlich Keyshops.",
    ]),
    # Bis 0.10.28 je Version der Titel der Änderung (ausführlich ab 0.10.0 in docs/neu.md), ab 0.10.29 eigene Punkte.
    ("0.10.28", "19.11.2026", ["VR-Ports laut Flat2VR Index und UEVR-Profile laut UEVR Hub"]),
    ("0.10.27", "13.11.2026", ["Sammlung nach Erscheinungsjahr filtern und Genres ausschließen"]),
    ("0.10.26", "03.11.2026", ["Zweitkauf in „Jetzt“, Recherche zu Lenkrad und VR-Mods"]),
    ("0.10.25", "03.11.2026", ["Meinungen auch für die VR-Sammlung, „Zweitkauf lohnt“"]),
    ("0.10.24", "03.11.2026", ["„Zu erledigen“ herunterladen und als Auftrag"]),
    ("0.10.23", "03.11.2026", ["Steam-Konto hängt nur Apps mit VR an"]),
    ("0.10.22", "03.11.2026", ["Elf Stränge, unabhängige Quellen warten nicht mehr aufeinander"]),
    ("0.10.21", "03.11.2026", ["Quellen gleichzeitig in Strängen, Pausen je Server, Protokoll in Blöcken"]),
    ("0.10.20", "03.11.2026", ["Vorschau des Meinungs-Imports ohne „davon 0 neu“"]),
    ("0.10.19", "03.11.2026", ["Auftrag für die Recherche ohne Umbrüche mitten im Satz"]),
    ("0.10.18", "03.11.2026", ["Meinungs-Import meldet gespeicherte Meinungen"]),
    ("0.10.17", "03.11.2026", ["Recherche fragt Technik, Stand, Lobbys, Deutsch und Umfang"]),
    ("0.10.16", "03.11.2026", ["Wikidata und Wikipedia für Retro-Spiele, Filter getauscht"]),
    ("0.10.15", "03.11.2026", ["Links aus „Zu erledigen“, schnellere Ansichten"]),
    ("0.10.14", "02.11.2026", ["DekuDeals als zweite Quelle der Sammlung"]),
    ("0.10.13", "02.11.2026", ["GameTDB im Abgleich (GameCube, Wii, DS, 3DS, PS3), PS3 mit Redump, Probe Wikidata"]),
    ("0.10.12", "02.11.2026", ["„DE fehlt“ in „Zu erledigen“ mit „ignorieren“, Erscheinungstag von IGDB, Probe GameTDB"]),
    ("0.10.11", "02.11.2026", ["PlayStation-Spiele auch nicht aus Playnite in der Sammlung"]),
    ("0.10.10", "02.11.2026", ["Konsolenspiele der gg.deals-Sammlung nicht in der Sammlung PC"]),
    ("0.10.9", "02.11.2026", ["Spalte in der Sortieren-Auswahl, Lesezeichen bis 200 Seiten"]),
    ("0.10.8", "02.11.2026", ["Zeile bleibt beim Aufklappen stehen, PC-Genres unter Genre, Sortieren-Auswahl"]),
    ("0.10.7", "02.11.2026", ["Tooltips mit tatsächlichem Tief, Mein Stand ohne Zucken, Wertung farbig, Zeile unter der Maus"]),
    ("0.10.6", "02.11.2026", ["VR-Einzelheiten ohne Doppeltes, Mein Stand als Grafik, Filter Crossplay, Preisverlauf mit überm Tief und Links"]),
    ("0.10.5", "02.11.2026", ["Meta im Meta-Blau, Steam im dunklen Blau des Steam-Logos"]),
    ("0.10.4", "02.11.2026", ["Teurere Wege in den PC-Einzelheiten nur bis 8 % über dem günstigsten und nah am Tief"]),
    ("0.10.3", "02.11.2026", ["PC-Einzelheiten nur mit Preisen, die zählen; VR-Einzelheiten neu angeordnet"]),
    ("0.10.2", "02.11.2026", ["„ignorieren“, Besitz mit zweiter Quelle, Pakete, violett statt Ungefähr-Zeichen"]),
    ("0.10.1", "02.11.2026", ["Datenlücken geschlossen: ITAD-Titelsuche, Aktiv für Mehrspieler zuerst, Spieler aus der Recherche, Meta aktiv"]),
    ("0.10.0", "02.11.2026", ["Preismuster aus dem eigenen Verlauf, Crossplay"]),
    ("0.9.9", "02.11.2026", ["Gg.deals-Sammlung über das Lesezeichen „Seite lesen“"]),
    ("0.9.8", "02.11.2026", ["Kürzen in allen Tabellen, Einzelheiten im Raster der Zeile, Ladenfarben, Preisverlauf alle an/ab"]),
    ("0.9.7", "02.11.2026", ["Steam-Konto in der Sammlung, 18 Monate Preise, sortierbare Tabellen, Einzelheiten nach Priorität"]),
    ("0.9.6", "28.10.2026", ["Schlüssel-Hinweise kurz mit Klappe, Retro „Quellen gelten“"]),
    ("0.9.5", "28.10.2026", ["Spieler je Art, kein „2+“, VR-Sammlung mit Genre, Sprachen nur ohne Deutsch"]),
    ("0.9.4", "28.10.2026", ["„am Tief“ überall, Wo-Marken je Laden, Spalten, VR-Spielinfos"]),
    ("0.9.3", "28.10.2026", ["Spielzeit und zuletzt gespielt aus dem Steam-Konto, Mischung „Liegt brach“"]),
    ("0.9.2", "28.10.2026", ["Zu erledigen „Meinung fehlt“ mit Auftrag für die Recherche"]),
    ("0.9.1", "28.10.2026", ["Preisverlauf je Titel wie im eShopKompass"]),
    ("0.9.0", "28.10.2026", ["Läden einzeln über IsThereAnyDeal, Jetzt PC nach Laden"]),
    ("0.8.27", "28.10.2026", ["Jetzt „Alle“ als eine Tabelle mit PC- und VR-Wünschen"]),
    ("0.8.26", "28.10.2026", ["Trend zählt halb in „wo kaufen“"]),
    ("0.8.25", "28.10.2026", ["Preissturz auch für VR-Wünsche"]),
    ("0.8.24", "28.10.2026", ["PC-Wünsche ohne Steam-ID, Geheimtipp gedämpft"]),
    ("0.8.23", "28.10.2026", ["Eine Spaltenreihenfolge für alle Tabellen, Aktiv auch für PC"]),
    ("0.8.22", "28.10.2026", ["VR-Wünsche als Tabelle, Karte als Einzelheiten"]),
    ("0.8.21", "28.10.2026", ["Trend wöchentlich für alle Spiele ab 50 Rezensionen"]),
    ("0.8.20", "28.10.2026", ["Marken umrandet ohne „?“, Switch-Systemwahl als Menü, „hinzugefügt am“, Jetzt mit PC über VR"]),
    ("0.8.19", "28.10.2026", ["Spaltenreihenfolge, Wichtiges links, Nachschlagen rechts"]),
    ("0.8.18", "28.10.2026", ["Trend und Pflege, Preissturz aus eigenem Preisverlauf"]),
    ("0.8.17", "28.10.2026", ["Hinweis-Marken in ihrer Farbe, Wunschliste PC wie im eShopKompass, Gekauftes bleibt gewünscht, Jetzt mit Reitern"]),
    ("0.8.16", "28.10.2026", ["Retro-IGDB mit deinem Titel, GameCube, Wii und PlayStation über Spiel-ID und Seriennummer"]),
    ("0.8.15", "28.10.2026", ["Urteil „wo kaufen“ aus Gemessenem, Gründe in der Zeile „Wo“"]),
    ("0.8.14", "28.10.2026", ["Sammlung schneller (Server hält sie bereit, Vorladen, Genre-Blasen in einem Messdurchgang)"]),
    ("0.8.13", "28.10.2026", ["Preise als Links, SimRacing und Geheimtipp farbig, Retro-Genre und Sprachen, Zu erledigen klärt selbst"]),
    ("0.8.12", "28.10.2026", ["Wunschliste PC und Jetzt laden wieder"]),
    ("0.8.11", "28.10.2026", ["PC-Wunschliste mit Spielinfos, Jetzt für alle Wünsche"]),
    ("0.8.10", "28.10.2026", ["Mein Stand in den Einzelheiten wieder gleich nach der Spalte „Spiel“"]),
    ("0.8.9", "28.10.2026", ["VR-Titel am PC ohne Playnite-Eintrag in allen Abrufen, Retro früher bei IGDB"]),
    ("0.8.8", "28.10.2026", ["Retro-Spielinfos aus der libretro-database, eigene Ordner-Listen als erste Quelle"]),
    ("0.8.7", "28.10.2026", ["Wunschliste PC zuerst mit Paketen und DLC, VR-Titel in der Sammlung PC, Liste als CSV"]),
    ("0.8.6", "28.10.2026", ["Beschleunigt auffüllen, DSiWare-Liste, strengere ähnliche Namen"]),
    ("0.8.5", "28.10.2026", ["Lenkrad auch für VR-Titel, SimHub als zweite Liste, Nexus-Spieleliste in Seiten zu 80"]),
    ("0.8.4", "28.10.2026", ["Retro 3DS über den Produktcode, ähnliche Namen in Zu erledigen"]),
    ("0.8.3", "28.10.2026", ["Marke Lenkrad aus Steam-Schlagwörtern und der Liste der Rennsimulationen"]),
    ("0.8.2", "27.10.2026", ["Wunschliste mit Unterreitern VR und PC"]),
    ("0.8.1", "27.10.2026", ["VR per Mod aus PCGamingWiki und Nexus Mods"]),
    ("0.8.0", "27.10.2026", ["IGDB im Abgleich, Rangfolge je Feld, Verbindungstest im Hintergrund"]),
    ("0.7.7", "27.10.2026", ["Nexus-Schlüssel, Mein Stand bei wenigen Spalten im Bild"]),
    ("0.7.6", "27.10.2026", ["Switch-Filter wie im eShopKompass, langsameres Gleiten, Link in der eShopKompass-Marke"]),
    ("0.7.5", "27.10.2026", ["Switch 2 wie im eShopKompass, ruhigeres Gleiten, Rezensionen über die Store-Schnittstelle"]),
    ("0.7.4", "27.10.2026", ["Reiter je Familie, Einstellungen, Proben nachgeschärft"]),
    ("0.7.3", "27.10.2026", ["Switch-Sammlung aus dem eShopKompass (nur lesend, eigenes Netz)"]),
    ("0.7.2", "27.10.2026", ["Darkmode gedämpft, Wertung als Zahl, alle aufklappen, Proben nachgebessert"]),
    ("0.7.1", "27.10.2026", ["Einzelheiten aus den Steam-Details, Aufklappen ohne Springen"]),
    ("0.7.0", "27.10.2026", ["Proben der neuen Quellen im Verbindungstest"]),
    ("0.6.2", "27.10.2026", ["Einzelheiten nur mit Mehrwert, Quellen als Tabelle"]),
    ("0.6.1", "27.10.2026", ["Sammlung: violett statt Ungefähr-Zeichen, Launcher, Genres einzeilig, Mein Stand fest"]),
    ("0.6.0", "27.10.2026", ["Sammlung wie im eShopKompass, Bibliothek als Reiter VR"]),
    ("0.5.8", "27.10.2026", ["Sammlung öffnet bei PC, Reiter in Familienfarben, PS3 / Vita"]),
    ("0.5.7", "27.10.2026", ["Retro: „DE fehlt“ aus No-Intro, Redump und Retool, Filter Sprache"]),
    ("0.5.6", "27.10.2026", ["Retro-Liste aus dem ROM-Ordner, Reiter Sammlung, Kopfleiste blendet aus"]),
    ("0.5.5", "27.10.2026", ["Entdecken je System: Konsolenspiele bleiben in der Sammlung"]),
    ("0.5.4", "26.10.2026", ["Aufpreis wieder rot, Keyshops zählen, Links direkt zum Spiel"]),
    ("0.5.3", "22.10.2026", ["Erster Abgleich fünf Minuten nach dem Start"]),
    ("0.5.2", "22.10.2026", ["Steam-Wunschliste abschaltbar"]),
    ("0.5.1", "22.10.2026", ["Nachbessern: Nachtragen leicht gemacht, Meta-Wunschliste sauber, Jetzt nah am Bestpreis"]),
    ("0.5.0", "22.10.2026", ["Wunschliste abgleichen: eine Stelle für Wünsche, Läden als Spiegel"]),
    ("0.4.9", "22.10.2026", ["Aufräumen: Bestpreis über beide Läden, volle Breite, Crossbuy-Begriff"]),
    ("0.4.8", "22.10.2026", ["Übersicht: Titelkarte mit festen Preisfeldern, Menüs, Crossbuy-Herkunft"]),
    ("0.4.7", "22.10.2026", ["Gemessene Kaufgründe: Steam-Spieler und Updates, VRDB"]),
    ("0.4.6", "22.10.2026", ["Aufgeräumte Titelzeile: Leiste zum Bestpreis, eine Wertungsskala, Klappe „Mehr“"]),
    ("0.4.5", "22.10.2026", ["Wertungen beider Läden, Sortierung und Filter in Wunschliste und Bibliothek"]),
    ("0.4.4", "22.10.2026", ["Merkmale mit Steam-Details abgleichen"]),
    ("0.4.3", "22.10.2026", ["Bestpreis-Leiste in Jetzt, Feinschliff in Entdecken, gg.deals alle Seiten"]),
    ("0.4.2", "22.10.2026", ["Reine Konsolenspiele (etwa PS4) aus Bibliothek und Sammlung ausklammern"]),
    ("0.4.1", "22.10.2026", ["Steam-Rezensionen für Entdecken: Wertung, Bekanntheit, Geheimtipps"]),
    ("0.4.0", "22.10.2026", ["Entdecken: ganze PC-Sammlung filtern, sortieren, Vorschläge ziehen"]),
    ("0.3.4", "22.10.2026", ["Herkunft je Titel, Bundles mit Inhalt, gg.deals per Lesezeichen, Import-Art wählbar"]),
    ("0.3.3", "22.10.2026", ["Meinungen aus der Recherche als Datei einlesen und je Titel zeigen"]),
    ("0.3.2", "22.10.2026", ["Bestpreis je Shop aus 24 Monaten statt Abstand, Differenz klein, Abrufzeit nur bei Veraltung"]),
    ("0.3.1", "22.10.2026", ["Zuordnung für alle Titel: Meta-ID für Käufe, Steam-ID prüfen, Namen lernen, Zu erledigen"]),
    ("0.3.0", "22.10.2026", ["Konten automatisch einlesen: Steam, gg.deals-Wunschliste, Sharenite, Meta-Wunschliste, ein Importfeld"]),
    ("0.2.8", "22.10.2026", ["Feinschliff: Wunsch entfernen, kein Crossbuy rot, Ausrichtung und Einrückung"]),
    ("0.2.7", "22.10.2026", ["Ausführlicheres Protokoll, Suche unter dem Namen aus dem Link"]),
    ("0.2.6", "22.10.2026", ["Einstellungen klappen Teile statt Karten, Zusammenführen mit Namenswahl"]),
    ("0.2.5", "22.10.2026", ["Lesezeichen scrollt auch Listen mit eigenem Rollbalken"]),
    ("0.2.4", "22.10.2026", ["Lesezeichen „Meta-Käufe lesen“ übergibt direkt an das Tool"]),
    ("0.2.3", "22.10.2026", ["Meta-Käufe nach dem Aufbau der Seite lesen, Seite springt nicht mehr"]),
    ("0.2.2", "22.10.2026", ["Ansicht und Bedienung wie im eShopKompass"]),
    ("0.2.1", "22.10.2026", ["Betrieb wie im eShopKompass: Live-Protokoll, Verbindungstest, Hinweise, Ruhezeit"]),
    ("0.2.0", "21.10.2026", ["Live-Preise von QuestStoreDB, Steam und gg.deals"]),
    ("0.1.2", "21.10.2026", ["Wunschliste blendet Besessenes aus"]),
    ("0.1.1", "21.10.2026", ["Umbenennung in VR-Navigator"]),
    ("0.1.0", "21.10.2026", ["Grundgerüst: Bibliothek, Wunschliste und Importe"]),
]

# Das Tool gibt sich immer als es selbst zu erkennen. Antwortet eine Quelle mit
# einer Sperre (403, 429) oder einer Prüfseite, hört es auf, statt sich zu tarnen.
USER_AGENT = f"vr-navigator/{VERSION} (privates Sammlungs-Tool)"
BLOCKED = (403, 429)


# Einzige Ausnahme von „nur öffentlich“ (0.7.3, Entscheidung 27.10.2026): die Sammlung des eShopKompass im
# eigenen Netz, nur diese eine Adresse, nur lesend, nur per Umgebungsvariable im Stack (nie aus der Oberfläche)
ESHOP_PATH = "/api/sammlung"


def eshop_url():
    """Adresse der Sammlung des eShopKompass aus ESHOP_URL (etwa http://eshop-kompass:8787), sonst ""."""
    base = os.environ.get("ESHOP_URL", "").strip().rstrip("/")
    p = urllib.parse.urlsplit(base)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.query or p.fragment \
            or p.path not in ("", "/"):
        return ""
    return base + ESHOP_PATH


def eshop_link():
    """Adresse des eShopKompass für Links im Browser aus ESHOP_LINK (etwa http://server.home.arpa:8787), sonst ""."""
    base = os.environ.get("ESHOP_LINK", "").strip().rstrip("/")
    p = urllib.parse.urlsplit(base)
    return base if p.scheme in ("http", "https") and p.hostname and not (p.username or p.password or p.query or p.fragment) else ""


def blocked_target(url):
    """Grund, warum das Tool eine Adresse nicht abruft, sonst "". Abgerufen wird nur das
    öffentliche Internet: Eigene Links könnten sonst Geräte im Heimnetz oder
    den Server selbst ansprechen. Geprüft wird jede Adresse, die der Name ergibt; lässt er sich
    hier nicht auflösen (etwa hinter einem Proxy), entscheidet der Abruf selbst."""
    p = urllib.parse.urlsplit(str(url or ""))
    own = eshop_url()
    if own and str(url) == own:
        return ""
    if p.scheme not in ("http", "https"):
        return "nur http und https"
    if p.username or p.password:
        return "Adresse mit Zugangsdaten"
    try:
        port = p.port or (443 if p.scheme == "https" else 80)
        infos = socket.getaddrinfo(p.hostname or "", port, proto=socket.IPPROTO_TCP)
    except (OSError, ValueError, UnicodeError):
        return ""
    for info in infos:
        try:
            ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        except ValueError:
            continue
        if not ip.is_global:
            return "Adresse nicht öffentlich"
    return ""


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Weiterleitungen nur ins öffentliche Internet."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        why = blocked_target(newurl)
        if why:
            raise urllib.error.URLError(f"Weiterleitung abgelehnt: {why}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), _SafeRedirect)


class FetchError(Exception):
    def __init__(self, url, status, detail=""):
        super().__init__(f"{status} bei {url} {detail}".strip())
        self.url, self.status = url, status


MAX_BODY = 20 << 20      # größte Antwort, gepackt und entpackt: Shopseiten haben unter 2 MB


def _inflate(raw, wbits):
    d = zlib.decompressobj(wbits)
    out = d.decompress(raw, MAX_BODY + 1)
    if len(out) > MAX_BODY:
        raise ValueError("Antwort zu groß")
    return out


def _decode(raw, enc):
    if enc == "gzip":
        return _inflate(raw, 16 + zlib.MAX_WBITS)
    if enc == "deflate":
        try:
            return _inflate(raw, zlib.MAX_WBITS)
        except zlib.error:
            return _inflate(raw, -zlib.MAX_WBITS)
    return raw


def request(url, ua=None, timeout=25, encoding="gzip, deflate", headers=None, data=None, raw=False):
    """HTTP GET (mit data POST, etwa IGDB) ohne Ausnahme: liefert Status, Text und Kopfdaten für die Diagnose.
    Mit raw (0.10.13, gepackte Datenbanken) stehen die Bytes unter „body“, der Text bleibt leer."""
    headers = {
        "User-Agent": ua or USER_AGENT,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
        "Accept-Encoding": encoding,
        **(headers or {}),
    }
    want_raw = raw
    req = urllib.request.Request(url, headers=headers, data=data)
    out = {"url": url, "status": 0, "text": "", "enc": "", "server": "", "error": ""}
    out["error"] = blocked_target(url)
    if out["error"]:
        return out
    try:
        try:
            resp = _opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            resp = e                      # Fehlerseiten haben auch einen Inhalt
        with resp:
            raw = resp.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                raise ValueError("Antwort zu groß")
            out["status"] = getattr(resp, "status", None) or resp.getcode()
            out["enc"] = (resp.headers.get("Content-Encoding") or "").lower()
            out["server"] = resp.headers.get("Server") or ""
            out["final"] = resp.geturl() if hasattr(resp, "geturl") else url   # nach Umleitungen (0.7.2, Diagnose)
            out["etag"] = resp.headers.get("ETag") or ""                       # 0.10.28: für If-None-Match
            if out["enc"] not in ("", "identity", "gzip", "deflate") and encoding != "identity":
                return request(url, ua, timeout, "identity", headers, data, want_raw)   # z. B. Brotli
            if want_raw:
                out["body"] = _decode(raw, out["enc"])
                return out
            charset = resp.headers.get_content_charset() or "utf-8"
            out["text"] = _decode(raw, out["enc"]).decode(charset, errors="replace")
    except Exception as e:                # Zeitüberschreitung, DNS, TLS
        out["error"] = str(e)[:160]
    return out


def fetch(url, timeout=25, ua=None, headers=None, data=None, raw=False, meta=None):
    """HTTP GET (mit data POST), gibt Text zurück, mit raw die Bytes. Wirft FetchError mit Statuscode.
    Mit meta (ein Dict, 0.10.28) stehen danach Status und ETag darin, etwa 304 nach If-None-Match."""
    r = request(url, ua, timeout, headers=headers, data=data, raw=raw) if raw else request(url, ua, timeout, headers=headers, data=data)
    if r["error"]:
        raise FetchError(url, 0, r["error"])
    if r["status"] >= 400:
        raise FetchError(url, r["status"])
    if meta is not None:
        meta.update(status=r["status"], etag=r.get("etag") or "")
    return r.get("body", b"") if raw else r["text"]


def challenge(text):
    """Prüfseite statt Inhalt (Cloudflare „Just a moment…“), sonst "". Das Hintergrundskript
    „challenge-platform“ allein genügt nicht: Es steht auch in normalen Seiten."""
    t = str(text or "")[:200_000]
    if "cf_chl_opt" in t or "<title>Just a moment" in t:
        return "Prüfseite von Cloudflare"
    return ""
