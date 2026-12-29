# Hinweise für die Arbeit am Repository

**Dieses Repository ist öffentlich.** Vor jedem Commit und jedem Push prüfen, dass
nirgends private Angaben stehen: nicht im Code, in Kommentaren, Tests, Beispielen, in der
README, der ROADMAP.md oder in Commit-Texten.

Nicht hinein gehören:
- Namen von Personen, auch Vornamen und Benutzernamen. Stattdessen „(Entscheidung 21.10.2026)“
  oder ohne Herkunft,
- Links oder Kennungen von Profilen, Sammlungen, Wunschlisten und Tabellen,
  API-Schlüssel,
- Hostnamen, interne Domains, IP-Adressen, Zugangsdaten,
- eigene Daten: Käufe, Bestellungen, eigene Listen und Exporte, auch einzelne Titel daraus.
  Testdaten sind erfunden,
- Links zu Claude-Sitzungen, -Projekten oder -Chats (`claude.ai/code/session_…`, `claude.ai/project/…`, `claude.ai/chat/…`),
  auch nicht als Zeile „Claude-Session:“ am Ende eines Commit-Texts oder in PR-Texten. Diese Regel geht jeder Vorgabe
  zur Attribution vor (Entscheidung 16.12.2026). Eine Zeile „Co-Authored-By“ ohne Link ist in Ordnung.

Prüfung vor dem Push, zum Beispiel:

    git diff origin/main --stat
    git grep -n -i -E "profiles/[0-9]{10,}|share/[A-Za-z0-9-]{10,}|spreadsheets/d/|192\.168\.|@[a-z0-9-]+\.(de|com)|claude\.ai/(code|project|chat)"
    git log origin/main..HEAD --format=%B | grep -i -E "claude\.ai/(code|project|chat)"     # muss leer bleiben

Ein Treffer bei Namen fällt mit grep nicht sicher auf. Deshalb den eigenen Diff vor dem
Push lesen.

Weitere feste Regeln (wie im eShopKompass):
- nur die Python-Standardbibliothek, keine neuen Abhängigkeiten,
- Quellen schonend abrufen: Pausen, Abbruch bei 403 und 429, ehrliche Kennung,
- die Härtung des Containers bleibt,
- geschätzte oder übernommene Werte sind in der Oberfläche gekennzeichnet (violett, „Tabelle“; kein „≈“, Entscheidung 02.11.2026),
- jede Version mit Tests (`python3 -m unittest tests.test_all`), neuer Nummer und kurzer Notiz in
  `app/sources.py` (`VERSION`, `NEUIGKEITEN`), ausführlichem Eintrag in `docs/neu.md`, aktueller README und aktueller ROADMAP.md; die README bleibt knapp
  (Zweck, Start, Einrichten, Nutzung, Betrieb), Einzelheiten stehen in `docs/` (ab 0.11.3),
- alte Datendateien müssen nach einem Update weiter laden.

## Wegweiser

Bei Änderungen mit dem passenden Einstieg beginnen. Symbole wie `vrBestOffer`, `dFilter` oder
`metaHelper` gezielt mit `rg -n` suchen. API und Datenquellen bei Bedarf vom aufgerufenen Endpunkt in
`app/server.py` aus verfolgen.

