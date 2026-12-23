# Leistung der Sammlung (V-3, 0.11.1)

Gemessen mit einer erfundenen Sammlung von 8000 Spielen (`app/leistung.py`, `synthetic`): dieselben Felder je Quelle
wie in der echten Sammlung; Anteile der Quellen, Namen, Kennungen und Texte erfunden. Gemessen über HTTP, wie die
Oberfläche fragt (mit gzip), in einem Cloud-Container, nicht auf dem Server zu Hause; dort ist alles langsamer, das
Verhältnis bleibt. Angegeben ist der Bereich aus zwei Läufen je Version.

| | 0.10.28 | 0.11.0 | 0.11.1 |
|---|---|---|---|
| `collection.json` auf der Platte | 14,8 MB | 14,8 MB | 14,8 MB |
| `/api/collection`, Inhalt | 9,9 MB | 9,9 MB | 7,0 MB |
| `/api/collection`, übertragen (gzip) | 1,38 MB | 1,38 MB | 0,63 MB |
| `/api/collection` kalt (Server rechnet) | 0,69–0,74 s | 0,68–0,76 s | 0,66–0,68 s |
| `/api/collection` warm | 0,03–0,04 s | 0,03 s | 0,02 s |
| `/api/collection` unverändert, Browser fragt nach | 1,38 MB neu | 1,38 MB neu | 304, 0 Byte, 1 ms |
| `/api/state` (Inhalt, übertragen) | 0,54 MB, 43 KB | gleich | gleich, ab 0.11.1 auch 304 |
| `/api/state` kalt | 0,39–0,47 s | 0,35–0,37 s | 0,35–0,36 s |
| eine Entscheidung („DE fehlt“ ignorieren), Antwort | 1,30–1,37 s | 0,81–0,89 s | 0,17–0,18 s |
| Antwort der Entscheidung, übertragen | 1400 KB | 1400 KB | 18 KB |
| danach `/api/collection` | 0,76–0,80 s | 0,80–0,82 s | 0,21–0,22 s |
| danach `/api/state` | 0,38–0,45 s | 0,40–0,42 s | 0,39 s |
| Rechenzeit des ganzen Laufs | 13,1–14,2 s | 11,1–11,7 s | 4,9–5,0 s |
| Speicher (Spitze des Prozesses) | 248 MB | 251 MB | 211–212 MB |

**Nach dem Zusammenführen mit 0.10.35** (14.12.2026, dasselbe Verfahren, ein Lauf je Stand): Seit 0.10.29 fasst die
Sammlung gleichnamige PC-Spiele zusammen und trägt mehr je Zeile (Launcher-Links, Spielszene), deshalb sind die
Antworten etwas größer. Das Verhältnis bleibt.

| | 0.10.35 (main) | 0.11.3 (zusammengeführt) |
|---|---|---|
| `/api/collection`, Inhalt | 10,8 MB | 7,8 MB |
| `/api/collection`, übertragen (gzip) | 1,46 MB | 0,71 MB |
| `/api/collection` kalt | 0,91 s | 0,85 s |
| `/api/collection` unverändert, Browser fragt nach | 1,46 MB neu | 304, 0 Byte, 2 ms |
| eine Entscheidung („DE fehlt“ ignorieren), Antwort | 1,51 s | 0,22 s |
| Antwort der Entscheidung, übertragen | 1479 KB | 18 KB |
| danach `/api/collection` | 0,94 s | 0,27 s |
| danach `/api/state` | 0,52 s | 0,49 s |
| Rechenzeit des ganzen Laufs | 16,0 s | 6,3 s |
| Speicher (Spitze des Prozesses) | 262 MB | 219 MB |

## Was sich geändert hat

