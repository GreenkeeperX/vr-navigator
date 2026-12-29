# Was ist neu

Neueste Version zuerst. Bis 0.10.28 standen diese Einträge oben in der README; sie sind hier unverändert gesammelt.

## 0.11.99

- **LaunchBox-Datenbank als Quelle für fehlende Spielerzahlen** (Entscheidung 29.12.2026; `app/launchbox.py`). Unter „Einlesen“,
  „Spielerzahlen: LaunchBox-Datenbank“, wählst du die heruntergeladene `Metadata.zip` (rund 110 MB). Der Server schreibt sie stückweise auf
  die Platte, liest sie im Hintergrund schrittweise und löscht sie danach. Übrig bleibt `launchbox.json` mit Name, Jahr und Höchstzahl.
  - Von Hand, weil die robots.txt der Website ZIP-Dateien von automatischen Abrufen ausnimmt.
  - Die Zahl füllt nur Lücken: Eine Quelle nennt Mehrspieler, keine eine Zahl. LaunchBox sagt nicht, ob sie online oder an einem Gerät gilt.
    Deshalb bleibt sie violett, steht in den Einzelheiten als „höchstens n“ und nie bei einer Art. Eine 1 zählt nicht.
  - Zugeordnet wird bei gleichem System und gleichem Namen, wenn das Jahr passt (PC ein Jahr Abstand, Konsolen drei). Nennen mehrere passende
    Einträge verschiedene Zahlen, bleibt die Lücke.
  - „Quellen im Vergleich“ misst sie mit, neu als „Höchstzahl, gleich welcher Art“.
- **„Quellen im Vergleich“ steht beim Abgleich** direkt unter „Quellen“. Bisher lag der Zustand der Quellen dort und ihr Vergleich im Status.
- **„Recherche: Spielerzahl“** zählt Widersprüche getrennt vom Rest. Seit 0.11.93 stehen dort alle Mehrspieler-Spiele ohne Zahl; der Text
  sprach noch von Widersprüchen. Der Rest heißt jetzt freiwillig.

## 0.11.98

- **Karte „Benachrichtigungen“ in allen Tools gleich** (Entscheidung 29.12.2026). Bisher hatte jedes Tool ein eigenes Formular, mit anderer
  Anordnung und anderen Schriftgrößen. Jetzt kommt es aus einem gemeinsamen Baustein (`js/meldeform.js`, Stand 1), der HTML, Maße und
  Absenden enthält; je Tool bleibt nur, was gemeldet wird.
  - Adresse von ntfy, Kanal, Token und Adresse des Tools stehen in einer Reihe, bei wenig Platz zwei und zwei, am Handy untereinander.
  - „Was gemeldet wird“ 15 px, Haken 14 px, Feldnamen und Hinweise 13 px.
  - Lehnt der Server eine Eingabe ab, steht der Grund neben den Knöpfen, und das Getippte bleibt stehen.

## 0.11.97