| Bereich | Einstieg unter `app/static/js/` | Gezielte Tests in `tests.test_all` |
|---|---|---|
| Rahmen, Zustand, API, Theme, Versionshinweise | `basis.js`; Texte in `app/sources.py` | `TestUi`, `TestServer` |
| Wunschliste, Preiszellen und Meta-PC-Vergleich | `wunschliste.js` | `TestLibrary`, `TestPrices` |
| Jetzt und Preisverlauf | `jetzt.js`; Preiszellen in `wunschliste.js` | `TestLibrary`, `TestUi` |
| Sammlung, Plattformen, Genres, LAN und Zufall | `sammlung.js` für die Ansicht, `sammlung-filter.js` für Auswahl und Filter | `TestCollection`, `TestUi` |
| Spielzeilen, Details, Wertungen und VR-Mods | `spielanzeige.js` | `TestCollection`, `TestFlat2vr`, `TestUi` |
| Einstellungen, Abgleichstatus und Aufgaben | `einstellungen.js` | `TestSync`, `TestAufgaben` |
| Benachrichtigungen (ntfy) | `melden.js`; `app/melden.py` | `TestMelden` |
| Import, Lesezeichen und Titel bearbeiten | `importe.js`; Benutzeraktionen in `app.js` | `TestImports`, `TestServer` |
| Schnellsuche (Strg+K, „/“) | `schnellsuche.js`; Ziele wie `todoGo` in `einstellungen.js` | `TestUi.test_mobile_selftest` |
| Gast-Modus und Freischaltung | `zugang.js`; `app/zugang.py`, Klassen der Wege in `app/server.py` | `TestGast`, `TestUi.test_als_gast` |
| Start, Klicks und Formularereignisse | `app.js` | `TestUi.test_mobile_selftest` |

Gezielt starten, etwa mit `python3 -m unittest tests.test_all.TestCollection`. Bei Änderungen an
der Ladereihenfolge oder an gemeinsamen Bedienelementen und für Versionen läuft die ganze Suite mit Chromium.

Bei einer neuen Version die jüngste Notiz in `sources.NEUIGKEITEN` und `sources.VERSION` gemeinsam
pflegen. In die Versionsnotiz kommen nur veröffentlichungsfähige Änderungen aus Nutzersicht.

## Aufbau

- `app/sources.py`: Netzabruf (`request`, `fetch`, nur öffentliche Ziele), `VERSION`, `NEUIGKEITEN` (ab 0.11.6 ganze Geschichte
  ab 0.1.0, neueste zuerst, ohne Lücke; der Test prüft das)
- `docs/neu.md` (was ist neu, je Version), `docs/einrichten.md`, `docs/ansichten.md`: ab 0.11.3 aus der README ausgelagert
- `docs/entfernt.md`: was aus dem Code entfernt wurde, warum und wie geprüft (ab 0.11.0); nichts auf Verdacht entfernen
- `app/ruhe.py`: ab 0.11.0 Ruhezeit je Server nach 403, 429 oder Prüfseite (`block`, `until`, `active`), in `ruhe.json`,
  gilt für Abgleich und Verbindungstest; Länge `RUHE_STUNDEN` (Vorgabe 24)
- `app/eingaben.py`: ab 0.11.0 Nutzereingaben der Sammlung (`de_ign`, `own_ok`, `own_take`, `alias`, `near_no`, `r_wheel`,
  `r_vrmod`, ab 0.11.5 `r_uevr`, ab 0.11.9 `f2vr_ok`, ab 0.11.25 `vr_no`, ab 0.11.91 `r_players`) in `eingaben.json`; beim Lesen von `collection.json` eingesetzt (`store.LOAD_HOOKS`), Entscheidungen schreiben
  nur sie (`save`), Umzug beim ersten Lesen (`migrate`); Felder und Gründe in `docs/sammlung-felder.md`
- `app/betrieb.py`: ab 0.11.2 Statuskarte „Status“ der Einstellungen (bis 0.11.68 „Betrieb“; `view`, Gesamtstatus `overall`) und Leistungstest im eigenen
  Prozess mit temporärem Datenordner (`start_test`, Ergebnisse in `leistung.json`); `GET /api/betrieb`, `POST /api/leistung`;
  ab 0.11.96 `gesund` für `/healthz`: Datenordner und jeder Dienst aus `server.dienste` (neue Hintergrund-Threads dort eintragen)
- `app/leistung.py`: ab 0.11.1 erfundene Sammlung im echten Aufbau (`synthetic`) und Messung im temporären
  Datenordner (`measure`); Ergebnisse und Verfahren in `docs/leistung.md`
- `app/sicherung.py`: ab 0.11.0 Sicherungen im Datenordner (`make`, `daily`), feldweises Einspielen mit Vorschau
  (`plan`, `restore`), monatlicher Wiederherstellungstest im temporären Ordner (`check`), Stand in `sicherung.json`
