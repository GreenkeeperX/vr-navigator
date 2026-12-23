# Entfernter Code

Hier steht, was aus dem Code entfernt wurde, warum, und wie geprüft wurde, dass nichts fehlt. Entfernt wird nur nach
Prüfung, nie auf Verdacht. Die alte Fassung steht in der Git-Geschichte.

## 0.11.0: vier Funktionen ohne Aufruf (Review vom 13.11.2026, Befund V8)

| Was | Seit | Wo verwendet | Warum nicht mehr nötig | Ersatz |
|---|---|---|---|---|
| `mods.game_url(dom)` (Link zur Spielseite bei Nexus Mods) | 0.8.17 | nirgends: kein Aufruf in `app/`, `app/static/`, `tests/` | Die Oberfläche baut die Links zu Nexus Mods (Spielseite und einzelne Mods) selbst (`app.js`, `nxLink`) | Links in `app.js` |
| `probes.uevr_info(text)` (Auswertung einer UEVR-Seite im Verbindungstest) | 0.8.17 | nirgends: keine Probe ruft sie auf | Die UEVR-Probe fiel in 0.7.2 weg (Browser-App ohne offene Schnittstelle, siehe Docstring von `probes`), die Auswertung blieb liegen; seit 0.10.28 liest `flat2vr.parse_uevr` den UEVR Hub | `flat2vr.parse_uevr` |
| `retro._same_title(a, b)` (zwei Titel gleich bis auf Artikel und Zeichen) | 0.8.17 | nirgends | Der Vergleich läuft über `titles.norm`, `_squash` und `article_front` direkt an den Stellen, die ihn brauchen | dieselben Hilfsfunktionen |
| `wiki.page_url(article)` und die Konstante `WIKI_PAGE` | 0.10.16 | nirgends; `WIKI_PAGE` nur in `page_url` | Den Link zur Wikipedia baut die Oberfläche aus `wp` (`app.js`, Einzelheiten eines Spiels) | Link in `app.js` |

Geprüft mit `grep -rn` über `app/`, `app/static/`, `tests/`, `docs/`, README und ROADMAP (kein Treffer außer der
Definition) und `git log -S` (eingeführt in 0.8.17 bzw. 0.10.16, nie aufgerufen). Die Tests (`python3 -m unittest
tests.test_all`) laufen danach unverändert durch. Keine Auswirkung auf Daten, Einstellungen oder Schnittstellen:
Keine der Funktionen schrieb etwas oder stand in einer Antwort des Servers.

## 0.11.8: `mods.mod_url` (nach Rückfrage, Entscheidung 15.12.2026)

| Was | Seit | Wo verwendet | Warum nicht mehr nötig | Ersatz |
|---|---|---|---|---|
| `mods.mod_url(dom, mid)` (Link zu einem Mod bei Nexus Mods) | 0.8.1 | nur in einem Test, der die Funktion selbst prüfte; kein Aufruf in `app/` oder `app/static/` | Die Oberfläche baut die Links zu einzelnen Mods selbst (`spielanzeige.js`, `nxLink`, mit `encodeURIComponent` und `Number`) | `nxLink` |

Geprüft mit `grep -rn mod_url` über `app/`, `app/static/`, `tests/`, `docs/`, README und ROADMAP (nur Definition, die
Testzeile und dieser Hinweis) und `git log -S "def mod_url"`. Die Testzeile prüfte nur die entfernte Funktion und fällt mit
ihr weg. Keine Auswirkung auf Daten, Einstellungen oder Schnittstellen.

## 0.11.27: nachgebaute VR-Zeilen (Konzept „ein Spiel, mehrere Fassungen“, Schritt 4a, Entscheidung 16.12.2026)

| Was | Seit | Wo verwendet | Warum nicht mehr nötig | Ersatz |
|---|---|---|---|---|
| `collection._pc_vr`, `_vr_ctx`, `_vr_tag` (VR-Marke und eigene Zeilen der VR-Titel am PC in `view`) | 0.8.9 | `_finish`, `rows` | Die Spiele aus VR-Titeln laufen jetzt durch `row` wie jedes Spiel; die Marke setzt eine Funktion für alle | `row`, `_vr_mark` |
| In `sammlung-filter.js`: Einträge `vr:<Titel>` neben der Sammlung, `markAs`, `GM.vrOf`, `pcKeyOf` | 0.8.x / 0.11.22 | `allGames`, `markKey`, `inSys` | Die Sammlung führt jedes Spiel selbst, mit `vr_of` am Spiel; der Reiter VR entsteht daraus (`vrRow`) | `vrRow`, `markKey` mit Schlüssel `vr:<Titel>` |

Geprüft mit `grep -rn "markAs\|vrOf\|pcKeyOf\|_pc_vr\|_vr_tag\|_vr_ctx"` über `app/`, `app/static/`, `tests/` (nur Kommentare
zur Herkunft) und einem Vergleich alt gegen neu mit einer echten Sicherung: Reiter VR mit denselben Spielen,
Einzelheiten gleich; in „Alle“ fallen nur doppelte gg.deals-Einträge weg. Mein Stand behält alte Schlüssel
(`vr:<Titel>`, früheres `pcvr:<Titel>` eines Pakets).

## 0.11.25: eigene Verbindungsregel der Oberfläche (Konzept „ein Spiel, mehrere Fassungen“, Entscheidung 16.12.2026)