- **Zeilen einzeln** (`collection.row`, `collection.rows`): Eine Entscheidung rechnet nur die Zeilen der betroffenen
  Spiele neu und setzt sie in die zwischengespeicherte Sammlung (`server.colview_patch`), statt alles neu zu bauen.
  Das gilt nur, wenn der Zwischenspeicher genau zum Stand der Dateien beim Lesen passt; sonst rechnet der nächste
  Abruf alles neu, wie bisher. Ein Test vergleicht die gepatchte Sammlung mit einer ganz neu gerechneten. Ab dem
  Zusammenführen mit 0.10.35: Betrifft eine Entscheidung eine PC-Zeile, die mit gleichnamigen Spielen anderer Launcher
  zusammengefasst werden kann (`collection.groupable`), tauscht der Server keine Zeile, und die Oberfläche lädt die
  Sammlung neu. Die Entscheidungen der Retro-Listen betrifft das nicht.
- **Antwort einer Entscheidung**: nur die geänderten Zeilen (`rows`), die Oberfläche tauscht sie aus. Vorher kam die
  ganze Sammlung zurück.
- **Ohne Beschreibung**: `/api/collection` lässt `desc` weg (ein Drittel der Antwort) und sagt mit `hd`, dass es eine
  gibt. Beim Aufklappen holt die Oberfläche sie über `POST /api/details`, gesammelt für alle aufgeklappten Spiele; die
  Liste herunterladen wartet darauf. Suche und Filter brauchen die Beschreibung nicht.
- **ETag und 304** für `/api/collection` und `/api/state`, dazu HTTP/1.1: Ohne HTTP/1.1 fragt Chromium mit dem ETag
  nicht nach. Eine Verbindung ohne weitere Anfrage endet nach 60 Sekunden; eine Anfrage, deren Inhalt der Server nicht
  liest (zu groß, falscher Typ), beendet ihre Verbindung.
- **Stile und Skript mit Kennung** in der Adresse (`app.js?v=…`): der Browser behält sie ein Jahr. Bis 0.11.85 war das die
  Version, ein Update lud also alle Dateien neu; ab 0.11.86 die Prüfsumme des Inhalts (`server.static_file`), ein Update lädt
  nur die geänderten. `index.html` fragt jedes Mal nach.

## Was bleibt

- Nach einem Abgleich oder Import rechnet der Server die Sammlung einmal ganz (0,6–0,8 s, davon das Lesen von
  `collection.json` 0,1–0,3 s); das tut er im Hintergrund, bevor jemand fragt.
- `/api/state` rechnet nach einer Entscheidung neu (0,4 s, davon die Retro-Listen gut die Hälfte), ebenfalls im
  Hintergrund; die Antwort der Entscheidung bringt die geänderte Liste schon mit.
- **SQLite ist nicht nötig**: Eine Entscheidung braucht 0,17 s, die große Datei wird dabei nicht geschrieben, und die
  verbleibenden Rechnungen laufen im Hintergrund. Neu prüfen, wenn die Sammlung deutlich wächst oder der
  Leistungstest der Statuskarte (V-5) auf dem Server Werte über einer Sekunde für eine Entscheidung zeigt.

## Umbau „ein Spiel, mehrere Fassungen“ (0.11.25 bis 0.11.29)

Gemessen mit einer echten Sicherung (einige Tausend Spiele), `collection.view` ohne HTTP, bestes von fünf Läufen,
0.11.24 gegen 0.11.29 auf demselben Rechner:

| | 0.11.24 | 0.11.28 | 0.11.29 |
|---|---|---|---|
| ganze Sammlung (`view`) | 100 % | etwa +10 % | etwa +8 % |
| eine Zeile nach einer Entscheidung (`rows`) | etwa 1 ms | etwa 10 ms | unter 1 ms |

Die Verbindung VR-Titel und Spiel (`vr_links`) wird nicht gespeichert, sondern bei jedem Rechnen der Sammlung neu
bestimmt. Seit 0.11.29 rechnet `_names` jeden Namen nur einmal (`lru_cache`), und eine Entscheidung nimmt die
Verbindungen aus der zwischengespeicherten Ansicht (`server.decided`), statt sie über alle Spiele neu zu bestimmen.
Der Rest des Aufschlags ist das Füllen der Lücken aus den Spielinfos des VR-Titels (`_vr_fill`). Auf dem Server zu
Hause zeigt „Leistung messen“ der Statuskarte den Vergleich je Version.

## Selbst messen