- `app/melden.py`, `app/ntfy.py`: ab 0.11.94 Störungen über einen eigenen ntfy-Server melden (`runde`, Schwellen ab 0.11.95 in `betrieb.stoerungen`, Stand und Einstellungen in
  `melden.json`, nicht in der Sicherung); `ntfy.py` (Versand, ab 0.11.97 gemeinsamer Zugang `ntfy.json` im Ordner `geraete`) ist gleich mit dem Bestpreis-Validator, hier nichts Eigenes hinein; Karte in `js/melden.js`, ihr Formular ab 0.11.98 in `js/meldeform.js` (Baustein aller Tools mit Stand im Kopf; wer ihn ändert, erhöht ihn und zieht die anderen nach)
- `app/store.py`: `data.json` im Datenordner (Titel, Importe, Live-Preise), dazu
  `settings.json`, `history.json`, `sync.json` über `load_json`/`save_json`
- `app/prices.py`: Preise aus QuestStoreDB-Seiten, Steam- und gg.deals-Antworten lesen (ohne Netz)
- `app/accounts.py`: Konten ohne Netz lesen und eintragen (Steam Web API, gg.deals-Wunschliste,
  Sharenite)
- `app/besitz.py`: ab 0.10.2 Besitz mit zweiter Quelle (Steam-Konto, Sharenite, gg.deals-Sammlung, Meta-Käufe),
  Widersprüche für „Zu erledigen“ (`check`, ab 0.11.54 mit Prüf-Links; „gehört mir“ und ab 0.11.55 „gehört mir nicht“ über `settle`, `own_seen` und `own_no` am Titel), ohne Netz
- `app/sync.py`: Abgleich je Quelle (erst Konten, dann Zuordnung, ab 0.10.21 dann Stränge (ab 0.10.22 elf) gleichzeitig mit Pausen je Server, `HOSTS`), Zeitplan, Einstellungen, Verbindungstest (siehe
  `docs/abrufe.md`)
- `app/titles.py`: Namen vergleichen, Kennungen aus Links, Titel finden, anlegen, zusammenführen,
  Vorschläge für ähnliche Namen, Steam-ID prüfen, ab 0.11.55 Steam-Fassung unter ähnlichem Namen (`steam_candidates`, `pc_open`), ab 0.11.56 gelöschte Titel merken (`drop`, `dropped`, `undrop`, Feld `no_vr`), Liste „Zu erledigen“ (`todo`), Suchlinks
- `app/imports.py`: Vergleichstabelle, Playnite-CSV, gg.deals-Wunschliste (CSV), ab 0.9.9 gg.deals-Sammlung
  (Lesezeichen, Launcher je Karte, `import_ggcoll`), Meta-Bestellungen
  und Meta-Wunschliste (Lesezeichen-JSON oder Text), Meinungen (`docs/meinungen.md`),
  Erkennung der Art (`detect`);
  jeder Import aus Datei oder Text erst als Vorschau; das Lesezeichen „Meta-Käufe lesen“ übergibt
  hinter `#meta=` und übernimmt direkt (Entscheidung 21.10.2026)
- `app/retro.py`: Retro-Liste (Dateinamen aus dem ROM-Ordner oder CSV) zu einem Eintrag je Spiel und
  System, Region und Sprache aus No-Intro- und Redump-Namen, „nicht mehr in der Liste“; Fassungslisten
  (libretro-DAT, Retool) zu Gruppen und „DE fehlt“ je Spiel (`build_index`, `match`), 3DS über den
  Produktcode, ähnliche Namen zum Bestätigen (`similar`, `near_list`, `settle_near`); ab 0.8.8 Spielinfos der
  libretro-database (`parse_meta`, `meta_for`, `mark_meta`) und deine Ordner-Listen `…_ordner.csv`
  (`parse_folder_list`, `apply_folder_lists`, Widersprüche `own_list`, `settle_own`)