- **Ein Zugang zu ntfy für alle Tools** (Entscheidung 29.12.2026), nach den
  [gemeinsamen Regeln](https://github.com/GreenkeeperX/Bestpreis-Validator/blob/main/docs/benachrichtigungen.md#ein-zugang-für-alle-tools):
  Ist der Ordner der gemeinsamen Geräteliste eingehängt, liegen Adresse und Token dort in `ntfy.json` (`app/ntfy.py`, wieder gleich mit der
  Kaufzentrale). Kanal, Auswahl, an und aus bleiben je Tool. Am Stack ändert sich nichts, wenn `geraete` schon eingehängt ist.
  - Ein schon eingetragener, abweichender Zugang bleibt, der Haken „Eigene Adresse und eigenes Token“ ist dann gesetzt. Fehlt der Ordner,
    gilt die letzte Kopie in `melden.json`.
  - Schreiben darf den gemeinsamen Zugang nur ein freigeschaltetes Gerät, auch bei ausgeschaltetem Gast-Modus. Strenger als in der
    Kaufzentrale: Ein hier eingetragener Zugang kommt nicht beim Start in den Ordner, sondern erst beim Speichern an einem solchen Gerät.
    Ohne Gast-Modus könnte ihn jeder im Heimnetz eingetragen haben.
  - Eine neue Adresse verlangt auch das Token neu, sonst ließe sich das gespeicherte damit abgreifen.
- **Klickfläche der Haken** unter „Was gemeldet wird“ endet am Text. Bisher reichte sie über die ganze Zeile.
- Der Test `test_source_last_success` hing von der Sekunde ab, in der er lief: Sein „Fehler“ war keiner. Jetzt antwortet die Quelle mit 403.

## 0.11.96

- **Healthcheck wie in der Kaufzentrale** (Entscheidung 29.12.2026), nach den
  [gemeinsamen Regeln](https://github.com/GreenkeeperX/Bestpreis-Validator/blob/main/docs/betrieb.md): `/healthz` prüft jeden Dienst im
  Hintergrund, nicht nur den Zeitplan (`betrieb.gesund`). Das sind Abgleich, Sicherung, Benachrichtigungen und das Vorrechnen der Ansichten,
  alle an einer Stelle gestartet (`server.dienste`). Ist einer beendet, kommt 503 mit „Dienst läuft nicht mehr: Sicherung“.
- Mit `AUTO_SYNC=0` fehlt nur der Abgleich, die übrigen Dienste zählen weiter.
- Unverändert: Zeiten im Image, Weg, Aufbau der Antwort. Eine gesperrte Quelle, wenig Speicher oder eine alte Sicherung machen den Container
  nicht „unhealthy“, das zeigen die Statuskarte und die Benachrichtigungen. Am Stack ändert sich nichts.

## 0.11.95

- **Meldeschwellen** nach dem Grundsatz der Kaufzentrale (Entscheidung 28.12.2026): nur, was man sonst verpasst und was sich nicht von selbst
  erledigt (`betrieb.stoerungen`).
  - **Abgleich:** seit 48 Stunden kein vollständiger Lauf bei eingeschaltetem Zeitplan (`abgleich_steht`; bei großem Abstand das Doppelte davon) statt
    nach jedem Abbruch. Dasselbe steht als Problem in der Statuskarte.
  - **Quelle:** seit sieben Tagen und mindestens drei Läufen nichts geliefert, davor schon (`stille_quellen`). Der Stand je Quelle merkt sich dafür
    `bad_at` und `bad_n`; vorher zählte die Zeit seit dem letzten Erfolg, und eine Quelle, die nur wöchentlich fragt, hätte sich nach einem einzigen
    Fehlschlag gemeldet. Ein Lauf, den eine Sperre mittendrin beendet, zählt als geliefert. Nach dem Update beginnt die Zählung neu.
  - **Speicher:** Problem ab 1 GB statt 500 MB, auch in der Statuskarte; für die Meldung erst ab 2 GB wieder in Ordnung.
  - **Sicherung:** wie bisher drei Tage und der Wiederherstellungstest; „noch keine Sicherung“ meldet sich nicht, die erste kommt von selbst.

## 0.11.94

- **Störungen aufs Handy** (Entscheidung 28.12.2026): Karte „Benachrichtigungen“ in den Einstellungen, über einen eigenen ntfy-Server, aus bis zum
  Einrichten ([docs/benachrichtigungen.md](benachrichtigungen.md)). Gemeldet werden die Probleme der Statuskarte und Quellen, die der Abgleich
  seit mindestens drei Tagen vergeblich fragt (`melden.stille_quellen`, über `ok_at`). Einzelne Fehlschläge und Ruhezeiten nicht.
- Je Art ein Haken: Sicherung, Speicher, Abgleich, Quelle (`melden.ARTEN`; die Art eines Problems nennt `betrieb.view` in `arten`).
- Jede Störung einmal, nach dem Beheben wieder scharf; was nicht ankommt, geht in der nächsten Runde (alle 30 Minuten) hinaus. Lässt sich der Stand
  bei voller Platte nicht speichern, gilt er im Arbeitsspeicher, damit dieselbe Meldung nicht jede Runde kommt.
- Nachts von 22 bis 8 Uhr still, in der Zeitzone des Browsers (der Container läuft meist in UTC). `#status` in der Adresse öffnet die Statuskarte.
- Der Versand (`app/ntfy.py`) ist unverändert aus dem Bestpreis-Validator übernommen: Das Token geht nur an die eingetragene Adresse, Weiterleitungen
  und Proxys gelten nicht. Einstellungen und Token stehen in `melden.json`, nicht in der Sicherung und nicht im Browser.

## 0.11.93

- **Mehrspieler aus der Zahl:** Nennt libretro (oder GameTDB, Wikidata, DekuDeals) zwei oder mehr Spieler, zählt das Spiel als Mehrspieler, auch wenn
  IGDB nur „Single player“ führt. Bis dahin stand die Zahl da, der Filter „Mehrspieler“ ließ das Spiel aber aus. Bei Retro-Spielen ist IGDBs Angabe
  oft unvollständig. Wer nur Einzelspieler führt, nennt der Tooltip (`solo_alt`). „Nur Einzelspieler“ laut Steam oder Recherche geht weiter vor.
- **Keine verlorenen Zahlen:** DekuDeals und GameTDB füllen die Online-Zahl auch dann, wenn schon eine Zahl für ein Gerät da ist.
- **Auftrag „Spielerzahl prüfen“** nimmt alle Mehrspieler-Spiele ohne Zahl auf, 30 je Auftrag: erst Widersprüche, dann VR, PC, Konsolen, je
  Gruppe die besser bewerteten zuerst. In „Quellen im Vergleich“ steht statt „davon im Auftrag“, wie viele schon ohne Ergebnis recherchiert sind.

## 0.11.92

- **Wie oft fehlt die Spielerzahl?** „Quellen im Vergleich“ (Einstellungen, Status) zählt die Mehrspieler-Spiele ohne Zahl, getrennt nach VR,
  PC und Konsolen mit Retro (`quellen.ohne_zahl`). Dazu steht, wie viele davon schon im Auftrag „Spielerzahl“ sind und bei wie vielen
  Spielen mit Online-Modus die Online-Zahl fehlt. Grundlage für die Entscheidung, ob die Recherche auch diese Spiele aufnimmt.
- **Wo fehlt sonst etwas?** Darunter steht je Gruppe, bei wie vielen Spielen Genre, Erscheinungsjahr, Spielzeit, Wertung oder Beschreibung ganz
  fehlen (`quellen.luecken`). So zeigt sich, wo eine neue Quelle am meisten bringt.

## 0.11.91

- **Recherche „Spielerzahl“** (Zu erledigen; `aufgaben.py`, Liste `players`): Spiele mit Widerspruch (`pl_doubt`, violett, zuerst) und solche,
  deren einzige Zahl nur für ein Gerät gilt (`pl_local`). Der Auftrag fragt die Höchstzahl je Art ab (online, an einem Gerät, Koop online,
  Koop an einem Gerät), jede mit Link. Die Antwort kommt über Einlesen, erst als Vorschau, und steht als `r_players` in `eingaben.json`.
  - Zahlen der Recherche gelten nur, wo keine Datenbank eine nennt. Belegen sie zwei verschiedene Websites, gelten sie als bestätigt, mit
    einer bleiben sie violett. Ohne Link wird nichts übernommen. „unklar“ kommt je nach Alter des Spiels wieder.
- **Neue Quellen finden:** Der Auftrag prüft nebenbei, welche Website solche Zahlen für viele Spiele nennt, ob sie eine Schnittstelle hat und
  was sie zu automatischen Abrufen sagt (`quellen_tipps`, abgelegt in `quellen_tipps.json`). „Quellen im Vergleich“ zählt dazu, auf welchen
  Websites die Recherche fündig wurde (`quellen.funde`). Eingebaut wird nichts von selbst.

## 0.11.90

- **Spielerzahlen behalten ihre Art:** DekuDeals nennt oft „Offline: 1“. Das gilt für ein Gerät, wurde aber als Höchstzahl des ganzen Spiels
  gelesen. Jetzt legt `merge_deku` Offline und Online getrennt in `plm` ab. Eine 1 von DekuDeals, libretro oder GameTDB (`PL_GERAET`) ist
  neben einem Online-Modus kein Widerspruch mehr: Sie steht in `pl_local`, die Oberfläche zeigt ein normales „2+“ mit der Zahl an einem Gerät
  im Tooltip. `pl_doubt` (violett) bleibt für echte Widersprüche, etwa Splitscreen laut Steam und 1 an einem Gerät laut DekuDeals.
- **Quellen im Vergleich** (Einstellungen, Status; `app/quellen.py`, ohne Netz): Je Angabe steht da, wie oft eine Quelle von den anderen
  abweicht. Verglichen werden Mehrspieler ja oder nein, Spieler an einem Gerät, Spieler online und das Erscheinungsjahr, gelesen aus den
  Angaben je Quelle vor dem Zusammenführen.
  - **weicht ab:** anders als mindestens eine andere Quelle. **allein dagegen:** Mindestens zwei andere sind sich einig, nur diese nicht.
  - Auffällig (violett) ab 15 % allein bei mindestens 30 solchen Spielen (`MIN_ANTEIL`, `MIN_BASIS`); beim Jahr zählt erst mehr als ein Jahr
    Unterschied (`JAHR_TOL`). Bis zu 20 Beispiele im Tooltip.
  - Nur eine Messung: Sie ändert keine Angabe und keine Rangfolge. Playnite ist keine unabhängige Quelle, es übernimmt Angaben oft selbst.
    Switch-Spiele aus dem eShopKompass zählen nicht mit, dort vergleicht er selbst.

## 0.11.89

- **Widersprüche bei der Spielerzahl:** Jede Quelle füllte bisher nur Lücken, am Ende prüfte niemand, ob alles zusammenpasst. So stand bei
  einem Spiel „2+ online“ (Online-Modus laut Steam oder IGDB, ohne Zahl) und zugleich „max. Spieler 1“, weil eine andere Quelle 1 nennt
  (am PC DekuDeals, das oft nur „Offline: 1“ kennt, bei Retro-Spielen auch libretro, GameTDB oder Wikidata). Jetzt prüft
  `collection.pl_check` jede Zeile, nachdem alle Quellen zusammengeführt sind, und noch einmal nach den Angaben des VR-Titels (`_vr_fill`):
  - Nennt eine Quelle Mehrspieler, gilt eine Höchstzahl unter 2 nicht, gleich aus welcher Quelle (DekuDeals, libretro, GameTDB, Wikidata,
    Playnite). Die Zahl fällt weg, die Angabe der Quelle steht in `pl_doubt` (`n`, `src`). Die Oberfläche zeigt „2+“ violett, der Tooltip nennt den Widerspruch.
  - Die Höchstzahl ist nie kleiner als die Zahl einer einzelnen Art in `plm`, etwa Koop online laut IGDB oder eine Zahl aus der Recherche.
  - Ohne Mehrspieler bleibt eine 1 stehen (Einzelspieler).
- **Filter „ab 2 Spieler“** zählt jedes Spiel mit einer Mehrspieler-Art als 2, nicht nur solche mit der Marke „multi“.
- **Status:** Zeile „Widerspruch Spielerzahl“ mit der Zahl der Spiele (`betrieb.view(pl_doubt=…)`, aus `server.pl_doubt`), die ersten 40 Namen
  im Tooltip. Nur zum Nachsehen: Der Status bleibt „alles in Ordnung“, denn die Regel löst den Fall schon, und es gibt nichts von Hand zu bestätigen.

## 0.11.88

- **Gast-Ansicht:** Der Hinweis unter „Gerät freischalten“ heißt „Du befindest dich in der Gast-Ansicht.“ statt „Das ist die Gast-Ansicht.“
  Er steht nicht mehr fett. Baustein „Zugang“ Stand 11, gleich in allen drei Tools.

## 0.11.87

- **„?“ immer am selben Platz:** Die Legende öffnet über `#helpBtn` in der Kopfzeile, wie im eShopKompass. Bisher stand „?“ in der
  Werkzeugzeile von `listBar`: je nach Filtern an anderer Stelle, und in den PC-Wünschen, der Sammlung und den Einstellungen gar nicht.
- **Legende als Fenster** (`dialog#legende`, `openLegend`): drei Abschnitte, zuerst der zur offenen Ansicht. Neu darin: die Zeichen von Mein
  Stand und die Marken VR, VR per Mod, VR-Mod und Geheimtipp.
- **Kopfzeile springt nicht mehr:** Der Platz der Bildlaufleiste bleibt frei (`scrollbar-gutter`), auch wenn eine Ansicht ganz auf den
  Bildschirm passt. Vorher rückten beim Wechsel alle Knöpfe um rund 15 px.
- **Am Handy** steht der Knopf für hell und dunkel vor „Aktualisieren“ in der zweiten Zeile, weil oben „?“ dazukam.
- **Antworten rund 40 ms früher** (aus dem Pokédex übernommen): `disable_nagle_algorithm`. Kopfzeilen und Inhalt gehen als zwei Pakete hinaus,
  das zweite wartete bisher auf die Bestätigung des ersten.
- **Packen ab 1,4 KB** statt ab 20 KB (`PACKEN_AB`), Bilder gar nicht mehr. Seite und Versionsgeschichte mit ETag. Messung in `docs/leistung.md`.

## 0.11.86

- **Startseite wieder so schnell wie vor dem Reiter Mitspieler:** Die Zeilen des Reiters steckten in `/api/state` und kamen bei jedem Öffnen
  mit. Jetzt holt sie der Reiter selbst (`GET /api/mates`, ETag, auch für Gäste), der Zustand nennt nur `mates_n`. Nach einem Abgleich fragt
  der offene Reiter nach, bis dahin bleibt die Liste stehen. Messung in `docs/leistung.md`.
- **Preis für Mitspieler in der Sammlung schlanker:** `server.slim` lässt leere und nicht gezeigte Felder weg.
- **Updates laden weniger:** Stile und Skripte tragen die Prüfsumme ihres Inhalts in der Adresse statt der Version (wie im Pokédex). Der
  Server liest und packt jede Datei nur einmal.

## 0.11.85

- **Sammlung ohne feste Preisspalten (Entscheidung 23.12.2026):** `mppCols` hängt nur noch am Filter „Preis“. Bisher bekamen Gäste die
  Spalten Preis und Wo immer, damit auch jeder in der Gast-Ansicht. Die Zeile „Preis“ in den Einzelheiten der Gäste bleibt.
- **„Günstig zum Mitspielen“** setzt zusätzlich den Filter „Mehrspieler“. Einzelspieler standen darin, weil die Auswahl nur den Import und
  Steam fragte: Nannte der Import „Mehrspieler“, Steam aber „Einzelspieler“, blieb der Preis hängen. Jetzt gelten die Arten, die in der Zeile
  stehen (`mitspieler.kinds`, `needs_copy`, Feld `mate`). Spiele nur mit Lokal oder Splitscreen fallen heraus, zweifelhafte Steam-IDs
  (`store_doubt`) bekommen gar keinen Preis.
- **Jetzt, Mitspieler wie der Reiter PC:** `pcwish.mates` baut die Zeilen wie die PC-Wünsche, die Oberfläche zeigt sie mit `pcTable` und
  `pcDetail`: elf Spalten, Einzelheiten mit Bild, Läden und Preisverlauf, Sortieren über Auswahl und Spaltenköpfe, Laden, „alle
  aufklappen“ und die vier Ansichten. Die eigene kleine Tabelle (`matesPart`, `mitspieler.near_list`) ist weg.
- **Jetzt, PC:** Die Auswahl „Sortieren“ wirkte dort nicht (immer „Nah am Tief“). Behoben.
- **VR-Preise ohne Ladenwort:** `vrPrice` schreibt „Keyshop“ oder „Händler“ nicht mehr hinter den Preis. Der Laden steht unter „Wo“ und im Tooltip.
- **Reihenfolge der Preise:** erst die Wunschliste, dann Mehrspielerspiele (alle 20 Stunden), dann die übrigen PC-Spiele mit Steam-ID, höchstens
  300 je Lauf (`MP_REST`) und jedes alle 7 Tage (`MP_REST_DAYS`). Antwortet eine Quelle nicht, gelten die Spiele nicht als abgefragt und
  sind beim nächsten Lauf gleich wieder dran.
- **Kopfzeile:** zwischen allen Knöpfen 10 px, wie zwischen Version und Auge; gleich im Pokédex (0.99.94) und im eShopKompass (1.7.84).
  „Gast-Ansicht beenden“ steht unter dem Hinweis. Baustein „Zugang“ Stand 10.

## 0.11.84

- **Als Gast anzeigen:** neuer Knopf mit dem Auge in der Kopfzeile, an der Stelle, an der Gäste „Gast“ sehen; nur an freigeschalteten
  Geräten, solange der Gast-Modus an ist. Ein Klick zeigt das ganze Tool wie einem Gast, ein Klick auf „Gast“ führt zurück; andere offene
  Tabs ziehen nach. Es ist keine nachgestellte Ansicht: Ein zweiter Cookie (`vr_geraet_ansicht`, bis der Browser schließt) lässt
  `zugang.wer` antworten wie bei einem Gast, der Server schickt also nur dessen Daten und lehnt Änderungen ab. Die Liste der Geräte
  bleibt unberührt. Baustein „Zugang“ Stand 9, gleich im Pokédex (0.99.92) und im eShopKompass (1.7.83).

## 0.11.83

- **Preise für Mitspieler:** Mehrspielerspiele, die du schon hast, kosten Mitspieler weiter Geld. Neue Quelle `mitspieler`
  (`app/mitspieler.py`, `sync._mitspieler`) im Strang der PC-Wunschliste nach `itad`, also nachrangig. Höchstens alle 20
  Stunden (`MP_HOURS`) für die PC-Spiele der Sammlung mit Steam-ID und Online, Koop, LAN, MMO oder allgemein Mehrspieler.
  Nur Lokal oder Splitscreen zählt nicht, weil dafür niemand eine eigene Fassung braucht. gg.deals fragt je 100 App-IDs
  einmal, IsThereAnyDeal gebündelt wie bei den Wünschen. Rückwirkend kommt der Verlauf je Laden für höchstens 10 Spiele je
  Lauf (`MP_HIST`). Abgelegt in `mitspieler.json` im Aufbau eines PC-Wunschs, daher gelten `verlauf.pc` und `pcwish.record` unverändert.
- **Für dich (Entscheidung 23.12.2026):** In der Sammlung keine festen Spalten, in den Einzelheiten nichts. Unter Jetzt gibt es den Reiter
  **Mitspieler** (`S.mates`, `mitspieler.near_list`) mit den Spielen höchstens 10 % über dem Tief (`mitspieler.NEAR`; bei
  den Wünschen 5 %). Er zeigt Spiel, max. Spieler, Preis, überm Tief und Wo. Ein Klick auf „Wo“ öffnet den Preisverlauf
  (`GET /api/verlauf?mp=<Schlüssel>`), der Name führt in die Sammlung.
- **Schnellwahl „Günstig zum Mitspielen“** (für dich und Gäste): Filter „Preis“ nah am Tief, sortiert nach Preis. Filter
  „Preis“ (mit Preis, nah am Tief) und Sortierung „Preis“ gibt es auch einzeln. In deiner Ansicht erscheinen die Spalten Preis
  und Wo nur, solange der Filter „Preis“ wirkt (`mppCols`, Entscheidung 23.12.2026: keine Marke am Namen).
- **Für Gäste:** Die Sammlung zeigt die Spalten Preis und Wo (`mpp`, `mpw`, `only: Zugang.gast()`), dazu die Zeile „Preis“
  mit Preisverlauf in den Einzelheiten.
- Quest-Spiele über Meta sind noch nicht dabei (QuestStoreDB, je Titel eine Seite). Siehe ROADMAP.

## 0.11.82

- **Alle auf- und zuklappen in Jetzt und den Wunschlisten:** dieselben zwei Symbole wie in der Sammlung, vor den Ansichten. Sie öffnen alle
  angezeigten Titel (`wall`, je Ansicht ein Schalter `V.wAll`, einzeln wieder Zugeklapptes in `V.wShut`, nicht gemerkt) und im Reiter VR
  auch die Gruppen „Noch nicht im Besitz“ und „Schon im Besitz“. Bisher war dort immer höchstens ein Titel offen, und die Symbole gab es
  nur im Reiter VR für die Gruppen. Grau wie ab 0.11.80, wenn sie nichts ändern (`foldSync` zählt die Titel über `aria-expanded`).

## 0.11.81

- **Feste Schriftstufen:** 23 px Name des Tools, 17 px Kartenüberschriften, 15 px Grundschrift, Reiter und Suchfeld, 14 px Filter
  der Sammlung (Menüs 30 px hoch), 13 px Tabellen, Hinweise und Knöpfe, 12 px kleine Knöpfe und Marken mit Fläche, 11 px Spaltenköpfe
  und Chips, 10 px Sprachmarken, 9 px Sortierpfeile; festgehalten in `docs/oberflaeche.md`. Die letzten halben Pixel fallen weg:
  „Preisverlauf“ (`.vlb`) 13 statt 12,5 px, der Hinweis auf das Hauptspiel eines DLC (`.dlcof`) 12 statt 11,5 px, `.wo` steht
  gleich auf 12 px (wurde schon von einer späteren Regel so gesetzt). Ausnahme bleibt der gemeinsame Gast-Kasten (`.zg`).
  Der eShop-Kompass zieht mit 1.7.79 auf dieselben Stufen (Entscheidung 23.12.2026).

## 0.11.80

- **Symbole auf-/zuklappen zeigen, was geht:** „alle aufklappen“ ist grau, wenn schon alles offen ist, „alle zuklappen“, wenn nichts offen
  ist. In der Sammlung zählen die angezeigten Spiele (`V.gAll`, `V.gShut`), in den Klappgruppen der VR-Wunschliste die `details[data-kc]`
  (`foldSync` nach jedem Zeichnen und jedem Auf- oder Zuklappen). Vorher war nur „alle zuklappen“ grau, und nur in der Sammlung.
- **„+ Titel“ entfernt:** Knopf und Formular der VR-Wunschliste fallen weg (Entscheidung 23.12.2026); Wünsche kommen aus den Wunschlisten
  bei Meta und gg.deals. `POST /api/title/new` bleibt. Einzelheiten in `docs/entfernt.md`.

## 0.11.79

- **Knopf „Filter“ mit Regler-Symbol:** Rahmen und Kartenfarbe wie `details.menu>summary`, Regler-Symbol (`DF_ICON`), kein Pfeil (▾ hieße
  „Menü“), nie gefüllt. Offen (`aria-expanded`) Rahmen und Symbol leicht türkis, die Filter stehen frei darunter. Ein „dauerhaft
  aktivierter“ Knopf zum Aufklappen war gewöhnungsbedürftig (Entscheidung 23.12.2026). Hervorgehoben ist nur die Zahl der wirkenden Filter.

## 0.11.78

- **Filter der Sammlung zum Zuklappen:** Mischungen (`.chips.mix`) und Filterzeile (`.dfilter`) stehen in `#dfold` unter dem Knopf
  „Filter“ in der Suchleiste (`dfBtn`, `dfOpen`, Aktion `dfold`). Am Handy (bis 760 px) startet das zu, am PC offen; eine abweichende
  Wahl merkt sich das Gerät in `V.folds["d-filter"]`. Die Zahl am Knopf zählt die wirkenden Filter (`dfCount`, ohne Suche, Sortierung und
  Reiter). Die Marken der gewählten Filter mit „alle Filter zurücksetzen“ und die Klappe „Alle n Spiele“ bleiben außerhalb. Am Handy
  beginnt die Tabelle so rund 220 px früher.
- **Leiste über der Liste:** In der Sammlung steht alles hinter der Suche in `.tools` wie bei den Wünschen, die Ansichten ganz rechts.
  „alle aufklappen“ und „alle zuklappen“ sind in Sammlung und VR-Wunschliste zwei Symbole (`foldIcons`, `.gfold`), „herunterladen“ ist
  ein Symbol davor (`DL_ICON`, `.gdlb`); in den Einstellungen bleibt der Text. Der offene Knopf „Filter“ ist nicht gefüllt wie ein Hauptknopf.

## 0.11.77

- **Jetzt mit Hinweisklappe:** Der Satz über der Tabelle ist jetzt eine Klappe `.gnote` wie bei den PC-Wünschen und in der Sammlung
  (`nowNote`, gemerkt als `nownote`, startet zu). Oben steht die Zahl („12 Wünsche nah am Tief“), darunter Regel und letzter Abruf.
  Damit sind die Zeilen über der Tabelle in Jetzt und Wunschliste dasselbe Element und in jedem Browser gleich hoch; vorher stand
  dort ein `p.hint` gegen eine Klappe mit Dreieck, am Handy über drei Zeilen.

## 0.11.76

- **Tabelle springt nicht mehr:** Unter Jetzt und Wunschliste beginnt die Tabelle überall 4 px unter der Textzeile darüber. Die Hinweisklappe
  `.gnote` (PC-Wünsche, Sammlung) hatte unten 8 px statt 4 px wie `.hint` (Jetzt); die Gruppen der VR-Wünsche (`details.grp`) hatten
  eine höhere Überschrift (Zeilenhöhe 19 px, Abstand nur unten).
- **Spaltenbreiten:** „Preis“ unter „Jetzt, Alle“ 96 statt 100 px, „Wo“ bei den VR-Wünschen 96 statt 80 px, wie gleich benannte Spalten
  der anderen Tabellen.

## 0.11.75

- **Einstellungen in allen drei Tools gleich:** Zustand als farbige Marke (`marke`, `.badge`) hinter Status, Zu erledigen, Abgleich und
  Gast-Modus, auch zugeklappt; Abgleich nennt „alles ok“ oder was klemmt, dahinter Stand und nächsten Lauf; belegt und frei überall gleich.
- **Ruhende Server und Sperren, Letzte Läufe:** Tabellen mit Kopfzeile statt loser Zeilen (`runsSubs`).
- **Gast-Modus (Baustein „Zugang“, Stand 8):** Geräte und Tools nebeneinander, am Handy untereinander; die Tools stehen dort und auf
  `/anmelden` wie in ihrer eigenen Kopfzeile (`MARKEN`).

## 0.11.74

- **Anmeldung über https und http gemischt (Baustein „Zugang“, Stand 7):** Von einer https-Seite aus sperrt der Browser jede Anfrage an
  http-Adressen. Ob ein Tool unter seiner IP-Adresse antwortet, fragt dann der Server (`/healthz`, nur bekannte Adressen, 3 s).

## 0.11.73

- **Kasten „Gast-Modus“:** Abstand zwischen der Tabelle der Geräte und der Tabelle der Tools. „Weiteres Gerät freischalten“ ist nicht mehr hell
  gefüllt (Regel in `docs/oberflaeche.md`, Baustein „Zugang“, Stand 6).

## 0.11.72

- **Gast-Modus je Tool (Baustein „Zugang“, Stand 5):** Mit gemeinsamer Geräteliste gelten die Geräte weiter überall, An und Aus aber je
  Tool (`tools` in `geraete.json`), geschaltet an einem freigeschalteten Gerät von jedem Tool aus. Wo noch nie geschaltet wurde, geht der
  Gast-Modus mit an, sobald er irgendwo an ist; ein bewusst ausgeschaltetes Tool bleibt aus. Ein Tool mit Stand 4 richtet sich bis zu
  seinem Update nach „irgendwo an“.
- **„Wie ging das noch mal?“** im Kasten „Gast-Modus“: Anleitung für neues Gerät, neue Adresse, neues Tool, verlorenes Gerät und den
  Fall, dass keines mehr freigeschaltet ist.

## 0.11.71

- **Gemeinsame Geräteliste (Baustein „Zugang“, Stand 4),** freiwillig: Ist in allen drei Containern derselbe Ordner unter `/geraete`
  eingehängt, gelten An, Aus, Geräte und Kurzcodes überall (`geraete.json`, Regeln in `app/zugang.py`). `zugang.json` ist dann die Kopie.
- **Seite `/anmelden`** (`app/anmelden.html`): führt den Browser der Reihe nach durch die Tools, denn er hält je Name und IP-Adresse
  einen eigenen Schlüssel. Nicht erreichbare Adressen lässt sie aus. Eine neue Adresse bestätigt ein schon freigeschalteter Browser.
- Bisherige Geräte ziehen beim ersten Start um; stand derselbe Browser mehrfach in der Liste, wird daraus beim Anmelden ein Eintrag.

## 0.11.70

- **Einstellungen eines Gasts wie die eigenen,** gleich in allen drei Tools: Ansicht (offen, nennt die gewählten Farben), Gerät
  freischalten (zu, „nur mit Code“), Version und Quellen (zu, nennt Version und letzten Abruf). Karten wie sonst (`card`), gemerkt wie
  alle Klappen. Ohne Sprungleiste, dafür sind es zu wenige.
- Die Marke „Gast“ öffnet „Gerät freischalten“ und springt hin (`openTo`), auch wenn die Einstellungen schon offen sind.
- Farbwahl als Knopfgruppe (`themeWahl`, `#thmWahl`) mit markierter Auswahl.

## 0.11.69

- **Einstellungen in fester Ordnung (Entscheidung 22.12.2026),** gleich für VR-Navigator, eShopKompass und Pokédex: Status, Zu erledigen (nur
  wenn etwas offen ist), Eigenes des Tools (hier Einlesen), Abgleich, Sicherung, Gast-Modus. Jede Karte ist ein `details` (`card`,
  `.card.fold`) mit Angaben in der Kopfzeile, gemerkt wie alle Klappen; Vorgabe zu: Status und Gast-Modus.
- **„Betrieb“ heißt „Status“** und steht oben. Zugeklappt nennt die Zeile Gesamtstatus, Gründe, belegten und freien Platz. Darin Version,
  Abgleich, Sicherung, Wiederherstellungstest, Arbeitsspeicher, Speicherplatz (mit der Obergrenze für Bilder) und Leistungstest.
- **Quellen nur noch einmal:** Tabelle, ruhende Server mit den letzten Sperren und die letzten Läufe stehen beim Abgleich (`runsSubs`);
  Quellen mit Problem zuerst, noch nicht gelaufene zuletzt.
- **„Zu erledigen“:** alle Listen sind zu und nennen ihre Zahl. Die Sprungleiste zeigt Hinweise (violett) und Probleme (rot) des Status,
  Offenes und Quellen mit Problem. Ein Sprung klappt das Ziel und alles darum auf (`openTo`).
- Der Hinweis „Bildspeicher voll“ über den Ansichten führt direkt zur Obergrenze; auch die Klappzeile „Speicherplatz“ nennt ihn.
- Die Suche der Listen öffnet die Klappen der Einstellungen nicht mehr (`searching`).

## 0.11.68

- **Gast-Modus im Zweifel gesperrt:** War `zugang.json` nicht lesbar, legte der Speicher sie beiseite und las die Vorgabe, also „aus“; jeder
  Browser durfte wieder ändern. Jetzt gilt der Gast-Modus dann als eingeschaltet, ohne ein Gerät, und das Protokoll des Containers
  nennt es. Hinein geht es mit dem Startcode (nach einem Neustart steht dort ein neuer). Ohne je eingeschalteten Gast-Modus ändert sich nichts.
- Ist die Platte voll, bleibt ein freigeschaltetes Gerät freigeschaltet; vorher scheiterte die erste Anfrage des Tages am Speichern des Besuchs.
- Baustein „Zugang“ Stand 3, gleich in Pokédex, eShopKompass und VR-Navigator.

## 0.11.67

- **Geräte per QR-Code oder Link freischalten (Entscheidung 22.12.2026):** „Weiteres Gerät freischalten“ zeigt neben dem Kurzcode einen QR-Code
  und einen Link. Am Handy genügt die Kamera; die Seite fragt nach, bevor sie freischaltet. Der Code steht im Link hinter `#`,
  den Teil schickt der Browser nie an einen Server. Unter `localhost` steht nur der Code, der Link führte am anderen Gerät ins Leere.
- **`js/qr.js`** zeichnet die QR-Codes ohne Bibliothek; zusammen mit `app/zugang.py` und `js/zugang.js` (Stand 2) gleich in
  Pokédex, eShopKompass und VR-Navigator. Geprüft gegen eine fremde Bibliothek im Pokédex (`tests/qr_referenz.json`).

## 0.11.66

- **Gast-Modus (Entscheidung 22.12.2026):** Bisher durfte jedes Gerät im Heimnetz alles ändern. Eingeschaltet (Vorgabe: aus) ändern
  nur noch freigeschaltete Geräte; alle anderen sehen, suchen, filtern und lassen sich Spiele vorschlagen. Der Baustein
  (`app/zugang.py`, `js/zugang.js`) ist derselbe wie im Pokédex (0.99.73) und im eShopKompass (1.7.61). Einschalten und
  Freischalten: README, Abschnitt Gast-Modus.
- **Jeder Weg des Servers hat eine Klasse** (`GAST_FREI`, `ADMIN_LESEN`, `GAST_FREI_POST`, `ADMIN_POST` in `app/server.py`); was
  fehlt, ist für Gäste gesperrt. Der Zustand für Gäste (`state_for`) lässt Konten, Marken der Schlüssel, Importe, Protokoll,
  „Zu erledigen“, Aufträge und die Herkunft der Titel (Kaufdatum, Bestellung) weg.
- **Oberfläche für Gäste:** Marke „Gast“ in der Kopfzeile, eigene kleine Einstellungen (Gerät freischalten, Ansicht, Version und
  Stand je Quelle), keine Knöpfe zum Ändern. Das Lesezeichen „Meta-Käufe lesen“ übernimmt nur in einem freigeschalteten Browser.

## 0.11.65

- **Antworten in beliebiger Reihenfolge einlesen:** Kam eine Meta- oder Steam-Kennung nach der Meinung
  dazu, galt die Meinung als überholt, auch wenn sie diese Fassung schon behandelte. Jetzt merkt sie sich ihre Kennungen (`ids`);
  bei älteren Meinungen zählen die Adressen ihrer Quellen (`titles.opinion_knows`).

## 0.11.64

- **Plakat mit gleich hohen Streifen (Entscheidung 22.12.2026):** Der Name steht in einer Zeile und endet bei Bedarf mit „…“; ganz
  steht er in Hoverkarte und Einzelheiten. Auch die Angaben darunter bleiben in einer Zeile. Damit Preis und Abstand zum Tief
  hineinpassen, stehen in Jetzt und Wunschliste der günstigste Laden und die Art (VR, PC) oben rechts im Bild (`wMarks`).
- **„Auftrag kopieren“ neben „herunterladen“:** Bei „Meinung fehlt“ stand der Knopf in einer eigenen Zeile darunter (`todoTools`).
- **Weniger erneute Recherchen:** Findet das Tool zu einem im Meta Store gekauften Titel mit Crossbuy später eine Steam-Fassung,
  bleibt die Meinung gültig, denn der Kauf gilt schon am PC (`titles.todo`).

## 0.11.63

- **Plakat ohne Springen (Entscheidung 22.12.2026):** Das Bild war im Plakat (16:10) höher als in der Kachel (16:9) und saß mittig;
  beim Umschalten rutschte es. Es liegt jetzt oben an und ist genau so groß wie in der Kachel, mit demselben Rand. Die übrige Höhe
  liegt unter dem Streifen, dahinter steht das unscharfe Bild (`imgFit` setzt `.cvp` im Plakat immer). Der eShopKompass (1.7.59)
  macht es genauso, die Plakate sind in beiden Tools gleich hoch.
- **Rabatt im Plakat lesbar:** Im hellen Design stand er dunkelblau auf dem dunklen Streifen, jetzt hellblau wie im eShopKompass.
- **Stand der Bilder (Wunsch 22.12.2026):** Unter „Abgleich je Quelle“ nennt die Zeile der Bilder, wie viele lokal liegen, wie viele
  fehlen und wie viele Läufe das etwa noch dauert, dazu den Stand je Art (erstes Bild je Spiel, weitere kleine, große). Der laufende
  Abgleich und das Protokoll nennen den Rest ebenfalls (`bildspeicher.fortschritt`, in `sync.json` am Eintrag `bilder` als `teile`,
  `left` und `runs`). Die Zahlen erscheinen nach dem ersten Abgleich mit dieser Version.

## 0.11.62

- **Wertung in den Kacheln wieder unter dem Bild (Entscheidung 22.12.2026):** 0.11.59 hatte sie zusammen mit dem Plakat ins Bild
  gesetzt; gewünscht waren dort nur die Zusatzangaben. Sie steht wieder als zweite Angabe, in Jetzt und Wunschliste nach den
  Preisen. Das Plakat bleibt, wie es ist.

## 0.11.61

- **Meinungen ohne Lücke (Entscheidung 22.12.2026):** Der Auftrag ließ `mehrspieler` leer, wenn keine Spielerzahlen zu finden
  waren; für die Quest gibt es aber nie öffentliche Zahlen. `fassung` und `mehrspieler` sind jetzt immer auszufüllen, ohne direkten
  Beleg aus genannten Anhaltspunkten, die Begründung beginnt dann mit „Geschätzt:“. Alle übrigen Felder bleiben ohne Beleg leer.
- **`freunde`:** eigener Wert für Mehrspieler nur per Einladung oder Code. Er passte vorher in keine Stufe. Solche Titel kommen
  nicht wegen der Lobbys zur Wiedervorlage (`titles.opinion_old`) und zählen nicht in „wo kaufen“.
- **Vorschau:** `imports.opinion_open` nennt vor dem Übernehmen, welche Meinung Fassung oder Mehrspieler offen lässt.
- **In Deutschland gesperrte Spiele:** Fehlt eine App im deutschen Store, fragt `_app_checks` einmal den US-Store (`cc=us`) und merkt
  sich `de: false`. Name und VR sind damit geklärt, die Frage „Steam zeigt die App im deutschen Store nicht“ entfällt; auch früher
  bestätigte Apps werden einmal nachgefragt. Die Marke „Steam: nicht in DE“ sagt, dass es dort keinen Preis gibt.
- **Plakat nachgestellt (Entscheidung 22.12.2026):** Zusatzangaben und Wertung im Bild (`.gt-kb`, `.gt-i .gt-r`) decken wieder 60
  Prozent wie der Streifen bis 0.11.58, der Streifen selbst 50 statt 45 Prozent.

## 0.11.60

- **„Auftrag kopieren“ überall gleich (Entscheidung 22.12.2026):** Unter „Meinung fehlt“ war der Knopf gefüllt wie eine
  Hauptaktion (`button.primary`, älter als die Aufträge der übrigen Listen), sonst umrandet. Jetzt ist er überall umrandet;
  gefüllt bleibt in den Einstellungen „Aktualisieren“.

## 0.11.59

- **Plakat durchsichtiger (Entscheidung 22.12.2026):** Der Streifen unter dem Namen deckt noch 45 statt 60 Prozent und ist
  schwächer unscharf, ein Schatten hält die Schrift lesbar. Die Zusatzangaben oben rechts haben denselben Grund statt der
  Kartenfarbe; auf ihm gelten immer die Farben der dunklen Ansicht (`.gt-k,.gt-r` an der Regel `:root[data-theme=dark]`).
- **Wertung unten rechts:** `gtRate` setzt die Wertung in ihrer Farbe in Kacheln und Plakat, in Sammlung, Jetzt und
  Wunschliste. Im Plakat steht sie auf der Grundlinie der Angaben, in den Kacheln als Marke im Bild; in der Angabenzeile
  entfällt sie dafür.
- **Zusatzangaben in den Kacheln:** `gBadges` läuft auch dort, ohne die Prüfhinweise „Steam-ID prüfen“ und „nicht mehr in
  der Liste“. Am Handy stehen höchstens zwei Marken im Bild, alle weiteren in Liste und Einzelheiten.

## 0.11.58

- **Fehlende Fassung finden (Entscheidung 22.12.2026):** Die Steam-Suche lief nur für Wünsche; bei Titeln, die nur bei Meta gekauft
  sind, blieb die Steam-Fassung unbekannt. `_assign` sucht sie jetzt mit (`ASSIGN_STEAM`, 15 Anfragen je Lauf) und übernimmt
  auch bei gleichem Namen nur Apps, die laut Steam VR können. Ähnliche Namen stehen unter „Steam-Fassung finden“.
- **Quest-Fassung unter anderem Namen:** `titles.meta_candidates` nimmt genau einen Treffer mit gleichem Kern („Zeta VR“ und
  „Zeta: Definitive Edition“, „… Quest Edition“) von selbst. Beginnt nur der eine Name mit dem anderen („Zeta Rally DX“) oder
  steht im Meta Store nur der Teil vor dem Doppelpunkt, wird es ein Vorschlag (`meta_near`) unter „Ohne Meta-ID“, mit „dieses“
  und „keine“ (`meta_none`). Eine Zahl nach dem gemeinsamen Anfang gilt als anderer Teil der Reihe, auch bei Steam. „&“ ist
  „and“. `SEARCH_V` 4: alles ohne Treffer wird einmal neu gesucht.
- **Antworten tragen Fehlendes nach:** `meta` und `pcver` nehmen eine Kennung auch für Titel an, nach denen das Tool nicht
  fragt, solange dort keine steht. Eine Steam-ID daraus gilt vom Namen her als geklärt (`steam_res`). Wie `steam_at` merkt
  `meta_at`, wann die Quest-Fassung dazukam; eine ältere Meinung wird dann neu recherchiert.
- **Kurze Netzaussetzer:** Die Oberfläche liest nach einem Verbindungsabbruch nach 0,7 und 2,5 Sekunden noch einmal, erst dann
  erscheint der Fehler. Ein abgerissener Download zählt mit; Speichern (POST) wird nie wiederholt.

## 0.11.57

- **Gegenstück sichtbar (Rückmeldung 22.12.2026):** „Steam-ID prüfen“ nannte nur den Namen und die Steam-App; womit sie zu
  vergleichen ist, blieb offen. Jetzt stehen beide Seiten nebeneinander: der Titel mit seiner Seite im Meta Store (ohne
  Meta-ID die Herkunft) und die App mit dem Namen, den Steam nennt. „Derselbe Titel?“ verlinkt beide Seiten, „Steam-Fassung
  finden“ die Meta-Seite, „Ohne Meta-ID“ die Steam-Seite. Die Aufträge nennen die Meta-Seite als `meta_seite`, bei Paaren `seiten`.
- **Beantwortet bleibt beantwortet:** Nannte eine Recherche eine andere Steam-App, prüfte der nächste Abgleich deren Namen
  und fragte bei einem umbenannten Spiel gleich wieder. `steam_res` am Titel merkt die recherchierte App; geprüft wird sie nur noch auf VR.
- **„VR“ mitten im Namen:** `titles.without_vr` lässt VR an jeder Stelle weg. „Derselbe Titel?“ findet damit „Star Ride VR 2“ und
  „Star Ride 2“, auch mit einer anderen Fassung am Ende („Deluxe Edition“). Die Suche bei QuestStoreDB fragt zusätzlich ohne
  „VR“ (nur bei Namen, in denen es steht) und nimmt einen Treffer, wenn genau einer passt. Trägt schon ein anderer Titel die Meta-ID,
  bleibt es beim Vorschlag. Frühere Fehlschläge gelten nicht mehr (`SEARCH_V` 3), die Suchen verteilen sich wie bisher über mehrere Abgleiche.

## 0.11.56

- **Vorschau auf einen Klick (Hinweis 22.12.2026):** Der Server prüft eine Datei mehrere Sekunden. Zeichnete sich die Seite
  in dieser Zeit neu (Bilder, Zustand jede Minute, Nachladen nach Entscheidungen), stand „Vorschau“ wieder unbenutzt da, und es sah aus, als
  hätte der Klick nicht gezählt. `runImport` (`app.js`) merkt jetzt in `V.busy`, was läuft: „prüft …“, gesperrt, ein zweiter
  Klick zählt nicht. Eine gewählte Datei prüft es sofort. Eingefügten Text merkt sich die Seite beim Tippen.
- **Schnellere Vorschau:** `import_todo` nimmt für die Vorschau die schon gerechnete Sammlung und wartet nicht mehr auf das
  Schloss eines Abgleichs. Eine Vorschau verwirft auch keine Zwischenspeicher mehr (`_wrote` nur beim Übernehmen).
- **Spiele ohne VR verlassen die VR-Liste:** Bisher landete ein solcher Titel nach „falsch“ unter „Ohne Meta-ID“ und blieb
  auch nach „keine“ ein VR-Titel. `collection.flat_titles` findet sie: nur am PC gekauft, kein Wunsch, keine Meta-ID, die als falsch
  gelöste Steam-App steht unter demselben Namen in der Sammlung und hat laut Steam kein VR, und die Suche nach einer
  Quest-Fassung blieb ohne Treffer. Das läuft bei jedem Abgleich und nach dem Einlesen der Antworten. Für Spiele aus anderen
  Läden gibt es „kein VR-Spiel“ unter „Ohne Meta-ID“ und die Antwort „kein VR“ im Auftrag.
- **Gelöscht bleibt gelöscht:** `titles.drop` merkt den Namen in `no_vr` (`data.json`); Sharenite und Playnite legen ihn nicht
  wieder an. „Rückgängig“ und „Titel hinzufügen“ heben das auf, ein Meta-Kauf oder Wunsch legt den Titel ohnehin neu an.
- **Genre nicht mehr in der Recherche (Entscheidung 22.12.2026):** Offen waren zuletzt vor allem Demos, Programme, kleine
  Spiele von itch.io und Homebrew, die keine Datenbank führt; der Aufwand lohnt nicht. Genres kommen aus Steam (samt
  Schlagwörtern), IGDB, libretro, GameTDB, DekuDeals und Playnite. Schon übernommene Antworten (`r_genre`) gelten weiter.
- **Noch nicht erschienen:** Nennt Steam für eine App noch keinen Erscheinungstag, wartet „Steam-ID prüfen“ bis zum
  Erscheinen, denn die Angabe zu VR kommt dort oft erst spät.

## 0.11.55

- **Übersehene Steam-Fassungen (Hinweis 22.12.2026):** Die Steam-Suche nahm nur genau gleiche Namen. `titles.steam_candidates`
  vergleicht jetzt den Kern ohne VR-Zusatz, Klammer und Ausgabe: genau ein Treffer mit gleichem Kern und VR im Namen gilt,
  alles andere wird Vorschlag (`steam_near`, höchstens 4), aber nur, wenn die App laut Steam VR kann. Unter „Zu erledigen“,
  „Steam-Fassung finden“ stehen dazu Wünsche, bei denen die alte Tabelle einen PC-Preis nannte (`pc_open`). Auftrag `pcver`,
  „keine“ als `steam_none`. Fehlschläge früherer Suchen ohne Vorschläge zählen nicht, der nächste Abgleich sucht neu.
- **Nicht erschienen ist nicht kostenlos:** Steam nennt für beides keinen Preis. `library.steam_soon` liest den
  Erscheinungstag (`muster.unreleased`): Steht dort kein ganzer Tag oder einer in der Zukunft, gibt es keinen Steam-Preis, „Wo“
  empfiehlt Steam nicht mehr, und die 0 € fallen aus dem Preisverlauf.
- **„gehört mir nicht“:** `besitz.settle` mit `mine=False` nimmt den Besitz heraus und merkt `own_no` am Titel. Sharenite und
  Playnite tragen ihn dann nicht wieder ein; das Steam-Konto, ein Meta-Kauf oder die Angabe von Hand schon (`confirm`).
  „geprüft“ heißt jetzt „gehört mir“. Jede Zeile führt auch zu gg.deals; fehlt das Spiel dort in der Sammlung, heißt der Link
  „+ gg.deals“ und öffnet die Spielseite oder die Suche.
- **Entscheidungen ohne Wartezeit:** Jeder Klick rechnete den ganzen Zustand neu, bei einer großen Sammlung mehrere
  Sekunden. In den Listen Besitz, Wunschliste abgleichen und Steam-Fassung nimmt `quick` (`app.js`) die Zeile sofort heraus, der
  Server antwortet mit `lite` nur knapp (`server.answer`), und der Zustand kommt einmal nach der letzten Entscheidung.
- **Meinung nach neuer Fassung:** Kommt die Steam-ID erst nach der Recherche (`steam_at`), steht der Titel wieder im Auftrag.

## 0.11.54

- **Besitz direkt prüfen (Entscheidung 22.12.2026):** Jede Meldung unter „Besitz: Quellen widersprechen sich“ trägt Links zur
  Seite im Laden und, wenn die gg.deals-Sammlung das Spiel nennt, zur Spielseite dort (`links` aus `besitz.check`). Über der
  Liste stehen die Seiten mit allem auf einmal: Steam-Lizenzen, Meta-Bestellungen, gg.deals-Sammlung.
- **„geprüft“:** `besitz.settle` (`POST /api/besitz`) merkt am Titel in `own_seen` je Laden die Kennung und blendet die Meldung
  aus, bis sich die Kennung ändert. Der Besitz bleibt, wie er ist; „Rückgängig“ holt die Meldung zurück.
- **Nur aus der alten Tabelle:** Die Liste zeigt je Spiel Preise, Wertung, „Wo“ und das Fazit der Recherche (`wishBrief`),
  am Namen die Hoverkarte der Wunschliste. Die Knöpfe heißen „wünschen“ und „kein Interesse“ (bisher „behalten“ und
  „entfernen“); was sie tun, ist gleich geblieben.

## 0.11.53

- **Playnite-Export als Abgleich (Entscheidung 22.12.2026):** `app/playnite.py` vergleicht einen Export mit dem vorigen
  (`compare`): neu, nicht mehr enthalten, umgezogen (gleicher Name und gleiches System unter anderem Schlüssel), geändert.
  Der vorige Stand liegt klein in `collection.json` unter `playnite` (Name, Laden, System je Schlüssel). Beim ersten Mal
  gelten die Playnite-Spiele der Sammlung als voriger Export, denn bis 0.11.52 ersetzte jeder Export den davor.
- **Nichts wird gelöscht:** `merge` ersetzt `collection.replace`. Neue Angaben von Playnite gelten für Playnites eigene
  Felder, ein leeres Feld im Export löscht keines. Fehlende Spiele bekommen `pn_gone` und stehen unter „Zu erledigen“
  (`gone_list`, `POST /api/playnite/gone` mit `keep` oder `drop`). Steht ein fehlendes Spiel im Steam-Konto, bleibt es ohne
  Rückfrage. Fehlen von einem Launcher mit mindestens `ABSENT_MIN` Spielen mehr als die Hälfte, warnt die Vorschau nur.
- **Entscheidungen ziehen mit:** `collection.adopt` nimmt Nutzereingaben und Mein Stand zum neuen Schlüssel mit, auch
  wenn ein Spiel aus der gg.deals-Sammlung jetzt über Playnite oder das Steam-Konto kommt (`sync_gg`).
- **Prüfbericht je Launcher:** `checks` stellt den letzten Export dem Steam-Konto (App-ID) und der gg.deals-Sammlung (Name)
  gegenüber; nur zum Nachsehen.
- **Steam-Konto vollständiger:** `GetOwnedGames` mit `skip_unvetted_apps=false`. Ohne den Zusatz lässt Steam Spiele weg, die es
  noch nicht für alle Profilfunktionen freigegeben hat.
- **Besitz:** Ein Playnite-Import überschreibt die Angabe aus dem Steam-Konto an VR-Titeln nicht mehr.

## 0.11.52

- **Vermutete Steam-IDs belegen:** Nennt der Playnite-Export keine Quelle, schließt das Tool aus der Nummer auf Steam. Bis
  0.11.51 galt so eine ID nur, wenn Steam denselben Namen nennt; umbenannte und bei Steam übersetzte Spiele verloren damit
  alle Angaben von Steam. `collection.steam_proof` nimmt jetzt eine zweite Angabe aus Name, Steam-Konto (`steam_play`),
  Erscheinungstag (bis `STEAM_DAYS` Tage Abstand), Entwickler oder ähnlichem Namen (`_similar`, ohne häufige Wörter).
  Der Rest steht unter „Zu erledigen“, „Steam-ID der Sammlung“ (`steam_todo`, `POST /api/steamcol`, Auftrag `steamcol`);
  die Entscheidung liegt als `steam_ok` in `eingaben.json` und gilt für genau diese Nummer.
- **Doppelte aus gg.deals:** gg.deals nennt Spiele wie Steam. `sync_gg` und `_finish` vergleichen deshalb auch mit dem Namen,
  den Steam zu einer belegten ID nennt (`steam_names`).
- **itch statt Steam:** Kennt Steam eine vermutete Nummer nicht und endet sie nicht auf 0, zeigt die Zeile itch als Vermutung
  (`itch_guess`, violett). Gespeichert bleibt, was der Import ergab; der Schlüssel ändert sich nicht.
- **Genres:** Steams Schlagwörter (`stag`, seit 0.8.3 für das Lenkrad gelesen, kein neuer Abruf) bestätigen vorhandene
  Genres und bringen höchstens drei, wo keine Quelle eines nennt (`merge_stag`, nur die ersten acht Schlagwörter). Was danach
  kein Genre hat oder nur eines von Playnite, kommt in die Recherche „Genre“ (`genre_open`, Auftrag `genre`, 100 je Auftrag).
  Die Antwort nennt ein bis drei Genres aus der Liste des Tools, „kein Spiel“ oder „unklar“ und liegt als `r_genre` in
  `eingaben.json`; was Playnite auch sagt, gilt als bestätigt (`merge_research`).
- **Folge-Recherchen:** Kommt ein Spiel wieder, steht unter `bisher`, was die letzte Recherche ergab (Tag, Antwort, Grund,
  Quellen), und der Auftrag verlangt, zuerst das zu prüfen und dann nach Neuem zu suchen (`aufgaben.before`, `REVIEW`;
  Meinungen: `imports.opinion_before`, `OPINION_REVIEW`). Für VR-Mods merkt sich das Tool jetzt auch „unklar“; „nein“ und
  „unklar“ kommen nach der Frist von `titles.recheck_due` wieder, hinter den ungeprüften (`aufgaben.again`).
- **Auftrag für ähnliche VR-Ports:** „VR per Mod: ähnlicher Name“ lässt sich kopieren und einlesen (Auftrag `f2vr`).
- **Plakat (Entscheidung 22.12.2026):** dieselbe Spaltenbreite wie die Kacheln (220 statt 200 px) und statt des Verlaufs ein
  fester, leicht unscharfer Streifen hinter dem Namen, höchstens zwei Zeilen.

## 0.11.51

- **Genres in Kacheln und Hoverkarte:** Die Kacheln schnitten die Genres nach einer Zeile stumm ab (`.gtags.fit` ohne
  `fitTags`, das nur Tabellenzeilen kannte). `fitTags` kürzt jetzt auch `.gt-g .gtags.fit` auf „+n weitere“ mit den
  übrigen im Tooltip. Die Hoverkarte der Sammlung zeigt alle Genres umbrechend (`gHoverCard`), wie die der Wunschliste.
- **Zusatzangaben im Plakat:** Das Plakat der Sammlung zeigte keine Marken am Namen, auch nicht die der Switch-Spiele
  (Switch 2, S2-Upgrade, Spielmodi, GameShare, ohne Deutsch). Sie stehen jetzt wie im eShopKompass oben rechts im Bild,
  jede auf einer festen Fläche in Kartenfarbe (`.gt-k`, `.gt-kb`; `gBadges(g, true)`, `kBadges(g, true)` als Liste,
  ohne den Hinweis „aus: Paket“, der in den Einzelheiten steht).

## 0.11.50

- **Zuletzt erfolgreich je Quelle:** `sync.merge_sources` ersetzt beim Zwischenstand und am Ende eines Laufs die
  Einträge je Quelle und trägt `ok_at` mit. Nur ein Erfolg mit mindestens einem Abruf (`_contact_ok`) erneuert ihn;
  Fehler, Ruhezeit, Läufe ohne Abruf und das Lesezeichen behalten ihn. Ältere Stände ohne `ok_at` übernehmen ihren
  Zeitpunkt, wenn sie ein solcher Erfolg waren, sonst steht „unbekannt“. Die Zeile je Quelle (`srcRow`, in „Abgleich“
  und „Betrieb“) zeigt bei einem Problem „zuletzt erfolgreich …“ unter dem letzten Versuch, sonst im Tooltip.
- **Wiedervorlage nach Alter (Entscheidung 21.12.2026):** statt 180 Tagen für alle bestimmt `titles.recheck_due` die
  Frist aus dem Alter des Spiels am Tag der letzten Recherche: jünger als zwei Jahre ein Jahr, bis fünf Jahre zwei
  Jahre, danach drei Jahre, ohne bekanntes Erscheinen ein Jahr (`RECHECK`). Gilt für Meinungen der Mehrspieler-Titel
  (Erscheinen aus IGDB oder dem Jahr der Steam-Details, `titles.title_year`) und UEVR (`rel` oder `year` der Sammlung).
  Ein jüngeres UEVR-Profil im Hub zählt wie bisher sofort.
- **Aufträge Lenkrad und UEVR:** je Spiel `jahr` und `laden` (`aufgaben._ausgabe`), damit die Recherche dieselbe
  Ausgabe prüft. Lenkrad: „nein“ mit dem Grund „keine Unterstützung dokumentiert“, Gamepad allein zählt nicht.
  UEVR: „spielbar“ auch als begründete Schätzung, ein Profil allein reicht nicht. „unklar“ nur bei Widersprüchen.
- **Platzhalternamen:** Ein nackter Meta-Link im Inhalt eines Bundles legt einen Titel „Meta <ID>“ an. `titles.fix_placeholder`
  ersetzt den Namen, sobald ein Import (`upsert`) oder die QuestStoreDB-Seite derselben Meta-ID einen echten Namen nennt.
  Eigene Namen sind nie Platzhalter und bleiben.
- **Bestätigte Steam-IDs:** `sync._assign` prüft einmal auch bestätigte, nicht von Hand gesetzte Steam-IDs auf VR (im
  Rahmen von `APPINFO_MAX`). Zeigt Steam die App ohne VR, gilt sie als unbestätigt und steht unter „Steam-ID prüfen“;
  „passt“ macht sie zur Angabe von Hand, die nicht wiederkommt.

## 0.11.49

- **Bilder für Spiele nur im Meta Store (Entscheidung 17.12.2026):** Bis hier bekamen VR-Titel ohne Steam-Fassung bewusst
  kein Bild (Entscheidung 15.12.2026). Jetzt nimmt `collection.row` auch für sie `bilder.pics` (IGDB, über den Namen
  zugeordnet, violett im Tooltip), `sync._sgdb` fragt SteamGridDB auch für sie. In der Wunschliste gibt `library.info`
  VR-Wünschen ohne Steam-Bild die IGDB-Bilder als `pics` mit (`wishPics` in der Oberfläche, `sync._wunsch_bilder` speichert
  sie). Pakete und Apps, die IGDB nicht führt, bleiben beim Plattform-Zeichen.
- **DLC der PC-Wunschliste:** gg.deals kennzeichnet DLC schon (`kind` „dlc“). Neu: `pcwish.dlc_parents` sucht das
  Hauptspiel über den Namen (Teil vor „:“ oder „ - “, längster zuerst; ohne Trenner nur bei Resten wie „Soundtrack“ oder
  „Season Pass“; ein Spiel „Name: … Edition“ zählt auch als „Name“) in der Sammlung am PC und auf der Wunschliste.
  Am DLC `of` und `of_pic` (Steam-Titelbild des Hauptspiels; ein DLC hat bei gg.deals keine Steam-ID). Die Oberfläche
  stellt DLC unter die Spiele unter „DLC n“ (`wBody`), in Kacheln und Plakat ohne eigene Kachel wie im eShopKompass, mit
  „Hauptspiel ✓“, „Hauptspiel gewünscht“ oder „ohne Hauptspiel?“ (violett, Name im Tooltip). In der Sammlung bleiben
  DLC weg: Playnite und das Steam-Konto liefern nur Spiele, gekaufte DLC kennt keine offene Schnittstelle.
- **Kopfzeile in Kacheln und Plakat:** klappt das offene Spiel zu (`gtlHead`, `tshut`), statt zu sortieren.
- **Marken:** `.b` und `.wo` mit `text-box: trim-both cap alphabetic` wie im eShopKompass, „Wo“ in 12 px wie „VR“ und „PC“;
  ohne `text-box` (Firefox) oben .1em und unten .2em Polster.
- **Bilder und Leistung:** Bilder sind wieder sofort sichtbar und ab dem ersten Bild ganz im Rahmen (`object-fit: contain`
  statt der Klasse `ld` aus 0.11.48, die sie bis zum Laden verbarg). Fehlende Bilder zeichnen die Ansicht gesammelt nach
  400 ms neu statt je Bild. `famOf` merkt die Familie je System (Filter der Sammlung je Zeichnen etwa 9 ms schneller).

## 0.11.48

- **Doppelte Einträge zusammenfassen (Entscheidung 17.12.2026):** `titles.amp` („&“ gleich „and“) für das Weglassen von
  Playnite-Einträgen ohne Launcher und von gg.deals-Einträgen; `titles.same` (zusätzlich ohne Fassungszusatz am Ende wie
  „GOTY“, „Enhanced Edition“, „Definitive Edition“; nicht „Remastered“ oder „Remake“) als Schlüssel in `group_pc`.
  Innerhalb eines Schlüssels entscheidet `collection._same_game`: dieselbe IGDB-ID, eine Fassung laut IGDB
  (`version_parent`, neu gelesen mit `igdb.V` 5 und am Spiel `vp`, in der Zeile `ig_vp`) oder, wo IGDB fehlt, kein
  widersprechendes Jahr und verschiedene Läden oder dasselbe Jahr. Damit auch zwei Steam-Kennungen eines Spiels und
  Einträge mit nur vermutetem Laden (die Gruppe braucht einen mit belegtem Laden). Fassungen mit eigener IGDB-ID folgen,
  sobald IGDB sie neu gelesen hat (`igdb.reread`). Dasselbe Spiel auf verschiedenen
  Systemen (PC und Switch) bleibt je System eine Zeile.
- **Titelbild von Steam:** das Kopfbild `header.jpg` im Ordner der Spielszenen (`prices.steam_head`, in der Oberfläche
  `stHead`/`withHead`), vor den Spielszenen; vorher war die erste Spielszene das Titelbild. Ohne neuen Abruf der
  Steam-Details; lädt es nicht, rückt die erste Szene nach. Je Spiel weiter höchstens sechs Bilder.
- **Bilder ohne Sprung:** `imgFit` setzt `ld`, erst dann ist das Bild sichtbar; das Seitenverhältnis bleibt je Bild
  gemerkt (`IMG_R`), `imgPrep` setzt bekannte Bilder nach `keepImgs` und in der Hoverkarte sofort ins richtige Format.
- **Speicherplatz:** wer während einer laufenden Zählung fragt, bekommt deren Ergebnis (wie Pokédex 0.99.50).

## 0.11.47

- **SteamGridDB (Entscheidung 17.12.2026):** neuer Schritt `sync._sgdb` im Strang IGDB, nach IGDB (dessen Bilder zählen
  zuerst). Nur mit Schlüssel (`sgdb_key`, „Konten und Schlüssel“), nur für Spiele der Sammlung ganz ohne Bild (kein
  belegtes Steam-Bild, keine Ersatzbilder, keine VR-Titel ohne Steam; Steam-Spiele erst nach ihren Steam-Details),
  höchstens `SGDB_MAX` (40) je Lauf mit je drei Abrufen (Suche, Banner 460×215/920×430, Heldenbild), neu nach
  `SGDB_DAYS` (180), ohne Treffer nach `SGDB_MISS_DAYS` (60). Zugeordnet nur bei genau gleichem Namen (`sgdb.pick`), bei
  mehreren gleichnamigen über das Jahr. Bilder nur von `cdn*.steamgriddb.com`, als „nur über den Namen zugeordnet“
  (violett), am Spiel `sgdb`, in `bilder.pics` ganz zuletzt. Antwortaufbau aus der Bibliothek von SteamGridDB
  (node-steamgriddb); die Schnittstelle ist hier nicht abrufbar und im Test nachgebaut.
- **Höchstens sechs Bilder je Spiel (Entscheidung 17.12.2026):** `bildspeicher.JE_SPIEL`, `bilder.MAX` und
  `prices.SHOTS_MAX` 6 statt 8, in der Oberfläche `PICS_MAX`. Gespeicherte siebte und achte Bilder räumt `aufraeumen`
  nach der Gnadenfrist weg.
- **Speicherplatz im Betrieb wie im Pokédex:** `GET /api/speicher` (`betrieb.speicher`, höchstens alle fünf Minuten
  gezählt, lädt erst beim Aufklappen), Teile nach Größe mit Balken, jede Stufe klappbar; Bilder nach Quelle und Art
  (`bildspeicher.belegung`: erstes Bild, weitere klein, groß; „nicht mehr gebraucht“), Sicherungen je Datei, kleine
  Dateien als „Sonstiges“. Ersetzt „Dateien im Datenordner“ und die Zeilen Daten, Bilder und Frei der Faktentabelle;
  die eigene Obergrenze steht jetzt dort. Eingerückte Klappzeilen in normaler Schrift.
- **Entfernt:** die IGDB-Suche über `alternative_names` und der Namensvergleich mit anderen Namen bei jeder Suche aus
  0.11.46 (Entscheidung 17.12.2026, Sorge vor falschen Treffern), siehe [entfernt.md](entfernt.md).

## 0.11.46

- **Fremde Steam-ID (`store_doubt`):** Die IGDB-Angaben kamen über diese Steam-ID und gehören damit zum falschen Spiel;
  die Zeile ließ sie deshalb weg und hatte kein Bild. `sync._igdb` sucht solche Spiele jetzt zusätzlich über den Namen
  (`collection.doubtful`, Ergebnis `igdb_n`, im Rest der Namenssuchen eines Laufs); die Zeile nimmt `igdb_n` für Bilder
  und Angaben, Bilder gelten als über den Namen zugeordnet (violett).
- **GOG:** neuer Schritt `sync._gog` vor dem Bildspeicher. Öffentliche Produktschnittstelle mit der GOG-ID aus Playnite,
  Spielszenen (`ggvgm` klein, `ggvgl_2x` groß) und Hintergrund, nur von `images*.gog-statics.com`
  (`bilder.parse_gog`, `bildspeicher.HOSTS`). Antwortaufbau aus der öffentlichen Schnittstelle, hier nicht abrufbar und
  daher im Test nachgebaut.
- **IGDB, andere Namen:** `pick` vergleicht bei jeder Namenssuche zusätzlich die anderen Namen der Treffer, und die
  letzte Anfrage sucht über `alternative_names`. Einträge ohne Treffer ohne Marke `alt` werden dafür einmal neu gesucht
  (in den üblichen `IGDB_NAMES` je Lauf).
- Weitere Quellen geprüft: SteamGridDB hätte fast alle Spiele, braucht aber einen eigenen API-Schlüssel; Epic und itch.io
  haben keine offene Schnittstelle für Bilder ohne Anmeldung.

## 0.11.45

- **Switch-Einzelheiten:** 0.11.42 hatte den Medienbereich nur in der älteren Zeile ohne `kv`; die Zeile aus dem
  eShopKompass ab 1.7.17 (`kDetail`) zeigte deshalb weder Bild noch „Trailer suchen“. Jetzt beide.
- **Bildformat:** `imgFit` (beim Laden jedes Bilds und nach `keepImgs`) vergleicht das Format mit dem Kasten. Weicht es
  mehr als 8 % ab, zeigt es das Bild ganz (`cv`, `contain`) vor einer unscharfen Fassung desselben Bilds (`cvp`,
  `--cvbg`), wie im eShopKompass 1.7.46. Kacheln halten ihren 16:9-Kasten fest (Bild absolut), Pfeile und Unterschrift
  liegen darüber.
- **Plakat:** Zeichen und Name mittig zueinander, Abstand 5 px, oben über langen Namen.

## 0.11.44

- **Video-Links:** das rote Dreieck aus 0.11.43 ist wieder „▷“ (Entscheidung 17.12.2026: das rote Dreieck nur im
  eShopKompass, wo der Link zu YouTube führt).
- **Switch-Titelbild:** Der eShopKompass gibt ab 1.7.47 in `img.wide` das Titelbild des eShops aus titledb
  (`img-eshop.cdn.nintendo.net`) statt des 500 px breiten Bilds der Nintendo-Europa-Suche. `collection.from_eshop`
  nimmt es unverändert; das alte Bild räumt der Bildspeicher nach der Gnadenfrist weg.
- **PS4 und PS5:** Aus dem ROM-Ordner (Ordner „PS4“/„PS5“, `.pkg`) kommen sie über IGDB (Plattform 48 und 167) zu
  Szenen und Hülle; Test `test_bilder_playstation`. Bilder direkt aus dem PlayStation Store nicht: dafür gibt es keine
  offene Schnittstelle, und die Kennungen des Stores fehlen.

## 0.11.43

- **Switch-Zeichen:** `pfMark` zeichnet Switch und Switch 2 mit dem Zeichen des eShopKompass (`PF_GLYPH.sw`, quer
  liegende Konsole); das Handheld-Zeichen bleibt für Game Boy, DS und andere Handhelds.
- **Video-Links:** „Trailer suchen“, „Trailer/Gameplay ansehen“ und der eigene Clip beginnen mit einem roten, ausgefüllten
  Dreieck (`PLAY`, Klasse `.yt`, selbst gezeichnet, kein Markenlogo) statt „▷“, wie im eShopKompass 1.7.45.

## 0.11.42

- **Switch-Spiele wie im eShopKompass 1.7.44:** `/api/sammlung` gibt in `img` zusätzlich `shots` mit, die Szenen des
  eShops aus titledb. `collection.from_eshop` übernimmt höchstens 8, nur von Nintendos Bildservern; `bilder.pics`
  stellt sie hinter das Titelbild („Spielszene laut Nintendo“), der Bildspeicher holt sie nach den ersten Bildern
  aller Spiele. Die Einzelheiten der Switch-Spiele haben jetzt den Medienbereich (`gMedia`) mit Blättern und
  Großansicht und den Link „Trailer suchen“ (YouTube-Suche, keine Quelle nennt Videos; ohne Bild in den Angaben).
- **Ersatzbild in der Liste:** Die schlanke Sammlung schickt `pics` erst mit den Einzelheiten. Lud das erste Bild nicht
  (etwa ein libretro-Name, den es dort nicht gibt, oft bei GBA), zeigten Liste, Vorschau und Kacheln das Plattform-Zeichen,
  die Einzelheiten aber das nächste Bild. Jetzt hat jede Zeile `palt` (die nächsten drei, `server.PALT`), `picsOf` nimmt
  sie, und `imgBad` zeichnet nach einem Fehlbild neu.

## 0.11.41

- **Switch-Bilder aus dem eShopKompass** (Konzept 16.12.2026): `/api/sammlung` des eShopKompass gibt ab 1.7.38 `img`
  {wide, square} mit, die Bilder der Nintendo-Europa-Suche. `collection.from_eshop` übernimmt nur https-Adressen von
  Nintendos Bildservern (`bilder.nintendo`), `bilder.pics` stellt das 2:1-Bild als „Titelbild laut Nintendo“ an den
  Anfang. Der Bildspeicher speichert und leitet auch an `fs-prod-cdn.nintendo-europe.com`, `www.nintendo.com`,
  `assets.nintendo.com` und `img-eshop.cdn.nintendo.net` weiter. Ohne Bild bleibt das Plattform-Zeichen.

## 0.11.40

- **Kürzere Fußzeile beim PC-Wunsch** (Entscheidung 16.12.2026): „Spielinfos von Steam und IGDB“ steht im Tooltip der
  Zeile unter den Einzelheiten statt in ihr; dort bleiben „auf der Liste seit“, „Preis von“ und die Links.

## 0.11.39

- **Bild auch in der Liste** (Entscheidung 16.12.2026): Die Einzelheiten von Jetzt und Wunschliste zeigen das Bild in allen
  vier Ansichten, wie die Sammlung. Damit gibt es keine Ausnahme mehr: links Bild und Angaben, rechts Beschreibung und
  beim VR-Wunsch darunter die Preiskarten.

## 0.11.38

- **Ein Aufbau für alle Einzelheiten** (Entscheidung 16.12.2026): Beim VR-Wunsch stehen die Karten der Läden (Meta, Steam
  bzw. gg.deals, Preisverlauf) rechts unter der Beschreibung (`.vsp`), in allen Ansichten, damit es keine Ausnahme gibt.
  Links ist damit Platz für Bild und Angaben nebeneinander (`.wrow`), wie beim PC-Wunsch und in der Sammlung; das Bild
  kommt weiter nur in Vorschau, Kacheln und Plakat. Am Handy steht das Bild über den Angaben.

## 0.11.37

- **Bild neben statt über den Angaben** (Entscheidung 16.12.2026: untereinander blieb zu viel Platz leer, vor allem
  außerhalb von VR): beim PC-Wunsch steht das Bild links neben den Angaben wie in der Sammlung (`.gdl`), beim VR-Wunsch
  rechts unter der Beschreibung, wo neben Angaben und Karten der Läden Platz frei war. Gilt auch für „Jetzt, Alle“.
- Behoben: `.facts{flex-basis:100%}` schlug `.vdf>*{flex-basis:auto}` (gleiche Spezifität, später in der Datei). Wurde die
  Zeile der Einzelheiten eines VR-Wunschs höher als die Angaben, zogen sich die Angaben auseinander. Jetzt
  `.gd .vdf>*`.

## 0.11.36

- **Bild in den Einzelheiten von Jetzt und Wunschliste** (Entscheidung 16.12.2026, Variante A der Vorschau): in Vorschau,
  Kacheln und Plakat steht das Steam-Bild oben links über den Angaben (`wMedia` in `wunschliste.js`), darunter
  „Gameplay ansehen“ oder „Trailer ansehen“, wenn die Steam-Seite ein Video hat. In der Liste bleiben die Einzelheiten
  ohne Bild, weil dort jede Zeile möglichst wenig Höhe braucht. Es gelten dieselben Regeln wie für Kacheln und
  Hoverkarte (`wishPics`): VR-Wunsch nur bei belegter Steam-Fassung, PC-Wunsch nur mit sicherer Steam-ID. Blättern und
  Großansicht laufen über den Schlüssel mit Vorsatz („vw:“, „pw:“, `wishOf`), wie die Hoverkarte. Das Bild nimmt nur
  die Breite der Angaben (`contain: inline-size`), die Spalten der Zeile bleiben, wo sie sind.
- **Medienbereich ohne Überschrift und ohne Videozeile** (Entscheidung 16.12.2026, gilt überall): „Medien · Steam-Fassung
  · PC-Spiel“ und die Zeile „Steam „Name des Videos“ · n Videos auf der Steam-Seite“ entfallen. Woher das Bild stammt,
  steht weiter im Tooltip des Bilds und in der Beschriftung im Bild; Name und Zahl der Videos im Tooltip des Links
  (`mvTip`). Ein eigener Clip nennt Quelle und Startzeit weiter darunter.
- **Gekaufter PC-Wunsch** (`collection.from_wishes`): Kaufst du ein Spiel von der PC-Wunschliste, kommt es als
  Steam-Spiel in die Sammlung. Bisher rief der Abgleich dann Steam-Details und IGDB noch einmal ab, obwohl der Wunsch
  sie schon hatte. Jetzt übernimmt das Spiel sie bei gleicher Steam-ID, aus der PC-Wunschliste oder, wenn der Wunsch
  schon weggefallen ist, aus `weg` in `pcwish.json`: dort bleiben Steam-Details und IGDB eines weggefallenen Wunschs je
  Steam-ID `WEG_TAGE` (90) Tage stehen (`pcwish.keep_gone`), ohne Pakete, DLC und unsichere Steam-IDs. Nur frische
  Angaben im aktuellen Aufbau, wie bei VR-Titel und Sammlung (`share`). Läuft in `sync._share`. Ältere `pcwish.json`
  ohne `weg` laden wie bisher.
- **Bilder eine Woche Gnadenfrist**: `bildspeicher.aufraeumen` löscht ein Bild erst, wenn es seit `GNADE_TAGE` (7) keine
  Zeile mehr braucht (`bilder.json`, „ungenutzt“). Ein gerade gekaufter Wunsch steht oft erst einen Abgleich später in der
  Sammlung; sein Bild wird dazwischen nicht gelöscht und neu geholt. Die Grenze von höchstens der Hälfte je Lauf bleibt.
- Ein zeitliches Aufräumen der Wünsche selbst braucht es nicht: Ein PC-Wunsch, der von der gg.deals-Liste fällt, fällt
  samt Preisverlauf aus `pcwish.json`; VR-Titel, die weder gewünscht noch gekauft sind, ruft der Abgleich nicht mehr ab.

## 0.11.35

- **Ein Spiel über seinen Schlüssel** (`gameOf`): Seit 0.11.27 ist ein Spiel in den Daten ein Eintrag. Für den Reiter VR
  baut die Oberfläche bei Spielen mit VR-Titel eine eigene Zeile mit demselben Schlüssel (`vrGameRow`), weil der Reiter
  andere Spalten zeigt (Besitz bei Meta oder Steam, Crossbuy, Meta-Wertung). Hoverkarte (bis 0.11.33), Großansicht und
  die Knöpfe von Mein Stand suchten über alle Spiele und fanden dort die PC-Zeile: andere Bilder, und Mein Stand konnte
  unter einem anderen Schlüssel landen als angezeigt (`markKey` kennt bei der VR-Zeile auch „vr:<Titel>“). Jetzt nehmen
  alle drei zuerst die gezeigte Zeile. Ganz zusammengelegt werden die Zeilen bewusst nicht: sonst müsste jede Spalte,
  jeder Filter und jede Sortierung den Reiter kennen. Der Selbsttest prüft, dass im Reiter VR jede Zeile ihre VR-Zeile
  findet.

## 0.11.34

- **Ansichten für Jetzt und Wunschliste** (Konzept und Entscheidung 16.12.2026): Liste, Vorschau, Kacheln und Plakat wie in
  der Sammlung (`G_VIEWS`), der Umschalter steht rechts in der Leiste. Die Wahl gilt je Seite (`V.nview` für Jetzt,
  `V.wview` für die Wunschliste, in `vn.view`), nicht für die Sammlung. Gebaut in `wunschliste.js` (`wBody`, `wTiles`):
  die drei Tabellen (VR, PC, „Jetzt, Alle“) liefern ihre Zeilen, Kacheln und Plakat zeichnen daraus Knöpfe mit Bild,
  Name, Preisen und Genres. Aufgeklappt folgt über die ganze Breite die Kopfzeile, die Tabellenzeile und ihre
  Einzelheiten, die übrigen Genres stehen also unter der Spalte Genre wie in der Liste (Test im Selbsttest).
  - Kachel: VR-Wunsch Meta, PC und überm Tief; PC-Wunsch Preis, überm Tief und Wo; „Jetzt, Alle“ dazu VR oder PC.
    Plakat: der günstigste Preis und überm Tief im Bild, Aufpreis hellrot, am Tief hellgrün.
  - Bild: die Steam-Spielszene, beim VR-Wunsch nur mit belegter Steam-Fassung, beim PC-Wunsch nur mit sicherer
    Steam-ID (`wishPics`); sonst das Plattform-Zeichen. Reine Meta-Titel bleiben ohne Bild (Entscheidung 15.12.2026).
  - Marken mit Preisverlauf stehen in Kacheln als schlichte Marke, weil die Kachel selbst ein Knopf ist.
- **Hoverkarten überall**: `data-hc` mit „vw:“ (VR-Wunsch) oder „pw:“ (PC-Wunsch) vor dem Schlüssel; `hcHtml` wählt die
  Karte. Die Karte eines Wunschs zeigt die Spalten seiner Tabelle, Genres und den Anfang der Beschreibung
  (`wHoverCard`). In der Liste erscheint sie am Namen, in den übrigen Ansichten auch am Bild.
- **Reiter VR der Sammlung**: Die Hoverkarte blieb dort seit 0.11.27 leer. Sie suchte das Spiel über alle Spiele und
  fand das PC-Spiel mit demselben Schlüssel, dessen Zeile die Spalten des Reiters VR nicht kennt. Jetzt sucht sie zuerst
  in den gezeigten Zeilen.
- **Switch und Switch 2**: Die Reiter fassen beide zusammen (bewusst); das Plattform-Zeichen nennt jetzt das eigene System
  (`sw1`).
- **Bildspeicher**: holt nach den Bildern der Sammlung auch die der Wünsche (`sync._wunsch_bilder`), nach denselben Regeln
  wie die Oberfläche; Aufräumen behält sie.

## 0.11.33

- **IGDB-Bilder schneller**: Seit 0.11.17 liest der Abgleich Einträge aus dem Stand direkt vor den Bildern (`igdb.V_IMG`)
  gebündelt über die IGDB-ID nach. Noch ältere Stände suchten das Spiel dagegen erneut über den Namen, höchstens
  `IGDB_NAMES` (120) je Lauf, und bekamen ihre Bildkennungen erst so. Jetzt gilt für jeden zugeordneten Eintrag vor dem
  aktuellen Stand dasselbe (`igdb.reread`): ein Abruf für bis zu 500 Spiele, die Zuordnung bleibt, die Spielzeit auch.
  Einträge ohne Treffer suchen weiter über den Namen.

## 0.11.32

- **Bilder, die nicht laden**: Ein Bild, das es bei der Quelle nicht gibt (etwa ein vermuteter Name bei
  libretro-thumbnails oder eine entfernte Spielszene), zeigte erst einen Kasten in voller Größe mit den Blätter-Knöpfen
  und klappte dann zusammen; in der Vorschau wurde der graue Kasten unsichtbar. Jetzt an drei Stellen:
  - Der Bildspeicher merkt sich beim Speichern, was bei der Quelle fehlt (`bilder.json`, „miss“, wie bisher). Sammlung
    und Einzelheiten lassen diese Bilder weg (`bildspeicher.fehlend`, `ohne_fehlende`), `/bild` meldet sie gleich mit 404
    statt weiterzuleiten. Wird ein solches Bild später doch gespeichert, gilt es wieder (`fehlt` mit `da`).
  - Lädt ein Bild im Browser auch über die Ausweichadresse nicht, merkt sich die Oberfläche das zwei Tage auf diesem
    Gerät (`imgBad`, `BAD_IMG` in `vn.badimg`) und zeigt es beim nächsten Zeichnen nicht mehr.
  - Was gerade fehlschlägt, räumt seinen Platz: Vorschau, Kacheln, Plakat und Karten zeigen das Plattform-Zeichen, die
    Hoverkarte verliert den Bildkasten, Einzelheiten und Zufallsspiel zeichnen mit dem nächsten Bild oder ohne Bild neu.
- **Plattform-Zeichen** (`pfMark`, Entscheidung 16.12.2026): selbst gezeichnet, keine Markenlogos. Ein Symbol je Art
  (PC, VR, Handheld, Konsole), darunter das System, beim PC der Launcher; Farbe wie die Reiter je System. Es liegt immer
  hinter dem Bild und erscheint nur, wenn keins da ist.
- **Ohne Bild kein Bildbereich** (Entscheidung 16.12.2026): Die Einzelheiten zeigen den Medienbereich nur mit Bild. Ein
  Trailer oder dein Clip steht dann als Angabe „Video“, das Formular für den Clip als „Eigener Clip“ (`gVideoRows`). Der
  Link „Spielbilder und Trailer auf …“ fällt dann weg, die Spielseite steht schon in der Linkzeile. Das Zufallsspiel
  zeigt ohne Bild das Plattform-Zeichen.
- **Kein Flackern beim Neuzeichnen** (`keepImgs` in `basis.js`): Bisher legte jedes Zeichnen alle Bilder neu an; bis der
  Browser sie wieder zeichnete, blitzten leere Kästen auf. Jetzt wandern schon geladene Bilder (gleiche Quelle) in die
  neue Fassung.

## 0.11.31

- **VR-Reiter von Wunschliste und Jetzt**: Seit 0.11.27 gab es zwei Funktionen `vrRow`, eine in `wunschliste.js` für
  die Zeilen der VR-Wunschliste und eine in `sammlung-filter.js`. Die Skripte teilen den globalen Namensraum, die
  später geladene überschrieb die erste, und die Reiter zeigten nur „[object Object]“. Die der Sammlung heißt jetzt
  `vrGameRow`; ein Test prüft, dass keine Funktion zweimal definiert ist (`TestUi.test_function_names_unique`).
- **Sammlung während des Abgleichs**: Der Abgleich schreibt laufend `data.json` und `collection.json`. Jeder Abruf von
  Sammlung oder Zustand rechnete dann alles neu, auf dem kleinen Server viele Sekunden, und bis er fertig war, hatte
  sich schon wieder eine Datei geändert. Jetzt bekommen Abrufe zum Lesen (`/api/collection`, `/api/state`,
  `/api/details`, `/api/betrieb`) während eines Abgleichs den letzten gerechneten Stand, solange er jünger ist als
  `server.SYNC_STALE_S` (120 Sekunden); `_warm` rechnet ihn im Hintergrund nach. Eine eigene Änderung (POST) rechnet
  wie bisher frisch, und der nächste Abruf danach auch. Nach dem Abgleich lädt die Oberfläche wie bisher alles neu.
- **Am PC gekauft** (Entscheidung 16.12.2026): gg.deals nimmt gekaufte Spiele selbst von der Wunschliste. Der Abgleich
  tut dasselbe, ohne auf das nächste Lesen der gg.deals-Liste zu warten (`lists.pc_bought`, Marke `gg_bought`): Titel
  mit Besitz am PC verlieren die Quelle gg.deals; trug nur sie den Wunsch, fällt er weg. Die Meta-Wunschliste ist davon
  unabhängig, „behalten“ (`wish_keep`) bleibt, ein Kauf bei Meta zählt nicht.
- **Meta-Links** (`titles.meta_url`): mit Namen in der Adresse (`meta.com/de-de/experiences/<name>/<ID>/`), sonst
  landete der Link auf der Startseite. Der Name kommt aus dem VRDB- oder QuestStoreDB-Link, sonst aus dem Titel. Gilt
  für „Zu erledigen“, die Wunschlisten-Gruppen, die Suchlinks und den Preisverlauf.

## 0.11.30

- „Meinung fehlt“ unter „Zu erledigen“ (`titles.todo`, Art `opinion`): Titel deiner VR-Sammlung, die du nur am PC hast
  und zu denen keine Meta-ID bekannt ist, zählen nicht mehr (Entscheidung 16.12.2026). Die Meinung dient dort der Frage,
  ob sich die andere Fassung zusätzlich lohnt; ohne Quest-Fassung im Meta Store gibt es keine. Taucht später eine
  Meta-ID auf, kommt der Titel wieder in die Liste. Nur bei Meta gekaufte Titel bleiben, weil die Recherche auch klärt,
  ob es eine Steam-Fassung gibt. Wünsche bleiben wie bisher.

## 0.11.29

Nach dem Umbau „ein Spiel, mehrere Fassungen“: ein Rechenweg und Leistung.

- **Ein Rechenweg**: Bisher rechnete der Reiter VR Genre, Spielerzahl, Jahr, Firmen, Spielzeit und Spielfläche aus den
  Spielinfos des VR-Titels (`library.info`), die Sammlung aus ihren eigenen Quellen. Bei einem Teil der Spiele zeigten
  VR und PC deshalb verschiedene Genres oder Spielerzahlen. Jetzt gilt die Zeile der Sammlung (Steam vor Playnite vor
  Meta, Entscheidung 16.12.2026); `collection._vr_fill` füllt ihre Lücken aus dem VR-Titel, auch Spielerzahlen je Art
  aus der Recherche, und nennt dann „VR-Titel“ unter den Quellen. `vrRow` in `sammlung-filter.js` nimmt diese Felder
  aus der Zeile des Spiels. Wertung, Preise, Crossbuy und Besitz im Reiter VR bleiben die des VR-Titels.
- **Leistung**: `_names` rechnet jeden Namen nur einmal; eine Entscheidung nimmt die Verbindungen aus der
  zwischengespeicherten Ansicht, statt sie neu zu bestimmen (`rows(..., links)`, `server.decided`), und ohne sie nur,
  wenn ein PC-Spiel betroffen ist. Messung in `docs/leistung.md`.
- Geprüft und ohne Änderung: „Zu erledigen“, KI-Aufträge und der Bildspeicher nennen kein Spiel doppelt (der
  Bildspeicher nimmt jede Adresse einmal und nur Zeilen der Sammlung). IGDB für Spiele, die nur über den Namen mit einem
  VR-Titel verbunden sind, wird weiter von beiden Seiten gefragt; das sind wenige, ein eigener Weg lohnt nicht.

## 0.11.28

Unterbau, Schritt 4b des Konzepts „ein Spiel, mehrere Fassungen“: jede Angabe je Spiel von einer Stelle.

- **Wer abruft**: Führt die Sammlung das Spiel bei Steam (sichere ID, `collection.steam_fetched`), holen `_details` und
  `_igdb` der Sammlung Steam-Details und IGDB; `_vr_info` lässt den VR-Titel dann aus. Alle übrigen VR-Titel fragt
  `_vr_info`, und `_igdb` lässt die Spiele aus VR-Titeln (`pcvr:`, `vr:`) aus. Die Spielerzahl misst `_players` am
  VR-Titel; `_active` lässt diese Steam-Spiele aus.
- **Weitergabe**: `collection.share` läuft jetzt vor und nach den Strängen (`sync._share`), damit die andere Seite
  die Angaben noch im selben Abgleich bekommt, und nimmt auch Spiele, die aus dem VR-Titel entstanden sind (`from_vr`),
  ohne Steam-ID oder nur auf der Quest. Die bekommen so Genre, Beschreibung und Jahr aus IGDB.
- Mit einer echten Sicherung geprüft: Ansicht unverändert; ein guter Teil der VR-Titel mit Steam-ID fragt Steam-Details
  und IGDB nicht mehr selbst, und die meisten Steam-Spiele mit VR-Titel messen keine eigene Spielerzahl mehr.
- Was die Zusammenlegung nicht entfernt, mit Grund: `library.info` rechnet die Angaben eines VR-Titels weiter selbst,
  weil Wunschliste und Jetzt auch Titel zeigen, die du nicht besitzt und die kein Spiel der Sammlung sind.

## 0.11.27

Unterbau, Schritt 4a des Konzepts „ein Spiel, mehrere Fassungen“ (Entscheidung 16.12.2026): ein Eintrag je Spiel.

- **Sammlung**: Jedes Spiel, das du besitzt, steht genau einmal in `collection.json`. Neu sind Einträge `vr:<Titel>`
  mit `src` „vr“ und System „VR“ für VR-Titel nur auf der Quest (Meta ohne Crossbuy) und für Pakete; VR-Titel am PC
  ohne anderes Spiel bleiben `pcvr:<Titel>`. Beide entstehen in `sync_pcvr` nur, wenn kein Spiel der Sammlung den Titel
  schon führt (`vr_links`). Der VR-Titel in `data.json` bleibt der Kauf mit Preisen und Wunsch und zeigt auf sein Spiel.
- **Oberfläche**: Die Zeilen des Reiters VR baut `allGames` aus der Sammlung (`vrRow`) statt aus eigenen Einträgen
  `vr:` neben der Sammlung. Ein Spiel mit VR-Titel steht in „Alle“ und PC einmal, unter VR mit den Angaben des
  VR-Titels; Mein Stand gilt für beide (`markKey`, auch der alte Schlüssel `vr:<Titel>`).
- **Marke VR**: `_vr_mark` setzt sie an jedes Spiel mit VR-Titel, sonst wie bisher aus Steam. Eine Klammer am Ende des
  Namens zählt beim Verbinden nicht („Spiel (PCVR)“ ist „Spiel“). Spiele, die nur den Namen mit einem VR-Spiel teilen
  (die flache Fassung), tragen die Marke nicht mehr.
- **gg.deals-Sammlung**: Ein Eintrag `gg:<Slug>`, dessen Slug der Name eines VR-Titels ist, der schon als Spiel
  der Sammlung steht, erscheint nicht mehr zusätzlich.
- Mein Stand eines Pakets, das bis 0.11.26 `pcvr:<Titel>` hieß, zieht beim nächsten Wartungslauf an `vr:<Titel>`
  (`merge_marks`).
- Geprüft mit einer echten Sicherung, alt gegen neu: Reiter VR unverändert (gleiche Spiele), „Alle“ und PC ohne
  doppelte gg.deals-Einträge, Einzelheiten gleich.

## 0.11.26

Unterbau, Schritt 3 des Konzepts „ein Spiel, mehrere Fassungen“: Abrufe je Spiel nur einmal.

- `collection.share` gleicht vor den Strängen des Abgleichs (nach `sync_pcvr`, unter dem Schloss) VR-Titel und
  Steam-Spiele der Sammlung PC mit derselben Steam-ID ab: Steam-Details (`sdet` am Titel, `steam` in der Sammlung),
  IGDB (`igdb`, nur Treffer im aktuellen Aufbau) und die Spieler gerade jetzt (`play`, vom VR-Titel an die Sammlung,
  weil `_players` öfter misst). Es gilt die neuere Fassung; was frisch ist, fragen `_details`, `_vr_info`, `_igdb` und
  `_active` danach nicht mehr ab. Veraltetes, „nicht gefunden“ und ein anderer Launcher werden nicht weitergegeben.
- Steam-Rezensionen teilte `_rating` schon seit 0.7 (vom Spiel der Sammlung an den VR-Titel). Bilder speichert der
  Bildspeicher je Adresse nur einmal (0.11.19).
- Im Protokoll: „VR-Titel und Sammlung: n Angaben … übernommen statt neu abgerufen“.

## 0.11.25

Unterbau, Schritt 1 und 2 des Konzepts „ein Spiel, mehrere Fassungen“ (Entscheidung 16.12.2026: vollständig umsetzen,
gleicher Name darf ohne widersprechende Steam-ID verbinden, Spiele nur bei Meta bleiben in „Alle“).

- **Verbindung auf dem Server**: `collection.vr_links` rechnet in `view` (nach `group_pc`), welcher VR-Titel welches
  PC-Spiel der Sammlung ist: zuerst `from_vr` (der Eintrag entstand aus dem VR-Titel), dann dieselbe Steam-ID
  (Schlüssel und Aliase `steam:N`, belegte `steam_id`), dann derselbe Name (`titles.norm`, VR-Zusätze bleiben stehen),
  wenn keine Seite eine andere Steam-ID trägt. Die Antwort von `/api/collection` trägt `vr_link` ({Titel: Spiel}),
  die Zeile des Spiels `vr_of`. Die Oberfläche nimmt das statt der eigenen Regel aus 0.11.22 (`pcKeyOf` liest nur noch
  `C.vr_link`).
- **Trennen**: `vr_no` an einem Spiel der Sammlung in `eingaben.json` (`collection.settle_vr`, `POST /api/vrlink`),
  in den Einzelheiten „auch VR-Titel · trennen“ bzw. „mit VR-Titel verbinden“, mit Rückgängig. Beim Trennen behält
  der VR-Titel den gemeinsamen Stand als eigenen.
- **Mein Stand am Spiel**: `collection.merge_marks` zieht den Stand `vr:<Titel>` an das verbundene Spiel; hat das
  Spiel (oder eine Fassung aus `aliases`) schon einen, gilt dieser. Läuft in der Wartung (`server.marks_merge`), also
  gut zwei Minuten nach dem Start und danach alle zehn Minuten außerhalb eines Abgleichs. Alte Stände bleiben gültig.

## 0.11.24

Nachbesserungen nach Rückmeldung (16.12.2026).

- **Kopfzeile in Kacheln und Plakat**: `.gt-d` reicht nicht mehr mit negativem Rand bis an die Kante; die Texte stehen
  wie in der Liste 10 px vom Rand. Die Kopfzeile hat eine eigene Tönung (`--gth`, 12 % Markenfarbe) und eine Linie
  darüber; die Fläche reicht über `box-shadow` bis an den Rand, wie beim aufgeklappten Spiel.
- **Beliebte Mods**: ab dem dritten stehen sie unter „+n weitere“ zum Aufklappen (`details.vmore`) statt nur im Tooltip
  einer nicht klickbaren „+n“. Die Klappen haben einen Pfeil (▸/▾).
- **Ansicht-Schalter**: der Rahmen beim Überfahren liegt jetzt über dem gewählten Nachbarn (`z-index` 3 statt 1).
- Seit 0.11.22 stehen bei VR per Mod Steuerung, Version mit Datum, Komfort und „VRMods-List“ als Quelle nur noch im
  Tooltip über dem Port; dort standen schon Quelle mit Prüfdatum, Autoren, Perspektive, Preis, verlangte Spieldateien
  und die Fehler im Wortlaut. Sichtbar bleiben Name, Stand, Plattform (kurz) und die Zahl der Fehler.

## 0.11.23

Gemeinsamer Stand für VR-Titel und PC-Spiel (Rückfrage 16.12.2026: zwei Einträge für ein Spiel).

- `pcKeyOf` (vorher `inPc`) findet zu einem VR-Titel das Spiel der Sammlung PC: gleiche Steam-ID, dein VR-Titel am PC
  (`from_vr`) oder gleicher Name. `allGames` setzt am VR-Titel `markAs` auf diesen Schlüssel und merkt die Gegenrichtung
  in `GM.vrOf`.
- `markKey` nimmt den Stand, der schon da ist (zuerst `markAs`, dann der eigene Schlüssel, Aliase und der verbundene
  VR-Titel); ohne Stand schreibt der VR-Titel unter dem Schlüssel des PC-Spiels. Gespeichert wird wie bisher in
  `data.json` unter `marks`, alte Stände bleiben gültig.

## 0.11.22

Nachbesserungen nach Rückmeldung (16.12.2026).

- **alle aufklappen**: bis 0.11.21 nur bei höchstens 150 Spielen der Liste (`G_ALL`), bei großen Sammlungen also fast
  immer grau. Jetzt klappt es die angezeigten Spiele auf (je 100), „weitere zeigen“ öffnet die nächsten mit.
- **Reiter „Alle“ ohne doppelte VR-Titel**: Der Reiter zeigt neben der Sammlung auch die VR-Titel (seit dem Reiter VR in
  der Sammlung). Ein VR-Titel, den die Sammlung PC schon führt (gleiche Steam-ID, dein VR-Titel am PC oder gleicher
  Name), steht dort nicht mehr ein zweites Mal (`inPc`). Die übrigen, meist nur bei Meta gekauft, zeigen als Launcher
  ihren Laden statt „VR“.
- **Kacheln und Plakat**: keine Kopfzeile über den Kacheln; das aufgeklappte Spiel bekommt eine eigene, die nicht
  mitläuft. In Liste und Vorschau läuft die Kopfzeile weiter mit.
- **Hoverkarte**: auch in der Liste (über dem Namen) und in der Vorschau über Bild und Namen, nicht bei aufgeklapptem
  Spiel; Hintergrund leicht in der Markenfarbe getönt (`--hcbg`, wie im Pokédex). Die Beschreibung wird nach sechs
  Zeilen gekürzt statt nach 250 Zeichen.
- **Großansicht**: Der Dialog nahm die Breite aller Dialoge (560 px) und schnitt breite Bilder rechts ab; jetzt so
  breit wie das Bild und mittig.
- **Ansicht-Schalter**: Der gewählte Knopf liegt über seinen Nachbarn, der Rahmen ist vollständig.
- **VR per Mod**: je Weg eine Zeile, kurz Stand, Plattform und Zahl der Fehler; Steuerung, Version, Komfort und Quelle
  im Tooltip. Ab drei Ports stehen zwei da, der Rest unter „+n weitere“. Bei Mods (Nexus) zwei beliebte, die übrigen
  im Tooltip.

## 0.11.21

Steam zuerst beim lokalen Speichern (Rückfrage 16.12.2026: was passiert, wenn Steam-Bilder erst in späteren Läufen
kommen?).

- **Warten auf Steam**: Ein Spiel mit belegter Steam-Fassung, dessen Steam-Details noch nie gelesen wurden, bekommt in
  der Zeile `pic_wait`. Die Oberfläche zeigt die Ersatzbilder (IGDB usw.) wie bisher, `bildspeicher.wanted` lässt sie
  aber aus. Gespeichert wird erst, wenn klar ist, ob Steam Bilder hat: dann die von Steam, sonst die Ersatzbilder.
- **Aufräumen**: `aufraeumen` behält Ersatzbilder, die auf Steam warten (`wanted(rows, wait=True)`). Nicht mehr
  gebrauchte Bilder (Spiel weg oder Steam liefert jetzt Bilder) löscht es je Lauf bis zur Hälfte der gespeicherten.
  Bis 0.11.20 löschte es gar nichts, sobald mehr als die Hälfte wegfallen sollte. Bei leerer Sammlung nichts.

## 0.11.20

Bildspeicher ohne feste Grenze (Rückfrage 16.12.2026: 4000 MB reichen für eine große Sammlung nicht).

- **Reserve statt Grenze**: `bildspeicher.platz` rechnet, wie viel noch gespeichert werden darf: bis auf dem
  Datenträger des Datenordners `RESERVE_MB` (10 GB) frei bleiben. Ist der freie Platz nicht lesbar, gilt nur die
  eigene Obergrenze.
- **Eigene Obergrenze** (freiwillig): Einstellung `bilder_gb` (ganze Zahl in GB, 0 oder leer = keine), einzutragen in
  der Statuskarte „Betrieb“ in der Zeile „Bilder“.
- **Abgleich**: je Lauf bis zu 1000 Bilder (`BILDER_MAX`, vorher 400), Pausen unverändert. Ist kein Platz mehr, fragt
  der Lauf nichts an; geht der Platz während des Laufs aus, hört er auf. Das Ergebnis der Quelle trägt dann `full`,
  den Grund und die Zahl der wartenden Bilder.
- **Hinweis**: Ist der Bildspeicher voll, steht über Jetzt und Wunschliste ein Hinweis mit Link zu den Einstellungen,
  und die Statuskarte „Betrieb“ meldet „Bildspeicher voll, N Bilder warten“. Die übrigen Bilder kommen weiter direkt
  von der Quelle.
- Schätzung zum Bedarf: kleine Bilder etwa 40–80 KB, große Steam-Szenen (1920×1080) etwa 300–500 KB; bei einigen
  tausend Spielen mit Steam-Szenen also einige GB für die kleinen und ein Vielfaches für die großen.

## 0.11.19

Bilder lokal speichern, nach und nach (Wunsch 16.12.2026). Neues Modul `app/bildspeicher.py`, ohne Netz.

- **Ablage**: Ordner `bilder/` im Datenordner, je Bild eine Datei, Name aus SHA-1 der Adresse (24 Zeichen) und der
  Endung nach dem Inhalt (JPEG, PNG, WebP). Was kein Bild ist oder größer als 6 MB, wird nicht gespeichert.
- **Abgleich** (`sync._bilder`, eigener Strang „Bilder“): je Lauf höchstens 400 Bilder, Pause 0,5 s je Bildserver,
  je Server eine eigene Quelle, sodass eine Sperre (403, 429) nur diesen Server ruhen lässt. Reihenfolge: das erste
  kleine Bild jedes Spiels, dann die weiteren kleinen und Ausweichadressen, zuletzt die großen. Steam-Bilder nur, wo die
  Oberfläche sie zeigt. Fehlt ein Bild bei der Quelle (404, 410 oder kein Bild), wird es erst nach 60 Tagen wieder
  versucht (`bilder.json`). Über 4000 MB holt der Abgleich nichts mehr. Bilder von Spielen, die nicht mehr in der
  Sammlung sind, werden gelöscht, nie mehr als die Hälfte auf einmal.
- **Auslieferung**: Die Oberfläche fragt jedes Bild über `GET /bild?u=<Adresse>` an. Gespeichert: aus dem Ordner, ein
  Jahr im Browser gültig. Sonst: Weiterleitung (302) an die Quelle. Andere Server als die bekannten Bildserver gibt es
  nicht (404), damit `/bild` keine offene Weiterleitung ist.
- **Betrieb**: Die Statuskarte zeigt Zahl und Größe der Bilder; der Ordner steht in der Liste der Dateien. Bilder
  gehören nicht in die Sicherung.

## 0.11.18

Nachbesserung der Bildansichten nach dem ersten Blick (Rückmeldung 16.12.2026):

- **Umschalter**: vier SVG-Zeichen statt Wörter (`G_VIEWS` mit Zeichen, `gViewIcon`), Name und Erklärung im Tooltip.
- **Hoverkarte** (`gHoverCard`, `hcShow`, nach dem Vorbild der Hoverkarten der Pokémon-Liste im Pokédex): nach 300 ms
  neben dem Ziel, sonst links, sonst darunter; großes Bild mit Quelle, Name mit Marken, die Angaben der gezeigten Spalten
  (`V.hcCols`), Genres, Mein Stand, Anfang der Beschreibung. Die Beschreibung lädt sie selbst nach (`loadDetails`), ohne
  die Liste neu zu zeichnen. Ziele tragen `data-hc`: das Bild in der Vorschau, Kachel und Plakat. Nur bei Geräten mit
  Maus (`(hover: hover)`), ein Klick oder Scrollen blendet sie aus.
- **Kopfzeile**: Kacheln und Plakat stehen im Kasten der Liste unter der Kopfzeile (`.gr.nph`, klebt oben).
- **Einzelheiten mit Bild**: Bild und Angaben teilen sich die Spalten vor Genre (`.gdl`), Mein Stand und die weiteren
  Genres stehen wieder ab der Spalte Genre wie ohne Bild. Ersetzt die drei eigenen Spalten aus 0.11.15.
- **Zufallsspiel und Vorschläge**: Karten (`gHero`) mit Bild, Name, Angaben, Genres und Anfang der Beschreibung; das
  Zufallsspiel groß mit Medienbereich und Mein Stand. Ein Klick klappt die Zeile mit den Einzelheiten im Vorschlag auf,
  nicht zusätzlich in der Liste darunter (`V.pickOpen`).
- **Clip-Link**: in der Linkzeile in Textfarbe ohne Unterstreichung wie die Links daneben.

## 0.11.17

Bilder als Ersatz, wenn Steam keins hat (Entscheidung 16.12.2026: IGDB, libretro und GameTDB). Neues Modul
`app/bilder.py`, ohne Netz; gespeichert werden nur Kennungen, der Browser lädt die Bilder direkt von der Quelle.

- **Reihenfolge**: Steam bei belegter Steam-Fassung geht immer vor. Sonst bei Retro das Bildschirmfoto von
  libretro-thumbnails (`Named_Snaps`, Ausweichadresse `Named_Titles`) unter dem Namen der Fassung aus der
  libretro-database (`lr.n`; die Zeichen &*/:`<>?\|" werden wie bei RetroArch zu „_“), dann IGDB-Spielszenen,
  die GameTDB-Hülle und die IGDB-Hülle. Höchstens acht Bilder. VR-Titel ohne Steam-Fassung bekommen weiter keins.
- **IGDB**: Die Abfrage holt `cover.image_id` und `screenshots.image_id` dazu, am Spiel `igdb.img` (`c`, `s`).
  `igdb.V` 4. Einträge mit Stand 3 (`V_IMG`) liest der Abgleich gebündelt über die IGDB-ID nach (400 je Anfrage), ohne
  erneute Namenssuche; Spielzeit bleibt, Einträge ohne Treffer gelten weiter. Die PC-Wunschliste liest deshalb nichts neu.
  Bilder: `t_screenshot_med` (klein), `t_1080p` (groß), Hülle `t_cover_big`.
- **GameTDB**: Hülle über die Spiel-ID (`tdb.id`), Wii und GameCube `wii/cover/<Sprache>/<ID6>.png`, DS und 3DS
  `ds|3ds/cover/<Sprache>/<ID4>.jpg`, groß `coverM`; Sprache nach dem Regionsbuchstaben der ID (Deutschland und
  Europa erst DE, Ausweichadresse EN; USA US; Japan JA), wie USB Loader GX und rom-properties sie wählen. PS3 noch nicht.
- **Oberfläche**: `picsOf` vereint Steam und Ersatz; Beschriftung „Spielszene laut IGDB“, „Hülle laut GameTDB“,
  Überschrift „Medien · Bild von …“. Violett, wenn das Spiel dort nur über den Namen zugeordnet ist (nicht über die
  Steam-ID oder die Spiel-ID). Hüllen werden ganz gezeigt (`object-fit: contain`). Lädt ein Bild nicht, nimmt die
  Seite die Ausweichadresse (`data-fb`), sonst blendet sie es aus. In der Zeile steht das erste Bild (`pic`) für
  Vorschau und Kacheln, alle (`pics`) kommen mit den Einzelheiten.

## 0.11.16

Vier Ansichten der Sammlung zum Umschalten (Vergleich als Bildschirmfotos, Entscheidung 16.12.2026): ein Segment in
der Leiste neben „herunterladen“ (`G_VIEWS`, `gView`, gespeichert als `gview` in `vn.view`).

- **Liste**: wie bisher.
- **Vorschau**: die Zeile bekommt vorn ein Bild 64×36 (`.gr.th`, `gThumb`), sonst gleiche Spalten und Sortierung.
- **Kacheln**: Raster mit Bild 16:9, Name, den ersten zwei Spalten außer Genre und Launcher, Launcher und Genres
  (`gTiles`).
- **Plakat**: größere Bilder, Name, Spieler und Launcher als Schrift im Bild.

Kacheln und Plakat sind Knöpfe; ein Klick klappt unter der Reihe über die ganze Breite die gewohnte Zeile mit ihren
Einzelheiten auf (`.gt-d`, `grid-auto-flow: dense`, damit die Reihe darüber gefüllt bleibt). Das Bild ist die erste
Spielszene (`firstShot`), wie im Medienbereich nur bei belegter Steam-Fassung; sonst steht „kein Bild“. Die Bilder
laden erst beim Scrollen (`loading="lazy"`) und direkt von Steam, gespeichert werden weiter nur Adressen. Am Handy
(bis 620 px) zwei Kacheln je Reihe. Der Chromium-Selbsttest schaltet alle Ansichten bei 390 und 1366 px durch, prüft
Bilder, Aufklappen, kein seitliches Scrollen und dass die Wahl gemerkt wird.

## 0.11.15

Neue Anordnung der Einzelheiten mit Medien (vier Varianten als Bildschirmfotos verglichen, Entscheidung 16.12.2026):
Hat ein Spiel Medien, hat `.gd` die Klasse `hasm` und drei eigene Spalten statt des Rasters der Zeile: links der
Medienbereich (Bild, Video, Spielseite; `clamp(200px, 24 %, 300px)`), in der Mitte die Angaben (`.gdf`, bei VR-Titeln
`.gdv`), rechts Mein Stand und Beschreibung (`.gdm`), darunter die Linkzeile. Ohne Medien bleibt alles wie bisher im
Raster der Zeile (Mein Stand unter der Spalte Genre). Am Handy (bis 760 px) untereinander: Medien, Angaben, Mein Stand.
Der Chromium-Selbsttest prüft breit „links neben den Angaben, oben bündig“ und schmal „über den Angaben“.

## 0.11.14

Nachbesserung des Medienbereichs nach dem ersten Blick (15.12.2026):

- **Platz**: Der Medienbereich steht jetzt in der Spalte der Angaben (`.gdf`, bei VR-Titeln `.gdv`) direkt unter der
  letzten Angabe. Bisher stand er in einer eigenen Zeile des Rasters unter Angaben und Mein Stand, sodass eine lange
  Beschreibung daneben eine große Lücke darüber erzeugte. Am Handy bleibt die Reihenfolge Angaben, Medien, Mein Stand.
- **Mehrere Bilder**: Die Steam-Details legen bis zu acht Spielszenen ab (`prices._steam_shots`, `SHOTS_MAX`), je
  Vorschau und großes Bild, kurz gepackt (`pack_shots`: gemeinsamer Anfang der Adresse, je Bild nur der Dateiname),
  damit `collection.json` klein bleibt. Dafür `DETAILS_V` 6: die Details kommen nach und nach erneut dran. In der
  Sammlung sind die Bilder ein Feld der Einzelheiten (`server.DETAIL_FIELDS`, `shots`) und kommen erst beim Aufklappen
  über `/api/details`; bis dahin zeigt die Zeile die erste Szene. Pfeile im Bild blättern, „Steam-Spielszene 2/5“ zählt.
- **Großansicht**: Klick auf das Bild öffnet einen Dialog (`shotBox`) mit dem großen Bild, Pfeilen, Pfeiltasten, Esc
  oder Klick daneben zum Schließen. Eine Vergrößerung beim Überfahren gibt es nicht: am Handy gibt es kein Überfahren,
  und ein großes Bild beim bloßen Überfahren der Liste wäre im Weg.
- **Eigener Clip**: „eigenen Clip eintragen“ (oder „ändern“) steht klein in der Linkzeile unten; erst ein Klick zeigt
  das Formular im Medienbereich (`V.clipEdit`).

Geprüft im Chromium-Selbsttest: Bild direkt unter den Angaben bei 390 und 1366 px, Blättern, Großansicht mit großem
Bild und Blättern, Clip-Formular erst nach dem Klick; Unit-Test für Auswahl, Packen und dass die Bilder nicht in der
schlanken Sammlung stehen.

## 0.11.13

Spielbilder und Gameplay-Links in den Einzelheiten der Sammlung und im Zufallsspiel, damit sich ein Spieleabend schneller
entscheiden lässt (Vorschlag mit zwei Änderungen, Entscheidung 15.12.2026: Videos automatisch aus den Steam-Daten statt
von Hand gepflegt; Meta-Titel ohne abrufbares Bild bekommen kein Ersatzbild, nur den Link zum Laden).

- **Medienbereich** (`gMedia` in `spielanzeige.js`): unter den Angaben der aufgeklappten Zeile, über die ganze Breite,
  am Handy also unter den Spielangaben. Launcher und LAN-Spielerzahl bleiben in der Zeile. Das Bild lädt erst beim
  Aufklappen (`loading="lazy"`, ohne Referrer); die Sammlung lädt dadurch nichts zusätzlich. Das Zufallsspiel nutzt
  denselben Bereich mit einem Bild bis 480 px Breite (vorher `pickMedia`).
- **Herkunft beim Bild**: „Steam-Spielszene“ im Bild, darüber „Medien · Steam-Fassung · PC-Spiel“, „PC-Spiel mit VR“
  oder „VR-Spiel“ (VR laut Steam-Kategorien bzw. VR-Titel im Tool). Das Bild kommt nur, wenn die Steam-Fassung belegt
  ist: Steam-Spiel der Sammlung ohne geschätzten Launcher oder Zweifel an der ID, VR-Titel mit bestätigter Steam-ID
  (`steam_sure`). In einer gemeinsamen Steam-/GOG-Zeile sagt der Tooltip „gilt für die Steam-Fassung (nicht für GOG)“;
  das gilt unabhängig davon, welche Fassung der LAN-Filter gerade als passend zeigt. Steam sagt nicht, ob eine Szene in
  VR aufgenommen ist; das steht im Tooltip statt einer Vermutung.
- **Video der Steam-Seite** (`prices._steam_movie`, Feld `movie` der Steam-Details): zuerst ein Video mit „Gameplay“
  im Namen, sonst das hervorgehobene, sonst das erste. Der Knopf heißt dann „Gameplay ansehen“ oder „Trailer ansehen“,
  daneben Name und Zahl der Videos. Liefert Steam eine Videodatei (mp4 oder webm von `*.steamstatic.com`), öffnet der
  Klick sie direkt bei Steam; im neueren Aufbau ohne solche Datei öffnet er die Steam-Seite. Steam nennt keine Länge.
  Die Steam-Details haben dafür `v` 5 (`DETAILS_V`): alle Einträge kommen nach und nach erneut dran (Sammlung 120 je
  Lauf, VR-Titel und PC-Wunschliste in ihren Kontingenten).
- **Eigener Clip** (freiwillig): „eigenen Clip eintragen“ im Medienbereich, ein https-Link mit Startzeit (YouTube und
  Twitch `t=`, `start=`) und auf Wunsch die Länge („0:45“). Abgelegt als `clip` in `eingaben.json`
  (`collection.clip`, `collection.set_clip`, `POST /api/clip`; ohne Link entfernt). Er steht vor dem Steam-Video:
  „Gameplay ansehen · 0:40“, darunter Anbieter, „ab 1:35“ und „dein Clip“. Der Clip gehört zur Fassung, an der er
  gespeichert ist; liegt er an einer zusammengefassten GOG-Fassung, steht „GOG-Fassung“ dabei.
- **Ohne Video**: „Spielbilder und Trailer auf Steam“ (oder im Meta Store, bei GOG …), nur echte Spielseiten, keine
  Ladensuchen. Gibt es weder Bild noch Video noch Spielseite, fehlt der Bereich.

Geprüft mit erfundenen Spielen im Chromium-Selbsttest bei 390 und 1366 px: Bild und Clip, nur Bild, nur Spielseite und
eine gemeinsame Steam-/GOG-Zeile, bei der LAN laut GOG passt und das Bild als Steam gekennzeichnet bleibt; dazu das
Zufallsspiel. Unit-Test für Videoauswahl, Clip-Links und die Ablage je Fassung.

## 0.11.12

VRMods-List als weitere Quelle für „VR per Mod“ (ROADMAP, Flat-to-VR). Die Liste
(github.com/RototRobot/VRMods-List, CC BY 4.0) gibt es nur als Seite für GitHub Pages; der Abgleich liest deren Quelltext
aus dem Repository (`raw.githubusercontent.com/RototRobot/VRMods-List/master/index.html`, rund 400 KB) wie den Flat2VR
Index höchstens einmal am Tag und nur, wenn er sich geändert hat (ETag). Von 249 Karten standen bei der Prüfung 153
Spiele weder im Flat2VR Index noch im UEVR Hub.

`flat2vr.parse_vrmods` liest je Karte Spiel, Mod und Ersteller („BetterVR by …“), Link, Steuerung (Bewegungssteuerung
oder 3DOF), Perspektive und Komfort (1 bis 3) und legt sie im Aufbau der Ports in `vrmods.json` ab (`from` "vrml").
Werkzeuge ohne Spiel (Injektoren, vorpX) fallen weg; Emulatoren für ein Spiel nennen kein System und kommen nur als
Vorschlag unter „Zu erledigen“. Zugeordnet wird mit denselben Regeln wie der Flat2VR Index (`flat2vr.load_ports`), also
auch mit ähnlichen Namen als Vorschlag. Weniger als 100 Karten gelten als unlesbar, die alte Liste gilt weiter.

In der Sammlung zählen diese Mods wie ein Port („VR per Mod“). Die Einzelheiten nennen Mod, Ersteller, Steuerung, Komfort
(angenehm, mittel, fordernd) und im Tooltip Perspektive und Quelle („VRMods-List (CC BY 4.0)“, Namensnennung).

Ein Praxistest mit einer echten Sammlung und den aktuellen Listen hat die Regeln für Vorschläge geschärft:

- Dasselbe Spiel in mehreren Launchern darf bis zu drei Jahre auseinander liegen (`flat2vr.SAME_YEARS`; die Läden
  nennen oft verschiedene Starttermine, etwa Early Access und Vollversion). Bisher galt jedes abweichende Jahr als
  zweites Spiel.
- Nennt die Quelle ein Jahr („Spiel (1996)“) und liegt das Spiel mehr als ein Jahr davon entfernt, ist es meist eine
  Neuauflage gleichen Namens: kein Vorschlag mehr (`flat2vr._far`). Das gilt auch für ähnliche Namen und für
  Source-Ports ohne erkennbares System.
- „Anniversary“ allein ist Teil des Namens, nur „Anniversary Edition“ gilt als Fassung.
- Ports für Automaten (MAME, NAOMI, Model 2 …) gelten für das System „Arcade“, Ports mit IWAD- oder `.wad`-Dateien
  für die PC-Fassung; beide schlagen nichts mehr für gleichnamige Handheld- oder Konsolenspiele vor.

Im Test sank die Zahl der Vorschläge dadurch um etwa ein Viertel, ohne dass eine Zuordnung verloren ging.

## 0.11.11

Source-Ports für Retro- und Konsolenspiele (Flat-to-VR, ROADMAP). Der Flat2VR Index nennt bei den meisten Source-Ports
das Spiel ohne System („Super Mario 64“), sagt aber in `required_files`, welche Dateien der Port braucht („N64 ROM
(.z64)“, „GameCube disc image“, „SCUS-94900“). `flat2vr.needs` liest daraus die Systeme (Namen wie in der Sammlung, auch
Dateiendungen und Produktcodes), ob die PC-Fassung genügt (Steam, GOG, DOS, PC; „auf einem PC einrichten“ zählt nicht)
und ob der Port seine Daten mitbringt.

- Nennt `required_files` ein System, gilt der Name auch für die Spiele dieses Systems in der Sammlung (gleiche Regeln:
  ganzer Name, Doppelte bekommen nichts, ähnliche Namen als Vorschlag).
- Verlangt ein Port nur Konsolendateien, bekommt die PC-Fassung desselben Namens ihn nicht mehr (bisher galt jeder Name
  ohne Systemzusatz für den PC, auch wenn der Port etwa eine Xbox-Disc verlangt).
- Nennt der Index weder System noch PC-Fassung und bringt der Port keine Daten mit, kommen gleichnamige Spiele anderer
  Systeme als Vorschlag unter „Zu erledigen“ („System laut Index unklar“), mit „passt“ und „falsch“.
- Die Einzelheiten nennen im Tooltip des Ports, welche Spieldateien er verlangt.

`flat2vr.json` bekommt dafür je Port `sys`, `pcreq` und `bundled` (`flat2vr.V` 2); der nächste Abgleich liest den Index
einmal ohne „wenn geändert“ neu. Alte Dateien laden weiter, bis dahin gilt die bisherige Zuordnung.

## 0.11.10

Freie Abrufe für die PC-Sammlung (ROADMAP seit 0.4.8). Den größten Teil gab es schon: Seit 0.8.23 misst „Aktive Spieler
PC“ je Lauf bis zu 100 Spiele (`ACTIVE_MAX`), erst die PC-Wunschliste, mit dem Rest die Steam-Spiele der Sammlung, jedes
nach 7 Tagen neu; seit 0.10.1 Mehrspieler-Spiele zuerst. Neu:

- Die Steam-Spieler der VR-Titel dürfen je Lauf 80 Abrufe machen (`PLAYERS_MAX`). Sind danach alle VR-Titel aktuell und
  kam keine Sperre, bekommt „Aktive Spieler PC“ im selben Strang den Rest dazu (`sync._spare`), also bis zu 80 Spiele der
  Sammlung mehr. Beide fragen denselben Server mit denselben Pausen; ein Lauf dauert damit höchstens um diese Abrufe länger.
- Reihenfolge der noch nie gemessenen Spiele (`sync._mp_first`): Mehrspieler zuerst, darin gut bewertete (Steam ab 85 %
  bei mindestens 50 Rezensionen, wie der Filter „Gut bewertet“ der Wunschliste), dann nach Zahl der Rezensionen. Danach
  gilt wie bisher: die älteste Messung zuerst, nach 7 Tagen neu.
- Das Protokoll nennt das zusätzliche Kontingent.

## 0.11.9

Flat-to-VR, Schritt 2: Der Flat2VR Index und der UEVR Hub nennen keine Steam-ID, darum ordnet `flat2vr.assign` nur gleiche
Namen zu. Was er bewusst nicht zuordnet, sammelt er jetzt als Vorschlag (`assign(..., near)`):

- ein Zusatz in Klammern, der nicht passt: „Spiel (Remake)“ gegen „Spiel“, oder ein Jahr, zu dem kein Spiel dieses Namens passt;
- ein Fassungszusatz nur auf einer Seite (`flat2vr.core`: „Definitive Edition“, „Game of the Year Edition“, „Remastered“,
  „Director's Cut“, „20th Anniversary Edition“ und ähnliche am Ende des Namens);
- ein Name, der zu mehreren verschiedenen Spielen passt.

Spiele mit eingebautem VR und Spiele, die den Eintrag schon haben, stehen nicht darin; ein Systemzusatz („SNES“) bleibt
eine harte Bedingung. Die Liste steht unter Einstellungen, „Zu erledigen“, „VR per Mod: ähnlicher Name“, mit Laden und
Jahr (so unterscheidest du zwei gleichnamige Spiele), dem Port oder Profil als Link und dem Grund. „passt“ zeigt den
Eintrag am Spiel, „falsch“ verwirft den Vorschlag, beides mit „Rückgängig“ (`POST /api/f2vr/near`). Die Entscheidung liegt
je Spiel unter `f2vr_ok` in `eingaben.json` (Port nach Slug, UEVR nach Spielname) und übersteht jeden neuen Export. Das
Protokoll des Abgleichs nennt die Zahl der offenen Vorschläge.

Dasselbe Spiel in mehreren Launchern (etwa Steam und GOG, gleicher Name, kein Widerspruch bei Jahr oder IGDB-Kennung,
dieselbe Regel wie die Zusammenfassung in der Sammlung) galt bisher als Doppelname und bekam keinen Port; jetzt bekommen
beide Fassungen ihn (`flat2vr.same_game`). Unter „Zu erledigen“ steht ein solches Spiel einmal, die Entscheidung gilt für
alle Fassungen.

## 0.11.8

„Was ist neu?“: Versionen, die nach der in diesem Browser zuletzt mit „Verstanden“ quittierten erschienen sind, tragen die
Marke „neu für dich“ (Vergleich je Stelle der Nummer, `verNewer`). Wer noch nie quittiert hat, sieht keine Marke.

Spielfläche für Meta-Titel ohne VRDB: VRDB nennt die Spielmodi des Meta Store, ist aber von der Entwicklungsumgebung aus
nicht erreichbar, und ohne echte Seite als Vorlage liest das Tool kein Feld auf Verdacht. Stattdessen nutzt es das Feld
„komfort“ der Meinungen-Recherche, die ihre Quellen nennt (meist eben die Spielmodi laut VRDB oder Store): Nennt Steam für
den Titel keine Arten, liest `platz.from_text` daraus „im Sitzen“, „im Stehen“, „Roomscale“, „nur Roomscale“ und eine
Mindestfläche; Verneinungen wie „kein Roomscale nötig“ zählen nicht (gilt jetzt auch für die Steam-Zeile). Angezeigt
violett mit „laut Recherche“ im Tooltip. Der Auftrag für die Recherche fragt die Spielfläche laut Store und die
Mindestfläche jetzt ausdrücklich ab.

Aufgeräumt: `mods.mod_url` ohne Aufruf entfernt (siehe [entfernt.md](entfernt.md)).

## 0.11.7

VR-Platzbedarf, nur aus dokumentierten Angaben (`app/platz.py`). PCGamingWiki führt in der Vorlage „VR support“ je Art
ein Feld („play area seated“, „play area standing“, „play area room-scale“); der Abgleich liest sie mit den übrigen
VR-Feldern derselben Seite (kein zusätzlicher Abruf, Einträge mit `v` 3 liest er nach und nach neu). Steam nennt die Art
und eine Mindestfläche oft in der Zeile „VR Support“ der Systemanforderungen oder in der Beschreibung („Room Scale 2m by
2m area required“); das Tool liest daraus die Arten nur in dieser Zeile, „nur Roomscale“ auch aus der Beschreibung, und
die Mindestfläche nur aus einem Satz über die Spielfläche, mit Einheit (Fuß in Meter umgerechnet). Dafür liest der
Abgleich die Steam-Details der VR-Apps einmal neu, alle anderen nicht.

Die Einzelheiten nennen die Zeile „Spielfläche“ (Sammlung, VR-Titel, VR-Wunschliste): Arten laut PCGamingWiki normal,
aus dem Steam-Text gelesene Arten und die Mindestfläche violett, ein Widerspruch zwischen den Quellen im Tooltip. Filter
„Spielfläche“ in der Sammlung: „im Sitzen“, „ohne Roomscale“ (sitzend oder stehend, nicht nur Roomscale), „Roomscale“;
Spiele ohne Angabe fallen dabei heraus. Keine Schätzung aus Genre oder Schlagwörtern. VRDB (Meta-Titel) zeigt die
Spielmodi ebenfalls; das Feld wird erst gelesen, wenn eine echte Seite als Probe vorliegt.

## 0.11.6

Versionsanzeige wie im Pokédex: Die Version steht als runde Marke rechts in der Kopfzeile vor Suche und Thema,
in der Farbe des Namens und fett, solange die neue Version in diesem Browser nicht quittiert ist. Der Hinweis nach
einem Update nennt gleich die Punkte der neuen Version (`/api/neuigkeiten?version=…`, nur bei Bedarf geladen) und hat
„Alle Versionen“ und „Verstanden“. Der Dialog „Was ist neu?“ zeigt die ganze Geschichte ab 0.1.0 (vorher nur ab
0.10.29); bis 0.10.28 je Version der Titel der Änderung, die ausführliche Fassung ab 0.10.0 steht hier. Kopf mit ✕
bleibt stehen, nur die Liste scrollt, ein Klick daneben schließt. Auf schmalen Bildschirmen stehen Name, Version,
Suche und Thema in der ersten Zeile, Stand und „Aktualisieren“ in der zweiten.

## 0.11.5

UEVR-Qualität über die Recherche-Aufträge: Unter „Zu erledigen“ steht „Recherche: UEVR-Qualität“ mit allen PC-Spielen,
für die der UEVR Hub ein Profil kennt, die Spiele mit hohem Geheimtipp-Wert zuerst. Der Auftrag (kopieren oder
herunterladen) nennt je Spiel die Zahl der Profile, die Schlagwörter und das Datum des jüngsten Profils und fragt nach
„gut“ (spielt sich wie ein VR-Spiel), „spielbar“ (mit Abstrichen) oder „schlecht“, nach der Steuerung (6DOF, 3DOF,
Gamepad), den bekannten Problemen und dem empfohlenen Profil, jeweils mit Quellen und Stand (uevr-profiles.com, UEVR Hub,
Reddit, PCGamingWiki, Videos mit Datum). Die Antwort zeigt erst eine Vorschau; übernommen wird nur, was eine Quelle nennt.
Das Ergebnis liegt bei deinen Eingaben (`r_uevr` in `eingaben.json`) und übersteht jeden neuen Export.

In der Sammlung: „gut“ oder „spielbar“ gibt die Marke „VR per Mod“ (violett wie die übrigen Recherchen, Grund im
Tooltip), „schlecht“ nimmt den bloßen Hinweis „VR-Mod“ weg, solange nichts anderes auf eine Mod deutet. Die Einzelheiten
nennen unter „VR per Mod“ Urteil, Steuerung, Profil, Probleme, Quellen und Stand. Ein Spiel kommt wieder in den Auftrag,
wenn der Hub ein jüngeres Profil hat als die Recherche oder diese sechs Monate alt ist; „unklar“ lässt es offen.
Bei zusammengefassten PC-Zeilen gilt die Recherche einer Launcher-Zeile für die ganze Zeile.
Die Marke „VR per Mod“ aus einer Recherche (auch VR-Mods, 0.10.26) ist jetzt wirklich violett gestrichelt; vorher
überdeckte das Türkis des Hinweises die Farbe.

uevr-profiles.com selbst ruft das Tool nicht ab: Die Seite baut sich erst im Browser, eine dokumentierte Schnittstelle
oder Nutzungsbedingungen für Abrufe gibt es nicht (schon 0.7.2 deshalb gestrichen). Sie steht als Quelle im Auftrag.

## 0.11.4

Schnellsuche: <kbd>Strg</kbd>+<kbd>K</kbd> (am Mac <kbd>⌘</kbd><kbd>K</kbd>) oder <kbd>/</kbd> öffnet von jeder Ansicht
aus einen Kasten, der über die ganze Sammlung (alle Systeme, VR-Titel) und beide Wunschlisten sucht. Groß- und
Kleinschreibung, Akzente und Satzzeichen zählen nicht, Wörter dürfen in anderer Reihenfolge stehen. Vorn stehen ganze
Namen, dann Namensanfänge; je Treffer steht, wo das Spiel liegt (Wunschliste VR, Wunschliste PC, Sammlung mit System
und Launcher). Pfeiltasten wählen, <kbd>Enter</kbd> oder ein Klick öffnet die Einzelheiten wie die Namen unter „Zu
erledigen“. „/“ zählt nicht, solange ein Eingabefeld den Fokus hat. Die Lupe oben öffnet die Suche ebenfalls, die
Legende „?“ nennt die Tasten. Ist die Sammlung noch nicht geladen, lädt die Suche sie nach; sonst fragt sie den Server
nicht.

Außerdem zusammengeführt mit 0.10.29 bis 0.10.35: „Was ist neu?“ und `/healthz` kommen von dort, Ruhezeiten und
Sicherungen stehen unter 0.11.0.

## 0.11.3

Die README ist kurz (Zweck, Start, Einrichten, Nutzung, Betrieb); Einzelheiten stehen in `docs/` (diese Datei,
[einrichten.md](einrichten.md), [ansichten.md](ansichten.md)). Die kurzen Hinweise in der Oberfläche
(„Was ist neu?“ an der Versionsnummer, ab 0.10.31) kommen aus `sources.NEUIGKEITEN`, diese Datei bleibt die
ausführliche Liste. Scheitert das Vorrechnen der Ansichten im Hintergrund, steht der Fehler im Protokoll
des Containers (vorher still), und der Server versucht es erst nach einer Minute wieder.

## 0.11.2

Statuskarte „Betrieb“ als letzte Karte der Einstellungen: zugeklappt nur der Gesamtstatus (grün alles in Ordnung,
violett Hinweise, rot Probleme, jeweils mit Grund), aufgeklappt Quellen, ruhende Server, die letzten Läufe und Sperren,
letzte Sicherung, letzter Wiederherstellungstest, Daten, Speicher, freier Platz und Version. Dort auch der
Leistungstest: nur auf Klick, nie während eines Abgleichs, mit erfundenen Daten in einem eigenen Prozess, ohne Netz.

## 0.11.1

Schneller nach einer Entscheidung: „DE fehlt“ ignorieren, „Liste gilt“ und „dieselbe Fassung“ rechnen nur die
betroffenen Spiele neu (0,17 statt 0,85 s mit 8000 erfundenen Spielen). Die Sammlung lädt ohne Beschreibungen (die
kommen beim Aufklappen) und wird nicht noch einmal übertragen, wenn sie sich nicht geändert hat. Messung in
[leistung.md](leistung.md).

## 0.11.0

Deine Entscheidungen zur Sammlung stehen in einer eigenen kleinen Datei (`eingaben.json`). Ein neuer Playnite-Export
löscht die übernommenen Recherchen zu Lenkrad und VR-Mods nicht mehr. Der Umzug geschieht beim ersten Start, nach einer
Sicherung und mit Prüfung; siehe [sammlung-felder.md](sammlung-felder.md).

Nach einer Sperre (403, 429, Prüfseite) ruht der ganze Server 24 Stunden, auch für den Verbindungstest, und das
übersteht einen Neustart. Der Abgleich speichert nach jeder Quelle und holt einen unterbrochenen Lauf nach. Täglich eine
Sicherung im Datenordner, monatlich ein Wiederherstellungstest. „Sicherung einlesen“ zeigt erst eine Vorschau und spielt
feldweise ein.

(Ruhezeiten und Sicherungen hießen im Entwurf zuerst 0.10.29; die Nummer gehört seit dem Zusammenführen
zur Fassung auf main, deshalb stehen sie hier unter 0.11.0.)

## 0.10.35

Die Einzelheiten zusammengefasster PC-Spiele zeigen abweichende
Spielerangaben mit dem jeweiligen Launcher. Mit aktivem LAN-Filter zählt jede Fassung einzeln.
Die Spalte **LAN-Spieler** zeigt die passenden Launcher und deren LAN-Kapazität.

## 0.10.34

Die Sammlung übernimmt ausdrückliche Einzelspielerangaben aus der
Playnite-Spalte `Features`, wenn keine stärkeren Daten vorliegen. Dafür den Export erneut einlesen.

## 0.10.33

Ohne angegebene Spielerzahl erscheint in „max. Spieler“ eine **1**, wenn Steam
oder IGDB Einzelspieler für die Fassung belegt. Bei unbekanntem Spielmodus bleibt das Feld leer.

## 0.10.32

Docker und Portainer können den Betriebszustand des VR-Navigators anzeigen.

## 0.10.31

Die Versionsnummer im Kopf öffnet **Was ist neu?**. Nach einem Update
erscheint ein Hinweis. **Gelesen** blendet ihn in diesem Browser aus.

## 0.10.30

Der [Wegweiser für die Entwicklung](../CLAUDE.md#wegweiser) führt zu den Dateien
und Tests je Bereich. Die JavaScript-Dateien sind nach Ansicht und Aufgabe aufgeteilt. Bedienung,
Datendateien und Installationsweg bleiben gleich.

## 0.10.29

Unter **Sammlung → Alle → Plattformen** lassen sich PC, VR, Switch, Switch 2
und ältere Systeme kombinieren. Die Schnellwahlen liefern PC + VR, zusätzlich beide Switch-Generationen
oder alle Systeme ohne Nintendo. Die Einzelreiter bleiben als Schnellzugriff erhalten.

PC-Spiele mit gleichem Namen und passenden Angaben stehen einmal in der Liste, mit ihren Launchern
und verfügbaren Links in den Einzelheiten. Steam-IDs ohne bekannte Importquelle bleiben bis zur
Bestätigung als Vermutung gekennzeichnet. Bei fehlender eindeutiger Spielseite führt der Link, sofern
verfügbar, zur gekennzeichneten Suche im jeweiligen Store. Steam-Einzelspieler und plattformbezogene
IGDB-Mehrspielerdaten werden beim nächsten regulären Abgleich eingelesen.

Für einen Spieleabend lässt sich ein **Zufallsspiel** aus den aktuellen Treffern ziehen.
„max. Spieler“ bietet jede Stufe von 2 bis 10. Bei aktivem LAN-Filter zählt die LAN-Kapazität.
Ein Vorschlag zeigt bei vorhandenen Steam-Daten eine Spielszene und verlinkt auf die Steam-Medien.

In Jetzt und auf der VR-Wunschliste zählt beim Meta-Vergleich der niedrigste PC-Preis aus Steam,
Händler und Keyshop. Die Spalte **PC** zeigt Preis und Herkunft. Die Spaltenköpfe der Listen
bleiben beim Scrollen sichtbar, wenn die Ansicht als Tabelle dargestellt wird.
Ein günstiger gg.deals-Preis mit Tiefstpreisbeleg kann auch ohne Steam-Aktion in „Jetzt“ erscheinen.

## Stand 0.10.28

Wunschliste (VR mit Abgleich gegen die Wunschlisten der Läden, PC als Spiegel der gg.deals-Wunschliste mit Preisen und Spielinfos), Jetzt für VR- und PC-Wünsche, Sammlung (alle Spiele je System als Liste mit Spalten wie im eShopKompass, dazu der Reiter VR mit deinen VR-Titeln, Mein Stand, Filter und Vorschläge, Retro-Liste aus dem ROM-Ordner mit Spielinfos aus der libretro-database und deinen Ordner-Listen), Konten (Steam, gg.deals, Sharenite), Zuordnung aller Titel, Tief über beide Läden, Meinungen aus der Recherche, Meta-Lesezeichen, Importe und Live-Preise von QuestStoreDB (Meta), Steam
und gg.deals, dazu Gemessenes: Steam-Spieler und -Updates, Crossbuy, Version und Meta-Wertung von
VRDB, daraus das Urteil „wo kaufen“ je Wunschtitel.

## 0.10.28

Flat-to-VR. Einmal am Tag liest der Abgleich den Flat2VR Index (VR-Ports für Flachbildspiele, offene
Daten unter CC0 1.0) und den UEVR Hub (gesammelte UEVR-Profile), jeweils nur, wenn sich die Datei geändert hat. Hat ein
PC-Spiel deiner Sammlung einen Port, trägt es die Marke „VR per Mod“; die Einzelheiten nennen je Port Stand (Alpha, Beta,
stabil, aufgegeben), PCVR oder Quest ohne PC, Steuerung, Version mit Datum und bekannte Fehler, mit Link zum Ersteller
und dem Prüfdatum im Tooltip. Gibt es nur ein UEVR-Profil, steht der Hinweis „VR-Mod“ (gestrichelt), denn ein Profil
heißt nicht, dass das Spiel gut läuft; die Einzelheiten nennen Zahl der Profile, 6DOF oder 3DOF, Bewegungssteuerung und
verlinken Profil und Hub. Zugeordnet wird vorsichtig über den Namen: Ein Zusatz in Klammern muss passen (Jahr, System,
„Remake“), und passen zwei Spiele zum selben Namen, bekommt keines den Eintrag. Fällt ein Port aus der Quelle, sagt das
Protokoll, an welchem Spiel er hing. Spiele mit Port oder Profil fallen aus dem Auftrag „VR-Mods prüfen“.

## 0.10.27

Zwei Filter mehr in der Sammlung. Das Menü „Erschienen“ grenzt nach dem Erscheinungsjahr ein: „ab 2020“
zeigt 2020 und neuer, „vor 2015“ alles bis 2014, beides zusammen einen Zeitraum; Spiele ohne Jahr fallen dann heraus,
das Menü nennt ihre Zahl. Im Menü „Genre“ hat jede Zeile den Schalter „ohne“: Spiele mit diesem Genre verschwinden aus
der Liste, auch zusammen mit gewählten Genres. Ausgeschlossene Genres stehen rot und durchgestrichen im Menü, die Zahl
dahinter nennt, wie viele Spiele gerade ausgeblendet sind; unter den Filtern stehen sie als rote Marken „ohne … ×“.
Beide Filter gelten in jedem Reiter der Sammlung, auch unter VR, und stehen im Link der Ansicht.

## 0.10.26

Sagt die Recherche bei einem gekauften VR-Titel „zweitkauf“ (die Fassung im anderen Laden lohnt
zusätzlich), holt der Abgleich auch dessen Preise, und „Jetzt“ zeigt die andere Fassung mit der violetten Marke
„Zweitkauf Steam“ oder „Zweitkauf Meta“, sobald sie im Angebot nah am Tief ist. Unter „Zu erledigen“ zwei Recherchen
zur Sammlung: „Sim-Racing: Lenkrad prüfen“ für Rennspiele, die nur Steam-Schlagwörter nennen (Lenkrad mit Force
Feedback ja, teilweise oder nein; „nein“ nimmt den Hinweis weg), und „VR-Mods“ für Spiele ohne VR-Fassung und ohne
Mod laut PCGamingWiki, je Auftrag 100, die besser bewerteten zuerst (UEVR, Flat2VR, Luke Ross …). Treffer stehen
violett als „VR per Mod“ in der Sammlung und zählen im Filter VR-Mod; geprüfte Spiele kommen nicht wieder.

## 0.10.25

Der Meinungs-Auftrag nimmt nach den Wünschen auch deine VR-Sammlung, solange du ein Spiel nur in einem
Laden hast (im Auftrag „gekauft“). Neu gefragt ist dort „zweitkauf“: ob sich die Fassung im anderen Laden zusätzlich
lohnt, etwa wegen besserer Technik, mehr Inhalt oder lebendigerer Lobbys. Die Einzelheiten zeigen dann „andere Fassung
lohnt zusätzlich“ mit Grund. Das Protokoll der Zuordnung zählt fehlende Meinungen nicht mehr als offene Fälle.

## 0.10.24

Jede Liste unter „Zu erledigen“ lässt sich als CSV-Datei herunterladen, alle zusammen mit „alles
herunterladen“. Wo eine Recherche helfen kann (Ohne Meta-ID, Steam-ID prüfen, PC-Wunsch: Steam-ID, Derselbe Titel?,
Retro: ähnlicher Name, Retro: Genre weicht ab), gibt es dazu „Auftrag kopieren“ wie bei den Meinungen, mit bis zu 50
Einträgen. Die Antwort der KI ist eine JSON-Datei mit derselben Kennung je Eintrag; unter Einlesen, „Datei oder Text“
zeigt das Tool erst, was es mit jeder Antwort täte (Meta-ID eintragen, Steam-ID bestätigen oder entfernen, Paar
zusammenführen, Genre der Quellen nehmen …), samt Grund und Quellen, und übernimmt erst auf Klick. Unklare Antworten
und Einträge, die nicht mehr offen sind, bleiben liegen. Antwortet die Recherche bei „Ohne Meta-ID“ mit „keine“
(keine Quest-Fassung), verschwindet der Titel aus der Liste. Besitz-Widersprüche, Wunschlisten-Gruppen und „DE fehlt“
gibt es nur zum Herunterladen: Dafür muss jemand in deine Konten schauen, oder das Tool weiß schon mehr als eine Recherche.

## 0.10.23

Das Steam-Konto hängt eine App nur noch an einen Titel, wenn sie laut Steam VR kann, auch bei
gleichem Namen. Bisher kam so etwa die Fassung ohne VR oder ein gleichnamiges neues Spiel an einen VR-Titel, samt
„gekauft am PC“. Solche Zuordnungen löst der nächste Abgleich: Steam-ID und Steam-Besitz fallen weg, die App kommt an
diesen Titel nicht wieder, das Protokoll nennt die Titel. Von Hand gesetzte oder unter „Zu erledigen“ bestätigte
Steam-IDs bleiben.

## 0.10.22

Elf statt sieben Stränge. Quellen verschiedener Server, die nicht voneinander abhängen, warten nicht mehr
aufeinander (IGDB, PCGamingWiki und Nexus Mods, DekuDeals und Wikidata, QuestStoreDB und VRDB laufen je für sich); ein
Lauf dauert damit etwa so lange wie seine längste Quelle. Pausen und Abfragen je Server bleiben gleich.

## 0.10.21

„Aktualisieren“ ist schneller. Nach Konten und Zuordnung laufen die Quellen in sieben Strängen
gleichzeitig (Steam-Laden, PC-Wunschliste, Meta, Steam-Spieler, Spielinfos, Sim-Racing und Retro, DekuDeals und
Wikidata). An jeden Server geht trotzdem nur ein Abruf zur Zeit, mit derselben Pause wie bisher, auch wenn zwei Quellen
denselben Server nutzen. Im Protokoll steht jede Quelle als ein Block, sobald sie fertig ist; was noch läuft, steht darunter
unter „läuft gerade“, und eine Zeile „Stränge“ nennt am Ende, wie lange jeder Strang brauchte.

## 0.10.20

Auch die Vorschau des Meinungs-Imports sagt, wie viele Spiele gefunden wurden und bei welchen eine
bisherige Meinung ersetzt wird, statt „davon 0 neu“.

## 0.10.19

Der kopierte Auftrag für die Recherche hat jeden Absatz in einer Zeile, ohne Umbrüche mitten im Satz.

## 0.10.18

Nach dem Meinungs-Import steht „n Spiele haben jetzt eine Meinung“ statt „0 neu angelegt“; der
Import hängt Meinungen nur an Titel, die das Tool schon kennt, und nennt nicht zugeordnete.

## 0.10.17

Der Auftrag an die Recherche fragt zusätzlich, wie das Spiel auf der Quest 3 und am PC läuft, welche
Fassung den neueren Stand hat (auch Meta-PC gegen Steam), wie lebendig die Lobbys je Plattform sind, ob es Deutsch gibt
und wie groß der Umfang ist. Aktuellere Fassung und lebendigere Lobbys zählen halb in „wo kaufen“. Mehrspieler-Titel
kommen nach sechs Monaten wieder in den Auftrag.

## 0.10.16

Wikidata und die deutsche Wikipedia im Abgleich für alle Retro-Spiele, bis 100 je Lauf: deutsche
Beschreibung (Einleitung des Wikipedia-Artikels, wo GameTDB keine deutsche hat), deutscher Titel, USK oder PEGI, wo keine
Freigabe steht, Spielerzahl zur Bestätigung. Ein Treffer zählt nur als Videospiel mit derselben Plattform oder, wo
Wikidata nur eine andere Fassung führt, demselben Jahr. In der Sammlung steht der Filter Mehrspieler neben „max.
Spieler“ (Genre davor); der PC-Preis ist nicht mehr fett, wie die VR-Preise.

## 0.10.15

Unter Einstellungen, „Zu erledigen“ führt jeder Name zu den Einzelheiten des Spiels: VR-Titel auf die
Wunschliste VR (sonst in die Sammlung, Reiter VR), PC-Wünsche auf die Wunschliste PC, Retro-Spiele in ihr System der
Sammlung; die Zeile ist aufgeklappt, gesucht wird nach dem Namen. Schneller: Der Server rechnet Zustand und Sammlung nach
jedem Abgleich und Import vorab und hält sie bereit, bis sich eine Datei ändert; die Wunschliste PC zeigt wie die
Sammlung erst 100 Zeilen und lädt beim Scrollen nach; Preise und Daten formatiert die Oberfläche ohne Neuaufbau je Wert.

## 0.10.14

DekuDeals als zweite Quelle für die Sammlung (PC, PlayStation 4 und 5, Xbox, Switch):
je Spiel die Suche und die Spielseite, höchstens 30 Spiele je Lauf, bekannte zuerst, alle vier Monate neu. Ein Treffer
zählt nur mit gleichem Namen und der richtigen Plattform (am PC „Steam“). Daraus kommen die Spielzeit laut
HowLongToBeat (vor IGDB, IGDB bleibt im Tooltip), OpenCritic, Metacritic wo Steam keine nennt, USK oder PEGI, Deutsch
wo Steam nichts sagt; Spieler, Genre und Jahr werden bestätigt oder ergänzt, ein anderes Jahr steht violett.

## 0.10.13

GameTDB im Abgleich für GameCube, Wii, DS, 3DS und PS3, einmal im Monat je Datenbank. Damit gibt es
deutsche Beschreibungen, deutsche Titel, USK oder PEGI, Spielerzahl, Genre und Erscheinen; gefunden wird über die
Spiel-ID im Dateinamen, sonst über den Namen. PS3 bekommt die Fassungsliste von Redump („DE fehlt“). Der
Verbindungstest probiert zusätzlich Wikidata und die deutsche Wikipedia als Quelle für alle übrigen Systeme.

## 0.10.12

Unter Einstellungen, „Zu erledigen“ stehen alle Retro-Spiele mit „DE fehlt“ je System, mit
„ignorieren“ einzeln, je System oder für alle; die Marke verschwindet dann, das Spiel zählt als „ohne Deutsch“, und in
den Einzelheiten holt „wieder melden“ es zurück. IGDB liefert den genauen Erscheinungstag, wo sonst keiner da ist. Der
Verbindungstest probiert GameTDB für GameCube und Wii (die libretro-database hat dafür keine Spielinfos).

## 0.10.11

Auch aus Playnite kommen keine PlayStation-Spiele mehr in die Sammlung (sie kommen später aus dem
ROM-Ordner); schon übernommene fallen beim nächsten Abgleich weg, Retro-Einträge bleiben.

## 0.10.10

Konsolenspiele aus der gg.deals-Sammlung (Zusatz wie „(PS4)“ oder „(PS4 & PS5)“ hinter dem Namen)
kommen nicht mehr in die Sammlung PC; schon übernommene fallen beim nächsten Abgleich weg. Das Ergebnis nennt ihre Zahl.

## 0.10.9

Statt „nach Spalte“ steht die sortierte Spalte selbst in „Sortieren“, mit Richtung („Preis ▲“), in
allen Tabellen. Das Lesezeichen liest bis zu 200 Seiten der gg.deals-Sammlung oder -Wunschliste (vorher 30) und gibt
nur die Launcher weiter; bitte das Lesezeichen neu anlegen (Fassung 10).

## 0.10.8

Beim Aufklappen bleibt die angeklickte Zeile an ihrer Stelle, auch wenn darüber eine andere zuklappt.
Genres der PC-Einzelheiten (Wunschliste, Jetzt) stehen unter der Spalte Genre. Die Zeile unter der Maus wird im
Darkmode dunkler statt heller. Nach einem Klick auf einen Spaltenkopf steht in „Sortieren“ „nach Spalte“; eine andere
Wahl dort sortiert wieder danach (Jetzt und Wunschliste wie in der Sammlung).

## 0.10.7

Tooltips zu „am Tief“, Tief, Rabatt, „kaufen“ und „gut“ nennen den tatsächlichen Tiefpreis mit Laden
und Datum, den Preis jetzt und den Abstand. Im Preisverlauf steht „jetzt“ am Tief grün, beim Tiefstpreis mit ★.
Wertungen in den Einzelheiten immer in der Farbe der Wertung (auch VR und der schwächere Laden), bei PC mit der Zahl der
Rezensionen. Die Zeile unter der Maus hebt sich leicht ab. Mein Stand baut beim Klicken nur die eigene Zeile neu
(kein Zucken der Tabelle), die Zeichen sind kräftiger und sitzen in der Namenszeile mittig. Genres der Einzelheiten
stehen bündig und näher an der Zeile. Ein Tief von 0 € (Gratis-Aktion bei gg.deals) zählt bei PC-Wünschen nicht mehr
als Tief; vorher stand dadurch jeder Preis „am Tief“.

## 0.10.6

VR-Einzelheiten zeigen die Genres unter der Spalte Genre und keine Marke doppelt. Die Zeichen von
Mein Stand sind Grafiken, die nicht von der Schrift abhängen; beim Klicken verschiebt sich nichts. Filter „Crossplay“
in der Sammlung. Preisverlauf: Spalte „überm Tief“, unter „zuletzt“ Preis grün und Rabatt blau nur bei einem guten
Preis, Läden und Preise als Links.

## 0.10.5

Meta im Meta-Blau, Steam im dunkleren Blau des Steam-Logos (vorher war Steam im dunklen Modus
heller als Meta).

## 0.10.4

ein teurerer Weg (Händler statt Keyshop, ein anderer Laden) steht in den Einzelheiten der PC-Wünsche nur
noch, wenn er höchstens 8 % über dem günstigsten Preis jetzt und höchstens 10 % über dem Tief liegt; gekauft wird fast
immer zum günstigsten Preis, Ausnahmen wie günstig gekauftes Guthaben zählen nur nah am Tief (Entscheidung 02.11.2026).

## 0.10.3

Einzelheiten der PC-Wünsche zeigen Händler, Keyshop und Läden nur, wenn sie höchstens 10 % über dem
günstigsten Preis jetzt liegen; „Üblich“ und „Steam-Angebote“ nur, wenn ein Steam-Angebot in üblicher Höhe den
günstigsten Preis jetzt unterböte und höchstens 5 % über dem Tief läge (dann mit dem Preis, den es hätte). Bei
VR-Titeln bleibt beides, weil es Meta gegen Steam abwägt. VR-Einzelheiten in Jetzt und Wunschliste: links die
Angaben, ab der Spalte Meta die Karten der Läden, rechts die Kurzbeschreibung (Steam oder IGDB); bei PC-Wünschen
beginnt die Beschreibung unter „Wo“. Marken und Genres, die in der Zeile unter „+n weitere“ verschwinden, stehen in
den Einzelheiten. Crossplay ist eine Marke am Namen statt eines Zeichens an der Spielerzahl. ○ ▷ ✓ so kräftig wie
★ und ✕, Rahmen beim Überfahren vollständig. Herkunft in der Sammlung als „n Quellen“ (welche im Tooltip). Im
Preisverlauf: „typisch“ bei gg.deals der Preis, der in den letzten 90 Tagen am längsten galt; „zuletzt“ grün bei
einem guten Preis; schließen mit ✕ oben rechts (bleibt beim Scrollen stehen), Esc oder Klick daneben.

## 0.10.2

Mein Stand kennt „ignorieren“ (rotes ✕, Gegenstück zu Favorit): Ein ignoriertes Spiel kommt in keiner
Mischung und in „Überrasch mich“ mehr vor, in der Liste bleibt es (Filter „ignoriert“). Backlog ○ ist pink, der Stern
fett. Besitz mit zweiter Quelle: das Steam-Konto gegen Sharenite und die gg.deals-Sammlung, die Meta-Käufe gegen
Sharenite (Oculus) und die gg.deals-Sammlung (Launcher Meta). Widersprüche stehen in „Zu erledigen“ als Meldung, der
Besitz bleibt. „Wo kaufen“ zählt auch eine Meta-Version, die seit über einem Jahr unverändert ist, während Steam später
ein Update bekam (abgeleitet, halb, violett; Meta nennt kein Update-Datum). Pakete: Liegen mindestens zwei deiner
VR-Wünsche in einem Meta-Bundle oder Crossbuy-Paket, das das Tool kennt (Titel mit Inhalt und Meta-Preis), steht in den
Einzelheiten Paketpreis gegen die Summe der Einzelpreise, dazu die Marke „im Paket günstiger“. In den Einzelheiten der
Wünsche „Steam-Angebote“: wann zuletzt und wie oft bisher, aus dem eigenen Verlauf. Crossplay heißt nach der Quelle
„Crossplay (Steam)“ oder „Crossplay (PCGW)“, die Recherche „Crossplay Quest/PC“. Kein „≈“ mehr in der Oberfläche:
Abgeleitetes, Übernommenes und Werte aus nur einer Quelle stehen violett.

## 0.10.1

PC-Wünsche ohne Steam-ID (GOG, Epic …) bekommen Preise je Laden über die Titelsuche von
IsThereAnyDeal (nur bei gleichem Namen oder Slug). Aktive Steam-Spieler in der Sammlung kommen zuerst für
Mehrspieler-Spiele. Für VR-Titel fragt der Auftrag für die Meinungen auch die Höchstzahl der Spieler online und lokal;
sie gilt nur, wo keine Datenbank eine Zahl nennt, und steht violett da. Für Meta-Titel misst das Tool, wie
viele neue Meta-Bewertungen je Monat dazukommen (Meta nennt keine Spielerzahlen): Zeile „Meta aktiv“ in den
Einzelheiten und grau in der Spalte Aktiv, wenn Steam keine Zahl hat. Nur ein Hinweis.

## 0.10.0

Preismuster aus dem eigenen Verlauf. Aus allen Steam-Angeboten (VR-Titel und PC-Wünsche) rechnet das
Tool den üblichen Rabatt je Alter des Spiels, die Monate mit vielen Angeboten und die übliche Dauer eines Angebots
(Kasten „Was dein Preisverlauf zeigt“ in der Legende und im Preisverlauf). Liegt ein laufendes Steam-Angebot deutlich
(10 Punkte) unter dem für das Alter üblichen Rabatt, steht neben dem Namen „üblich −x %“; in den Einzelheiten steht
der übliche Rabatt immer, wenn genug Angebote da sind. Keine Vorhersage, nur die Zahl, auf der eine beruhen würde
(Entscheidung 02.11.2026). Im Preisverlauf je Laden der Rhythmus (üblicher Abstand zwischen zwei Angeboten).
Crossplay (Partien über Plattformen hinweg) aus PCGamingWiki mit den Plattformen und aus der Steam-Kategorie
„Plattformübergreifender Mehrspielermodus“: Zeichen ⇄ in der Spalte max. Spieler, Zeile „Crossplay“ in den
Einzelheiten; Crossplay zwischen Quest und PC aus der Recherche bleibt in den Meinungen.

## 0.9.9

Das Lesezeichen „Seite lesen“ liest auch deine Sammlung bei gg.deals, samt Launcher je Spiel (Steam,
GOG, Epic, Ubisoft, EA, Battle.net, Xbox, Amazon, itch, Humble, Rockstar). Spiele, die weder Playnite noch das
Steam-Konto noch deine VR-Titel am PC unter demselben Namen führen, stehen damit in der Sammlung PC (Herkunft
„gg.deals-Sammlung“). Das Lesezeichen neu anlegen (Fassung 9).

## 0.9.8

In allen Tabellen kürzen sich erst die Genres, dann die Marken neben dem Namen zu „+n weitere“;
die Einzelheiten stehen im Raster der Zeile (links die Angaben, ab der Spalte Genre die übrigen Genres, Mein
Stand, Beschreibung, Gespielt), Steam-Wertungen dort immer in Prozent, Marken nicht doppelt; immer nur ein Eintrag
offen; im Preisverlauf alle Läden auf einmal an- oder abwählen; Ladenfarben für Steam, Microsoft, Humble,
Fanatical, Green Man Gaming und Keyshop.

## 0.9.7

Spiele aus dem Steam-Konto ohne Playnite-Eintrag stehen in der Sammlung (Herkunft „Steam-Konto“),
Preise werden 18 Monate behalten, die Tabellen in Jetzt und Wunschliste sortieren per Klick auf den Spaltenkopf,
die Einzelheiten folgen einer festen Reihenfolge (Wertung, Trend, Spieler, Koop, Spielzeit, Aktiv, Meta, Update,
USK, Erschienen, VR per Mod, Sim-Racing, Mods), PC-Wünsche zeigen den Rabatt des günstigsten Ladens.