Ab 0.11.1 misst `leistung.measure(n)` dasselbe ohne HTTP in einem temporären Datenordner. Es schaltet den Datenordner
für den ganzen Prozess um; im laufenden Server deshalb nur in einem eigenen Prozess. Ab 0.11.2 tut das der Knopf
„Leistung messen“ der Statuskarte (`betrieb.start_test`, `python -m app.leistung N`): erfundene Sammlung so groß wie
deine (auf Tausend aufgerundet), niedrige Priorität, kein Netz, nie während eines Abgleichs; der Zeitplan wartet, bis
der Test fertig ist. Die Ergebnisse stehen mit Version und Zeit in `leistung.json` und in der Karte; so lassen sich
Versionen auf dem Server zu Hause vergleichen.

## Während des Abgleichs (0.11.31)

Der Abgleich schreibt laufend `data.json` und `collection.json`. Bis 0.11.30 rechnete deshalb jeder Abruf von Sammlung und
Zustand während eines Abgleichs alles neu: auf einem schnellen Rechner mit einer großen Sammlung zusammen knapp drei
Sekunden, auf einem kleinen Server ein Vielfaches, dazu teilt sich der Prozess die Rechenzeit mit dem Abgleich.
Meist hatte sich bis zum Ende der Rechnung schon wieder eine Datei geändert, die Sammlung lud nicht. Ab 0.11.31 liefern
Abrufe zum Lesen während eines Abgleichs den letzten Stand (höchstens `SYNC_STALE_S` alt), `_warm` rechnet ihn alle
`SYNC_STALE_S / 2` im Hintergrund nach. Eigene Änderungen rechnen wie bisher frisch.

## Vergleich 0.11.50, 0.11.85 und 0.11.86 (23.12.2026)

Was die Änderungen vom 22. und 23.12.2026 kosten: dieselbe erfundene Sammlung (8000 Spiele), dazu 400 erfundene PC-Wünsche und Preise für
Mitspieler zu 3600 Spielen (bewusst mehr als üblich). Startseite in Chromium, die Leitung auf 2 Mbit/s und 80 ms gedrosselt, je zwei Läufe
abwechselnd. „Wieder“ heißt: zweites Öffnen, der Browser hat alles schon.

| | 0.11.50 | 0.11.85 | 0.11.86 |
|---|---|---|---|
| Startseite zum ersten Mal, Inhalt da | 1,4–1,6 s | 2,6 s | 1,6–1,7 s |
| dabei übertragen | 264 KB | 533 KB | 293 KB |
| Startseite wieder | 0,3–0,4 s | 0,3 s | 0,3 s |
| `/api/state`, übertragen | 88 KB | 329 KB | 88 KB |

Die Liste der Mitspieler steckte ab 0.11.83 im Zustand und kam nach jedem Abgleich und jeder Entscheidung neu mit; seit 0.11.85 mit
allen Angaben der PC-Wünsche. Ab 0.11.86 holt sie der Reiter selbst (`GET /api/mates`, ETag), der Zustand nennt nur die Anzahl. In der
Sammlung trägt der Preis nur noch die Felder, die die Oberfläche zeigt (`server.slim`). Der übrige Zuwachs der Startseite sind die neuen
Teile der Oberfläche (Gast-Modus, QR-Codes, Filter); der Gast-Modus selbst kostet je Anfrage unter einer Millisekunde.

## Abgleich mit eShopKompass und Pokédex (0.11.87, 23.12.2026)

Was eines der drei Tools schneller machte, wurde in den beiden anderen geprüft. Für den VR-Navigator blieb zweierlei: Der Pokédex schaltet
seit 0.59.0 die Bündelung kleiner Pakete ab (`disable_nagle_algorithm`), hier wartete jede Antwort mit Inhalt noch darauf (kleine Antwort über
127.0.0.1: 44 ms, jetzt unter 3 ms). Und Antworten zwischen 1,4 und 20 KB gingen ungepackt hinaus. Startseite wie oben gemessen, je drei Läufe: zum
ersten Mal 1,56–1,59 s, jetzt 1,45–1,46 s, übertragen 293 KB, jetzt 266 KB; beim zweiten Öffnen unverändert 0,3 s.