- `app/collection.py`: ganze Sammlung je System für die Sammlung (`collection.json`) aus dem Playnite-Export
  (Zeilen der Oberfläche: `view`, ab 0.11.1 je Spiel `row` und nur einige `rows`)
  und ab 0.8.9 deinen VR-Titeln am PC ohne Playnite-Eintrag (`sync_pcvr`), Steam-Konto (`sync_steam`),
  gg.deals-Sammlung (`sync_gg`),
  Merkmale (Mehrspieler, Spielerzahl, Genre-Gruppen, Wertung), Geheimtipp-Wert; ab 0.11.25 welcher VR-Titel welches Spiel ist
  (`vr_links`, in der Antwort `vr_link`, am Spiel `vr_of`), Trennen (`settle_vr`, `vr_no`) und Mein Stand am Spiel (`merge_marks`); ab 0.11.26 Abrufe je Steam-ID teilen (`share`); ab 0.11.27 ein Eintrag je Spiel: VR nur auf der Quest und Pakete als
  `vr:<Titel>` (`VRONLY`, System VR), zusammen mit `pcvr:` in `FROM_VR`, VR-Marke über `_vr_mark`;
  ab 0.11.28 wer abruft (`steam_fetched`), `share` auch über `from_vr` und nach den Strängen (`sync._share`);
  ab 0.11.29 füllt `_vr_fill` Lücken eines Spiels aus `library.info` des VR-Titels, der Reiter VR nimmt die Zeile des Spiels
- `app/playnite.py`: ab 0.11.53 Playnite-Export als Abgleich ohne Netz: Vergleich mit dem vorigen Export (`compare`, Stand in
  `collection.json` unter `playnite`), Übernehmen ohne Löschen (`merge`), Fehlendes unter „Zu erledigen“ (`gone_list`, `settle`),
  Prüfbericht je Launcher (`checks`); Entscheidungen ziehen mit `collection.adopt` an einen neuen Schlüssel
- `app/bilder.py`: ab 0.11.17 Bilder ohne Steam, ohne Netz: Adressen bei IGDB (`igdb_ids`, `_igdb`), libretro-thumbnails
  (`libretro`, Name der Fassung aus `lr.n`) und GameTDB (`gametdb`, Spiel-ID aus `tdb.id`), zusammen in `pics`; in der Zeile
  `pic` (erstes Bild) und `pics` (Feld der Einzelheiten); die Oberfläche nimmt `picsOf`
- `app/bildspeicher.py`: ab 0.11.19 Bilder lokal im Ordner `bilder/` des Datenordners (`wanted` Reihenfolge, `offen`, `speichern`
  nach Inhalt, `fehlt` für 60 Tage, `aufraeumen`; ab 0.11.20 statt fester Grenze `platz`: Reserve `RESERVE_MB`, eigene Obergrenze `bilder_gb`; ab 0.11.21 Ersatzbilder erst nach den Steam-Details, `pic_wait`); abgerufen in `sync._bilder`, ausgeliefert über `GET /bild?u=`; ab 0.11.32 lassen Sammlung und Einzelheiten Bilder weg, die bei der Quelle fehlen (`fehlend`, `ohne_fehlende`), ohne Bild zeigt die Oberfläche `pfMark`
  (gespeichert aus dem Ordner, sonst Weiterleitung an die Quelle, nur bekannte Bildserver)
- `app/sgdb.py`: ab 0.11.47 SteamGridDB ohne Netz: Suche, Zuordnung nur bei gleichem Namen (`pick`), Banner und Heldenbild
  (`image`); abgerufen in `sync._sgdb` für Spiele ganz ohne Bild, am Spiel `sgdb`, in `bilder.pics` zuletzt
- `app/platz.py`: ab 0.11.7 VR-Platzbedarf ohne Netz: Spielfläche aus PCGamingWiki (`from_pcgw`, Felder „play area …“) und
  aus den Steam-Details (`from_steam`: Zeile „VR Support“, Mindestfläche `area`), ab 0.11.8 aus dem Feld „komfort“ der Recherche
  (`from_text`, nur wenn Steam keine Arten nennt), zusammen in `merge`; am Spiel `pa`