| Was | Seit | Wo verwendet | Warum nicht mehr nötig | Ersatz |
|---|---|---|---|---|
| In `sammlung-filter.js`: Zwischenspeicher `PCK`, `nameKey(n)` und der Rumpf von `pcKeyOf(g)` (VR-Titel über Steam-ID, `from_vr` oder Namen einem PC-Spiel zuordnen) | 0.11.22 | `pcKeyOf` in `allGames` (gemeinsamer Stand, `markAs`) und `inSys` (Reiter „Alle“) | Der Server rechnet die Verbindung jetzt selbst und strenger (keine widersprechende Steam-ID), gibt sie als `vr_link` mit der Sammlung aus und beachtet dein Trennen (`vr_no`) | `collection.vr_links`; `pcKeyOf` liest nur noch `C.vr_link` |

Geprüft mit `grep -rn "nameKey\|PCK"` über `app/`, `app/static/`, `tests/` (kein Treffer mehr) und dem Selbsttest der
Oberfläche (VR-Titel einmal in „Alle“, unter VR vorhanden, Mein Stand gemeinsam), der jetzt die Verbindung vom Server
nimmt. Keine Auswirkung auf Daten: die Regel speicherte nichts.

## 0.11.47: IGDB-Suche über andere Namen (Entscheidung 17.12.2026)

| Was | Seit | Wo verwendet | Warum nicht mehr nötig | Ersatz |
|---|---|---|---|---|
| Letzte Anfrage `where alternative_names.name ~ …` in `igdb.name_queries`, Rückgriff `igdb.pick(res, name, True)` in `sync._igdb`, Neusuche ohne Marke `alt` | 0.11.46 | Namenssuche der Sammlung | Andere Namen eines Spiels (Regionstitel, Abkürzungen) treffen leichter ein falsches Spiel; ein falsches Bild ist schlimmer als keins | SteamGridDB (`sync._sgdb`) für Spiele ganz ohne Bild, nur bei genau gleichem Namen |

Geblieben ist der Vergleich mit den anderen Namen, wenn mit dem Titel aus der eigenen Ordner-Liste gesucht wird (0.8.16).
Die Marke `alt` an alten Einträgen stört nicht und wird nicht mehr gelesen. Geprüft mit `grep -rn "alternative_names\|\"alt\"\|pick(res, name, True)"`
über `app/` und `tests/`; die Tests laufen unverändert durch. Treffer, die 0.11.46 so schon gefunden hat, bleiben bis zur
nächsten regulären Neusuche stehen.

## 0.11.53

| Entfernt | Seit | Wer griff zu | Warum | Ersatz |
|---|---|---|---|---|
| `collection.replace` (neuer Playnite-Export ersetzt alle Playnite-Spiele der enthaltenen Systeme) | 0.5.x | `server.import_collection`, Tests | Ein unvollständiger Export löschte Spiele samt Abgerufenem | `playnite.merge` (löscht nichts, markiert Fehlendes) |

Geprüft mit `grep -rn "collection.replace("` über `app/` und `tests/`.

## 0.11.56: Auftrag „Genre prüfen“ (Entscheidung 22.12.2026)

| Entfernt | Seit | Wer griff zu | Warum | Ersatz |
|---|---|---|---|---|
| Auftrag `genre` in `aufgaben.py` (`TITLES`, `ASK`, `items`, `_decide`, `apply`), `collection.genre_open`, `research.genre` in `/api/state`, Liste „Recherche: Genre“ in `einstellungen.js` | 0.11.52 | „Zu erledigen“, Einlesen, Tests | Recherche kostet Zeit und KI-Nutzung, offen waren vor allem Einträge, die keine Datenbank führt | die automatischen Quellen; ohne Angabe bleibt das Genre leer |

Geblieben sind `r_genre` und `collection.merge_research`: Schon übernommene Antworten gelten weiter. Geprüft mit
`grep -rn "genre_open\|\"genre\"\|genreList\|rge\b"` über `app/` und `tests/`.

## 0.11.80: Knopf „+ Titel“ der VR-Wunschliste (nach Rückfrage, Entscheidung 23.12.2026)

| Was | Seit | Wo verwendet | Warum nicht mehr nötig | Ersatz |
|---|---|---|---|---|
| Knopf „+ Titel“ (`data-act="addopen"`, `V.add`) und das Formular darunter (`data-form="add"`: Name, Link) | Formular aus den ersten Versionen, Knopf seit 0.11.30 | nur in der Leiste der VR-Wunschliste | Wünsche werden bei Meta und gg.deals gepflegt; das Tool spiegelt sie. Ein Eintrag nur im Tool bekam sofort den Hinweis „keine Liste“, also Handarbeit. Die PC-Wunschliste ist ein reiner Spiegel und hatte den Knopf nie | Wunschlisten der Läden |

Die Schnittstelle `POST /api/title/new` (`server.new_title`) bleibt: Tests legen damit Titel an, und alte Einträge mit der Quelle
„von Hand“ laden und zählen unverändert. Geprüft mit `grep -rn "addopen\|V.add\|data-form=\"add\"\|title/new"` über `app/static/`
und `tests/` (danach nur noch die Schnittstelle und ihre Tests). Keine Auswirkung auf Daten oder Einstellungen.