- `app/quellen.py`: ab 0.11.90 Quellen im Vergleich ohne Netz: Angaben je Quelle vor dem Zusammenführen (`angaben`), Abweichungen je
  Angabe und Quelle (`vergleich`), gezeigt beim Abgleich (`quellenSub`, Daten aus `server.betrieb_view`); misst nur; ab 0.11.91 Websites aus der Recherche zur Spielerzahl (`funde`, `quellen_tipps.json`), ab 0.11.92 Mehrspieler ohne Zahl (`ohne_zahl`) und fehlende Angaben (`luecken`)
- `app/launchbox.py`: ab 0.11.99 LaunchBox-Datenbank ohne Netz: hochgeladene `Metadata.zip` im Hintergrund lesen (`annehmen`, `parse`), Verzeichnis
  `launchbox.json`, Spiel über System, Name und Jahr finden (`find`); füllt in der Sammlung nur fehlende Höchstzahlen (`collection.merge_lb`);
  Karte in `js/importe.js` (`lboxCard`), Stand in `/api/betrieb`
- `app/muster.py`: Preismuster aus dem eigenen Verlauf (üblicher Steam-Rabatt je Alter, Monate mit vielen Angeboten),
  Marke „üblich −x %“ (`stats`, `usual`, `annotate`), ab 0.10.2 Steam-Angebote je Spiel (`rhythm`), ohne Netz und ohne feste Zahlen
- `app/gametdb.py`: ab 0.10.13 GameTDB (GameCube, Wii, DS, 3DS, PS3) ohne Netz: gepackte XML lesen (`parse`), Spiel über
  Spiel-ID oder Namen finden (`find`), am Spiel als `tdb` ablegen (`mark`); abgerufen in `sync._gametdb`
- `app/deku.py`: ab 0.10.14 DekuDeals ohne Netz: Suche (`search_slug`), Kasten „Details“ der Spielseite (`parse`),
  passt zum Spiel (`fits`: Name und Plattform), für welche Spiele (`wanted`); abgerufen in `sync._deku`, in der Sammlung
  `collection.merge_deku`
- `app/wiki.py`: ab 0.10.16 Wikidata und deutsche Wikipedia ohne Netz: Suche (`candidates`), Einträge (`entities`), Treffer
  über Plattform oder Jahr (`pick`), Einleitungen (`extracts`), am Spiel als `wiki` (`compact`); abgerufen in `sync._wiki`,
  in der Sammlung `collection.merge_wiki`
- `app/aufgaben.py`: ab 0.10.24 Aufträge zu den Listen unter „Zu erledigen“ (`items`, `task`, `tasks`) und ihre Antworten
  (`parse`, `apply`, erst als Vorschau); eingelesen in `server.import_todo`; ab 0.10.26 auch Lenkrad und VR-Mods der Sammlung
  (`r_wheel`, `r_vrmod` am Spiel in `collection.json`); ab 0.11.5 UEVR-Qualität (`uevr`, `uevr_due`, Ergebnis `r_uevr`)
- `app/flat2vr.py`: ab 0.10.28 Flat2VR Index (Ports) und UEVR Hub (Profile) ohne Netz: lesen (`parse_ports`, `parse_uevr`),
  vorsichtig über den Namen zuordnen (`assign`), weggefallene Einträge (`removed`); abgerufen in `sync._flat2vr` mit ETag,
  in der Sammlung `collection.f2vr_match`; ab 0.11.9 ähnliche Namen als Vorschlag (`assign` mit near, `core`, `same_game`),
  Liste `collection.f2vr_near`, Entscheidung `collection.settle_f2vr` (`f2vr_ok`); ab 0.11.11 System der Source-Ports aus
  `required_files` (`needs`), damit auch für Retro- und Konsolenspiele; ab 0.11.12 VRMods-List (`parse_vrmods`, `vrmods.json`,
  zusammen mit den Ports über `load_ports`)
- `app/mitspieler.py`: ab 0.11.83 Preise für Mitspieler ohne Netz: welche Spiele (`wanted`: erst Mehrspieler, dann der Rest, `kinds`, `needs_copy`), Zeile `mpp` (`cell`,
  `attach`), Reiter Mitspieler unter Jetzt (`pcwish.mates`, Zeilen wie PC-Wünsche; ab 0.11.86 über `GET /api/mates` erst beim Öffnen des Reiters, im Zustand nur `mates_n`); abgerufen in `sync._mitspieler`, abgelegt in `mitspieler.json`;
  Spalten der Sammlung nur mit Filter „Preis“ (ab 0.11.85 auch für Gäste); Einzelheiten nur für Gäste
- `app/igdb.py`: IGDB ohne Netz (Anfragen bauen, Antworten lesen, Steam-Spiele gebündelt über die Steam-ID); abgerufen in `sync._igdb`
- `app/itad.py`: IsThereAnyDeal ohne Netz: Preise je offiziellem Laden für die PC-Wunschliste; abgerufen in `sync._itad`
- `app/mods.py`: VR per Mod ohne Netz: PCGamingWiki („VR support“) und Nexus Mods; abgerufen in `sync._pcgw`, `sync._nexus`
- `app/probes.py`: Proben neuer Quellen für den Verbindungstest (`run`), nur dort; ab 0.11.0 auch hier mit Ruhezeit je Server
- `app/trend.py`: Steam-Trend (Rezensionen der letzten 30 Tage gegen alle) und Pflege (letztes Update), ohne Netz
- `app/verlauf.py`: Preisverlauf je Titel für `GET /api/verlauf` (Normalpreis, Tief, übliche Angebote), ohne Netz
- `app/wheel.py`: Sim-Racing ohne Netz: Steam-Schlagwörter (Hinweis), Liste der Rennsimulationen (Bestätigung)
- `app/pcwish.py`: PC-Wunschliste (`pcwish.json`), Spiegel der gg.deals-Wunschliste; Zeilen mit Preisen und ab 0.8.11
  Spielinfos nach den Regeln der Sammlung (`info`); abgerufen in `sync._pcwish` und `sync._pcwish_info`
- `app/lists.py`: Wunschliste abgleichen (gekauft und noch gewünscht, im Tool entfernt, nur
  aus der Tabelle), Aktionen für ganze Gruppen, lange nicht gelesene Lesezeichen-Listen
- `app/library.py`: Zeilen für Jetzt, Wunschliste und den Reiter VR der Sammlung, ab 0.10.2 Pakete gegen Einzelpreise (`bundle_deals`)
- `app/zugang.py`, `app/anmelden.html` (gemeinsame Geräteliste, Test `GemeinsameGeraete`), `app/static/js/zugang.js` und `app/static/js/qr.js` (QR-Codes, ab 0.11.67): ab 0.11.66 Gast-Modus, gemeinsamer Baustein von Pokédex, eShopKompass und
  VR-Navigator (Stand im Kopf beider Dateien; wer sie ändert, erhöht ihn und zieht die anderen nach). Welcher Weg für Gäste offen
  ist, steht in `app/server.py` (`GAST_FREI`, `ADMIN_POST` …), was sie im Zustand bekommen, in `state_for`; jeder neue Weg gehört in
  genau eine Klasse (Test `TestGast`)
- `app/server.py`: Webserver und JSON-Schnittstelle; ab 0.11.1 HTTP/1.1, ETag für Sammlung und Zustand, Sammlung
  ohne Beschreibung (`slim`, `POST /api/details`), Zeilen nach einer Entscheidung (`decided`, `colview_patch`)
- `app/static/`: Oberfläche, reines JavaScript ohne Build. `index.html` bestimmt die Ladereihenfolge
  der klassischen Skripte. Sie teilen den globalen Zustand. Ein Aufruf auf Dateiebene darf nur auf
  bereits geladene Definitionen zugreifen. `js/app.js` lädt zuletzt und startet die Oberfläche. Ab 0.11.4
  `js/schnellsuche.js` (Schnellsuche, eigener Dialog `#qs` in `index.html`).
  Farben, Marken und Klappen nach `docs/oberflaeche.md`.
- `tests/test_all.py`: alle Tests, mit `tests/ui_selbsttest.html` (Oberfläche bei 390 px in Chromium); Antworten der Quellen sind erfundene Nachbauten im echten
  Aufbau, keine gespeicherten Seiten

Lokal starten: `python3 -m app.server` (Port 8788, Daten in `./data/`, ignoriert).
