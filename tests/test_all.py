import contextlib
import copy
import gzip
import io
import json
import re
from datetime import datetime, timedelta, timezone
import os
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["DATA_DIR"] = tempfile.mkdtemp()

from app import accounts, aufgaben, betrieb, bildspeicher, collection, eingaben, imports, leistung, library, lists, melden, ntfy, playnite, prices, retro, ruhe, server, sicherung, sources, store, sync, titles, wheel, zugang  # noqa: E402

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"


def ui_scripts(page):
    # ab 0.11.1 liefert der Server die Skripte mit ?v=Version (index_html)
    return re.findall(r'<script src="(js/[a-z-]+\.js)(?:\?v=[^"]*)?"></script>', page)


def ui_js():
    scripts = ui_scripts((STATIC / "index.html").read_text(encoding="utf-8"))
    return "\n".join((STATIC / name).read_text(encoding="utf-8") for name in scripts)

# Erfundene Beispiele im Format der eigenen Vergleichstabelle und der Exporte; keine echten Daten
SHEET = """Spiel,Aufschlag,gg.deals best,Bestpreis,Gutschein,,Vergleich,meta,Rabatt,Crossbuy,https://queststoredb.com/on_sale/
Sky Garden,-2,6,4,"4,2","0,2","-1,8",7,40%,Yes,https://vrdb.app/game/sky-garden/1111111111111111
Laser Tennis,3,"12,5","15,5",18,,,30,48%,No,https://queststoredb.com/game/laser-tennis-2222222222222222/
Moon Rover (Bundle-Fassung),,,8,,,,10,20%,No,
Nur ein Name,,,,,,,,,,
,,,,,,,,,,
"""

PLAYNITE = """﻿Name,Sortiername,Kategorien,Spiel-ID,Schlagwörter,Features
Sky Garden,,,3000001,"VR, Puzzle",Single Player
Flat Racer,,,3000002,"Racing",Single Player
Moon Rover VR,,,3000003,"Asymmetric VR",
Laser Tennis,,,3000004,"Sports",
Epic Thing,,,0123456789abcdef0123456789abcdef,"VR",
"""

META_JSON = json.dumps({"kind": "meta-bestellungen", "links": [
    {"href": "https://www.meta.com/de-de/experiences/sky-garden/1111111111111111/", "text": "Sky Garden"},
    {"href": "https://www.meta.com/experiences/3333333333333333/", "text": "Deep Dive 19,99 €"},
    {"href": "https://www.meta.com/experiences/3333333333333333/", "text": "Deep Dive"},
    {"href": "https://www.meta.com/help/", "text": "Hilfe"},
    {"href": "https://www.meta.com/experiences/4444444444444444/", "text": ""},
], "text": "egal"})

META_TEXT = """Meine Bestellungen
Sky Garden
12. Okt. 2025
7,99 €
Deep Dive    19,99 €
Gesamt
21.10.2026
"""


def empty():
    return json.loads(json.dumps(store.EMPTY_DATA))


TDB_XML = """<?xml version="1.0" encoding="UTF-8"?>
<datafile>
<WiiTDB version="20991231" games="6"/>
<game name="Star Hop">
  <id>GSHD01</id><type>GameCube</type><region>PAL</region><languages>DE</languages>
  <locale lang="EN"><title>Star Hop</title><synopsis>A hop in space.</synopsis></locale>
  <locale lang="DE"><title>Sternenhüpfer</title><synopsis>Ein Hüpfspiel im All.</synopsis></locale>
  <developer>Kite Works</developer><publisher>Paper Moon</publisher>
  <date year="2003" month="11" day="14"/><genre>3D platformer,action</genre>
  <rating type="USK" value="6"/><wi-fi players="0"/><input players="2"><control type="gamecube" required="true"/></input>
</game>
<game name="Star Hop">
  <id>GSHP01</id><type>GameCube</type><region>PAL</region><languages>EN,FR</languages>
  <locale lang="EN"><title>Star Hop</title></locale><date year="2003" month="11" day="14"/><input players="2"/>
</game>
<game name="Star Hop">
  <id>GSHE01</id><type>GameCube</type><region>NTSC-U</region><languages>EN</languages>
  <locale lang="EN"><title>Star Hop</title></locale><date year="2003" month="9" day="1"/><input players="2"/>
</game>
<game name="The Night Tram">
  <id>RNTP01</id><type></type><region>PAL</region><languages>EN,FR,DE</languages>
  <locale lang="EN"><title>The Night Tram</title><synopsis>Ride the last tram.</synopsis></locale>
  <locale lang="DE"><title>Nachtbahn</title></locale>
  <developer>Kite Works</developer><date year="2009"/><genre>racing</genre>
  <rating type="PEGI" value="7"/><wi-fi players="4"/><input players="4"/>
</game>
<game name="The Night Tram">
  <id>RNTE01</id><type/><region>NTSC-U</region><languages>EN</languages>
  <locale lang="EN"><title>The Night Tram</title></locale><input players="4"/>
</game>
<game name="The Night Tram (Demo)">
  <id>DNTE01</id><type/><region>NTSC-U</region><locale lang="EN"><title>The Night Tram (Demo)</title></locale>
</game>
<game name="Orbit Golf">
  <id>WOGP</id><type>WiiWare</type><region>PAL</region><locale lang="EN"><title>Orbit Golf</title></locale>
</game>
</datafile>
"""

def pn(col, games, data=None):
    """Playnite-Export in eine Sammlung übernehmen; gibt die Zahl der neuen Spiele zurück."""
    return playnite.merge(col, games, data)["new_n"]


# DekuDeals-Artikelseite (0.10.14), erfunden, im Aufbau des Kastens „Details“
DEKU_ITEM = ("<html><head><title>Harbor Heist | Deku Deals</title><script>var x = {\"Genre: \": 1};</script></head><body>"
             "<h1>Harbor Heist</h1><h4>Details</h4><ul class=\"details\"><li><b>MSRP:</b> €29,99</li>"
             "<li><b>Release date:</b> March 20, 2020</li><li><b>Genres:</b> <a>Action</a>, <a>Adventure</a></li>"
             "<li><b>Number of players:</b><ul><li>Offline: 1 - 4</li><li>Local: 1 - 4</li><li>Online: 1 - 8</li></ul></li>"
             "<li><b>Developer:</b> Kite Works</li><li><b>Publisher:</b> Lantern Games</li>"
             "<li><b>Metacritic:</b> <span>82</span> <span>7.4</span></li><li><b>OpenCritic:</b> 80</li>"
             "<li><b>How Long To Beat:</b><ul><li>Main Story: 12½ hours</li><li>Main + Extras: 20 hours</li>"
             "<li>Completionist: 31 hours</li></ul></li><li><b>USK Rating:</b> 12</li>"
             "<li><b>Languages:</b> English, German, French</li><li><b>Platforms:</b> Steam, PlayStation 5, Switch</li></ul>"
             "<p>Online: 1 - 99 in der Beschreibung zählt nicht</p></body></html>")

class TestTitles(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(titles.norm("Rover’s Moon Trip™"), titles.norm("rovers moon trip"))
        self.assertEqual(titles.norm("Pokémon: X!"), "pokemon x")
        self.assertEqual(titles.base_norm("Moon Rover (Bundle-Fassung)"), titles.base_norm("Moon Rover VR"))

    def test_ids_from_links(self):
        self.assertEqual(titles.meta_id_from("https://www.meta.com/de-de/experiences/x/1234567890/"), "1234567890")
        self.assertEqual(titles.meta_id_from("https://queststoredb.com/game/moon-rover-6666666666666666/"), "6666666666666666")
        self.assertEqual(titles.meta_id_from("https://vrdb.app/game/moon-rover/5555555555555555?ratingPeriod=all"), "5555555555555555")
        self.assertEqual(titles.meta_id_from("https://www.meta.com/help/"), "")
        self.assertEqual(titles.steam_id_from("https://store.steampowered.com/app/3000009/Moon_Rover/"), "3000009")
        self.assertEqual(titles.link_kind("https://evil.example/vrdb.app"), "")

    def test_set_ids_merges(self):
        d = empty()
        a, _ = titles.upsert(d, "Sky Garden", meta_id="1")
        b, _ = titles.upsert(d, "Himmelsgarten", steam_appid="2")
        d["titles"][b]["owned"]["pc"] = {"src": "hand"}
        d["titles"][b]["note"] = "PC-Fassung schöner"
        titles.set_ids(d, a, steam_appid="2")
        self.assertEqual(list(d["titles"]), [a])
        t = d["titles"][a]
        self.assertEqual((t["meta_id"], t["steam_appid"]), ("1", "2"))
        self.assertIn("pc", t["owned"])
        self.assertEqual(t["note"], "PC-Fassung schöner")
        with self.assertRaises(ValueError):
            titles.set_ids(d, a, meta_id="abc")

    def test_upsert_joins_when_second_id_known(self):
        d = empty()
        a, _ = titles.upsert(d, "Sky Garden", meta_id="1")
        b, _ = titles.upsert(d, "Sky Garden PC", steam_appid="2")
        k, new = titles.upsert(d, "Sky Garden", meta_id="1", steam_appid="2")
        self.assertFalse(new)
        self.assertEqual(k, a)
        self.assertNotIn(b, d["titles"])

    def test_name_conflict_with_other_id(self):
        d = empty()
        titles.upsert(d, "Sky Garden", meta_id="1")
        k, new = titles.upsert(d, "Sky Garden", meta_id="9")
        self.assertTrue(new)
        self.assertEqual(len(d["titles"]), 2)


    def test_merged_and_renamed_names_still_match(self):
        # Nach „Zusammenführen“ oder Umbenennen findet ein späterer Import den Titel unter dem
        # alten Namen wieder, statt ihn doppelt anzulegen
        d = empty()
        a, _ = titles.upsert(d, "Moon Rover", steam_appid="42")
        b, _ = titles.upsert(d, "Moon Rover VR")
        titles.merge(d, a, b)
        self.assertEqual(titles.find(d, name="Moon Rover VR"), a)
        res = imports.import_meta(d, "Bestellnummer 9000000000000001\nGESAMT 1,99 €\nMoon Rover VR\nGekauft", dry=False)
        self.assertEqual(res["new"], 0)
        self.assertEqual(len(d["titles"]), 1)


class TestWiedervorlage(unittest.TestCase):
    def test_recheck_by_age(self):
        """0.11.50 (Entscheidung 21.12.2026): Meinungen und UEVR nach dem Alter des Spiels am Tag der Recherche wieder:
        jünger als zwei Jahre nach einem Jahr, bis fünf Jahre nach zwei, danach nach drei Jahren; unbekannt nach einem Jahr."""
        self.assertEqual(titles.recheck_days("2026-03-01", "2026-12-01"), 365)
        self.assertEqual(titles.recheck_days("2024", "2026-12-01"), 730)       # nur das Jahr: Mitte des Jahres
        self.assertEqual(titles.recheck_days("2024-12-02", "2026-12-01"), 365)
        self.assertEqual(titles.recheck_days("2021-11-30", "2026-12-01"), 1095)
        self.assertEqual(titles.recheck_days("", "2026-12-01"), 365)
        self.assertEqual(titles.recheck_days("bald", "2026-12-01"), 365)
        self.assertFalse(titles.recheck_due("2026-12-01", "2018", "2029-11-29"))
        self.assertTrue(titles.recheck_due("2026-12-01", "2018", "2029-12-01"))
        self.assertTrue(titles.recheck_due("", "2018", "2026-12-21"))
        op = {"mehrspieler": "lebendig", "at": "2025-01-01T00:00:00+00:00"}
        from datetime import datetime as _dt, timezone as _tz
        then = _dt(2026, 6, 1, tzinfo=_tz.utc)
        self.assertTrue(titles.opinion_old(op, then, released="2024-10-01"))       # jung: nach einem Jahr
        self.assertFalse(titles.opinion_old(op, then, released="2019"))            # alt: erst nach drei Jahren
        self.assertFalse(titles.opinion_old(dict(op, mehrspieler="keiner"), then))
        self.assertFalse(titles.opinion_old(dict(op, mehrspieler="freunde"), then))      # 0.11.61: ohne offene Lobbys
        o = imports.parse_opinions({"app": imports.OPINION_MARK, "titles": [{"name": "Orbit Golf", "fassung": "gleich", "mehrspieler": "Freunde"}]})[0]
        self.assertEqual((o["mehrspieler"], imports.opinion_open(o)), ("freunde", []))
        self.assertEqual(imports.opinion_open({"fassung": "quest", "mehrspieler_pc": "tot"}), [])
        t = {"steam_appid": "5", "sdet": {"app": "5", "year": "2019", "date": "3 Mar, 2019"}, "igdb": {"app": "6", "date": "2020-01-01"}}
        self.assertEqual(titles.title_year(t), "2019")                             # IGDB zu einer anderen App zählt nicht
        self.assertEqual(titles.title_year({"igdb": {"date": "2020-05-02"}}), "2020-05-02")

    def test_placeholder_name(self):
        """0.11.50: „Meta <ID>“ aus einem nackten Link im Bundle-Inhalt bekommt den echten Namen, sobald ihn ein Import
        oder der Laden für dieselbe Kennung nennt; eigene Namen, Notizen und Besitz bleiben; keine Dublette."""
        d = empty()
        b, _ = titles.upsert(d, "Moon Rover Bundle", meta_id="5555555555555555")
        d["titles"][b]["owned"] = {"meta": {"src": "meta"}}
        keys = titles.set_bundle(d, b, ["https://www.meta.com/experiences/7777777777777777/"])
        k = keys[0]
        self.assertEqual(d["titles"][k]["name"], "Meta 7777777777777777")
        d["titles"][k]["note"] = "eigene Notiz"
        k2, new = titles.upsert(d, "Comet Chase", meta_id="7777777777777777")
        self.assertEqual((k2, new), (k, False))
        t = d["titles"][k]
        self.assertEqual((t["name"], t["note"], t["owned"]["meta"]["src"]), ("Comet Chase", "eigene Notiz", "bundle"))
        self.assertEqual(sum(1 for x in d["titles"].values() if x.get("meta_id") == "7777777777777777"), 1)
        self.assertFalse(titles.fix_placeholder(t, "Anderer Name"))                # echter Name bleibt
        self.assertFalse(titles.fix_placeholder({"name": "Meta 123456"}, "Steam 99999"))


class TestImports(unittest.TestCase):
    def test_num(self):
        self.assertEqual(imports.num("4,2"), 4.2)
        self.assertEqual(imports.num("1.299,00 €"), 1299.0)
        self.assertEqual(imports.num("12.5"), 12.5)
        self.assertIsNone(imports.num(""))
        self.assertIsNone(imports.num("86%"))

    def test_sheet(self):
        d = empty()
        prev = imports.import_sheet(d, SHEET, dry=True)
        self.assertEqual(prev["n"], 4)
        self.assertEqual(d["titles"], {})                 # Vorschau ändert nichts
        res = imports.import_sheet(d, SHEET, dry=False)
        self.assertEqual(res["new"], 4)
        t = d["titles"]["meta-1111111111111111"]
        self.assertEqual(t["sheet"]["meta"], 7.0)
        self.assertEqual(t["sheet"]["meta_low"], 4.0)
        self.assertEqual(t["sheet"]["gg"], 6.0)
        self.assertTrue(t["crossbuy"])
        self.assertTrue(t["wish"])
        self.assertEqual(t["links"]["vrdb"], "https://vrdb.app/game/sky-garden/1111111111111111")
        lt = d["titles"]["meta-2222222222222222"]
        self.assertEqual(lt["sheet"]["gg"], 12.5)
        self.assertIs(lt["crossbuy"], False)
        self.assertIn("qsdb", lt["links"])
        only = d["titles"][titles.find(d, name="Nur ein Name")]
        self.assertIsNone(only["sheet"])
        # Zweiter Import legt nichts doppelt an
        self.assertEqual(imports.import_sheet(d, SHEET, dry=False)["new"], 0)
        self.assertEqual(len(d["titles"]), 4)

    def test_playnite_only_vr_and_known(self):
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        res = imports.import_playnite(d, PLAYNITE, dry=False)
        names = [e["name"] for e in res["entries"]]
        # VR-Schlagwort, Asymmetric VR, schon bekannt (Laser Tennis), ohne Flat Racer
        self.assertEqual(names, ["Sky Garden", "Moon Rover VR", "Laser Tennis", "Epic Thing"])
        sky = d["titles"]["meta-1111111111111111"]
        self.assertEqual(sky["steam_appid"], "3000001")
        self.assertFalse(sky["steam_sure"])                # ohne Quellenspalte nur vermutet
        self.assertEqual(sky["owned"]["pc"]["label"], "PC")
        epic = d["titles"][titles.find(d, name="Epic Thing")]
        self.assertEqual(epic["steam_appid"], "")          # keine Zahl: keine Steam-ID
        # Moon Rover VR und „Moon Rover (Bundle-Fassung)“: nur ein Vorschlag, kein stilles Zusammenführen
        sug = titles.suggestions(d)
        self.assertEqual(len(sug), 1)
        self.assertEqual({sug[0]["a_name"], sug[0]["b_name"]}, {"Moon Rover (Bundle-Fassung)", "Moon Rover VR"})
        d["not_same"] = [sorted([sug[0]["a"], sug[0]["b"]])]
        self.assertEqual(titles.suggestions(d), [])

    def test_playnite_source_column(self):
        csv_text = "Name;Spiel-ID;Schlagwörter;Quelle\nSky Garden;3000001;VR;Steam\nOther;1207658930;VR;GOG\n"
        es = imports.parse_playnite(csv_text)
        self.assertEqual([(e["steam_appid"], e["steam_sure"], e["label"]) for e in es],
                         [("3000001", True, "Steam"), ("", False, "GOG")])

    def test_meta_bookmarklet(self):
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        res = imports.import_meta(d, META_JSON, dry=False)
        self.assertEqual([(e["name"], e["meta_id"], e["price"]) for e in res["entries"]],
                         [("Sky Garden", "1111111111111111", None), ("Deep Dive", "3333333333333333", 19.99)])
        self.assertEqual(res["new"], 1)
        sky = d["titles"]["meta-1111111111111111"]
        self.assertIn("meta", sky["owned"])
        v = library.view(d)
        self.assertIn("Sky Garden", [r["name"] for r in v["library"]])

    def test_meta_text(self):
        es = imports.parse_meta(META_TEXT)
        self.assertEqual([(e["name"], e["price"]) for e in es], [("Sky Garden", None), ("Deep Dive", 19.99)])

    def test_meta_order_page(self):
        # Erfundene Bestellseite im echten Aufbau: Menü, Blöcke mit Bestellnummer, Fußzeile
        text = "\n".join(["Zum Hauptinhalt", "Meta Quest", "Bestellungen und Rücksendungen", "Galerie", "Abmelden",
                          "Digitale Produkte", "Käufe",
                          "25.09.2026", "Bestellnummer 9000000000000001", "GESAMT 6,99\u00a0€", "Sky Garden", "Gekauft",
                          "Zu den Bestelldetails",
                          "26.09.2026", "Bestellnummer 9000000000000002", "GESAMT 3.500\u00a0¥", "Moon Rover: Mirror &amp; Dust",
                          "Gekauft", "Zu den Bestelldetails",
                          "27.09.2026", "Bestellnummer 9000000000000003", "GESAMT 9,99\u00a0€", "Laser Tennis", "Erstattet",
                          "Zu den Bestelldetails",
                          "Meta Store", "Ray-Ban Meta-Brillen", "Datenschutzrichtlinie", "©2026 Meta."])
        es = imports.parse_meta(json.dumps({"kind": "meta-bestellungen", "links": [
            {"href": "https://www.meta.com/order/digital/9000000000000001/", "text": "Zu den Bestelldetails"}], "text": text}))
        self.assertEqual([(e["name"], e["price"]) for e in es],
                         [("Sky Garden", 6.99), ("Moon Rover: Mirror & Dust", None)])

    def test_meta_transactions(self):
        # Erfundene Transaktionen (Meta Pay): Titel, Stand, Datum, Betrag
        text = "\n".join(["Meta-Konto", "Meta Pay", "Transaktionen", "Alle", "Spiele", "Sonstige",
                          "Sky Garden", "Abgeschlossen", "25.09.2026", "6,99\u00a0€",
                          "Deep Dive", "Abgeschlossen", "12. Feb. 2025", "1.794\u00a0¥",
                          "Laser Tennis", "Erstattet", "12. Feb. 2025", "9,99\u00a0€"])
        es = imports.parse_meta(text)
        self.assertEqual([(e["name"], e["price"]) for e in es], [("Sky Garden", 6.99), ("Deep Dive", None)])

    def test_meta_bad_json(self):
        with self.assertRaises(ValueError):
            imports.parse_meta("{kaputt")


    def test_origin_and_bundle(self):
        """Herkunft je Titel (mit Zeile der Tabelle, für alte Daten vermutet) und Bundle-Inhalt."""
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        t = d["titles"][titles.find(d, "", "", "Nur ein Name")]
        self.assertEqual([(o["label"], o["detail"], o["guess"]) for o in titles.origins(t, d)],
                         [("Vergleichstabelle", "Zeile 5", False)])
        old = dict(t)
        old.pop("origin")
        self.assertEqual([(o["src"], o["guess"]) for o in titles.origins(old, d)], [("sheet", True)])
        b = titles.find(d, "", "", "Moon Rover (Bundle-Fassung)")
        d["titles"][b]["owned"] = {"meta": {"src": "meta"}}
        d["titles"][b]["meta_miss"] = titles.now_iso()
        self.assertIn(b, [x["key"] for x in titles.todo(d)])
        keys = titles.set_bundle(d, b, ["Comet Chase", "https://vrdb.app/game/orbit-golf/5555555555555555", " "])
        self.assertEqual([d["titles"][k]["name"] for k in keys], ["Comet Chase", "orbit golf"])
        og = d["titles"][keys[1]]
        self.assertEqual((og["meta_id"], og["owned"]["meta"]["src"]), ("5555555555555555", "bundle"))
        self.assertEqual(og["origin"]["bundle"]["detail"], "Moon Rover (Bundle-Fassung)")
        self.assertNotIn(b, [x["key"] for x in titles.todo(d)])
        r = library.row(b, d["titles"][b], data=d)
        self.assertEqual([x["name"] for x in r["contains"]], ["Comet Chase", "orbit golf"])
        with self.assertRaises(ValueError):
            titles.set_bundle(d, b, ["https://example.org/kein-spiel"])

    def test_ggpage_and_guess(self):
        """gg.deals-Wunschliste aus dem Lesezeichen; unklare Dateien melden sich statt still nichts."""
        store.DATA_DIR = tempfile.mkdtemp()
        d = empty()
        k, _ = titles.upsert(d, "Orbit Golf")
        payload = json.dumps({"kind": "gg-wunschliste", "hv": 5, "items": [
            {"slug": "orbit-golf", "name": "Orbit Golf"}, {"slug": "comet-chase", "name": ""},
            {"slug": "../boese", "name": "x"}]})
        self.assertEqual(imports.detect(payload), "meta")
        res = imports.import_auto(d, payload, dry=True)
        self.assertEqual([(e["name"], e["known"]) for e in res["entries"]], [("Orbit Golf", True), ("comet chase", False)])
        imports.import_auto(d, payload, dry=False)
        self.assertEqual(set(d["titles"][k]["wish_src"]), {"gg"})
        self.assertEqual(d["gg_unknown"], ["comet chase"])
        self.assertEqual(d["imports"]["ggwish"]["via"], "Lesezeichen")
        with self.assertRaises(ValueError) as e:
            imports.import_auto(d, "Irgendwas;Ganz;Anderes\n1;2;3\n", dry=True)
        self.assertIn("Art", str(e.exception))
        res = imports.import_auto(d, SHEET, dry=True)
        self.assertEqual((res["kind"], res["guess"]), ("sheet", False))
        # Lesezeichen 7: Pakete und DLC kommen mit; VR-Titel nur aus Spielen, einmal je Slug. Ab 0.8.7 stehen Pakete
        # und DLC auf der PC-Wunschliste, Bundles von gg.deals (Angebote mehrerer Läden) fallen weg
        payload = json.dumps({"kind": "gg-wunschliste", "hv": 7, "items": [
            {"kind": "game", "slug": "orbit-golf", "name": ""}, {"kind": "game", "slug": "orbit-golf", "name": "Orbit Golf"},
            {"kind": "pack", "slug": "sky-bundle", "name": "Sky Bundle"}, {"kind": "dlc", "slug": "orbit-golf-holes", "name": "Mehr Löcher"},
            {"kind": "bundle", "slug": "12345", "name": "Very Positive (1k)"}]})
        res = imports.import_auto(d, payload, dry=True)
        self.assertEqual([e["name"] for e in res["entries"]], ["Orbit Golf"])
        self.assertEqual(res["gg"], {"raw": 5, "games": 1, "dups": 1, "other": {"bundle": 1}, "kinds": {"pack": 1, "dlc": 1},
                                     "shown": None, "read": 4})
        self.assertIn("Nicht übernommen: 1 Bundles (Very Positive (1k))", res["note"])
        imports.import_auto(d, payload, dry=False)
        from app import pcwish
        pw = store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]
        self.assertEqual(set(pw), {"orbit-golf", "pack:sky-bundle", "dlc:orbit-golf-holes"})
        rows = {r["key"]: r for r in pcwish.view(d, {"games": {}})["rows"]}
        self.assertEqual(rows["pack:sky-bundle"]["url"], "https://gg.deals/pack/sky-bundle/")
        self.assertEqual(rows["dlc:orbit-golf-holes"]["kind"], "dlc")
        self.assertTrue(rows["orbit-golf"]["vr"])
        # Lesezeichen 8 (0.8.8): nennt gg.deals mehr Einträge, als Links da waren, steht es in der Vorschau
        obj = json.loads(payload)
        obj.update(hv=8, shown=6)
        res = imports.import_auto(d, json.dumps(obj), dry=True)
        self.assertEqual((res["gg"]["shown"], res["gg"]["read"]), (6, 4))
        self.assertIn("gg.deals nennt 6 Einträge, gelesen wurden 4: 2 Karten", res["note"])
        obj["shown"] = "viele"
        self.assertIsNone(imports.import_auto(d, json.dumps(obj), dry=True)["gg"]["shown"])

    def test_opinions(self):
        """Meinungen-Datei: erkannt, nur bekannte Titel, Crossbuy nur ohne eigenen Wert."""
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        b, _ = titles.upsert(d, "Comet Chase")
        d["titles"][b]["crossbuy"] = True
        doc = {"app": "vr-navigator-meinungen", "stand": "2026-10-22", "titles": [
            {"name": "Anderer Name", "steam_appid": "3000040", "fazit": "Ruhig und schön.", "fassung": "PC",
             "mehrspieler": "ruhig", "crossbuy": False, "unbekannt": "weg",
             "quellen": [{"url": "https://example.org/a", "titel": "Test"}, {"url": "javascript:alert(1)"}]},
            {"name": "Comet Chase", "crossbuy": False, "fassung": "besser"},
            {"name": "Nebula Drift", "fazit": "fehlt im Tool"}]}
        text = json.dumps(doc)
        self.assertEqual(imports.detect(text), "opinions")
        res = imports.import_auto(d, text, dry=True)
        self.assertEqual((res["n"], res["what"]), (2, "Meinungen"))
        self.assertIn("Nebula Drift", res["note"])
        # 0.11.61: was Fassung oder Mehrspieler offen lässt, steht schon in der Vorschau
        self.assertIn("Ohne klares Ergebnis (2): Comet Chase (Fassung und Mehrspieler), Nebula Drift (Fassung und Mehrspieler)", res["note"])
        self.assertEqual((res["attach"], res["unknown"]), (True, 1))  # 0.10.18: Meldung ohne „neu angelegt“
        self.assertEqual((res["had"], [e["had"] for e in res["entries"]]), (0, [False, False]))  # 0.10.20
        self.assertNotIn("opinion", d["titles"][a])
        imports.import_auto(d, text, dry=False)
        o = d["titles"][a]["opinion"]
        self.assertEqual((o["fassung"], o["mehrspieler"], o["stand"]), ("pc", "ruhig", "2026-10-22"))
        self.assertNotIn("unbekannt", o)
        self.assertEqual([q["url"] for q in o["quellen"]], ["https://example.org/a"])
        self.assertNotIn("fassung", d["titles"][b]["opinion"])
        self.assertEqual(imports.import_auto(d, text, dry=True)["had"], 2)  # 0.10.20: ersetzt beide
        rows = {r["name"]: r for r in library.view(d)["wishlist"] + [library.row(k, t) for k, t in d["titles"].items()]}
        self.assertEqual((rows["Orbit Golf"]["crossbuy"], rows["Orbit Golf"]["crossbuy_src"]), (False, "Recherche"))
        self.assertEqual((rows["Comet Chase"]["crossbuy"], rows["Comet Chase"]["crossbuy_src"]), (True, "Hand"))

    def test_lists(self):
        """Wunschliste abgleichen: gekauft und noch gewünscht, im Tool entfernt und im Laden noch
        gewünscht, Wunsch nur aus der Tabelle; Aktionen und wann ein Hinweis von selbst geht."""
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        b, _ = titles.upsert(d, "Comet Chase")
        c, _ = titles.upsert(d, "Harbor Heist", meta_id="1234567890123456")
        e, _ = titles.upsert(d, "Quiet Garden")
        titles.set_wishes(d, "gg", [a, c])
        titles.set_wishes(d, "steam", [a])
        d["titles"][a]["owned"] = {"pc": {"src": "steam", "label": "Steam", "at": "2026-10-01"}}
        d["titles"][b].update(wish=True, sheet={"at": "2026-10-01"})
        d["titles"][e]["wish"] = True
        titles.wish_by_hand(d["titles"][c], False)
        got = {x["name"]: x for x in lists.check(d)}
        self.assertEqual({n: x["kind"] for n, x in got.items()},
                         {"Orbit Golf": "owned", "Harbor Heist": "off", "Comet Chase": "table", "Quiet Garden": "table"})
        self.assertIn("gg.deals-Wunschliste, Steam-Wunschliste", got["Orbit Golf"]["why"])
        self.assertEqual([l["label"] for l in got["Orbit Golf"]["links"]], ["gg.deals", "Steam"])
        # Links direkt zum Spiel, bei gg.deals ohne bekannte Seite die Suche
        self.assertEqual([l["url"] for l in got["Orbit Golf"]["links"]],
                         ["https://gg.deals/search/?title=Orbit+Golf", "https://store.steampowered.com/app/3000040/"])
        self.assertEqual(library._gg_low({"retail_low": 9.0, "keyshops_low": 6.5}), (6.5, "gg.deals, Allzeit-Tief (Keyshops)"))
        self.assertIn("nur aus der alten Tabelle", got["Comet Chase"]["why"])
        # „behalten“: Wunsch von Hand, der Hinweis geht; trotz Besitz behalten ebenso
        lists.apply(d, "keep", [b, a])
        self.assertEqual(d["titles"][b]["wish_src"].keys(), {"hand"})
        self.assertTrue(d["titles"][a]["wish_keep"])
        # Eine Liste im Laden führt den Titel: der Tabellen-Hinweis geht von selbst
        titles.set_wishes(d, "meta", [e])
        self.assertEqual({x["name"] for x in lists.check(d)}, {"Harbor Heist"})
        # Im Laden entfernt: der Hinweis geht beim nächsten Abgleich
        titles.set_wishes(d, "gg", [a])
        self.assertEqual(lists.check(d), [])
        self.assertRaises(ValueError, lists.apply, d, "egal", [a])
        # Fehlt auf einer Laden-Wunschliste: Meta-ID, Meta-Wunschliste gelesen, dort nicht
        d["imports"] = {"metawish": {"at": "2026-10-22"}}
        f, _ = titles.upsert(d, "Sofa Smash", meta_id="2345678901234567", steam_appid="3000050")
        titles.set_wishes(d, "gg", [a, f])
        # 0.8.12: steht er auf einer anderen Laden-Wunschliste, ist das kein Fall für „Zu erledigen“ mehr (die Preise beider
        # Läden holt das Tool ohnehin); die Karte nennt es weiter mit Link zum Nachtragen
        self.assertEqual(lists.missing(d["titles"][f], lists.lists_read(d, {"gg_wish": "x"})), ["meta"])
        self.assertFalse([x for x in lists.check(d, {"gg_wish": "x"}) if x["kind"] == "missing"])
        self.assertIn("gg.deals/search/?title=Sofa+Smash", lists.add_links(d["titles"][f])[-1]["url"])
        # 0.8.17: Gekauftes fällt nicht mehr von selbst weg; was 0.8.13 so abgeräumt hat (wish_done), ist wieder gewünscht.
        # Mit Crossbuy bei Meta gekauft bleibt es ein Fall, mit Hinweis
        g, _ = titles.upsert(d, "Pixel Kart")
        d["titles"][g].update(wish=False, wish_done="2026-10-28T03:00:00+00:00", owned={"pc": {"src": "steam"}})
        h, _ = titles.upsert(d, "Moon Rover", meta_id="3456789012345678")
        titles.set_wishes(d, "gg", [a, f, h])
        d["titles"][h].update(owned={"meta": {"at": "2026-10-01"}}, crossbuy=True)
        self.assertEqual(lists.undo_auto(d), ["Pixel Kart"])
        self.assertTrue(d["titles"][g]["wish"])
        self.assertNotIn("wish_done", d["titles"][g])
        self.assertEqual(lists.undo_auto(d), [])
        got = {x["name"]: x for x in lists.check(d, {"gg_wish": "x"})}
        self.assertEqual((got["Pixel Kart"]["kind"], got["Moon Rover"]["kind"]), ("owned", "owned"))
        self.assertIn("Crossbuy", got["Moon Rover"]["why"])
        st = lists.stale(d, datetime(2026, 10, 22, tzinfo=timezone.utc))
        self.assertEqual([x["src"] for x in st], ["meta"])

    def test_pc_bought(self):
        """0.11.31: Am PC gekauft: gg.deals nimmt den Titel selbst von der Wunschliste, das Tool auch. Die Meta-Wunschliste
        bleibt, trotz Besitz behalten (wish_keep) bleibt, bei Meta gekauft zählt nicht."""
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        b, _ = titles.upsert(d, "Harbor Heist", meta_id="1234567890123456", steam_appid="3000041")
        c, _ = titles.upsert(d, "Moon Rover", meta_id="3456789012345678")
        e, _ = titles.upsert(d, "Sofa Smash", steam_appid="3000050")
        titles.set_wishes(d, "gg", [a, b, c, e])
        titles.set_wishes(d, "meta", [b])
        for k in (a, b, e):
            d["titles"][k]["owned"] = {"pc": {"src": "steam", "label": "Steam"}}
        d["titles"][c]["owned"] = {"meta": {"at": "2026-10-01"}}
        d["titles"][e]["wish_keep"] = True
        self.assertEqual(lists.pc_bought(d), ["Orbit Golf"])
        self.assertFalse(d["titles"][a]["wish"])
        self.assertTrue(d["titles"][b]["wish"])
        self.assertEqual(set(d["titles"][b]["wish_src"]), {"meta"})
        self.assertEqual(set(d["titles"][c]["wish_src"]), {"gg"})
        self.assertEqual(set(d["titles"][e]["wish_src"]), {"gg"})
        self.assertEqual({x["name"] for x in lists.check(d) if x["kind"] == "owned"}, {"Harbor Heist", "Moon Rover"})
        self.assertEqual(lists.pc_bought(d), [])

    def test_meta_url(self):
        """0.11.31: Meta-Links mit Namen in der Adresse, sonst landen sie auf der Startseite des Stores."""
        t = {"name": "Glass Tower: Die Rückkehr", "meta_id": "1234567890123456"}
        self.assertEqual(titles.meta_url(t), "https://www.meta.com/de-de/experiences/glass-tower-die-ruckkehr/1234567890123456/")
        t["links"] = {"qsdb": "https://queststoredb.com/game/glass-tower-2-1234567890123456/"}
        self.assertEqual(titles.meta_url(t), "https://www.meta.com/de-de/experiences/glass-tower-2/1234567890123456/")
        t["links"]["vrdb"] = "https://vrdb.app/game/glass-tower/1234567890123456"
        self.assertIn("/experiences/glass-tower/1234567890123456/", titles.meta_url(t))
        self.assertEqual(titles.meta_url({"name": "x"}), "")
        self.assertEqual(lists.add_links(t)[0]["url"], titles.meta_url(t))

    def test_opinion_todo(self):
        """Meinung fehlt (0.9.2): Wünsche ohne Recherche in „Zu erledigen“, der Auftrag nennt sie mit Kennungen
        und dem Aufbau der Antwort; nach dem Einlesen der Antwort sind sie weg."""
        d = empty()
        a, _ = titles.upsert(d, "Harbor Heist", meta_id="1234567890123456", steam_appid="3000040")
        b, _ = titles.upsert(d, "Rally Moth")
        c, _ = titles.upsert(d, "Night Tram", steam_appid="3000041")
        d["titles"][a]["wish"] = d["titles"][b]["wish"] = True
        ops = [x for x in titles.todo(d) if x["kind"] == "opinion"]
        self.assertEqual([x["key"] for x in ops], [a, b])
        self.assertEqual((ops[0]["meta_id"], ops[0]["steam_appid"]), ("1234567890123456", "3000040"))
        task = imports.opinion_task(d, "2026-10-28")
        self.assertIn('"meta_id": "1234567890123456"', task)
        self.assertIn('"name": "Rally Moth"', task)
        self.assertNotIn("Night Tram", task)
        self.assertIn('"app": "vr-navigator-meinungen", "stand": "2026-10-28"', task)
        self.assertIn("crossplay", task)
        # 0.10.19: jeder Absatz in einer Zeile, kein Umbruch mitten im Satz
        self.assertTrue(task.startswith("Recherchiere") and task.split("\n")[0].endswith("„Geschätzt:“ und nennst sie."))
        self.assertIn("\nCrossbuy heißt: ein Kauf im Meta Store gilt für Quest und PC-VR. Steam gehört nie dazu; gemeinsames Spielen von Quest und PC ist Crossplay, kein Crossbuy.\n", task)
        d["titles"][a]["added"], d["titles"][b]["added"] = "2026-01-05", "2026-10-27"
        self.assertIn("Rally Moth", imports.opinion_task(d, limit=1))
        self.assertNotIn("Harbor Heist", imports.opinion_task(d, limit=1))
        # Die Antwort im verlangten Aufbau geht durch den Import
        doc = {"app": "vr-navigator-meinungen", "stand": "2026-10-28", "titles": [
            {"name": "Harbor Heist", "meta_id": "1234567890123456", "steam_appid": "3000040", "fazit": "Gut.", "fassung": "gleich"},
            {"name": "Rally Moth", "fazit": "Kurz."}]}
        imports.import_auto(d, json.dumps(doc), dry=False)
        self.assertEqual([x for x in titles.todo(d) if x["kind"] == "opinion"], [])
        self.assertEqual(imports.opinion_task(d), "")

    def test_opinion_more_fields(self):
        """0.10.17: Technik je Fassung, aktuellere Fassung, Mehrspieler je Plattform, Deutsch, Umfang; Mehrspieler-Titel
        nach OPINION_DAYS wieder im Auftrag, nach den neuen; „wo kaufen“ nutzt Stand und getrennte Lobbys."""
        d = empty()
        a, _ = titles.upsert(d, "Harbor Heist", meta_id="1234567890123456", steam_appid="3000040")
        b, _ = titles.upsert(d, "Laser Tennis", steam_appid="3000041")
        c, _ = titles.upsert(d, "Sky Garden", steam_appid="3000042")
        for k in (a, b, c):
            d["titles"][k]["wish"] = True
        doc = {"app": "vr-navigator-meinungen", "stand": "2026-11-03", "titles": [
            {"name": "Harbor Heist", "meta_id": "1234567890123456", "fazit": "Gut.", "technik_quest": "72 Hz, scharf auf Quest 3.",
             "technik_pc": "Höhere Sichtweite.", "aktueller": "pc", "aktueller_grund": "Quest bekam das letzte Kapitel später.",
             "mehrspieler_quest": "lebendig", "mehrspieler_pc": "tot", "deutsch": True, "deutsch_grund": "Untertitel",
             "umfang": "Etwa acht Stunden.", "mehrspieler": "falsch"},
            {"name": "Laser Tennis", "fazit": "Nur allein.", "mehrspieler": "keiner"}]}
        imports.import_auto(d, json.dumps(doc), dry=False)
        op = d["titles"][a]["opinion"]
        self.assertEqual((op["aktueller"], op["mehrspieler_quest"], op["deutsch"], op["umfang"]), ("pc", "lebendig", True, "Etwa acht Stunden."))
        self.assertNotIn("mehrspieler", op)                    # unbekannter Wert fällt weg
        self.assertEqual([x["key"] for x in titles.todo(d) if x["kind"] == "opinion"], [c])
        # nach mehr als einem Jahr (Erscheinen unbekannt, 0.11.50): der Mehrspieler-Titel kommt wieder, der
        # Einzelspieler-Titel nicht; neue zuerst
        d["titles"][a]["opinion"]["at"] = d["titles"][b]["opinion"]["at"] = "2025-06-01T00:00:00+00:00"
        ops = [x for x in titles.todo(d) if x["kind"] == "opinion"]
        self.assertEqual(sorted(x["key"] for x in ops), sorted([a, c]))
        self.assertTrue(next(x for x in ops if x["key"] == a)["old"])
        task = imports.opinion_task(d, "2026-11-03")
        self.assertLess(task.index("Sky Garden"), task.index("Harbor Heist"))
        self.assertIn(imports.OPINION_REVIEW, task)              # 0.11.52: die alte Meinung ist Ausgangspunkt
        self.assertIn('"stand": "2026-11-03",\n   "aktueller": "pc"', task)
        self.assertIn('"technik_quest": "72 Hz, scharf auf Quest 3."', task)
        for f in ("technik_quest", "aktueller", "mehrspieler_quest", "deutsch", "umfang"):
            self.assertIn(f, task)
        d["titles"][a]["opinion"]["at"] = "2026-01-01T00:00:00+00:00"
        r = library.row(a, d["titles"][a], hist={}, data=d)
        texts = [w["text"] for w in (library.where_buy(r) or {}).get("why", [])]
        self.assertIn("Recherche: Steam-Fassung aktueller", texts)
        self.assertIn("Recherche: Mehrspieler auf der Quest lebendiger", texts)

    def test_opinion_crossbuy_needs_evidence(self):
        """Crossbuy gilt nur im Meta Store: eine Begründung mit Steam, Crossplay oder der eigenen
        Zuordnung ist kein Beleg und fällt weg; Crossplay steht als eigenes Feld."""
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf")
        b, _ = titles.upsert(d, "Comet Chase")
        c, _ = titles.upsert(d, "Harbor Heist")
        doc = {"app": "vr-navigator-meinungen", "titles": [
            {"name": "Orbit Golf", "crossbuy": False, "crossbuy_grund": "Zwischen Meta und Steam nirgends bestätigt."},
            {"name": "Comet Chase", "crossbuy": False, "crossbuy_grund": "Laut deiner Zuordnung kein Crossbuy."},
            {"name": "Harbor Heist", "crossbuy": True, "crossbuy_grund": "Store-Seite nennt Quest und Rift.",
             "crossplay": True, "crossplay_grund": "Quest und PC in einer Lobby."}]}
        res = imports.import_auto(d, json.dumps(doc), dry=False)
        self.assertIn("Crossbuy ohne Beleg verworfen (2)", res["note"])
        self.assertNotIn("crossbuy", d["titles"][a]["opinion"])
        self.assertNotIn("crossbuy", d["titles"][b]["opinion"])
        o = d["titles"][c]["opinion"]
        self.assertEqual((o["crossbuy"], o["crossplay"], o["crossplay_grund"]), (True, True, "Quest und PC in einer Lobby."))
        self.assertNotIn("crossbuy_dropped", o)
        self.assertEqual(library.row(c, d["titles"][c])["crossbuy_src"], "Recherche")


# Erfundene Sammlung im Aufbau eines Playnite-Exports (alle Spiele, alle Läden)
COLLECTION = """\ufeffName,Sortiername,Kategorien,Spiel-ID,Schlagwörter,Features,Genres,Erscheinungsdatum,Hinzugefügt,Communitywertung,Expertenwertung,Nutzerwertung,Entwickler,Versteckt
Harbor Heist,,Steam,3000101,"co-op, heist","Multiplayer, Co-Operative, Supports Online Co-Op, 4 Players in Co-Op",Shooter,12.03.2019,01.02.2020 10:00:00,88,81,,Kite Works,False
Sofa Smash,,Epic,abc123def,"local multiplayer","Supports Couch Co-Op, Split Screen","Fighting, Arcade",2021,05.06.2025 12:00:00,74,,,Pillow Games,False
Quiet Garden,,,3000103,"relaxing, Puzzle",Single Player,"Puzzle, Indie",01.01.2023,01.01.2023 08:00:00,95,,,Moss Studio,False
Hidden Tower,,GOG,1207650001,"roguelike","",Role-playing (RPG),2018,,61,70,,,True
Fleet Night,,itch.io,,"","Supports LAN or System-Link Play, Massively Multiplayer Online (MMO)",Strategy,,,,,,,False
"""


class TestCollection(unittest.TestCase):
    def test_pc_launcher_variants_and_platform_specific_multiplayer(self):
        from app import igdb

        games = collection.parse("Name,Spiel-ID,Quelle,Plattformen,Features\n"
                                 "City Lines,3700101,Steam,PC,Local Multiplayer\n"
                                 "City Lines,880001,GOG,PC,\n"
                                 "City Lines,citylines,Nintendo,Switch,Local Multiplayer\n")
        hit = {"id": 175, "name": "City Lines", "game_modes": [{"name": "Co-operative"}],
               "multiplayer_modes": [{"platform": 130, "offlinemax": 4, "offlinecoop": True}]}
        app = {"success": True, "data": {"type": "game", "name": "City Lines", "categories": [{"id": 2}],
               "screenshots": [{"path_thumbnail": "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3700101/ss_test.jpg?t=1"}]}}
        games["steam:3700101"].update(steam=dict(prices.steam_details(json.dumps({"3700101": app}), "3700101"), ok=True),
                                     igdb=igdb.compact(hit))
        games["gog:880001"]["igdb"] = igdb.compact(hit, "PC")
        console = next(g for g in games.values() if g.get("system") == "Switch")
        console["igdb"] = igdb.compact(hit, "Switch")
        rows = {r["system"]: r for r in collection.view({"games": games})["games"]}
        self.assertEqual(len(collection.view({"games": games})["games"]), 2)
        self.assertEqual(set(rows["PC"]["stores"]), {"Steam", "GOG"})
        self.assertEqual(rows["PC"]["aliases"], ["gog:880001"])
        self.assertEqual({l["label"] for l in rows["PC"]["launcher_links"]}, {"Steam", "GOG (Suche)"})
        self.assertFalse(rows["PC"]["mp"])
        self.assertEqual(rows["PC"]["players"], 0)
        self.assertEqual(rows["PC"]["solo_src"], "Steam")
        self.assertTrue(rows["PC"]["screenshot"].endswith("/ss_test.jpg"))
        self.assertEqual(rows["Switch 2"]["players"], 4)
        self.assertFalse(igdb.mp_kinds(games["gog:880001"]["igdb"]))
        self.assertEqual(len(games), 3)
        games["gog:880001"]["igdb"]["id"] = 176
        self.assertEqual(len(collection.view({"games": games})["games"]), 3)

    def test_players_contradiction(self):
        """0.11.89: Mehrspieler laut einer Quelle und höchstens 1 Spieler laut einer anderen (DekuDeals, bei Retro Wikidata) ergibt keine 1,
        sondern „2+“ mit Widerspruch; die Höchstzahl ist nie kleiner als eine Art; der Filter „ab 2“ greift."""
        games = collection.parse("Name,Spiel-ID,Quelle,Plattformen,Features\n"
                                 "Brass Wall,3700201,Steam,PC,Local Multiplayer\n"
                                 "Far Bell,3700203,Steam,PC,Online Multiplayer\n"
                                 "Tall Reed,3700204,Steam,PC,Online Multiplayer\n"
                                 "Quiet Lamp,3700202,Steam,PC,\n")
        games["steam:3700201"]["deku"] = {"slug": "brass-wall", "players": {"offline": [1, 1]}}
        games["steam:3700202"]["deku"] = {"slug": "quiet-lamp", "players": {"offline": [1, 1]}}
        games["steam:3700203"]["deku"] = {"slug": "far-bell", "players": {"offline": [1, 1]}}
        games["steam:3700204"]["deku"] = {"slug": "tall-reed", "players": {"offline": [1, 2], "online": [2, 6]}}
        rows = {r["name"]: r for r in collection.view({"games": games})["games"]}
        # 0.11.90: „Offline: 1“ gilt für ein Gerät und widerspricht dem Online-Modus nicht; Zahlen behalten ihre Art
        f, t = rows["Far Bell"], rows["Tall Reed"]
        self.assertEqual((f["players"], f["pl_local"]), (0, {"n": 1, "src": "DekuDeals"}))
        self.assertNotIn("pl_doubt", f)
        self.assertEqual((t["players"], t["plm"]), (6, {"couch": [2, "DekuDeals"], "online": [6, "DekuDeals"]}))
        collection.merge_pcgw(t, {"page": True, "mp": ["online"], "pl": {"online": 6, "couch": 4}})
        self.assertEqual(t["plm"], {"couch": [4, "PCGamingWiki"], "online": [6, "DekuDeals, PCGamingWiki"]})
        b, q = rows["Brass Wall"], rows["Quiet Lamp"]
        self.assertIn("couch", b["mp"])
        self.assertEqual((b["players"], b["pl_src"], b["pl_doubt"]), (0, "", {"n": 1, "src": "DekuDeals"}))
        self.assertEqual((q["players"], q["pl_src"]), (1, "DekuDeals"))     # ohne Mehrspieler bleibt die 1
        self.assertNotIn("pl_doubt", q)
        self.assertEqual(server.pl_doubt({"games": list(rows.values())}), ["Brass Wall"])
        r = {"mp": ["multi", "coop"], "players": 2, "pl_src": "IGDB", "plm": {"online": [2, "IGDB"], "coop_on": [4, "IGDB"]}}
        collection.pl_check(r)
        self.assertEqual((r["players"], r["pl_src"]), (4, "IGDB"))
        self.assertNotIn("pl_doubt", r)
        v = betrieb.view(2, pl_doubt=["Brass Wall"])
        self.assertEqual(v["pl_doubt"], {"n": 1, "names": ["Brass Wall"]})
        self.assertEqual(v["level"], betrieb.view(2)["level"])           # nur zum Nachsehen, kein Hinweis

    def test_quellen_vergleich(self):
        """0.11.90: zählt je Angabe und Quelle Abweichungen und „allein dagegen“; auffällig erst ab genug Spielen."""
        from app import quellen

        def game(i, deku):
            return {"name": f"Moss Relay {i}", "system": "PC", "store": "Steam", "id": str(3700300 + i), "mp": ["multi", "online"],
                    "released": "2020-05-01", "steam": {"ok": True, "mp": ["multi", "online"], "year": "2021"},
                    "igdb": {"id": 900 + i, "modes": ["Multiplayer"], "on": 8, "year": "2020"},
                    "pcgw": {"page": True, "mp": ["online"], "pl": {"online": 8}},
                    "deku": {"slug": f"moss-{i}", "players": {"offline": [1, 1], "online": [2, deku]}, "released": "2015-01-01"}}
        games = {f"steam:{i}": game(i, 6 if i < 10 else 8) for i in range(30)}
        games["eshop:x"] = dict(game(99, 6), src="eshop")
        v = {a["k"]: {r["src"]: r for r in a["rows"]} for a in quellen.vergleich(games)}
        d = v["on"]["DekuDeals"]
        self.assertEqual((d["n"], d["ab"], d["basis"], d["allein"], d["pct"], d["auf"]), (30, 10, 30, 10, 33, True))
        self.assertEqual(len(d["names"]), 10)
        s = v["on"]["IGDB"]                        # weicht von DekuDeals ab, steht aber nicht allein
        self.assertEqual((s["ab"], s["allein"], s["auf"]), (10, 0, False))
        self.assertEqual((v["year"]["Steam"]["allein"], v["year"]["DekuDeals"]["allein"]), (0, 30))     # ein Jahr Abstand zählt nicht
        self.assertNotIn("off", v)                 # nur eine Quelle nennt sie: nichts zu vergleichen
        # „Offline: 1“ allein ist kein „nein“ zum Mehrspieler
        self.assertNotIn("DekuDeals", quellen.angaben({"deku": {"slug": "x", "players": {"offline": [1, 1]}}})["mp"])
        few = {k: games[k] for k in list(games)[:5]}
        self.assertFalse(any(r["auf"] for a in quellen.vergleich(few) for r in a["rows"]))
        self.assertEqual(quellen.vergleich({}), [])

    def test_mehrspieler_aus_der_zahl(self):
        """0.11.93: Eine Zahl ab 2 macht ein Spiel zum Mehrspieler, auch wenn IGDB nur Einzelspieler führt; Zahlen anderer Arten
        gehen nicht verloren; der Auftrag nimmt alle ohne Zahl, erst Widersprüche, dann VR, PC, Konsolen."""
        solo = {"id": 1, "modes": ["Single player"]}
        row = lambda **g: collection.row("k", dict({"name": "Paper Kite", "system": "SNES", "src": "retro"}, **g), {}, lambda *a: [], {})
        r = row(lr={"users": 2, "n": "Paper Kite"}, igdb=solo)
        self.assertEqual((r["mp"], r["players"], r["solo_alt"], r.get("solo_src")), (["multi"], 2, "IGDB", None))
        r = row(lr={"users": 1, "n": "Paper Kite"}, igdb=solo)
        self.assertEqual((r["mp"], r["solo_src"], r.get("solo_alt")), ([], "IGDB", None))
        r = row(system="PC", src="playnite", igdb={"id": 1, "off": 4, "modes": ["Multiplayer"]},
                deku={"slug": "x", "players": {"offline": [1, 2], "online": [1, 8]}})
        self.assertEqual((r["players"], r["pl_src"], r["plm"]), (8, "DekuDeals", {"couch": [4, "IGDB"], "online": [8, "DekuDeals"]}))
        # Einzelspieler laut Steam geht vor
        r = row(system="PC", src="playnite", store="Steam", id="3700501", steam={"ok": True, "solo": True, "mp": []},
                deku={"slug": "x", "players": {"offline": [1, 2]}})
        self.assertEqual((r["mp"], r["players"]), ([], 0))
        g = lambda k, **x: dict({"key": k, "name": k, "system": "PC", "mp": ["multi", "online"], "players": 0, "score": 50}, **x)
        rows = [g("a", system="SNES", score=99), g("b"), g("c", score=90), g("d", vr=True), g("e", pl_doubt={"n": 1, "src": "Playnite"}),
                g("f", players=4), g("h", kv={"max": 1}), g("i", mp=[])]
        todo = aufgaben.items("players", empty(), games=rows)
        self.assertEqual([x["name"] for x in todo], ["e", "d", "c", "b", "a"])
        self.assertEqual((todo[0]["bekannt"], todo[1]["bekannt"]), ("Online, ohne Zahl; Playnite: 1", "Online, ohne Zahl"))

    def test_launchbox(self):
        """0.11.99: LaunchBox-Datei hochladen, im Hintergrund lesen, Lücken füllen. Erfundene Datei im Aufbau von Metadata.xml."""
        from app import launchbox, quellen
        game = lambda i, n, p, y, m: (f"<Game><Name>{n}</Name><ReleaseDate>{y}-05-01T00:00:00+00:00</ReleaseDate><MaxPlayers>{m}</MaxPlayers>"
                                      f"<Cooperative>false</Cooperative><DatabaseID>{i}</DatabaseID><Platform>{p}</Platform></Game>")
        xml = ("<?xml version=\"1.0\" standalone=\"yes\"?><LaunchBox>" + "".join(game(*x) for x in (
            (1, "The Night Tram", "Super Nintendo Entertainment System", 1993, 4), (2, "Night Tram", "Windows", 1993, 2), (3, "Orbit Golf", "Windows", 2019, 8),
            (4, "Orbit Golf", "Windows", 2004, 2), (5, "Solo Kite", "Windows", 2020, 1), (6, "Iron Bell", "Windows", 2020, 16), (7, "Iron Bell", "MS-DOS", 2020, 4),
            (8, "Paper River", "Sega Genesis 32X", 1995, 2), (9, "Far Wall", "Windows", 2021, 6)))
            + "<GameAlternateName><AlternateName>Ferne Wand</AlternateName><DatabaseID>9</DatabaseID></GameAlternateName>"
              "<GameImage><DatabaseID>9</DatabaseID><FileName>x.jpg</FileName></GameImage></LaunchBox>").encode()
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("Files.xml", "<LaunchBox/>")
            z.writestr("Metadata.xml", xml)
        blob = blob.getvalue()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(store, "DATA_DIR", tmp):
            self.assertEqual(launchbox.laden(), {})
            launchbox.annehmen(io.BytesIO(blob), len(blob)).join(30)
            st = launchbox.stand()
            self.assertEqual((st["n"], st["running"], st["error"]), (9, False, ""))
            self.assertFalse(os.path.exists(os.path.join(tmp, launchbox.TEIL)))
            d = launchbox.laden()
            self.assertEqual(sorted(d["idx"]), ["PC", "SNES"])
            self.assertNotIn("solo kite", d["idx"]["PC"])                   # nur 1 Spieler: nichts zu füllen
            f = lambda name, year="", system="PC", **x: (launchbox.find(dict({"name": name, "system": system, "released": year}, **x), d) or {}).get("n")
            self.assertEqual((f("Orbit Golf", "2019"), f("Orbit Golf", "2003-11-02"), f("Orbit Golf", "2012"), f("Orbit Golf")), (8, 2, None, None))
            self.assertEqual((f("Iron Bell", "2020"), f("Ferne Wand"), f("Night Tram, The", "1994", "SNES")), (None, 6, 4))
            self.assertIsNone(f("Far Wall", system="PS5"))
            self.assertIsNone(launchbox.find({"name": "Wand", "system": "PC", "igdb": {"name": "Far Wall", "year": "2021"}}, d, fremd=True))
            # in der Zeile: füllt nur die Lücke, räumt den Widerspruch weg, bleibt ohne Art
            row = lambda **x: collection.row("k", dict({"name": "Far Wall", "system": "PC", "src": "playnite", "mp": ["multi", "online"], "released": "2021"}, **x),
                                             None, lambda *a: [], {}, d)
            r = row(players=1)
            self.assertEqual((r["players"], r["pl_src"], r.get("plm") or {}, r.get("pl_doubt")), (6, "LaunchBox", {}, None))
            r = row(igdb={"id": 1, "on": 4, "modes": ["Multiplayer"]})
            self.assertEqual((r["players"], r["pl_src"]), (4, "IGDB"))
            self.assertEqual(row(mp=[])["players"], 0)
            self.assertEqual(row(r_players={"v": "unklar"})["players"], 6)
            self.assertEqual(aufgaben.items("players", empty(), games=[dict(row(), key="k")]), [])
            a = quellen.angaben({"name": "Far Wall", "system": "PC", "src": "playnite", "igdb": {"id": 1, "off": 2, "on": 4}}, lbox=d)
            self.assertEqual((a["max"], a["mp"]["LaunchBox"], a["on"]), ({"IGDB": 4, "LaunchBox": 6}, True, {"IGDB": 4}))
            # falsche Dateien: Meldung, das alte Verzeichnis bleibt
            for falsch, teil in ((b"kein Archiv", "keine lesbare ZIP-Datei"), (blob[:-40], "keine lesbare ZIP-Datei")):
                launchbox.annehmen(io.BytesIO(falsch), len(falsch)).join(30)
                self.assertIn(teil, launchbox.stand()["error"])
                self.assertEqual(launchbox.stand()["n"], 9)
            with self.assertRaises(ValueError):
                launchbox.annehmen(io.BytesIO(blob[:50]), len(blob))        # Übertragung abgebrochen
            self.assertFalse(launchbox.stand()["running"])
            with self.assertRaises(ValueError):
                launchbox.annehmen(io.BytesIO(b""), launchbox.MAX_ZIP + 1)
            # über den Server: nur als application/zip
            srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                import http.client
                for typ, code in (("text/plain", 400), ("application/zip", 200)):
                    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=20)
                    c.request("POST", "/api/launchbox", body=blob, headers={"Content-Type": typ})
                    self.assertEqual(c.getresponse().status, code)
                    c.close()
                for t in [t for t in threading.enumerate() if t.name == "launchbox"]:
                    t.join(30)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_ohne_spielerzahl(self):
        """0.11.92: Mehrspieler ohne Zahl je Gruppe; Switch-Spiele aus dem eShopKompass und Einzelspieler zählen nicht."""
        from app import quellen
        mp = ["multi", "online"]
        rows = [{"system": "PC", "mp": mp, "players": 0}, {"system": "PC", "mp": mp, "players": 0, "players_r": {"v": "unklar"}},
                {"system": "PC", "mp": mp, "players": 4, "plm": {"couch": [4, "IGDB"]}}, {"system": "PC", "mp": mp, "players": 8, "plm": {"online": [8, "IGDB"]}},
                {"system": "PC", "mp": [], "players": 0}, {"system": "PC", "vr": True, "mp": mp, "players": 0},
                {"system": "VR", "mp": ["multi"], "players": 2}, {"system": "Switch 2", "kv": {"max": 1}, "mp": mp, "players": 0}]
        self.assertEqual(quellen.ohne_zahl(rows), [{"k": "VR", "mp": 2, "ohne": 1, "unklar": 0, "online": 1},
                                                   {"k": "PC ohne VR", "mp": 4, "ohne": 2, "unklar": 1, "online": 3}])
        rows = [{"system": "PC", "genres": ["Puzzle"], "year": "2020", "hours": 3, "mc": 80, "desc": "x"}, {"system": "PC", "genres": [], "score": 0},
                {"system": "SNES", "genres": ["Puzzle"]}, {"system": "Switch 2", "kv": {"max": 1}}]
        self.assertEqual(quellen.luecken(rows), {"groups": [["PC ohne VR", 2], ["Konsolen und Retro", 1]], "rows": [
            ["Genre", [1, 0]], ["Erscheinungsjahr", [1, 1]], ["Spielzeit", [1, 1]], ["Wertung", [0, 1]], ["Beschreibung", [1, 1]]]})

    def test_wish_dlc_parent_and_meta_pics(self):
        """0.11.49: DLC der PC-Wunschliste mit Hauptspiel über den Namen (auch „Spiel: … Edition“ in der Sammlung) und
        dessen Steam-Titelbild; VR-Wünsche ohne Steam-Bild bekommen die Bilder von IGDB."""
        shot = "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/3000777/ss_1.jpg"
        col = {"games": {"steam:3000777": {"name": "Harbor Heist: Anniversary Edition", "store": "Steam", "id": "3000777",
                                           "steam": {"screenshot": shot}},
                         "steam:3000778": {"name": "Lantern", "store": "Steam", "id": "3000778"}}}
        rows = [{"key": "dlc:harbor-heist-night-shift", "name": "Harbor Heist: Night Shift", "kind": "dlc"},
                {"key": "dlc:lantern-keepers-x", "name": "Lantern Keepers - Extra", "kind": "dlc"},
                {"key": "moon-rover", "name": "Moon Rover", "kind": ""},
                {"key": "dlc:moon-rover-soundtrack", "name": "Moon Rover Soundtrack", "kind": "dlc"}]
        from app import pcwish
        pcwish.dlc_parents(rows, col, {})
        self.assertEqual(rows[0]["of"], {"name": "Harbor Heist: Anniversary Edition", "in": "sammlung"})
        self.assertTrue(rows[0]["of_pic"].endswith("/apps/3000777/header.jpg"))
        self.assertNotIn("of", rows[1])            # „Lantern“ ist nicht „Lantern Keepers“
        self.assertEqual(rows[3]["of"], {"name": "Moon Rover", "in": "wunsch"})
        self.assertNotIn("of_pic", rows[3])
        inf = library.info({"name": "Quest Only", "igdb": {"id": 9, "img": {"c": "co1abc", "s": ["sc9xyz"]}}})
        self.assertEqual([(p["q"], p["k"], p["name"]) for p in inf["pics"]], [("IGDB", "szene", True), ("IGDB", "huelle", True)])
        self.assertNotIn("pics", library.info({"name": "Mit Steam", "steam_appid": "3000777",
                                               "sdet": {"app": "3000777", "ok": True, "screenshot": shot}, "igdb": {"id": 9, "img": {"c": "co1abc"}}}))

    def test_pictures_without_steam(self):
        """0.11.17: Bilder aus IGDB, libretro-thumbnails und GameTDB nur ohne belegtes Steam-Bild; Reihenfolge, Adressen,
        Ausweichadresse, Kennzeichnung bei Zuordnung über den Namen; VR-Titel ohne Steam bekommen keins."""
        from app import bilder, igdb, server
        ig = igdb.compact({"id": 11, "name": "Pixel Kart", "cover": {"image_id": "co1abc"},
                           "screenshots": [{"image_id": "sc9xyz"}, {"image_id": "../evil"}, {"image_id": "sc8uvw"}]}, "SNES")
        self.assertEqual(ig["img"], {"c": "co1abc", "s": ["sc9xyz", "sc8uvw"]})
        self.assertNotIn("img", igdb.compact({"id": 12, "name": "Ohne"}, "PC"))
        lr = bilder.libretro("Nintendo - Super Nintendo Entertainment System", "Pixel Kart: Turbo & Co (Europe)")
        self.assertEqual(lr["t"], "https://thumbnails.libretro.com/Nintendo%20-%20Super%20Nintendo%20Entertainment%20System/"
                                  "Named_Snaps/Pixel%20Kart_%20Turbo%20_%20Co%20%28Europe%29.png")
        self.assertIn("/Named_Titles/", lr["fb"])
        wii = bilder.gametdb("Wii", "RPKP01")
        self.assertEqual((wii["t"], wii["fb"]), ("https://art.gametdb.com/wii/cover/DE/RPKP01.png", "https://art.gametdb.com/wii/cover/EN/RPKP01.png"))
        ds = bilder.gametdb("DS", "APKE", via="name")
        self.assertEqual((ds["t"], ds["f"], ds.get("fb"), ds["name"]), ("https://art.gametdb.com/ds/cover/US/APKE.jpg",
                                                                         "https://art.gametdb.com/ds/coverM/US/APKE.jpg", None, True))
        self.assertIsNone(bilder.gametdb("PS3", "BLES01017"))
        self.assertIsNone(bilder.gametdb("Wii", "RP/P01"))
        store.save_json(collection.FILE, {"games": {
            "retro:snes:pixel kart": {"name": "Pixel Kart", "system": "SNES", "src": "retro", "lr": {"n": "Pixel Kart (Europe)"},
                                      "igdb": dict(ig, at="2026-12-01", v=igdb.V)},
            "name:wii:pixel party": {"name": "Pixel Party", "system": "Wii", "tdb": {"id": "RPKP01", "via": "id", "v": 1}},
            "steam:3000501": {"name": "Comet Hop", "store": "Steam", "id": "3000501", "igdb": dict(ig, id=13, at="2026-12-01", v=igdb.V),
                              "steam": {"ok": True, "name": "Comet Hop", "screenshot": "https://shared.fastly.steamstatic.com/a/ss.jpg"}},
            "gog:lantern": {"name": "Lantern Road", "store": "GOG", "id": "lantern", "igdb": dict(ig, id=14, img={"c": "co2def"}, at="2026-12-01", v=igdb.V)},
            "pcvr:meta-only": {"name": "Meta Only", "src": collection.PCVR, "igdb": dict(ig, id=15, at="2026-12-01", v=igdb.V)}}, "n": 5})
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        rk = rows["retro:snes:pixel kart"]
        self.assertEqual([(p["q"], p["k"]) for p in rk["pics"]], [("libretro", "szene"), ("IGDB", "szene"), ("IGDB", "szene"), ("IGDB", "huelle")])
        self.assertEqual(rk["pic"], rk["pics"][0])
        self.assertTrue(rk["pics"][1]["name"])          # Retro über den Namen bei IGDB
        self.assertEqual(rk["pics"][1]["t"], "https://images.igdb.com/igdb/image/upload/t_screenshot_med/sc9xyz.jpg")
        self.assertEqual(rows["name:wii:pixel party"]["pic"]["q"], "GameTDB")
        self.assertNotIn("pics", rows["name:wii:pixel party"])
        self.assertNotIn("pic", rows["steam:3000501"])   # Steam geht vor
        self.assertEqual(rows["gog:lantern"]["pic"]["k"], "huelle")
        # 0.11.49: auch VR-Titel ohne Steam bekommen die Bilder von IGDB (vorher bewusst ohne), über den Namen zugeordnet
        self.assertEqual((rows["pcvr:meta-only"]["pic"]["q"], rows["pcvr:meta-only"]["pic"]["name"]), ("IGDB", True))
        slim = server.slim(rk)
        self.assertNotIn("pics", slim)
        self.assertEqual((slim["pic"]["q"], slim["hd"]), ("libretro", 1))
        # 0.11.42: Ersatzbilder für Liste und Kacheln, falls das erste (libretro) nicht lädt
        self.assertEqual(slim["palt"][0]["t"], rk["pics"][1]["t"])
        self.assertLessEqual(len(slim["palt"]), server.PALT)
        self.assertNotIn("name", slim["palt"][0])

    def test_igdb_pictures_reread(self):
        """0.11.17: Einträge aus der Zeit vor den Bildern liest der Abgleich gebündelt über die IGDB-ID nach, ohne
        Namenssuche; Spielzeit bleibt; Einträge ohne Treffer gelten weiter als aktuell."""
        from app import igdb
        now = titles.now_iso()
        store.save_json(collection.FILE, {"games": {
            "name:ps2:star hop": {"name": "Star Hop", "system": "PS2", "igdb": {"id": 9, "name": "Star Hop", "hours": {"h": 5.0}, "at": now, "v": igdb.V_IMG}},
            # ab 0.11.46 einmal über die anderen Namen gesucht (alt), sonst stünde eine Namenssuche an
            "name:ps2:moth": {"name": "Moth", "system": "PS2", "igdb": {"none": True, "alt": True, "at": now, "v": igdb.V_IMG}},
            # 0.11.33: auch ältere Stände (hier 2) über die IGDB-ID statt über den Namen
            "name:pc:glass tower": {"name": "Glass Tower", "system": "PC", "igdb": {"id": 12, "name": "Glass Tower", "at": now, "v": 2}}}, "n": 3})
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            body = (data or b"").decode()
            calls.append((url, body))
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            if url.endswith("/games") and "where id = (" in body:
                return json.dumps([{"id": 9, "name": "Star Hop", "screenshots": [{"image_id": "sc1abc"}]},
                                   {"id": 12, "name": "Glass Tower", "cover": {"image_id": "co12ab"}}])
            return "[]"
        sources.fetch = fake
        sync._igdb(dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30), lambda m: None)
        self.assertFalse(any("search" in b or "name ~" in b for u, b in calls))
        g = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual((g["name:ps2:star hop"]["igdb"]["img"], g["name:ps2:star hop"]["igdb"]["v"]), ({"s": ["sc1abc"]}, igdb.V))
        self.assertEqual(g["name:ps2:star hop"]["igdb"]["hours"], {"h": 5.0})
        self.assertEqual(g["name:ps2:moth"]["igdb"]["v"], igdb.V_IMG)
        self.assertEqual((g["name:pc:glass tower"]["igdb"]["img"], g["name:pc:glass tower"]["igdb"]["v"]), ({"c": "co12ab"}, igdb.V))
        self.assertFalse(igdb.reread({"none": True, "v": 2}))

    def test_doubt_igdb_by_name_and_gog(self):
        """0.11.46: Spiele mit fremder Steam-ID suchen IGDB zusätzlich über den Namen (igdb_n, Bilder violett);
        GOG-Spiele bekommen Spielszenen über die Produktschnittstelle."""
        from app import bilder, igdb
        now = titles.now_iso()
        store.save_json(collection.FILE, {"games": {
            "steam:3700901": {"name": "Paper Lantern", "system": "PC", "store": "Steam", "id": "3700901", "store_guess": True,
                              "steam": {"ok": True, "name": "Völlig Anderes Spiel"},
                              "igdb": {"id": 5, "name": "Völlig Anderes Spiel", "img": {"c": "cowrong"}, "at": now, "v": igdb.V}},
            "gog:1207600001": {"name": "Moss Garden", "system": "PC", "store": "GOG", "id": "1207600001",
                               "igdb": {"none": True, "at": now, "v": igdb.V}}}, "n": 2})

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            body = (data or b"").decode()
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            if url.endswith("/games") and "Paper Lantern" in body:
                return json.dumps([{"id": 7, "name": "Paper Lantern", "screenshots": [{"image_id": "scright"}]}])
            if "api.gog.com/products/1207600001" in url:
                return json.dumps({"id": 1207600001, "images": {"background": "//images-4.gog-statics.com/bg1.jpg"},
                                   "screenshots": [{"image_id": "a1", "formatter_template_url": "https://images-1.gog-statics.com/a1_{formatter}.jpg"},
                                                   {"image_id": "x", "formatter_template_url": "https://example.org/x_{formatter}.jpg"}]})
            return "[]"
        sources.fetch = fake
        sync._igdb(dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30), lambda m: None)
        sync._gog(lambda m: None)
        col = store.load_json(collection.FILE, collection.EMPTY)
        g = col["games"]
        self.assertEqual((g["steam:3700901"]["igdb_n"]["id"], g["steam:3700901"]["igdb"]["id"]), (7, 5))
        self.assertEqual(g["gog:1207600001"]["gog"]["s"], [["https://images-1.gog-statics.com/a1_ggvgm.jpg", "https://images-1.gog-statics.com/a1_ggvgl_2x.jpg"]])
        rows = {r["key"]: r for r in collection.view(col)["games"]}
        r = rows["steam:3700901"]
        self.assertTrue(r["store_doubt"])
        self.assertEqual((r["pic"]["t"], r["pic"].get("name")), (bilder.IGDB_IMG + "t_screenshot_med/scright.jpg", True))
        self.assertEqual((rows["gog:1207600001"]["pic"]["q"], rows["gog:1207600001"]["pic"]["k"]), ("GOG", "szene"))
        self.assertTrue(sync.bildspeicher.erlaubt("https://images-1.gog-statics.com/a1_ggvgm.jpg"))
        self.assertEqual(bilder.parse_gog("kaputt"), {})
        self.assertEqual(bilder.parse_gog(json.dumps({"images": {"background": "//images.gog-statics.com/b.jpg"}})), {"bg": "https://images.gog-statics.com/b.jpg"})

    def test_duplicates_and_steam_head(self):
        """0.11.48: doppelte Einträge eines Spiels (& gegen and, Fassungszusatz, zwei Steam-IDs) werden eine Zeile, ein
        Remake mit eigener IGDB-ID nicht; Titelbild von Steam ist header.jpg."""
        from app import igdb, prices
        self.assertEqual(titles.same("Moon Rover & Friends: Complete"), titles.same("Moon Rover and Friends"))
        self.assertEqual(titles.same("Moon Rover GOTY Edition"), "moon rover")
        self.assertNotEqual(titles.same("Moon Rover Remastered"), "moon rover")
        row = lambda key, name, store, **kw: dict({"key": key, "name": name, "store": store, "guess": False, "system": "PC"}, **kw)
        groups = lambda rows: sorted(sorted(r["key"] for r in g) for g in collection._same_game(rows))
        # Fassung laut IGDB und dieselbe IGDB-ID: zusammen; Remake (eigene ID, keine Fassung): getrennt
        self.assertEqual(groups([row("a", "Moon Rover", "Steam", ig_id=1, year=2017), row("b", "Moon Rover Enhanced Edition", "Steam", ig_id=2, ig_vp=1, year=2025),
                                 row("c", "Moon Rover", "Epic", ig_id=1, year=2022)]), [["a", "b", "c"]])
        self.assertEqual(groups([row("a", "Moon Rover", "Steam", ig_id=1, year=2002), row("b", "Moon Rover Definitive Edition", "Steam", ig_id=3, year=2020)]), [["a"], ["b"]])
        # ohne IGDB: gleiches Jahr genügt auch im selben Laden, ein anderes Jahr trennt
        self.assertEqual(groups([row("a", "Moon Rover GOTY", "Steam", year=2010), row("b", "Moon Rover Game of the Year Edition", "Steam", ig_id=4, year=2010)]), [["a", "b"]])
        self.assertEqual(groups([row("a", "Moon Rover", "Steam", year=2010), row("b", "Moon Rover", "Steam", year=2014)]), [["a"], ["b"]])
        # gruppiert: eine Zeile, die mit belegtem Laden führt
        out = collection.group_pc([row("x:1", "Moon Rover", "Steam", guess=True, ig_id=1), row("x:2", "Moon Rover Enhanced Edition", "Steam", ig_id=2, ig_vp=1)])
        self.assertEqual([r["key"] for r in out], ["x:2"])
        self.assertEqual(igdb.compact({"id": 2, "name": "Moon Rover Enhanced Edition", "version_parent": 1})["vp"], 1)
        self.assertIn("version_parent", igdb.FIELDS)
        base = "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/123/"
        self.assertEqual(prices.steam_head(base + "ss_ab.600x338.jpg"), base + "header.jpg")
        self.assertEqual(prices.steam_head("https://images.igdb.com/x.jpg"), "")
        self.assertEqual(bildspeicher.wanted([{"screenshot": base + "ss_ab.600x338.jpg", "shots": [[base + "ss_ab.600x338.jpg", ""]]}])[:2],
                         [base + "header.jpg", base + "ss_ab.600x338.jpg"])

    def test_sgdb_cap_and_storage(self):
        """0.11.47: SteamGridDB nur für Spiele ganz ohne Bild und nur bei genau gleichem Namen (Bilder violett), höchstens
        sechs Bilder je Spiel, Speicherplatz der Bilder nach Quelle und Art."""
        from app import betrieb, bilder, bildspeicher, sgdb
        now = titles.now_iso()
        store.save_json(collection.FILE, {"games": {
            "itch:quiet-harbor": {"name": "Quiet Harbor", "system": "PC", "store": "itch", "id": "quiet-harbor", "released": "2021-05-02"},
            "itch:other-thing": {"name": "Other Thing", "system": "PC", "store": "itch", "id": "other-thing"},
            "epic:lantern": {"name": "Lantern Fields", "system": "PC", "store": "Epic", "id": "lantern",
                             "igdb": {"id": 9, "name": "Lantern Fields", "img": {"s": [f"scene{i}" for i in range(7)]}, "at": now, "v": 4}}}, "n": 3})
        asked = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            asked.append(url)
            self.assertEqual((headers or {}).get("Authorization"), "Bearer " + "k" * 32)
            if "/search/autocomplete/Quiet%20Harbor" in url:
                return json.dumps({"success": True, "data": [{"id": 41, "name": "Quiet Harbor", "release_date": 1262304000},
                                                             {"id": 42, "name": "Quiet Harbor", "release_date": 1620000000},
                                                             {"id": 43, "name": "Quiet Harbor 2"}]})
            if "/search/autocomplete/Other%20Thing" in url:
                return json.dumps({"success": True, "data": [{"id": 50, "name": "Other Thing Deluxe"}]})
            if "/grids/game/42" in url:
                return json.dumps({"success": True, "data": [{"url": "https://cdn2.steamgriddb.com/grid/a.png", "thumb": "https://cdn2.steamgriddb.com/thumb/a.jpg"}]})
            if "/heroes/game/42" in url:
                return json.dumps({"success": True, "data": [{"url": "https://example.org/h.png", "thumb": "https://example.org/h.jpg"}]})
            return json.dumps({"success": True, "data": []})
        sources.fetch = fake
        sync._sgdb(dict(sync.SETTINGS, sgdb_key="k" * 32), lambda m: None)
        self.assertFalse(any("Lantern" in u for u in asked))            # hat schon Bilder von IGDB
        g = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual(g["itch:quiet-harbor"]["sgdb"]["g"], ["https://cdn2.steamgriddb.com/thumb/a.jpg", "https://cdn2.steamgriddb.com/grid/a.png"])
        self.assertNotIn("h", g["itch:quiet-harbor"]["sgdb"])            # fremder Bildserver
        self.assertTrue(g["itch:other-thing"]["sgdb"]["none"])           # nur ähnlicher Name
        self.assertIsNone(sgdb.pick(json.dumps({"success": True, "data": [{"id": 1, "name": "A"}, {"id": 2, "name": "A"}]}), "A"))
        rows = {r["key"]: r for r in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        p = rows["itch:quiet-harbor"]["pic"]
        self.assertEqual((p["q"], p["k"], p["name"]), ("SteamGridDB", "titel", True))
        self.assertEqual(len(rows["epic:lantern"]["pics"]), bilder.MAX)
        self.assertEqual(bilder.MAX, 6)
        w = bildspeicher.wanted([{"pics": [{"t": f"https://images.igdb.com/igdb/image/upload/t_x/{i}.jpg"} for i in range(9)]}])
        self.assertEqual(len(w), bildspeicher.JE_SPIEL)
        self.assertTrue(bildspeicher.erlaubt("https://cdn2.steamgriddb.com/grid/a.png"))
        with self.assertRaises(ValueError):
            sync.save_settings({"sgdb_key": "kurz"})
        # Speicherplatz: ein gespeichertes Bild der Quelle SteamGridDB, eines, das keine Zeile mehr braucht
        bildspeicher.speichern("https://cdn2.steamgriddb.com/thumb/a.jpg", b"\xff\xd8\xff" + b"0" * 2000)
        bildspeicher.speichern("https://images.igdb.com/igdb/image/upload/t_x/alt.jpg", b"\xff\xd8\xff" + b"0" * 100)
        b = bildspeicher.belegung(list(rows.values()))
        self.assertEqual([(x["titel"], x["dateien"]) for x in b], [("SteamGridDB", 1), ("nicht mehr gebraucht", 1)])
        sp = betrieb.speicher(lambda: list(rows.values()), force=True)
        self.assertEqual(next(t for t in sp["teile"] if t["titel"] == "Bilder")["dateien"], 2)
        self.assertEqual(sp["gesamt"], sum(t["bytes"] for t in sp["teile"]))

    def test_media_movie_clip_and_versions(self):
        """0.11.13: Video der Steam-Seite (Gameplay vor Trailer, nur Dateien von Steam), eigener Clip mit Startzeit in
        eingaben.json, je Fassung; in der gemeinsamen Steam-/GOG-Zeile bleibt der Clip der GOG-Fassung als GOG erkennbar."""
        vid = "https://video.fastly.steamstatic.com/store_trailers/3700101/movie_max.mp4?t=1"
        d = {"movies": [{"id": 1, "name": "Launch Trailer", "highlight": True, "mp4": {"max": vid}},
                        {"id": 2, "name": "Co-op  Gameplay", "mp4": {"480": "https://example.org/fake.mp4"}, "webm": {"max": vid.replace(".mp4", ".webm")}}]}
        self.assertEqual(prices._steam_movie(d), {"name": "Co-op Gameplay", "url": vid.split("?")[0].replace(".mp4", ".webm"), "gp": True, "n": 2})
        self.assertEqual(prices._steam_movie({"movies": [{"name": "Teaser", "hls_h264": "https://x/a.m3u8"}]}),
                         {"name": "Teaser", "url": "", "gp": False, "n": 1})          # neuer Aufbau ohne Datei: Steam-Seite
        self.assertIsNone(prices._steam_movie({}))
        # 0.11.14: bis zu acht Spielszenen, kurz abgelegt; nur Bilder dieser App von Steam
        cdn = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3700101/"
        d["screenshots"] = [{"path_thumbnail": f"{cdn}ss_{n}.600x338.jpg?t=1", "path_full": f"{cdn}ss_{n}.1920x1080.jpg?t=1"} for n in range(10)] + \
            [{"path_thumbnail": "https://example.org/ss_x.jpg"}]
        packed = prices.pack_shots(prices._steam_shots(d, "3700101"))
        self.assertEqual((packed["base"], packed["f"][0]), (cdn, ["ss_0.600x338.jpg", "ss_0.1920x1080.jpg"]))
        self.assertEqual(len(prices.unpack_shots(packed)), prices.SHOTS_MAX)
        self.assertEqual(prices.unpack_shots(packed)[1][1], cdn + "ss_1.1920x1080.jpg")
        self.assertEqual(prices.unpack_shots(None), [])
        app = {"3700101": {"success": True, "data": dict(d, type="game", name="City Lines")}}
        self.assertTrue(prices.steam_details(json.dumps(app), "3700101")["movie"]["gp"])
        self.assertEqual(collection.clip("https://youtu.be/abc?t=1m35s", "0:40"), {"url": "https://youtu.be/abc?t=1m35s", "src": "YouTube", "start": 95, "len": 40})
        for bad in ("http://youtu.be/abc", "javascript:alert(1)", "https://user:pw@example.org/x"):
            with self.assertRaises(ValueError):
                collection.clip(bad)
        with self.assertRaises(ValueError):
            collection.clip("https://youtu.be/abc", "lang")
        store.DATA_DIR = tempfile.mkdtemp()
        col = json.loads(json.dumps(collection.EMPTY))
        col["games"].update(collection.parse("Name,Spiel-ID,Quelle,Plattformen\nCity Lines,3700101,Steam,PC\nCity Lines,880001,GOG,PC\n"))
        col["games"]["steam:3700101"]["steam"] = dict(prices.steam_details(json.dumps(app), "3700101"), ok=True)
        store.save_json(collection.FILE, col)
        c = store.load_json(collection.FILE, collection.EMPTY)
        eingaben.save(c, collection.set_clip(c, "gog:880001", "https://www.twitch.tv/videos/1?t=2m5s"))
        self.assertEqual(store.load_json(eingaben.FILE, {})["games"]["gog:880001"]["clip"]["start"], 125)
        c = store.load_json(collection.FILE, collection.EMPTY)
        row = next(r for r in collection.view(c)["games"] if r["name"] == "City Lines")
        self.assertEqual((row["key"], row["movie"]["name"], row["clip"]["store"], row["clip"]["src"]), ("steam:3700101", "Co-op Gameplay", "GOG", "Twitch"))
        self.assertEqual(len(row["shots"]), prices.SHOTS_MAX)
        self.assertTrue(row["screenshot"].endswith("/ss_0.600x338.jpg"))
        lean = server.slim(row)
        self.assertNotIn("shots", lean)        # kommt erst beim Aufklappen (/api/details)
        self.assertEqual(lean["hd"], 1)
        eingaben.save(c, collection.set_clip(c, "gog:880001", ""))
        self.assertNotIn("clip", store.load_json(collection.FILE, collection.EMPTY)["games"]["gog:880001"])
        with self.assertRaises(ValueError):
            collection.set_clip(c, "steam:404", "https://youtu.be/abc")

    def test_solo_requires_evidence_for_the_platform(self):
        from app import igdb, pcwish

        hit = {"id": 175, "game_modes": [{"name": "Single player"}, {"name": "Multiplayer"}],
               "multiplayer_modes": [{"platform": 130, "offlinemax": 4}]}
        foreign = igdb.compact(hit, "PC")
        solo = igdb.compact({"id": 176, "game_modes": [{"name": "Single player"}]}, "PC")
        for steam, ig, expected in (
            ({"ok": True}, {}, None),
            ({}, foreign, None),
            ({"ok": True}, solo, "IGDB"),
            ({"ok": True, "solo": True}, foreign, "Steam"),
        ):
            with self.subTest(steam=steam, ig=ig.get("id")):
                game = {"name": "Signal Garden", "system": "PC", "steam": steam, "igdb": ig}
                row = collection.view({"games": {"steam:3700901": game}})["games"][0]
                self.assertEqual(row.get("solo_src"), expected)
                self.assertEqual(pcwish.info(game).get("solo_src"), expected)
                self.assertEqual(library.info(dict(game, sdet=steam)).get("solo_src"), expected)

    def test_steam_proof(self):
        """0.11.52: eine vermutete Steam-ID gilt mit einer zweiten Angabe, nicht nur über den Namen; der Rest wird gefragt."""
        def g(steam, **kw):
            return dict({"name": "Quiet Garden", "system": "PC", "store": "Steam", "store_guess": True, "id": "3700910",
                         "steam": dict({"ok": True, "at": "2026-12-01"}, **steam)}, **kw)
        p = collection.steam_proof
        self.assertEqual(p(g({"name": "Quiet Garden"})), "Name")
        self.assertEqual(p(g({"name": "Stiller Hof"})), "")
        self.assertEqual(p(g({"name": "Stiller Hof"}), {"steam_play": {"3700910": {}}}), "Steam-Konto")
        self.assertEqual(p(g({"name": "Stiller Hof", "date": "12. Mai 2021"}, released="2021-05-11")), "Erscheinungstag")
        self.assertEqual(p(g({"name": "Stiller Hof", "date": "22. Mai 2021"}, released="2021-05-11")), "")
        self.assertEqual(p(g({"name": "Stiller Hof", "devs": ["Paper Moon Studio"]}, dev="Paper Moon")), "Entwickler")
        self.assertEqual(p(g({"name": "Garden of Echoes"})), "ähnlicher Name")
        self.assertEqual(p(g({"name": "Other Prologue"}, name="Lamp Prologue")), "")          # häufiges Wort belegt nichts
        col = {"games": {"steam:3700910": g({"name": "Stiller Hof"}, released="2021-05-11")}}
        self.assertEqual([(x["key"], x["steam"], x["year"]) for x in collection.steam_todo(col)], [("steam:3700910", "Stiller Hof", "2021")])
        self.assertTrue(collection.view(col)["games"][0]["store_doubt"])
        collection.settle_steam(col, "steam:3700910", True)
        self.assertEqual((collection.steam_todo(col), p(col["games"]["steam:3700910"])), ([], "deine Entscheidung"))
        self.assertNotIn("store_doubt", collection.view(col)["games"][0])
        collection.settle_steam(col, "steam:3700910", False)
        self.assertEqual(collection.steam_todo(col), [])
        self.assertTrue(collection.view(col)["games"][0]["store_doubt"])
        self.assertRaises(ValueError, collection.settle_steam, col, "steam:9", True)

    def test_itch_guess(self):
        """0.11.52: eine Nummer, die Steam nicht kennt und die nicht auf 0 endet, ist vermutlich eine von itch.io."""
        g = {"name": "Paper Lantern", "system": "PC", "store": "Steam", "store_guess": True, "id": "3700913", "steam": {"ok": False, "at": "2026-12-01"}}
        r = collection.view({"games": {"steam:3700913": g}})["games"][0]
        self.assertEqual((r["key"], r["store"], r["guess"], r["itch_guess"]), ("steam:3700913", "itch", True, True))
        self.assertEqual(r["launcher_links"][0]["label"], "itch (Suche)")
        self.assertEqual(g["store"], "Steam")             # gespeichert bleibt, was der Import ergab
        for kw in ({"id": "3700910"}, {"steam": {}}, {"store_guess": False}):
            self.assertFalse(collection.itch_guess(dict(g, **kw)))

    def test_steam_tags_as_genre(self):
        """0.11.52: Steam-Schlagwörter bestätigen Genres und füllen nur, wo keines steht. Ein bei Steam umbenanntes Spiel
        steht nicht noch einmal aus gg.deals in der Sammlung."""
        r = {"genres": ["Puzzle", "Abenteuer"], "gc": [], "srcs": ["Playnite"]}
        collection.merge_stag(r, ["Puzzle", "Horror"])
        self.assertEqual((r["genres"], r["gc"], r["srcs"]), (["Puzzle", "Abenteuer"], ["Puzzle"], ["Playnite", "Steam"]))
        r = {"genres": [], "srcs": ["Playnite"]}
        collection.merge_stag(r, ["Puzzle", "Horror", "Action", "Survival"])
        self.assertEqual(len(r["genres"]), 3)
        col = {"games": {"steam:3700920": {"name": "Harbor Heist", "system": "PC", "store": "Steam", "id": "3700920",
                                            "steam": {"ok": True, "name": "Night Dock", "at": "2026-12-01"}},
                         "gg:night-dock": {"name": "Night Dock", "system": "PC", "store": "Steam", "id": "night-dock", "src": collection.GGCOLL}}}
        self.assertEqual([x["key"] for x in collection.view(col)["games"]], ["steam:3700920"])

    def test_launcher_search_for_unconfirmed_and_non_steam_games(self):
        games = collection.parse("Name,Spiel-ID,Quelle\n"
                                 "Outer Field,1234,\n"
                                 "Lunar & Sky,external-id,Epic Games\n")
        rows = {r["name"]: r for r in collection.view({"games": games})["games"]}
        self.assertTrue(rows["Outer Field"]["guess"])
        self.assertEqual(rows["Outer Field"]["launcher_links"][0]["label"], "Steam (Suche)")
        self.assertIn("Lunar%20%26%20Sky", rows["Lunar & Sky"]["launcher_links"][0]["url"])
        guessed = games["steam:1234"]
        guessed.update(steam={"ok": True, "name": "City Lines"}, rev={"n": 300, "pct": 90})
        row = next(r for r in collection.view({"games": games})["games"] if r["key"] == "steam:1234")
        self.assertTrue(row["store_doubt"])
        self.assertIsNone(row["reviews"])
        self.assertEqual(row["launcher_links"][0]["label"], "Steam (Suche)")
        guessed["steam"]["name"] = "Outer Field"
        row = next(r for r in collection.view({"games": games})["games"] if r["key"] == "steam:1234")
        self.assertFalse(row["guess"])
        self.assertEqual(row["launcher_links"][0]["label"], "Steam")

    def test_group_pc_retains_different_launcher_player_modes(self):
        games = collection.parse("Name,Spiel-ID,Quelle,Features\n"
                                 "Moss Lantern,3700101,Steam,\n"
                                 "Moss Lantern,340001,GOG,Single Player\n")
        steam, gog = games["steam:3700101"], games["gog:340001"]
        steam["steam"] = {"ok": True, "name": "Moss Lantern"}
        row, = collection.view({"games": games})["games"]
        other, = row["launcher_players"]
        self.assertEqual((row["store"], other["store"], other["solo_src"]), ("Steam", "GOG", "Playnite"))
        self.assertNotIn("solo_src", row)
        steam["steam"]["solo"] = True
        row, = collection.view({"games": games})["games"]
        other, = row["launcher_players"]
        self.assertFalse(other["different"])
        gog["igdb"] = {"id": 51, "on": 8, "lan": True}
        row, = collection.view({"games": games})["games"]
        other, = row["launcher_players"]
        self.assertEqual((row["solo_src"], row["mp"], other["players"], other["plm"]["online"]),
                         ("Steam", [], 8, [8, "IGDB"]))
        self.assertIn("lan", other["mp"])
        self.assertTrue(other["different"])

    def test_playnite_solo_feature_is_a_fallback(self):
        games = collection.parse("Name,Spiel-ID,Quelle,Features,Tags\n"
                                 "Moss Lantern,340001,GOG,Single Player,\n"
                                 "Paper Night,340002,GOG,Einzelspieler,\n"
                                 'Bridge Crew,340003,GOG,"Single Player, Local Co-Op",\n'
                                 "Quiet Moon,340004,GOG,,Single Player\n")
        games["gog:340002"]["igdb"] = {"id": 51, "modes": ["Single player"]}
        rows = {r["name"]: r for r in collection.view({"games": games})["games"]}
        self.assertEqual(rows["Moss Lantern"]["solo_src"], "Playnite")
        self.assertEqual(rows["Paper Night"]["solo_src"], "IGDB")
        self.assertIn("couch", rows["Bridge Crew"]["mp"])
        self.assertNotIn("solo_src", rows["Bridge Crew"])
        self.assertNotIn("solo_src", rows["Quiet Moon"])
        # Bessere Mehrspielerdaten und ein aktualisierter Export können den Rückfall entkräften.
        games["gog:340001"]["igdb"] = {"id": 50, "on": 4}
        self.assertNotIn("solo_src", collection.view({"games": {"gog:340001": games["gog:340001"]}})["games"][0])
        col = {"games": games}
        pn(col, collection.parse("Name,Spiel-ID,Quelle,Features\nMoss Lantern,340001,GOG,\n"))
        self.assertNotIn("playnite_solo", col["games"]["gog:340001"])

    def test_parse(self):
        g = collection.parse(COLLECTION)
        self.assertEqual(sorted(g), ["epic:abc123def", "name:fleet night", "steam:3000101", "steam:3000103"])
        h = g["steam:3000101"]
        self.assertEqual(h["mp"], ["multi", "online", "coop"])
        self.assertEqual((h["players"], h["genres"], h["score"], h["score_src"], h["critic"]), (4, ["Shooter"], 88, "Community", 81))
        self.assertEqual((h["released"], h["added"], h["dev"], h["store_guess"]), ("2019-03-12", "2020-02-01", "Kite Works", False))
        self.assertNotIn("pub", h)                                 # Export ohne Spalte Publisher
        p = collection.parse("Name,Spiel-ID,Quelle,Entwickler,Publisher\nOrbit Golf,3000201,Steam,Kite Works,Paper Moon\n")
        self.assertEqual(p["steam:3000201"]["pub"], "Paper Moon")
        self.assertEqual(collection.view({"games": p})["games"][0]["pub"], "Paper Moon")
        s = g["epic:abc123def"]
        self.assertEqual(s["mp"], ["multi", "coop", "couch", "split"])
        self.assertEqual(s["players"], 0)                      # Splitscreen ohne Zahl: offen (bis 0.9.4 zwei)
        self.assertEqual(s["genres"], ["Kampfspiel", "Arcade"])
        q = g["steam:3000103"]
        self.assertTrue(q["store_guess"])                      # Zahl ohne Laden: vermutlich Steam
        self.assertEqual((q["mp"], q["players"], q["genres"]), ([], 0, ["Puzzle"]))
        f = g["name:fleet night"]                              # ohne Kennung: Schlüssel aus dem Namen
        self.assertEqual((f["store"], f["mp"], f["score"]), ("itch", ["multi", "online", "lan", "mmo"], None))
        # versteckte Spiele fehlen, Steam-ID im VR-Import sicher, wenn der Laden als Kategorie dasteht
        es = imports.parse_playnite("Name,Kategorien,Spiel-ID,Schlagwörter\nSky Garden,Steam,3000001,VR\n")
        self.assertEqual((es[0]["steam_appid"], es[0]["steam_sure"], es[0]["label"]), ("3000001", True, "Steam"))

    def test_systems(self):
        """Jedes Spiel mit System aus der Plattform-Spalte; PC, sobald ein PC dabei ist. Alte
        Dateien ohne System gelten als PC; ein neuer Import ersetzt nur seine Systeme."""
        so = collection.system_of
        self.assertEqual([so(["Sony PlayStation 4"]), so(["Sony PlayStation 2"]), so(["Sony PlayStation"]),
                          so(["Nintendo Game Boy Advance"]), so(["Nintendo Game Boy Color"]), so(["Nintendo Game Boy"]),
                          so(["Nintendo 3DS"]), so(["Nintendo DS"]), so(["Nintendo Super Nintendo Entertainment System"]),
                          so(["Nintendo Entertainment System"]), so(["Nintendo 64"]), so(["Nintendo GameCube"]),
                          so(["Nintendo Wii"]), so(["Nintendo Wii U"]), so(["Nintendo Virtual Boy"]), so(["Microsoft Xbox One"])],
                         ["PS4", "PS2", "PS1", "GBA", "GBC", "GB", "3DS", "DS", "SNES", "NES", "N64", "GameCube",
                          "Wii", "Wii U", "VB", "Xbox One"])
        self.assertEqual([so(["PC (Windows)", "Sony PlayStation 4"]), so([]), so(["Amiga"]), so([], "PlayStation", "PPSA00001_00")],
                         ["PC", "PC", "PC", "PS5"])
        text = ("Name,Spiel-ID,Quelle,Plattformen,Features\n"
                "Orbit Golf,3000040,Steam,PC (Windows),\n"
                "Orbit Golf,,,Sony PlayStation 4,\"Local Co-Op\"\n"
                "Pixel Kart,,,Nintendo Super Nintendo Entertainment System,\n"
                "Pixel Kart,,,Nintendo Super Nintendo Entertainment System,\n")
        stats = {}
        g = collection.parse(text, stats=stats)
        # 0.10.11: PlayStation bleibt draußen (kommt später aus dem ROM-Ordner), gezählt unter „ps“
        self.assertEqual(sorted(g), ["name:snes:pixel kart", "steam:3000040"])
        self.assertEqual((stats["systems"], stats["ps"]), ({"PC": 1, "SNES": 1}, 1))
        self.assertNotIn("system", g["steam:3000040"])        # PC bleibt wie in alten Dateien ohne Feld
        # ohne Laden und mit kleiner Zahl als Kennung: Steam vermutet, aber nur am PC
        self.assertEqual(collection.parse("Name,Spiel-ID,Plattformen\nDeep Dive,12345,Nintendo Switch\n")["name:switch:deep dive"]["store"], "")
        # alte Datei ohne System: alles PC; Reiter in der Reihenfolge PC, dann Konsolen
        old = {"games": {"steam:3000001": {"name": "Sky Garden", "store": "Steam", "id": "3000001"}}}
        self.assertEqual(collection.view(old)["games"][0]["system"], "PC")
        col = json.loads(json.dumps(old))
        pn(col, collection.parse("Name,Plattformen\nRetro Run,Nintendo Super Nintendo Entertainment System\n"))
        self.assertEqual(collection.view(col)["systems"], [["PC", 1], ["SNES", 1]])    # nur SNES dazu
        pn(col, g)                             # ab 0.11.53 löscht ein Export nichts, er markiert nur, was fehlt
        self.assertEqual(sorted(k for k, x in col["games"].items() if not x.get("pn_gone")), ["name:snes:pixel kart", "steam:3000040"])
        self.assertEqual(playnite.settle(col, "drop"), 2)
        self.assertEqual(sorted(col["games"]), ["name:snes:pixel kart", "steam:3000040"])
        # ein früherer Export mit PlayStation: fällt beim nächsten Abgleich weg, Retro-Einträge bleiben
        col["games"]["name:ps4:orbit golf"] = {"name": "Orbit Golf", "system": "PS4"}
        col["games"]["retro:ps1:star hop"] = {"name": "Star Hop", "system": "PS1", "src": "retro"}
        self.assertEqual(collection.drop_ps(col), 1)
        self.assertIn("retro:ps1:star hop", col["games"])

    def test_retro(self):
        """Retro-Liste: System aus Endung, sonst aus dem Ordner; Region und Sprache aus dem Namen;
        Archiv-Ordner, Spielstände und Beiwerk zählen nicht; ein Eintrag je Titel und System."""
        text = "\n".join([
            "ROMs/Nintendo - Game Boy/gb/Jump & Run/Moon Rover (Europe) (En,Fr,De).gb",
            "ROMs/Nintendo - Game Boy/gb/Jump & Run/Moon Rover (USA).gb",
            "ROMs/Nintendo - Game Boy/gb_zip/Moon Rover (Europe) (En,Fr,De).zip",
            "ROMs/Nintendo - Game Boy/gb/saves/Moon Rover (Europe).sav",
            "ROMs/Nintendo - Game Boy/gb/_Extras/Homebrew/Tiny Tennis (World) (Aftermarket) (Unl).gb",
            "ROMs/Nintendo - Super Nintendo Entertainment System/snes/Legend of Pixels, The (Germany).sfc",
            "ROMs/Nintendo - Super Nintendo Entertainment System/snes/Star Hop (Japan).sfc",
            "ROMs/Nintendo - Nintendo 3DS/3ds/Puzzle/0004000000ABC000 Comet Chase (CTR-P-ABCP) (v0) (E).standard.cia",
            "D:\\Spiele\\Retro\\PS1\\Harbor Heist (Europe) (Disc 1).chd",
            "D:\\Spiele\\Retro\\PS1\\Harbor Heist (Europe) (Disc 2).chd",
            "D:\\Spiele\\Retro\\Neu\\Comet Chase.iso",
            "ROMs/Spiele-Liste.xlsx"])
        self.assertTrue(retro.looks_like(text))
        self.assertFalse(retro.looks_like(PLAYNITE))
        self.assertEqual(imports.detect(SHEET), "sheet")
        games, st = retro.parse(text)
        self.assertEqual(sorted(games), ["retro:3ds:comet chase", "retro:gb:moon rover", "retro:gb:tiny tennis",
                                         "retro:ps1:harbor heist", "retro:snes:star hop", "retro:snes:the legend of pixels"])
        self.assertEqual((st["files"], st["archive"], st["save"], st["extra"], st["unknown"]), (8, 2, 0, 1, 1))    # saves/ zählt wie ein Archiv-Ordner
        self.assertEqual(retro.unknown_lines(text), ["Comet Chase.iso"])
        mr = games["retro:gb:moon rover"]
        self.assertEqual((mr["files"], mr["regions"], mr["langs"], mr["lang_guess"]), (2, ["Europe", "USA"], ["De", "En", "Fr"], False))
        lp = games["retro:snes:the legend of pixels"]
        self.assertEqual((lp["name"], lp["langs"], lp["lang_guess"]), ("The Legend of Pixels", ["De"], True))    # aus der Region: ≈
        self.assertEqual(games["retro:snes:star hop"]["langs"], ["Ja"])
        self.assertEqual(games["retro:gb:tiny tennis"]["flags"], ["homebrew"])
        cc = games["retro:3ds:comet chase"]
        self.assertEqual((cc["regions"], cc["tid"], cc["serial"]), (["Europe"], "0004000000ABC000", "CTR-P-ABCP"))
        self.assertEqual(games["retro:ps1:harbor heist"]["files"], 2)
        self.assertNotIn("Spiele", json.dumps(games))                  # keine Pfade in den Daten
        # Sammlung von 0.6.0: die erste PlayStation hieß „PS“, wird beim Einlesen zu PS1, ohne Doppel
        c0 = {"games": {"retro:ps:harbor heist": {"name": "Harbor Heist", "system": "PS", "src": retro.SRC, "info": {"x": 1}}}}
        retro.apply(c0, {k: g for k, g in games.items() if g["system"] == "PS1"}, dry=False)
        self.assertEqual(list(c0["games"]), ["retro:ps1:harbor heist"])
        self.assertEqual((c0["games"]["retro:ps1:harbor heist"]["system"], c0["games"]["retro:ps1:harbor heist"]["info"]), ("PS1", {"x": 1}))
        # CSV „System; Titel“
        g2, _ = retro.parse("System;Titel\nSNES;Star Hop (Japan)\nGame Boy Advance;Orbit Golf\n")
        self.assertEqual(sorted(g2), ["retro:gba:orbit golf", "retro:snes:star hop"])
        # Sammlung: Playnite und Retro nebeneinander; fehlt ein Spiel, wird es markiert statt gelöscht
        col = json.loads(json.dumps(collection.EMPTY))
        pn(col, collection.parse("Name,Plattformen\nStar Hop,Nintendo Super Nintendo Entertainment System\n"))
        self.assertEqual(retro.apply(col, games, dry=True), (6, []))
        self.assertEqual(retro.apply(col, games, dry=False)[0], 6)
        self.assertEqual(len(col["games"]), 7)                         # Playnite-Eintrag bleibt eigener Eintrag
        pn(col, collection.parse("Name,Plattformen\nOther Game,Nintendo Super Nintendo Entertainment System\n"))
        self.assertIn("retro:snes:star hop", col["games"])             # Playnite-Import lässt Retro stehen
        less, _ = retro.parse("\n".join(text.splitlines()[5:]))       # ohne die Game-Boy-Zeilen
        self.assertEqual(retro.apply(col, less, dry=True), (0, []))    # GB fehlt ganz: kein System der Liste
        fewer = {k: v for k, v in games.items() if k != "retro:snes:star hop"}
        self.assertEqual(retro.apply(col, fewer, dry=False), (0, ["Star Hop"]))
        self.assertEqual(retro.gone(col), [("Star Hop", "SNES")])
        v = {r["key"]: r for r in collection.view(col)["games"]}
        self.assertTrue(v["retro:snes:star hop"]["gone"])
        self.assertEqual(v["retro:gb:moon rover"]["files"], 2)
        fresh = lambda: {k: v for k, v in retro.parse(text)[0].items() if k != "retro:snes:star hop"}
        retro.apply(col, retro.parse(text)[0], dry=False)              # taucht wieder auf: Marke fällt weg
        self.assertFalse(retro.gone(col))
        retro.apply(col, fresh(), dry=False)
        self.assertEqual(retro.settle(col, "keep"), 1)                 # behalten: Spiel bleibt, Marke weg
        self.assertFalse(retro.gone(col))
        self.assertIn("retro:snes:star hop", col["games"])
        retro.apply(col, fresh(), dry=False)
        self.assertEqual(retro.settle(col, "drop"), 1)
        self.assertNotIn("retro:snes:star hop", col["games"])

    def test_retro_languages(self):
        """Gab es eine Fassung mit Deutsch? Fassungen eines Spiels über Produktcode (AMRE/AMRD),
        Retool-Gruppe oder gleichen Namen; Beta-Fassungen zählen nicht."""
        idx = retro.build_index(RETRO_DAT, RETRO_RETOOL)
        self.assertEqual(len(idx["rel"]), 7)
        g = lambda name, langs: {"name": name, "langs": langs}
        self.assertEqual(retro.match(g("Moon Rover", ["En"]), idx),
                         {"st": "missing", "alt": "Mondfahrer (Germany)", "guess": True, "via": "code"})
        self.assertEqual(retro.match(g("Star Hop", ["En"]), idx),
                         {"st": "missing", "alt": "Sternhuepfer (Europe) (En,Fr,De)", "guess": False, "via": "retool"})
        self.assertEqual(retro.match(g("The Legend of Pixels", ["En"]), idx)["via"], "name")
        self.assertEqual(retro.match(g("Pixel Kart", ["En"]), idx), {"st": "none"})
        self.assertEqual(retro.match(g("Mondfahrer", ["De"]), idx), {"st": "have"})
        self.assertEqual(retro.match(g("Comet Chase", ["En"]), idx), {"st": "unknown"})
        # ohne Retool-Liste bleibt die Umbenennung unerkannt
        self.assertEqual(retro.match(g("Star Hop", ["En"]), retro.build_index(RETRO_DAT))["st"], "none")
        self.assertTrue(retro.urls("GBA")[1].endswith("Game%20Boy%20Advance%20%28No-Intro%29.json"))
        self.assertIn("/metadat/redump/", retro.urls("PS1")[0])
        self.assertIsNone(retro.urls("Wii U"))
        col = {"games": {}}
        retro.apply(col, retro.parse("GBA/Moon Rover (USA).gba\nGBA/Pixel Kart (USA, Europe).gba\n3DS/Comet Chase (E).cia\n")[0], dry=False)
        self.assertEqual(retro.mark_languages(col, {"GBA": idx}), {"missing": 1, "none": 1})
        v = {r["name"]: r for r in collection.view(col)["games"]}
        self.assertEqual(v["Moon Rover"]["de"]["alt"], "Mondfahrer (Germany)")
        self.assertIsNone(v["Comet Chase"]["de"])

    def test_retro_disc_ids(self):
        """0.8.16: GameCube und Wii über die Spiel-ID („[RMRP01]“, auch nur im Ordnernamen), PlayStation über die
        Seriennummer; die Fassungsliste von Redump nennt sie im Feld serial."""
        dat = ('game (\n\tname "Moon Rover (Europe) (En,Fr,De)"\n\tserial "RVL-RMRP-EUR-B0"\n)\n'
               'game (\n\tname "Moon Rover (USA)"\n\tserial "RVL-RMRE-USA"\n)\n'
               'game (\n\tname "Comet Chase (Germany)"\n\tserial "DL-DOL-GCCD-NOE"\n)\n'
               'game (\n\tname "Harbor Heist (Germany)"\n\tserial "SLES-02376"\n)\n'
               'game (\n\tname "Harbor Heist (Europe)"\n\tserial "SLES-02375"\n)\n')
        idx = retro.build_index(dat)
        sy, a = retro.classify("Wii/wbfs/Mondfahrer [RMRE01]/RMRE01.wbfs")
        self.assertEqual((sy, a["title"], a["serial"], a["regions"]), ("Wii", "Mondfahrer", "ID-RMRE", ["USA"]))
        g = dict(a, name=a["title"])
        self.assertEqual(retro.match(g, idx), {"st": "missing", "alt": "Moon Rover (Europe) (En,Fr,De)", "guess": False, "via": "code",
                                               "langs": ["En"], "rel": "Moon Rover (USA)"})
        sy, b = retro.classify("GC/Comet Chase [GCCD01].iso")
        self.assertEqual(retro.match(dict(b, name=b["title"]), idx)["st"], "have")
        sy, c = retro.classify("PS1/Harbor Heist (Europe) [SLES_023.75].chd")
        self.assertEqual((sy, c["serial"]), ("PS1", "SLES-02375"))
        self.assertEqual(retro.match(dict(c, name=c["title"]), idx)["st"], "missing")      # andere Nummer, kein Deutsch
        self.assertEqual(retro.classify("Wii/RMRD01.wbfs"), (None, "unknown"))
        self.assertEqual(retro.classify("GC/Spiele/SPIDER.iso")[1]["title"], "SPIDER")

    def test_retro_3ds_and_near(self):
        """3DS (0.8.4): Fassung über den Produktcode im Dateinamen, Sprachen dann laut No-Intro; Gruppe über den
        Code auch bei anderem Titel. Ähnliche Namen nur als Vorschlag, bestätigt gilt der Titel der Liste."""
        dat = ('game (\n\tname "Moon Rover 3D (Europe) (En,Fr,De)"\n\trom ( name "Moon Rover 3D (Europe) (En,Fr,De).3ds" serial "CTR-P-AMQP" )\n)\n'
               'game (\n\tname "Moon Rover 3D (USA)"\n\trom ( name "Moon Rover 3D (USA).3ds" serial "CTR-P-AMQE" )\n)\n'
               'game (\n\tname "Pixel Garden Deluxe (Europe) (En,Fr,De)"\n\trom ( name "Pixel Garden Deluxe (Europe) (En,Fr,De).3ds" serial "CTR-P-BPGP" )\n)\n')
        digital = 'game (\n\tname "Tiny Tennis Tour (Europe) (eShop)"\n\trom ( name "Tiny Tennis Tour (Europe) (eShop).3ds" serial "CTR-N-JTTP" )\n)\n'
        idx = retro.build_index(dat + "\n" + digital)
        col = {"games": {}}
        retro.apply(col, retro.parse("3DS/0004000000AB1200 Moon Rover 3D (CTR-P-AMQP) (v0) (E).standard.cia\n"
                                     "3DS/0004000000AB1300 Mondrover (CTR-P-AMQE) (v0) (U).cia\n"
                                     "3DS/Pixel Garden (E).3ds\n3DS/Comet Chase (E).3ds\n")[0], dry=False)
        games = col["games"]
        self.assertEqual(games["retro:3ds:moon rover 3d"]["serial"], "CTR-P-AMQP")
        retro.mark_languages(col, {"3DS": idx})
        self.assertEqual(games["retro:3ds:moon rover 3d"]["de"]["st"], "have")
        self.assertEqual(games["retro:3ds:moon rover 3d"]["de"]["langs"], ["De", "En", "Fr"])
        # 0.8.16: die genau genannte Fassung zählt auch ohne Sprachangabe in der Liste (dann die Sprache ihrer Region)
        self.assertEqual(games["retro:3ds:mondrover"]["de"], {"st": "missing", "alt": "Moon Rover 3D (Europe) (En,Fr,De)", "guess": False, "via": "code",
                                                            "langs": ["En"], "rel": "Moon Rover 3D (USA)"})
        self.assertEqual(games["retro:3ds:pixel garden"]["de"], {"st": "unknown", "near": "Pixel Garden Deluxe"})
        self.assertNotIn("near", games["retro:3ds:comet chase"]["de"])
        v = {r["name"]: r for r in collection.view(col)["games"]}
        self.assertEqual((v["Moon Rover 3D"]["langs"], v["Moon Rover 3D"]["lang_guess"]), (["De", "En", "Fr"], False))
        self.assertEqual([x["near"] for x in retro.near_list(col)], ["Pixel Garden Deluxe"])
        # bestätigen: der Titel der Liste gilt, der Vorschlag ist weg; ablehnen: kommt nicht wieder
        g = retro.settle_near(col, "retro:3ds:pixel garden", True, idx)
        self.assertEqual(g["de"]["st"], "have" if "De" in g["langs"] else "missing")
        self.assertEqual(retro.near_list(col), [])
        col2 = {"games": {"retro:3ds:pixel": {"name": "Pixel Garden", "system": "3DS", "src": "retro", "langs": ["En"],
                                              "de": {"st": "unknown", "near": "Pixel Garden Deluxe"}}}}
        retro.settle_near(col2, "retro:3ds:pixel", False, idx)
        self.assertEqual(col2["games"]["retro:3ds:pixel"]["de"], {"st": "unknown"})
        # Liste der Download-Titel beim 3DS
        self.assertIn("Nintendo%203DS%20%28Digital%29.dat", retro.extra_urls("3DS")[0])
        self.assertIn("Nintendo%20DSi.dat", retro.extra_urls("DS")[0])

    def test_retro_dsiware_and_names(self):
        """0.8.6: DSiWare-Liste mit Dateinamen „00000000“ (der Name des Spiels gilt), Titel ohne Leerzeichen gleich,
        ähnliche Namen nur bei gleichen Zahlen (römisch wie arabisch)."""
        dat = ('game (\n\tname "Moon Rover (Europe) (En,Fr,De)"\n\tserial "KMRP"\n'
               '\trom ( name "00000000" size 1 crc 00000001 serial "KMRP" )\n)\n'
               'game (\n\tname "Mega Comet Zero (USA, Europe)"\n\trom ( name "Mega Comet Zero (USA, Europe).nds" size 1 )\n)\n'
               'game (\n\tname "Mega Comet Zero 2 (Europe)"\n\trom ( name "Mega Comet Zero 2 (Europe).nds" size 1 )\n)\n'
               'game (\n\tname "Pixel Garden (Europe)"\n\trom ( name "Pixel Garden (Europe).nds" size 1 )\n)\n'
               'game (\n\tname "Star Hop IV - Heimweg (Europe) (De)"\n\trom ( name "Star Hop IV - Heimweg (Europe) (De).nds" size 1 )\n)\n')
        idx = retro.build_index(dat)
        self.assertEqual(len(idx["rel"]), 5)
        self.assertNotIn("00000000", idx["grp"])
        g = lambda n: {"name": n, "langs": ["En"], "lang_guess": False}
        self.assertEqual(retro.match(g("Moon Rover"), idx)["st"], "missing")
        self.assertEqual(retro.match(g("MegaComet Zero"), idx)["st"], "none")                 # ohne Leerzeichen gleich
        self.assertEqual(retro.match(g("Pixel Garden 2"), idx), {"st": "unknown"})            # andere Zahl, kein Vorschlag
        self.assertEqual(retro.match(g("Mega Comet Zero 3"), idx), {"st": "unknown"})
        self.assertEqual(retro.match(g("Star Hop 4 Heimweg"), idx)["near"], "Star Hop IV - Heimweg")
        self.assertEqual(retro.extra_urls("GBA"), [])

    def test_vr_links(self):
        """0.11.25: der Server verbindet VR-Titel und Spiel der Sammlung PC (gleiche Steam-ID, aus dem VR-Titel
        entstanden, gleicher Name ohne widersprechende Steam-ID); Varianten bleiben getrennt, Trennen bleibt."""
        store.DATA_DIR = tempfile.mkdtemp()
        d = empty()
        a, _ = titles.upsert(d, "Anders Benannt", steam_appid="3400001")     # gleiche Steam-ID, anderer Name
        b, _ = titles.upsert(d, "Lantern Keepers")                          # nur Meta, gleicher Name
        c, _ = titles.upsert(d, "Sky Diver VR", steam_appid="3400009")      # Variante: eigene ID
        e, _ = titles.upsert(d, "Quiet Harbor", steam_appid="3400010")      # gleicher Name, andere ID
        f, _ = titles.upsert(d, "Comet Chase", steam_appid="3400011")
        d["titles"][f]["owned"] = {"pc": {"src": "steam", "label": "Steam"}}
        col = {"games": {
            "steam:3400001": {"name": "Ganz Anders", "store": "Steam", "id": "3400001"},
            "steam:3400002": {"name": "Lantern Keepers", "store": "Steam", "id": "3400002"},
            "steam:3400003": {"name": "Sky Diver", "store": "Steam", "id": "3400003"},
            "steam:3400004": {"name": "Quiet Harbor", "store": "Steam", "id": "3400004"}}}
        v = collection.view(col, d)
        self.assertEqual(v["vr_link"], {a: "steam:3400001", b: "steam:3400002", f: "pcvr:" + f})
        rows = {r["key"]: r for r in v["games"]}
        self.assertEqual((rows["steam:3400001"]["vr_of"], rows["steam:3400002"]["vr_of"]), (a, b))
        self.assertNotIn("vr_of", rows["steam:3400003"])
        # 0.11.29: Lücken des Spiels füllen die Spielinfos des VR-Titels (Recherche), die Zeile der Sammlung gilt sonst
        d["titles"][b]["opinion"] = {"spieler_online": 4}
        d["titles"][b]["sdet"] = {"ok": True, "app": "", "at": "2026-12-15T10:00:00Z", "genres": ["Puzzle"], "year": "2021"}
        col["games"]["steam:3400002"]["igdb"] = {"v": 0}
        v = collection.view(col, d)
        r2 = {r["key"]: r for r in v["games"]}["steam:3400002"]
        self.assertEqual(r2["plm"].get("online"), [4, "Recherche"])
        self.assertIn("VR-Titel", r2["srcs"])
        # eine einzelne Zeile nach einer Entscheidung sieht genauso aus, mit den Verbindungen aus der Ansicht
        one = collection.rows(col, d, ["steam:3400002"], links=v["vr_link"])["steam:3400002"]
        self.assertEqual(one, r2)
        self.assertEqual(collection.rows(col, d, ["steam:3400002"])["steam:3400002"], r2)
        col["games"]["steam:3400002"].pop("igdb")
        d["titles"][b].pop("opinion")
        d["titles"][b].pop("sdet")
        v = collection.view(col, d)
        # Mein Stand zieht ans Spiel; hat das Spiel schon einen, gilt seiner
        marks = {"vr:" + a: {"s": "done"}, "vr:" + b: {"fav": True}, "steam:3400002": {"s": "backlog"}, "vr:" + c: {"s": "started"}}
        self.assertEqual(collection.merge_marks(marks, v), 2)
        self.assertEqual(marks, {"steam:3400001": {"s": "done"}, "steam:3400002": {"s": "backlog"}, "vr:" + c: {"s": "started"}})
        self.assertEqual(collection.merge_marks(marks, v), 0)
        # ab 0.11.27: ein Paket hieß früher „pcvr:<Titel>“ und heißt jetzt „vr:<Titel>“, sein Stand zieht mit
        pk = {"vr_link": {c: "vr:" + c}, "games": []}
        marks = {"pcvr:" + c: {"s": "done"}}
        self.assertEqual(collection.merge_marks(marks, pk), 1)
        self.assertEqual(marks, {"vr:" + c: {"s": "done"}})
        # Trennen gilt dauerhaft, wieder verbinden hebt es auf
        self.assertEqual(collection.settle_vr(col, "steam:3400002", b, False), ["steam:3400002"])
        v = collection.view(col, d)
        self.assertNotIn(b, v["vr_link"])
        self.assertEqual({r["key"]: r for r in v["games"]}["steam:3400002"]["vr_no"], [b])
        collection.settle_vr(col, "steam:3400002", b, True)
        self.assertNotIn("vr_no", col["games"]["steam:3400002"])
        self.assertIn(b, collection.view(col, d)["vr_link"])
        with self.assertRaises(ValueError):
            collection.settle_vr(col, "steam:9", b, False)
        self.assertIn("vr_no", eingaben.FIELDS)
        # 0.11.27: Klammer am Ende zählt nicht („(PCVR)“), ein „VR“ im Namen schon (Variante); doppelte Einträge der
        # gg.deals-Sammlung fallen auch über ihre Kennung weg, wenn ein VR-Titel so heißt und schon dasteht
        g, _ = titles.upsert(d, "Star Hop (PCVR)", steam_appid="3400020")
        h, _ = titles.upsert(d, "Moon Rover VR", steam_appid="3400021")
        i, _ = titles.upsert(d, "Glass Tower VR", steam_appid="3400022")
        d["titles"][i]["owned"] = {"pc": {"src": "steam", "label": "Steam"}}
        col["games"].update({"gg:star-hop": {"name": "Star Hop", "store": "Steam", "id": "star-hop", "src": "ggcoll"},
                             "steam:3400030": {"name": "Moon Rover", "store": "Steam", "id": "3400030"},
                             "gg:glass-tower-vr": {"name": "Glass Tower", "store": "Steam", "id": "glass-tower-vr", "src": "ggcoll"}})
        v = collection.view(col, d)
        rows = {r["key"]: r for r in v["games"]}
        self.assertEqual(v["vr_link"].get(g), "gg:star-hop")
        self.assertNotIn(h, v["vr_link"])
        self.assertFalse(rows["steam:3400030"].get("vr"))           # die Flachbild-Fassung trägt kein „VR“
        self.assertNotIn("gg:glass-tower-vr", rows)                   # doppelt zu „Glass Tower VR“ aus dem VR-Titel
        self.assertEqual(v["vr_link"].get(i), "pcvr:" + i)

    def test_share_fetched(self):
        """0.11.26: VR-Titel und Spiel der Sammlung mit derselben Steam-ID teilen Steam-Details, IGDB und Spieler."""
        from app import igdb
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf", steam_appid="3600001")
        b, _ = titles.upsert(d, "Star Hop", steam_appid="3600002")
        det = dict(prices.steam_details(json.dumps({"3600001": {"success": True, "data": {"type": "game", "name": "Orbit Golf"}}}), "3600001"), ok=True)
        new, old = "2026-12-15T10:00:00Z", "2026-01-01T00:00:00Z"
        d["titles"][a].update(sdet=dict(det, at=new, app="3600001"), play={"now": 42, "at": new, "days": []})
        ig = dict(igdb.compact({"id": 77, "name": "Star Hop"}, "PC"), at=new, v=igdb.V)
        col = {"games": {"steam:3600001": {"name": "Orbit Golf", "store": "Steam", "id": "3600001", "steam": dict(det, at=old)},
                         "steam:3600002": {"name": "Star Hop", "store": "Steam", "id": "3600002", "igdb": ig},
                         "gog:9": {"name": "Orbit Golf", "store": "GOG", "id": "3600001"}}}
        n = collection.share(col, d, "2026-12-01", "2026-12-01", "2026-12-15")
        g1, g2 = col["games"]["steam:3600001"], col["games"]["steam:3600002"]
        self.assertEqual((g1["steam"]["at"], "app" in g1["steam"]), (new, False))
        self.assertEqual(g1["play"], {"now": 42, "at": new})
        self.assertEqual((d["titles"][b]["igdb"]["id"], d["titles"][b]["igdb"]["app"]), (77, "3600002"))
        self.assertNotIn("steam", col["games"]["gog:9"])        # anderer Launcher: keine Steam-Fassung
        self.assertEqual(n, 3)
        self.assertEqual(collection.share(col, d, "2026-12-01", "2026-12-01", "2026-12-15"), 0)
        # Veraltetes oder „nicht gefunden“ wird nicht weitergegeben
        d["titles"][b]["igdb"] = {"none": True, "at": new, "v": igdb.V}
        col["games"]["steam:3600002"].pop("igdb")
        self.assertEqual(collection.share(col, d, "2026-12-01", "2026-12-01", "2026-12-16"), 0)
        # 0.11.28: wer abruft: die Sammlung für Spiele bei Steam (nicht vermutet), sonst der VR-Titel
        col["games"]["steam:3600003"] = {"name": "Glass Tower", "store": "Steam", "id": "3600003", "store_guess": True}
        self.assertEqual(collection.steam_fetched(col), {"3600001", "3600002"})
        # ein Spiel nur auf der Quest (ohne Steam-ID) bekommt IGDB vom Titel, aus dem es entstand
        e, _ = titles.upsert(d, "Moon Rover")
        d["titles"][e]["igdb"] = dict(igdb.compact({"id": 88, "name": "Moon Rover"}, "PC"), at=new, v=igdb.V)
        col["games"]["vr:" + e] = {"name": "Moon Rover", "system": "VR", "src": collection.VRONLY, "store": "Meta", "id": "", "from_vr": e}
        self.assertEqual(collection.share(col, d, "2026-12-01", "2026-12-01", "2026-12-16"), 1)
        self.assertEqual(col["games"]["vr:" + e]["igdb"]["id"], 88)

    def test_pc_wish_bought(self):
        """0.11.36: ein gekaufter PC-Wunsch bringt Steam-Details und IGDB in die Sammlung mit, auch nachdem er von der
        PC-Wunschliste fiel (pcwish.keep_gone, `weg`); nichts wird dafür neu abgerufen."""
        from app import igdb, pcwish
        store.DATA_DIR = tempfile.mkdtemp()
        new, old = "2026-12-15T10:00:00Z", "2026-01-01T00:00:00Z"
        det = dict(prices.steam_details(json.dumps({"3700001": {"success": True, "data": {"type": "game", "name": "Lantern Bay"}}}), "3700001"), ok=True, at=new)
        ig = dict(igdb.compact({"id": 91, "name": "Lantern Bay"}, "PC"), at=new, v=igdb.V)
        store.save_json(pcwish.FILE, {"items": {
            "lantern-bay": {"name": "Lantern Bay", "appid": "3700001", "steam": det, "igdb": ig},
            "dust-pack": {"name": "Dust Pack", "appid": "3700002", "kind": "pack", "steam": det},
            "near-one": {"name": "Near One", "appid": "3700003", "id_near": True, "steam": det}}, "at": old, "via": "Datei"})
        pcwish.replace([], "Server", "2026-12-16T08:00:00Z")
        pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
        self.assertEqual(sorted(pw["weg"]), ["3700001"])                 # keine Pakete, keine unsichere Steam-ID
        self.assertEqual(pw["weg"]["3700001"]["igdb"]["id"], 91)
        col = {"games": {"steam:3700001": {"name": "Lantern Bay", "store": "Steam", "id": "3700001", "steam": dict(det, at=old)},
                         "gog:x": {"name": "Lantern Bay", "store": "GOG", "id": "3700001"}}}
        self.assertEqual(collection.from_wishes(col, pw, "2026-12-01", "2026-12-01"), 2)
        g = col["games"]["steam:3700001"]
        self.assertEqual((g["steam"]["at"], g["igdb"]["id"]), (new, 91))
        self.assertNotIn("steam", col["games"]["gog:x"])
        self.assertEqual(collection.from_wishes(col, pw, "2026-12-01", "2026-12-01"), 0)
        # nach WEG_TAGE fällt der Eintrag weg; ein noch gewünschtes Spiel teilt direkt aus der Liste
        later = (datetime(2026, 12, 16) + timedelta(days=pcwish.WEG_TAGE + 1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        pcwish.replace([], "Server", later)
        self.assertEqual(store.load_json(pcwish.FILE, pcwish.EMPTY)["weg"], {})
        col["games"]["steam:3700001"].pop("igdb")
        self.assertEqual(collection.from_wishes(col, {"items": {"a": {"appid": "3700001", "igdb": ig}}}, "2026-12-01", "2026-12-01"), 1)

    def test_pc_vr_in_collection(self):
        """VR am PC (0.8.7): Marke aus Steam, VR-Titeln, VR-Prüfung im Store, Name nur als Hinweis; VR-Titel am PC
        und Meta mit Crossbuy kommen dazu, wenn Playnite sie nicht kennt."""
        store.DATA_DIR = tempfile.mkdtemp()
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf", steam_appid="3300001")
        b, _ = titles.upsert(d, "Comet Chase VR", steam_appid="3300002")
        c, _ = titles.upsert(d, "Star Hop")
        e, _ = titles.upsert(d, "Moon Rover")
        d["titles"][b]["owned"] = {"pc": {"src": "steam", "label": "Steam"}}
        d["titles"][c]["owned"] = {"meta": {"src": "meta"}}
        d["titles"][c]["crossbuy"], d["titles"][c]["crossbuy_src"] = True, "Hand"
        d["titles"][e]["owned"] = {"meta": {"src": "meta"}}
        d["steam_apps"] = {"3300003": {"name": "Pixel Kart", "vr": True}}
        col = {"games": {
            "steam:3300001": {"name": "Orbit Golf", "store": "Steam", "id": "3300001"},
            "steam:3300003": {"name": "Pixel Kart", "store": "Steam", "id": "3300003"},
            "steam:3300004": {"name": "Harbor Heist VR", "store": "Steam", "id": "3300004"},
            "steam:3300005": {"name": "Revolver Night", "store": "Steam", "id": "3300005"}}}
        rows = {r["name"]: r for r in collection.view(col, d)["games"]}
        self.assertEqual(rows["Orbit Golf"]["vr_src"], "VR-Titel im Tool")
        self.assertEqual(rows["Pixel Kart"]["vr_src"], "VR-Prüfung im Steam-Store")
        self.assertTrue(rows["Harbor Heist VR"]["vr_guess"])
        self.assertFalse(rows["Revolver Night"].get("vr"))
        self.assertEqual((rows["Comet Chase VR"]["store"], rows["Comet Chase VR"]["key"]), ("Steam", "pcvr:" + b))
        self.assertEqual(rows["Star Hop"]["store"], "Meta (Crossbuy)")
        # Meta ohne Crossbuy läuft nicht am PC: ab 0.11.27 ein Spiel mit System VR (nur in „Alle“ und VR)
        self.assertEqual((rows["Moon Rover"]["key"], rows["Moon Rover"]["system"], rows["Moon Rover"]["store"]), ("vr:" + e, "VR", "Meta"))
        # 0.8.8: Lenkrad auch bei VR-Titeln, die Playnite nicht kennt (Liste der Rennspiele über die Steam-ID)
        store.save_json(wheel.LIST_FILE, {"simhub": {"apps": ["3300002"], "names": []}})
        rows = {r["name"]: r for r in collection.view(col, d)["games"]}
        self.assertEqual(rows["Comet Chase VR"]["wheel"]["src"], ["SimHub"])
        self.assertEqual(len(collection.view(col)["games"]), 4)   # ohne Daten wie bisher
        # 0.8.9: dieselben VR-Titel als eigene Spiele der Sammlung, damit die Abrufe sie mitnehmen
        self.assertEqual(collection.sync_pcvr(col, d), (3, 0))
        self.assertEqual(col["games"]["vr:" + e]["src"], collection.VRONLY)
        g = col["games"]["pcvr:" + b]
        self.assertEqual((g["src"], g["store"], g["id"], g["from_vr"]), ("pcvr", "Steam", "3300002", b))
        self.assertEqual(col["games"]["pcvr:" + c]["store"], "Meta (Crossbuy)")
        g["steam"] = {"ok": True, "genres": ["Rennen"], "mp": [], "year": "2024", "desc": "Rennen im All."}
        g["rev"] = {"n": 80, "pct": 90}
        rows = {r["key"]: r for r in collection.view(col, d)["games"]}
        self.assertEqual(len([r for r in rows.values() if r["name"] == "Comet Chase VR"]), 1)    # keine zweite Zeile
        r = rows["pcvr:" + b]
        self.assertEqual((r["from_vr"], r["vr"], r["vr_src"], r["src"], r["genres"], r["score"], r["srcs"][:2]),
                         (b, True, "VR-Titel im Tool", "steam", ["Rennen"], 90, ["VR-Titel im Tool", "Steam"]))
        self.assertEqual(r["url"], "https://store.steampowered.com/app/3300002/")
        self.assertEqual(rows["pcvr:" + c]["vr"], True)
        # Ein neuer Playnite-Export lässt sie stehen; kennt Playnite den Titel jetzt, fällt der Eintrag beim Abgleich weg
        pn(col, {"steam:3300001": {"name": "Orbit Golf", "store": "Steam", "id": "3300001", "system": "PC"}})
        self.assertIn("pcvr:" + b, col["games"])
        self.assertEqual(col["games"]["pcvr:" + b]["rev"]["n"], 80)
        col["games"]["steam:3300002"] = {"name": "Comet Chase VR", "store": "Steam", "id": "3300002", "system": "PC"}
        self.assertEqual(collection.sync_pcvr(col, d), (0, 1))
        self.assertNotIn("pcvr:" + b, col["games"])
        self.assertEqual(collection.sync_pcvr(col, d), (0, 0))

    def test_replace_keeps_fetched_and_gem(self):
        col = json.loads(json.dumps(collection.EMPTY))
        self.assertEqual(pn(col, collection.parse(COLLECTION)), 4)
        col["games"]["steam:3000103"]["rev"] = {"n": 300, "pct": 92, "at": "2026-10-01"}
        self.assertEqual(pn(col, collection.parse(COLLECTION)), 0)
        self.assertEqual(col["games"]["steam:3000103"]["rev"]["n"], 300)
        self.assertEqual(collection.gem(col["games"]["steam:3000103"]), (0.37, False))
        # ohne Rezensionen keine Aussage; Wertungen aus Playnite zählen nicht
        self.assertEqual(collection.gem(col["games"]["steam:3000101"]), (0.0, True))
        col["games"]["steam:3000101"]["rev"] = {"n": 40, "pct": 95}
        self.assertEqual(collection.gem(col["games"]["steam:3000101"]), (0.0, True))    # unter 50 Rezensionen
        col["games"]["steam:3000101"]["rev"] = {"n": 400, "pct": 69}
        self.assertEqual(collection.gem(col["games"]["steam:3000101"]), (0.0, False))   # unter 70 %
        del col["games"]["steam:3000101"]["rev"]
        v = collection.view(col)
        self.assertEqual(v["n"], 4)
        self.assertEqual([r["name"] for r in v["games"]], ["Fleet Night", "Harbor Heist", "Quiet Garden", "Sofa Smash"])
        self.assertEqual(v["games"][1]["url"], "https://store.steampowered.com/app/3000101/")
        self.assertIn("Puzzle", v["genres"])

    def test_server_import_export_restore(self):
        store.DATA_DIR = tempfile.mkdtemp()
        data = store.load_data()
        res = server.import_collection(data, COLLECTION, dry=True)
        self.assertTrue(res.pop("diff")["first"])
        self.assertEqual(res, {"n": 4, "new": 4, "console": 0, "systems": {"PC": 4}, "kept": 0, "ps": 0})
        self.assertNotIn("collection", data["imports"])
        server.import_collection(data, COLLECTION, dry=False)
        self.assertEqual(data["imports"]["collection"]["n"], 4)
        self.assertEqual(server.import_collection(data, COLLECTION, dry=True)["new"], 0)
        col = store.load_json(collection.FILE, collection.EMPTY)
        self.assertEqual(len(col["games"]), 4)


class TestPlaynite(unittest.TestCase):
    """0.11.53: Playnite-Export als Abgleich: er füllt Lücken, löscht nichts und wird gegen andere Quellen geprüft."""

    def g(self, name, store="GOG", gid="", **kw):
        return dict({"name": name, "store": store, "store_guess": False, "id": gid, "mp": [], "players": 0, "genres": [], "score": None,
                     "released": "", "added": "", "dev": ""}, **kw)

    def col(self, *games):
        c = json.loads(json.dumps(collection.EMPTY))
        playnite.merge(c, {f"{g['store'].casefold()}:{g['id']}": g for g in games})
        return c

    def test_fills_and_keeps(self):
        col = self.col(self.g("Quiet Garden", "Steam", "10", genres=["Puzzle"], players=4, dev="Kite Works"))
        g = col["games"]["steam:10"]
        g.update(steam={"ok": True, "name": "Quiet Garden"}, rev={"n": 9}, r_genre={"g": ["Puzzle"]})
        rep = playnite.merge(col, {"steam:10": self.g("Quiet Garden", "Steam", "10", store_guess=True, genres=["Action"], released="2020-01-02")})
        g = col["games"]["steam:10"]
        self.assertEqual((g["genres"], g["players"], g["dev"], g["released"], g["store_guess"]), (["Action"], 4, "Kite Works", "2020-01-02", False))
        self.assertEqual((g["rev"], g["r_genre"], g["steam"]["ok"]), ({"n": 9}, {"g": ["Puzzle"]}, True))
        self.assertEqual([(x["name"], x["what"]) for x in rep["changed"]], [("Quiet Garden", ["Genres", "Erscheinen"])])
        # ein Spiel, das bisher nur aus dem Steam-Konto bekannt war, wird ein Playnite-Spiel und behält Abgerufenes
        col["games"]["steam:20"] = {"name": "Sky Fort", "store": "Steam", "id": "20", "src": collection.STEAMACCT, "rev": {"n": 3}}
        playnite.merge(col, {"steam:10": self.g("Quiet Garden", "Steam", "10"), "steam:20": self.g("Sky Fort", "Steam", "20")})
        self.assertEqual((col["games"]["steam:20"].get("src"), col["games"]["steam:20"]["rev"]), (None, {"n": 3}))

    def test_absent_launcher_and_account(self):
        gog = [self.g(f"Spiel {i}", "GOG", str(i)) for i in range(6)]
        col = self.col(self.g("Quiet Garden", "Steam", "10"), self.g("Sky Fort", "Steam", "20"), *gog)
        rep = playnite.merge(col, {"steam:30": self.g("Orbit Golf", "Steam", "30")}, {"steam_play": {"10": [0, ""]}})
        self.assertEqual(rep["absent"], [{"store": "GOG", "n": 6, "of": 6}])
        self.assertEqual(([x["name"] for x in rep["gone"]], [x["name"] for x in rep["account"]]), (["Sky Fort"], ["Quiet Garden"]))
        self.assertEqual([x["key"] for x in playnite.gone_list(col)], ["steam:20"])
        self.assertEqual(len(col["games"]), 9)
        # der Launcher ist wieder da: seine Spiele sind nicht neu; ein zurückgekehrtes Spiel verliert den Hinweis
        full = {f"gog:{g['id']}": g for g in gog}
        full.update({"steam:30": self.g("Orbit Golf", "Steam", "30"), "steam:20": self.g("Sky Fort", "Steam", "20")})
        rep = playnite.merge(col, full)
        self.assertEqual(([x["name"] for x in rep["new"]], rep["absent"], playnite.gone_list(col)), (["Sky Fort"], [], []))
        self.assertRaises(ValueError, playnite.settle, col, "drop")

    def test_checks(self):
        col = self.col(self.g("Quiet Garden", "Steam", "10"), self.g("Sky Fort", "Steam", "20"), self.g("Moon & Rover", "GOG", "1"), self.g("Itch Ding", "itch", "2"))
        d = {"steam_play": {"10": [5, "", "Quiet Garden"], "40": [0, ""]}, "steam_apps": {"40": {"name": "Star Ride"}},
             "gg_coll": {"items": [{"slug": "a", "name": "Moon and Rover", "stores": ["GOG"]}, {"slug": "b", "name": "Old Mill", "stores": ["GOG"]}]}}
        a, b = playnite.checks(col, d)
        self.assertEqual((a["store"], a["src"], a["n"], a["other"], a["both"], a["only"], a["missing"]), ("GOG", "gg.deals", 1, 2, 1, [], ["Old Mill"]))
        self.assertEqual((b["store"], b["src"], b["both"], b["only"], b["missing"]), ("Steam", "Steam-Konto", 1, ["Sky Fort"], ["Star Ride"]))
        self.assertEqual(playnite.checks(collection.EMPTY, d), [])


class TestLibrary(unittest.TestCase):
    def test_vr_comparison_uses_cheapest_pc_offer(self):
        t = {"name": "City Lines", "steam_appid": "3700101", "meta_id": "1234567890123456", "wish": True,
             "live": {"meta": {"price": 23, "low": 22}, "steam": {"price": 38, "discount": 10},
                      "gg": {"retail": 25, "keyshops": 9, "keyshops_low": 8}}}
        row = library.row("city", t)
        self.assertEqual(row["gap_now"], 14)
        self.assertEqual(row["pc_best"], {"price": 9, "src": "gg.deals Keyshop"})
        self.assertEqual(row["best_all"]["best"], 8)
        self.assertEqual(library.where_buy(row)["shop"], "steam")
        self.assertIn("Keyshop", library.where_buy(row)["why"][0]["text"])
        self.assertTrue(library._near(row))
        del t["live"]["steam"]
        row = library.row("city", t)
        self.assertEqual((row["gap_now"], row["best_all"]["shop"]), (14, "gg"))
        self.assertEqual([r["key"] for r in library.view({"titles": {"city": t}})["now"]], ["city"])
        t["live"]["gg"].update(retail=7)
        self.assertEqual(library.row("city", t)["pc_best"], {"price": 7, "src": "gg.deals Händler"})

    def test_best_fallback(self):
        """Ohne eigenen Verlauf gilt das Allzeit-Tief einer anderen Quelle als Bestpreis (≈)."""
        d = empty()
        k, _ = titles.upsert(d, "Comet Chase", steam_appid="3000030", meta_id="1234567890123456")
        now = "2026-10-20T10:00:00+00:00"
        d["titles"][k].update(wish=True, live={
            "meta": {"price": 20.0, "base": 20.0, "low": 10.0, "low_at": "2025-12-24", "at": now},
            "steam": {"price": 12.0, "base": 24.0, "discount": 50, "at": now},
            "gg": {"retail": 12.0, "retail_low": 12.0, "at": now}})
        at = datetime(2026, 10, 20, 12, tzinfo=timezone.utc)
        r = library.row(k, d["titles"][k], at=at, hist={}, data=d)
        self.assertEqual((r["best"]["meta"]["best"], r["best"]["meta"]["level"], r["best"]["meta"]["over"]), (10.0, "", 10.0))
        self.assertIn("QuestStoreDB", r["best"]["meta"]["src"])
        self.assertEqual((r["best"]["steam"]["best"], r["best"]["steam"]["level"]), (12.0, "best"))
        # mit eigenem Verlauf (mit Preiswechsel) zählt der, ohne Quelle
        hist = {"steam": {"3000030": [["2025-01-01", 24.0], ["2025-06-01", 9.0], ["2025-06-10", 24.0]]}}
        r = library.row(k, d["titles"][k], at=at, hist=hist, data=d)
        self.assertEqual((r["best"]["steam"]["best"], r["best"]["steam"].get("src")), (9.0, None))

    def test_where_buy(self):
        """Wo kaufen (0.8.15): Gründe je Laden mit Gewicht, sonst egal; Recherche zählt halb."""
        d = empty()
        now = "2026-10-20T10:00:00+00:00"
        at = datetime(2026, 10, 20, 12, tzinfo=timezone.utc)
        k, _ = titles.upsert(d, "Comet Chase", steam_appid="3000030", meta_id="1234567890123456")
        t = d["titles"][k]
        t.update(wish=True, live={"meta": {"price": 20.0, "base": 20.0, "at": now}, "steam": {"price": 20.0, "base": 20.0, "at": now}})
        b = library.where_buy(library.row(k, t, at=at, hist={}, data=d))
        self.assertEqual((b["shop"], b["why"]), ("egal", []))
        # Crossbuy (2) gegen großen Preisabstand bei Steam (2): wieder egal
        t["live"]["steam"]["price"] = 10.0
        t.update(vrdb={"crossbuy": True})
        b = library.where_buy(library.row(k, t, at=at, hist={}, data=d))
        self.assertEqual(b["shop"], "egal")
        self.assertIn("10 € günstiger (50 %)", [x["text"] for x in b["why"]])
        # dazu Mehrspieler mit kaum Spielern auf Steam: Meta
        t.update(play={"now": 3, "peak": 7, "at": now}, vrdb={"crossbuy": True, "modes": "Single User, Multiplayer"})
        b = library.where_buy(library.row(k, t, at=at, hist={}, data=d))
        self.assertEqual(b["shop"], "meta")
        self.assertEqual(b["why"][0]["shop"], "meta")
        # ohne Crossbuy, und die Recherche sagt PC-Fassung besser (zählt halb): Steam
        t["opinion"] = {"fassung": "pc"}
        t["vrdb"]["crossbuy"] = False
        b = library.where_buy(library.row(k, t, at=at, hist={}, data=d))
        self.assertEqual(b["shop"], "steam")
        self.assertTrue(any(x["guess"] and x["w"] == 0.5 for x in b["why"]))
        # nur bei einem Laden; Besitz: kein Urteil
        k2, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        d["titles"][k2].update(wish=True, live={"steam": {"price": 9.0, "base": 9.0, "at": now}})
        self.assertEqual(library.where_buy(library.row(k2, d["titles"][k2], at=at, hist={}, data=d))["shop"], "steam")
        d["titles"][k2]["owned"] = {"pc": {"label": "Steam"}}
        self.assertIsNone(library.where_buy(library.row(k2, d["titles"][k2], at=at, hist={}, data=d)))
        # Trend (0.8.26): Steam-Wertung fällt in den letzten 30 Tagen deutlich: halber Punkt für Meta
        t["opinion"] = {}
        t["rev"] = {"n": 500, "pct": 80, "recent": {"up": 30, "down": 70}}
        b = library.where_buy(library.row(k, t, at=at, hist={}, data=d))
        self.assertIn({"shop": "meta", "text": "Steam-Wertung fällt (30 % in den letzten 30 Tagen, sonst 80 %)", "w": 0.5, "guess": False}, b["why"])

    def test_0102_owner_bundle_care(self):
        """0.10.2: Besitz mit zweiter Quelle, Pakete gegen Einzelpreise, Meta-Version lange unverändert."""
        from app import besitz
        d = empty()
        now = "2026-10-20T10:00:00+00:00"
        at = datetime(2026, 10, 20, 12, tzinfo=timezone.utc)
        ka, _ = titles.upsert(d, "Comet Chase", steam_appid="3000030")
        kb, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        kc, _ = titles.upsert(d, "Lantern Keep", meta_id="1234567890123401")
        for k in (ka, kb):
            d["titles"][k]["steam_sure"] = True
        d["titles"][kc]["owned"] = {"meta": {"src": "meta"}}
        d["steam_play"] = {"3000030": [10, "", "Comet Chase"]}
        accounts.apply_sharenite(d, [{"name": "Comet Chase", "source": "Steam", "vr": True},
                                     {"name": "Orbit Golf", "source": "Steam", "vr": True}], now)
        d["gg_coll"] = {"at": now, "items": [{"slug": "lantern-keep", "name": "Lantern Keep", "stores": ["Meta"]},
                                             {"slug": "sky-garden", "name": "Sky Garden", "stores": ["Meta"]}]}
        titles.upsert(d, "Sky Garden")
        d["imports"]["meta"] = {"at": now}
        r = besitz.check(d)
        self.assertEqual((r["steam"], r["meta"]), ({"both": 1, "one": 0}, {"both": 1, "one": 0}))
        self.assertEqual([(x["name"], x["kind"]) for x in r["doubt"]], [("Sky Garden", "meta"), ("Orbit Golf", "steam")])
        self.assertIn("im Steam-Konto nicht", r["doubt"][1]["why"])
        # 0.11.54: Seiten zum Prüfen; „geprüft“ blendet aus, bis sich die Kennung ändert, der Besitz bleibt
        self.assertEqual(r["doubt"][1]["links"], [{"label": "Steam", "url": "https://store.steampowered.com/app/3000040/"},
                                                   {"label": "gg.deals", "add": True, "url": "https://gg.deals/search/?title=Orbit+Golf"}])
        self.assertEqual(r["doubt"][0]["links"], [{"label": "gg.deals", "url": "https://gg.deals/game/sky-garden/"}])
        seen = copy.deepcopy(d)
        self.assertEqual((besitz.settle(seen, [kb, ka, "fehlt"]), [x["kind"] for x in besitz.check(seen)["doubt"]]), (1, ["meta"]))
        self.assertEqual(seen["titles"][kb]["owned"], d["titles"][kb]["owned"])
        kd, _ = titles.upsert(seen, "Orbit Golf Zwei")
        self.assertEqual(titles.merge(seen, kd, kb), kd)
        self.assertEqual(seen["titles"][kd]["own_seen"], {"steam": "3000040"})
        seen["titles"][kd].update(name="Orbit Golf", steam_appid="3000041")
        self.assertEqual([x["kind"] for x in besitz.check(seen)["doubt"]], ["meta", "steam"])
        # ohne gelesene Meta-Käufe kein Widerspruch bei Meta
        del d["imports"]["meta"]
        self.assertEqual([x["kind"] for x in besitz.check(d)["doubt"]], ["steam"])
        # Paket: zwei Wünsche zusammen 30 €, das Paket 20 €
        d2 = empty()
        keys = []
        for name, price in (("Night Tram", 12.0), ("Star Ride", 18.0), ("Rally Moth", 5.0)):
            k, _ = titles.upsert(d2, name, meta_id=str(1234567890123500 + len(keys)))
            d2["titles"][k].update(live={"meta": {"price": price, "base": price, "at": now}})
            keys.append(k)
        for k in keys[:2]:
            d2["titles"][k].update(wish=True)
        pk, _ = titles.upsert(d2, "Harbor Heist Bundle", meta_id="1234567890123599")
        d2["titles"][pk].update(contains=keys, live={"meta": {"price": 20.0, "base": 20.0, "at": now}})
        v = library.view(d2, at=at, hist={})
        w = {x["name"]: x for x in v["wishlist"]}
        b = w["Night Tram"]["bundles"][0]
        self.assertEqual((b["price"], b["wish_sum"], b["sum"], b["wish_save"], b["save"], b["open"]), (20.0, 30.0, 35.0, 10.0, 15.0, 3))
        self.assertNotIn("bundles", w.get("Rally Moth", {}))
        d2["titles"][keys[1]]["owned"] = {"meta": {"src": "meta"}}      # nur noch ein Wunsch offen: kein Vergleich
        self.assertNotIn("bundles", {x["name"]: x for x in library.view(d2, at=at, hist={})["wishlist"]}["Night Tram"])
        # Pflege je Laden: Meta-Version seit über einem Jahr unverändert, Steam danach gepflegt: halb für Steam
        k, _ = titles.upsert(d, "Laser Tennis", steam_appid="3000050", meta_id="1234567890123402")
        t = d["titles"][k]
        t.update(wish=True, live={"meta": {"price": 20.0, "base": 20.0, "at": now}, "steam": {"price": 20.0, "base": 20.0, "at": now}},
                 news={"date": "2026-10-01", "title": "Update"}, meta_ver={"v": "1.2", "since": "", "seen": "2025-08-01"})
        bw = library.where_buy(library.row(k, t, at=at, hist={}, data=d))
        self.assertIn({"shop": "steam", "text": "Meta-Version seit 2025-08 unverändert, Steam später gepflegt", "w": 0.5, "guess": True}, bw["why"])
        t["meta_ver"]["seen"] = "2026-03-01"
        self.assertEqual(library.where_buy(library.row(k, t, at=at, hist={}, data=d))["why"], [])
        # Steam-Angebote eines Spiels: zuletzt, Abstand ab drei Angeboten
        from app import muster
        pts = [["2025-01-01", 20.0], ["2025-03-01", 10.0], ["2025-03-10", 20.0], ["2025-05-01", 10.0], ["2025-05-10", 20.0],
               ["2025-07-01", 10.0], ["2025-07-10", 20.0]]
        self.assertEqual(muster.rhythm(pts, "2025-11-02", 20.0), {"n": 3, "last": "2025-07-01", "on": False, "gap": 61})
        self.assertIsNone(muster.rhythm([["2025-01-01", 20.0]], "2025-11-02", 20.0))

    def test_0103_pc_worth_and_recent(self):
        """0.10.3: Üblich am PC nur, wenn ein Steam-Angebot den günstigsten Preis jetzt unterböte und nah am Tief läge;
        „typisch“ bei gg.deals aus den letzten 90 Tagen."""
        from app import muster, verlauf
        u = {"pct": 50}
        self.assertTrue(muster.worth_pc(u, 20.0, {"retail": 15.0, "keyshops": 12.0, "low": 9.8}))
        self.assertEqual(u["price"], 10.0)
        self.assertFalse(muster.worth_pc({"pct": 50}, 20.0, {"keyshops": 9.0, "low": 8.0}))      # Keyshop schon günstiger
        self.assertFalse(muster.worth_pc({"pct": 50}, 20.0, {"keyshops": 15.0, "low": 6.0}))     # Tief weit entfernt
        self.assertFalse(muster.worth_pc({"pct": 50}, None, {"keyshops": 15.0, "low": 6.0}))
        pts = [["2025-01-01", 15.0], ["2025-09-01", 12.0], ["2025-10-20", 11.0]]
        s = verlauf.series("gg.deals", pts, "2025-11-02", None, "gg")
        self.assertEqual((s["typical"], s["typical_how"]), (12.0, "recent"))      # 49 Tage 12 €, 14 Tage 11 €
        self.assertEqual(verlauf.series("Steam", pts, "2025-11-02", 15.0, "steam")["typical_how"], "sales")

    def test_0106_verlauf_links(self):
        """0.10.6: je Reihe im Preisverlauf der Link zur Seite des Spiels im Laden."""
        from app import verlauf
        pts = [["2026-10-01", 20.0]]
        t = {"name": "Harbor Heist", "meta_id": "123", "steam_appid": "456", "live": {"gg": {"url": "https://gg.deals/game/harbor-heist/"}}}
        hist = {"meta": {"123": pts}, "steam": {"456": pts}, "gg": {"456": pts}}
        v = verlauf.vr(t, hist, "2026-11-02")
        self.assertEqual([s.get("url") for s in v["series"]], ["https://www.meta.com/de-de/experiences/harbor-heist/123/",
                         "https://store.steampowered.com/app/456/", "https://gg.deals/game/harbor-heist/"])
        e = {"name": "Night Tram", "slug": "night-tram", "ph": pts, "sh": {"Laden A": pts, "Laden B": pts},
             "itad": {"shops": [{"s": "Laden A", "p": 20.0, "u": "https://example.org/a"}, {"s": "Laden B", "p": 20.0, "u": "javascript:x"}]}}
        v = verlauf.pc(e, "2026-11-02")
        self.assertEqual([s.get("url") for s in v["series"]], ["https://gg.deals/game/night-tram/", "https://example.org/a", None])

    def test_ui_0103(self):
        """0.10.3: VR-Einzelheiten im Raster, ✕ und Klick daneben im Preisverlauf, Crossplay als Marke."""
        js = ui_js()
        for name in ("function vrDetail", 'class="vlx"', "function pcPair", "PC_ALT = 0.08, PC_ALT_LOW = 0.1", "function cbOff", "const mIcon", 'data-dset="xp"', "überm Tief</th>", "pcAlt(s.p, upto, r.low)", ">Crossplay</span>", 'querySelector(".gmarks")',
                     "nSrc === 1"):
            self.assertIn(name, js)
        self.assertNotIn("⇄", js)

    def test_0107_free_low(self):
        """0.10.7: ein Tief von 0 € (Gratis-Aktion) zählt nicht als Tief der PC-Wunschliste."""
        from app import pcwish
        store.save_json(pcwish.FILE, {"items": {"lantern-keep": {"name": "Lantern Keep", "slug": "lantern-keep", "gg": {
            "retail": 3.59, "retail_low": 0.0, "keyshops": 4.0, "keyshops_low": 3.0}}}})
        r = pcwish.view(empty(), {"games": {}})["rows"][0]
        self.assertEqual((r["low"], r["over"]), (3.0, 0.197))
        store.save_json(pcwish.FILE, {"items": {"lantern-keep": {"name": "Lantern Keep", "gg": {"retail": 3.59, "retail_low": 0.0}}}})
        r = pcwish.view(empty(), {"games": {}})["rows"][0]
        self.assertIsNone(r["low"])
        self.assertNotIn("over", r)

    def test_ui_0107(self):
        """0.10.7: Tooltips mit tatsächlichem Tief, Mein Stand ohne Neuaufbau, Wertung farbig, Zeile unter der Maus."""
        js = ui_js()
        css = (STATIC / "style.css").read_text(encoding="utf-8")
        for name in ("function lowTip", "function patchMarks", "const pcLowTip", "gxu", "Tief aller Läden"):
            self.assertIn(name, js)
        self.assertIn("@media (hover:hover)", css)
        self.assertIn(".gxu", css)

    def test_ui_0108(self):
        """0.10.8: Zeile bleibt beim Aufklappen stehen, PC-Genres unter Genre, Sortieren-Auswahl und Spalte."""
        js = ui_js()
        css = (STATIC / "style.css").read_text(encoding="utf-8")
        for name in ("function keepRow", "function sortSel", "nach Spalte", "pcDetail(r, 6, 9)", "--gg:${gg - gc + 1}"):
            self.assertIn(name, js)
        self.assertEqual(css.count("--hov:"), 3)

    def test_0110_gg_console(self):
        """0.10.10: Konsolenspiele aus der gg.deals-Sammlung („(PS4)“ hinter dem Namen) kommen nicht in die Sammlung PC."""
        self.assertTrue(all(collection.gg_console(n) for n in ("Lantern Keep (PS4)", "Sky Garden (PS4 & PS5)", "Comet Chase (PS3)",
                                                                  "Star Ride (PS Vita)", "Orbit Golf (Xbox Series X|S)", "Night Tram (Switch)")))
        self.assertFalse(any(collection.gg_console(n) for n in ("Lantern Keep", "Sky Garden (2024)", "PS5 Simulator", "Harbor Heist (PSX Style)")))
        d = empty()
        d["gg_coll"] = {"at": "2026-11-02", "items": [{"slug": "lantern-keep-ps4", "name": "Lantern Keep (PS4)", "stores": []},
                                                     {"slug": "sky-garden", "name": "Sky Garden", "stores": ["Steam"]}]}
        col = {"games": {"gg:lantern-keep-ps4": {"name": "Lantern Keep (PS4)", "src": collection.GGCOLL, "system": "PC"}}}
        self.assertEqual(collection.sync_gg(col, d), (1, 1))      # der alte Konsoleneintrag fällt beim Abgleich weg
        self.assertEqual(set(col["games"]), {"gg:sky-garden"})
        payload = json.dumps({"kind": "gg-sammlung", "hv": 10, "items": [
            {"kind": "game", "slug": "sky-garden", "name": "Sky Garden", "ctx": "steam"},
            {"kind": "game", "slug": "lantern-keep-ps4", "name": "Lantern Keep (PS4)", "ctx": ""}]})
        self.assertEqual(imports.import_meta(empty(), payload, dry=True)["ggc"]["console"], 1)

    def test_ui_0109(self):
        """0.10.9: Spalte in der Sortieren-Auswahl, Lesezeichen bis 200 Seiten, nur Launcher-Namen, Abbruch bei 403/429."""
        from app import imports
        js = ui_js()
        for name in ("function sortOpts", "COL_LABEL", "const last=Math.min(200,", "r.status===403||r.status===429", "it.ctx=slim("):
            self.assertIn(name, js)
        self.assertNotIn(">nach Spalte<", js)
        lx = js[js.index("const LX="):js.index("const slim")]
        for word in ("steam", "gog", "epic", "ubisoft", "uplay", "ea[ -]?app", "origin", "battle", "blizzard", "xbox", "microsoft",
                     "amazon", "prime", "itch", "humble", "rockstar", "oculus", "meta"):
            self.assertIn(word, lx)
        self.assertEqual(len(imports.GG_LAUNCHERS), 12)          # neuer Launcher: auch in LX im Lesezeichen nachtragen
        self.assertEqual(imports.gg_launchers("steam | epic games store", "Harbor Heist"), ["Steam", "Epic"])

    def test_grade_and_now(self):
        """Preisgüte wie im eShopKompass; Jetzt zeigt nur Angebote mit „kaufen“ oder „gut“."""
        g = library.grade
        self.assertEqual([g(10.2, 10), g(10.5, 10), g(11.5, 10), g(12.0, 10), g(13.0, 10), g(1.5, 1.0), g(None, 1)],
                         ["buy", "buy", "good", "good", "wait", "good", ""])
        d = empty()
        now = "2026-10-20T10:00:00+00:00"
        for name, app, price in (("Comet Chase", "3000030", 12.0), ("Orbit Golf", "3000040", 30.0)):
            k, _ = titles.upsert(d, name, steam_appid=app)
            d["titles"][k].update(wish=True, live={"steam": {"price": price, "base": 40.0, "discount": 50, "at": now},
                                                   "gg": {"retail": price, "retail_low": 10.0, "at": now}})
        v = library.view(d, at=datetime(2026, 10, 20, 12, tzinfo=timezone.utc), hist={})
        self.assertEqual(([r["name"] for r in v["now"]], [r["name"] for r in v["now_far"]]), (["Comet Chase"], ["Orbit Golf"]))

    def test_best_all(self):
        """Bestpreis über beide Läden: war Meta einmal günstiger, ist Steam jetzt nicht am Bestpreis."""
        d = empty()
        k, _ = titles.upsert(d, "Comet Chase", steam_appid="3000030", meta_id="1234567890123456")
        now = "2026-10-20T10:00:00+00:00"
        d["titles"][k].update(wish=True, live={
            "meta": {"price": 30.0, "base": 30.0, "low": 15.0, "low_at": "2025-12-24", "at": now},
            "steam": {"price": 18.0, "base": 40.0, "discount": 55, "at": now},
            "gg": {"retail": 18.0, "retail_low": 18.0, "at": now}})
        at = datetime(2026, 10, 20, 12, tzinfo=timezone.utc)
        r = library.row(k, d["titles"][k], at=at, hist={}, data=d)
        self.assertEqual((r["best_all"]["best"], r["best_all"]["shop"]), (15.0, "meta"))
        self.assertIn("QuestStoreDB", r["best_all"]["src"])
        self.assertEqual(r["best"]["steam"]["level"], "best")
        self.assertEqual((r["best"]["steam"]["all_level"], r["best"]["steam"]["all_over"]), ("", 3.0))
        self.assertEqual((r["best"]["meta"]["all_level"], r["best"]["meta"]["all_over"]), ("", 15.0))
        d["titles"][k]["live"]["steam"]["price"] = 14.0
        r = library.row(k, d["titles"][k], at=at, hist={}, data=d)
        self.assertEqual((r["best_all"]["shop"], r["best"]["steam"]["all_level"]), ("steam", "best"))
        d["titles"][k]["live"] = {}
        self.assertIsNone(library.row(k, d["titles"][k], at=at, hist={}, data=d)["best_all"])

    def test_crossbuy_origin(self):
        """Crossbuy mit Herkunft: von Hand vor VRDB vor Tabelle vor Recherche; ältere Daten ohne
        Angabe gelten mit Tabellenzeile als Tabelle. Widerspruch: der stärkere gilt, der andere
        steht daneben."""
        d = empty()
        k, _ = titles.upsert(d, "Comet Chase")
        t = d["titles"][k]
        t.update(crossbuy=False, sheet={"meta": 9.99, "at": "2026-10-21T10:00:00+00:00"})
        self.assertEqual(library.crossbuy(t), (False, "Tabelle", ""))
        t["opinion"] = {"crossbuy": True}
        self.assertEqual(library.crossbuy(t), (False, "Tabelle", ""))       # Recherche zählt nicht als Widerspruch
        t["vrdb"] = {"crossbuy": True}
        self.assertEqual(library.crossbuy(t), (True, "VRDB", "Tabelle: nein"))
        t.update(crossbuy=False, crossbuy_src="Hand")
        self.assertEqual(library.crossbuy(t), (False, "Hand", "VRDB: ja"))
        t.update(crossbuy=None, crossbuy_src=None, sheet=None, vrdb={})
        self.assertEqual(library.crossbuy(t), (True, "Recherche", ""))
        t.update(crossbuy=True, opinion=None)
        self.assertEqual(library.crossbuy(t), (True, "Hand", ""))           # alte Daten ohne Tabelle: von Hand
        imports.import_sheet(d, SHEET, dry=False)
        self.assertTrue(all(x.get("crossbuy_src") == "Tabelle" for x in d["titles"].values()
                            if x.get("crossbuy") is not None and x["name"] != "Comet Chase"))

    def test_gap_and_where(self):
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        imports.import_playnite(d, PLAYNITE, dry=False)
        imports.import_meta(d, META_JSON, dry=False)
        v = library.view(d)
        sky = next(r for r in v["wishlist"] if r["name"] == "Sky Garden")
        self.assertEqual(sky["gap"], -2.0)                 # Meta-Tief 4 gegen gg.deals 6
        self.assertEqual(sky["where"], "beide")
        self.assertEqual(v["counts"]["both"], 1)
        # Besessene Wunschtitel zählen getrennt; die Oberfläche blendet sie aus
        self.assertEqual(v["counts"]["owned_wish"], 2)    # Sky Garden (beide), Laser Tennis (PC)
        self.assertEqual(v["counts"]["wish"], 2)
        labels = [l["label"] for l in sky["links"]]
        self.assertEqual(labels[:2], ["Meta", "VRDB"])
        self.assertIn("Reddit", labels)


class TestTrend(unittest.TestCase):
    def test_trend_and_care(self):
        """Trend (0.8.18): letzte 30 Tage von Steam, sonst eigene Messungen; Pflege nach dem letzten Update."""
        from app import trend
        self.assertIsNone(trend.histogram("<html>"))
        self.assertEqual(trend.histogram(json.dumps({"success": 1, "results": {"recent": [
            {"recommendations_up": 3, "recommendations_down": 1}, {"recommendations_up": 2}]}})), {"up": 5, "down": 1})
        # zu wenige Rezensionen insgesamt oder im Zeitraum: kein Trend
        self.assertIsNone(trend.trend({"n": 40, "pct": 90, "recent": {"up": 30, "down": 0}}))
        self.assertIsNone(trend.trend({"n": 400, "pct": 90, "recent": {"up": 5, "down": 3}}))
        self.assertEqual(trend.trend({"n": 400, "pct": 80, "recent": {"up": 19, "down": 1}})["dir"], "up")
        self.assertEqual(trend.trend({"n": 400, "pct": 80, "recent": {"up": 15, "down": 5}})["dir"], "flat")
        # eigene Messungen: nur mit genauer Zahl positiver, Abstand 20 bis 120 Tage
        r = trend.keep(None, {"n": 1000, "pct": 90, "pos": 900, "at": "2026-08-01T10:00:00"})
        r = trend.keep(r, {"n": 1010, "pct": 90, "pos": 905, "at": "2026-08-10T10:00:00"})
        r = trend.keep(r, {"n": 1040, "pct": 89, "pos": 924, "at": "2026-09-01T10:00:00"})
        self.assertEqual(len(r["hist"]), 3)
        t = trend.trend(r)
        self.assertEqual((t["dir"], t["recent"], t["n"], t["src"], t["since"]), ("down", 63, 30, "own", "2026-08-10"))   # die jüngste Messung mit genug Abstand
        self.assertNotIn("hist", trend.keep(None, {"n": 500, "pct": 90, "at": "2026-09-01"}))   # Anteil gerundet: nicht gemessen
        self.assertIsNone(trend.trend({"n": 1000, "pct": 90, "hist": [["2026-09-01", 1000, 900], ["2026-09-05", 1040, 920]]}))
        self.assertEqual(trend.care("2026-09-01", "2026-10-28")["state"], "fresh")
        self.assertEqual(trend.care("2025-06-01", "2026-10-28")["state"], "stale")
        self.assertEqual(trend.care("2026-03-01", "2026-10-28")["state"], "ok")
        self.assertIsNone(trend.care(""))

    def test_price_drop(self):
        """Preissturz (0.8.18): Verlauf nur bei Änderung, Urteil gegen den Median der letzten 90 Tage."""
        from app import pcwish
        e = {}
        pcwish.record(e, {"retail": 29.99, "keyshops": 24.5}, "2026-07-01")
        pcwish.record(e, {"retail": 29.99, "keyshops": 24.5}, "2026-07-02")
        pcwish.record(e, {"retail": 29.99, "keyshops": 12.0}, "2026-10-20")
        self.assertEqual(e["ph"], [["2026-07-01", 24.5], ["2026-10-20", 12.0]])
        d = pcwish.drop(e["ph"], 12.0, "2026-10-28")
        self.assertEqual((d["usual"], d["pct"], d["days"]), (24.5, 51, 90))
        self.assertIsNone(pcwish.drop(e["ph"], 22.0, "2026-10-28"))            # nur 10 % darunter
        self.assertIsNone(pcwish.drop([["2026-10-20", 24.5]], 12.0, "2026-10-28"))   # zu kurzer Verlauf
        pcwish.record(e, {"retail": None, "keyshops": None}, "2026-10-21")    # ohne Preis: nichts
        self.assertEqual(len(e["ph"]), 2)
        pcwish.record(e, {"retail": 20.0}, "2028-06-01")                       # älter als 18 Monate: fällt weg
        self.assertEqual(e["ph"], [["2026-10-20", 12.0], ["2028-06-01", 20.0]])
        # history.json (0.9.7): ebenso auf 18 Monate gekürzt, der letzte Preis davor bleibt
        h = {"steam": {"3000001": [["2020-01-01", 9.0], ["2021-01-01", 8.0], ["2026-01-01", 7.0]]}, "meta": {"1": [["2026-02-01", 5.0]]}}
        sync._trim_history(h, "2026-10-01")
        self.assertEqual(h, {"steam": {"3000001": [["2021-01-01", 8.0], ["2026-01-01", 7.0]]}, "meta": {"1": [["2026-02-01", 5.0]]}})
        # 0.8.25: VR-Wünsche aus dem Preisverlauf je Laden (history.json), der deutlichere Sturz zählt
        at = datetime(2026, 10, 28, 12, tzinfo=timezone.utc)
        t = {"name": "Comet Chase", "meta_id": "1234567890123456", "steam_appid": "3000030", "wish": True,
             "live": {"meta": {"price": 9.99, "at": "2026-10-28T10:00:00+00:00"}, "steam": {"price": 18.0, "at": "2026-10-28T10:00:00+00:00"}}}
        hist = {"meta": {"1234567890123456": [["2026-06-01", 24.99], ["2026-10-25", 9.99]]},
                "steam": {"3000030": [["2026-06-01", 20.0], ["2026-10-25", 18.0]]}}
        d = library.row("a", t, at=at, hist=hist)["drop"]
        self.assertEqual((d["shop"], d["usual"], d["pct"]), ("meta", 24.99, 60))
        self.assertIsNone(library.row("a", t, at=at, hist={})["drop"])


class TestSources(unittest.TestCase):
    def test_blocked_target(self):
        self.assertEqual(sources.blocked_target("file:///etc/passwd"), "nur http und https")
        self.assertEqual(sources.blocked_target("http://127.0.0.1:8788/"), "Adresse nicht öffentlich")
        self.assertEqual(sources.blocked_target("https://user:pw@example.com/"), "Adresse mit Zugangsdaten")

    def test_version(self):
        self.assertRegex(sources.VERSION, r"^\d+\.\d+\.\d+$")


def f2_port(name, games, **kw):
    """Ein Port im Aufbau von data/ports.json des Flat2VR Index (erfunden)."""
    p = {"slug": titles.norm(name).replace(" ", "-"), "name": name, "games": games, "category": "mod", "authors": [{"name": "Kite Works"}],
         "platform": "pcvr", "controls": "6dof", "status": "beta", "version": "1.0.0", "version_date": "2026-09-01",
         "download_url": "https://example.org/" + titles.norm(name).replace(" ", "-") + "/releases", "source_url": "https://example.org/src",
         "license": "MIT", "required_files": "eigene Kopie", "known_bugs": [], "reviews": [], "added_by": "bot",
         "discovered_via": "https://example.org/liste", "last_checked": "2026-11-10"}
    p.update(kw)
    return p


def uevr_profile(game, n=0, tags=(), date="2025-03-01T10:00:00Z", author="Mala"):
    """Ein Profil im Aufbau von repo.json des UEVR Hubs (erfunden)."""
    folder = f"00000000-0000-4000-8000-{n:012d}"
    return {"ID": folder, "exeName": game.replace(" ", "") + "-Win64-Shipping", "gameName": game, "authorName": author,
            "modifiedDate": date, "sourceName": "uevr-profiles.com", "sourceUrl": "https://uevr-profiles.com/", "downloadDate": "2026-03-12T14:21:38Z",
            "zipHash": "0" * 32, "tags": list(tags), "sourceDownloadUrl": "https://uevr-profiles.com/",
            "downloadUrl": "https://gitfolderdownloader.github.io/?url=" + urllib.parse.quote(f"https://github.com/uevr-profiles/repo/tree/main/profiles/{folder}", safe="") + "&name=x"}


F2_PORTS = [f2_port("Lantern Hollow VR", ["Lantern Hollow"], known_bugs=["Zwischensequenzen flach", "Menü klein"], source_url="javascript:alert(1)"),
            f2_port("Comet Chase Remake VR", ["Comet Chase (Remake)"]),
            f2_port("Moon Rover Classic VR", ["Moon Rover (1999)"], status="alpha", platform="standalone"),
            f2_port("Pixel Kart XR", ["Pixel Kart (SNES)"], category="source-port"),
            f2_port("Echo Valley VR", ["Echo Valley"]),
            f2_port("Sky Arena Plus", ["Sky Arena"]),
            f2_port("Harbor Heist Duo", ["Old Harbor / Harbor Heist"], status="abandoned"),
            f2_port("Harbor Heist VR", ["Harbor Heist (PC)"], controls="gamepad")] + \
    [f2_port(f"Filler Port {i}", [f"Filler Game {i}"]) for i in range(20)]
def vrml_card(game, sub, tags="motion 1st", comfort="2 (Moderate)", link="https://example.org/mod"):
    """Eine Karte im Aufbau der Seite der VRMods-List (erfunden)."""
    return (f'<div class="game-item" data-tags="{tags}">\n  <a href="{link}">\n    <div class="image-container">\n'
            f'      <img src="https://example.org/i.jpg" alt="{game}" loading="lazy">\n      <h3>\n'
            f'        <span class="title-main">{game}</span>\n        <span class="title-sub">{sub}</span>\n      </h3>\n    </div>\n  </a>\n'
            f'  <div class="game-info-hidden" style="display: none;">\n    <span class="data-desc">Beschreibung</span>\n'
            f'    <span class="data-multiplayer">No</span>\n    <span class="data-comfort">{comfort}</span>\n  </div>\n</div>\n')


def vrml_page(cards):
    return ('<!DOCTYPE html><html><head><title>Game Filter Grid</title></head><body><div id="game-grid">\n'
            + "".join(cards) + "</div></body></html>")


VRML_FILL = [vrml_card(f"Filler Mod Game {i}", f"Filler Mod by Maker {i}") for i in range(100)]
F2_UEVR = [uevr_profile("Quiet Garden", 1, ["6DOF", "Motion Controls"], "2025-05-02T10:00:00Z", "Mala"),
           uevr_profile("Quiet Garden", 2, ["3DoF"], "2024-01-01T10:00:00Z", "Rook"),
           uevr_profile("Lantern Hollow", 3, ["3DOF"])] + [uevr_profile(f"Filler Game {i}", 10 + i) for i in range(50)]
F2_COL = {"games": {
    "steam:1": {"name": "Lantern Hollow", "store": "Steam", "id": "3000301", "released": "2022-04-01", "steam": {"name": "Lantern Hollow", "vr": False}},
    "steam:2": {"name": "Comet Chase", "store": "Steam", "id": "3000302", "released": "2024-02-02"},
    "gog:3": {"name": "Moon Rover", "store": "GOG", "id": "m1", "released": "1999-10-10"},
    "steam:4": {"name": "Moon Rover", "store": "Steam", "id": "3000304", "released": "2021-05-05"},
    "steam:5": {"name": "Pixel Kart", "store": "Steam", "id": "3000305", "released": "2019-01-01"},
    "retro:6": {"name": "Pixel Kart", "system": "SNES", "src": "retro", "released": "1993-01-01"},
    "steam:7": {"name": "Echo Valley", "store": "Steam", "id": "3000307", "released": "2018-06-01"},
    "gog:8": {"name": "Echo Valley", "store": "GOG", "id": "e8", "released": "2003-06-01"},
    "steam:9": {"name": "Sky Arena", "store": "Steam", "id": "3000309", "steam": {"name": "Sky Arena", "vr": True}},
    "steam:10": {"name": "Harbor Heist", "store": "Steam", "id": "3000310", "released": "2019-03-12"},
    "steam:11": {"name": "Quiet Garden", "store": "Steam", "id": "3000311", "released": "2023-01-01"}}}


class TestPlatz(unittest.TestCase):
    """VR-Platzbedarf (0.11.7): nur dokumentierte Angaben aus PCGamingWiki und den Steam-Details."""
    REQ = ('<strong>Minimum:</strong><br><ul class="bb_ul"><li><strong>OS:</strong> Windows 10<br></li>'
           '<li><strong>VR Support:</strong> SteamVR. Motion controllers needed. Requires room-scale tracking with a '
           '2m by 2m (6.5ft by 6.5ft) play area.</li></ul>')

    def test_steam(self):
        from app import platz
        self.assertEqual(platz.from_steam({"pc_requirements": {"minimum": self.REQ}}), {"m": ["room"], "only": True, "area": [2.0, 2.0]})
        de = '<li><strong>VR-Unterstützung:</strong> SteamVR. Seated or Standing, 1.5 x 1,2 m play area</li>'
        self.assertEqual(platz.from_steam({"pc_requirements": {"recommended": de}}), {"m": ["sit", "stand"], "only": False, "area": [1.5, 1.2]})
        # Fuß in Meter, die Beschreibung nur mit „play area“ oder „room scale“
        self.assertEqual(platz.from_steam({"about_the_game": "Room-scale only. Minimum play area of 8ft x 6ft."}),
                         {"m": ["room"], "only": True, "area": [2.4, 1.8]})
        self.assertIsNone(platz.from_steam({"about_the_game": "Fight 2 x 3 enemies while standing in a dark room."}))
        self.assertIsNone(platz.from_steam({"about_the_game": "A play area puzzle in 3 x 3 grids."}))       # ohne Einheit
        self.assertIsNone(platz.area("Room scale 40m x 40m arena"))                                          # unplausibel
        # Steam-Details: nur für VR-Apps, mit eigener Kennung für das Neulesen
        app = {"type": "game", "name": "Orbit Golf", "categories": [{"id": 53}], "pc_requirements": {"minimum": self.REQ}}
        det = prices.steam_details(json.dumps({"7": {"success": True, "data": app}}), "7")
        self.assertEqual((det["pa"], det["pav"]), ({"m": ["room"], "only": True, "area": [2.0, 2.0]}, prices.PA_V))
        flat = prices.steam_details(json.dumps({"7": {"success": True, "data": dict(app, categories=[])}}), "7")
        self.assertIsNone(flat["pa"])
        self.assertTrue(prices.details_stale({"ok": True, "v": prices.DETAILS_V, "vr": True}))
        self.assertFalse(prices.details_stale({"ok": True, "v": prices.DETAILS_V, "vr": False}))
        self.assertFalse(prices.details_stale(dict(det, ok=True)))
        self.assertFalse(prices.details_stale({"ok": False}))

    def test_merge(self):
        from app import platz
        self.assertEqual(platz.from_pcgw({"play area seated": "true", "play area standing": "false", "play area room-scale": "unknown"}),
                         {"m": ["sit"], "no": ["stand"]})
        self.assertIsNone(platz.from_pcgw({"htc vive": "true"}))
        st = {"m": ["room"], "only": True, "area": [2.0, 2.0]}
        p = platz.merge({"m": ["sit", "stand"], "no": []}, st)
        self.assertEqual(p, {"m": ["sit", "stand"], "src": "PCGamingWiki", "doubt": "Steam: nur Roomscale", "area": [2.0, 2.0], "asrc": "Steam"})
        self.assertEqual(platz.label(p), "im Sitzen, im Stehen · mind. 2 × 2 m")
        self.assertEqual(platz.merge(None, st), {"m": ["room"], "src": "Steam", "der": True, "only": True, "area": [2.0, 2.0], "asrc": "Steam"})
        self.assertEqual(platz.merge(None, {"m": [], "area": [1.5, 1.5]}), {"m": [], "area": [1.5, 1.5], "asrc": "Steam"})
        self.assertIsNone(platz.merge({"m": [], "no": ["room"]}, None))
        # VR-Titel: aus den Steam-Details der Steam-Fassung (library.info)
        t = {"name": "Orbit Golf", "steam_appid": 7, "sdet": {"ok": True, "pa": st}}
        self.assertEqual(library.info(t)["pa"]["m"], ["room"])
        self.assertNotIn("pa", library.info({"name": "Orbit Golf", "steam_appid": 8, "sdet": {"ok": True, "app": "7", "pa": st}}))

    def test_recherche(self):
        """0.11.8: Meta-Titel ohne Steam-Angabe: Spielfläche aus dem Feld „komfort“ der Recherche, Verneinungen zählen nicht."""
        from app import platz
        self.assertEqual(platz.from_text("Geht im Stehen und im Sitzen oder als Roomscale (Store)."), {"m": ["sit", "stand", "room"], "only": False})
        self.assertEqual(platz.from_text("Sitzend oder stehend, kein Roomscale nötig; Teleport."), {"m": ["sit", "stand"], "only": False})
        self.assertEqual(platz.from_text("Nur Roomscale, Spielfläche mindestens 2,5 x 2 m."), {"m": ["room"], "only": True, "area": [2.5, 2.0]})
        self.assertIsNone(platz.from_text("Flüssige Bewegung, Runden um 20 Minuten."))
        self.assertEqual(platz.from_steam({"pc_requirements": {"minimum": "<li><strong>VR Support:</strong> Seated, standing; room-scale not required</li>"}}),
                         {"m": ["sit", "stand"], "only": False})
        t = {"name": "Glass Tide", "opinion": {"komfort": "Im Sitzen oder Stehen, Roomscale möglich."}}
        self.assertEqual(library.info(t)["pa"], {"m": ["sit", "stand", "room"], "src": "Recherche", "der": True})
        # Steam nennt die Arten: Steam gilt, die Recherche nicht; nennt Steam nur die Fläche, ergänzt sie die Arten
        t["steam_appid"], t["sdet"] = 7, {"ok": True, "pa": {"m": ["room"], "only": True, "area": [2.0, 2.0]}}
        self.assertEqual(library.info(t)["pa"]["src"], "Steam")
        t["sdet"]["pa"] = {"m": [], "only": False, "area": [2.0, 2.0]}
        self.assertEqual(library.info(t)["pa"], {"m": ["sit", "stand", "room"], "src": "Recherche", "der": True, "area": [2.0, 2.0], "asrc": "Steam"})


class TestFlat2vr(unittest.TestCase):
    """0.10.28: VR-Ports aus dem Flat2VR Index und UEVR-Profile aus dem UEVR Hub."""

    def setUp(self):
        store.DATA_DIR = tempfile.mkdtemp()
        self._fetch, self._sleep = sources.fetch, sync.sleep
        sync.sleep = lambda s: None

    def tearDown(self):
        sources.fetch, sync.sleep = self._fetch, self._sleep

    def test_parse(self):
        from app import flat2vr
        ports = flat2vr.parse_ports(json.dumps(F2_PORTS))
        lh = ports[0]
        self.assertEqual((lh["name"], lh["plat"], lh["ctl"], lh["st"], lh["bugs_n"], lh["src"], lh["chk"]),
                         ("Lantern Hollow VR", "pcvr", "6dof", "beta", 2, "", "2026-11-10"))       # kein javascript:-Link
        self.assertIsNone(flat2vr.parse_ports("<html>"))
        self.assertIsNone(flat2vr.parse_ports('{"ports": []}'))
        bad = flat2vr.parse_ports(json.dumps([f2_port("Odd", ["Odd Game"], status="kaputt", download_url="http://user:pw@example.org/")]))[0]
        self.assertEqual((bad["st"], bad["dl"]), ("", ""))
        games = {g["name"]: g for g in flat2vr.parse_uevr("\ufeff" + json.dumps(F2_UEVR))}
        qg = games["Quiet Garden"]
        self.assertEqual((qg["n"], qg["dof"], qg["mc"], qg["date"], qg["by"]), (2, "6dof", True, "2025-05-02", ["Mala", "Rook"]))
        self.assertEqual(qg["dir"], "https://github.com/uevr-profiles/repo/tree/main/profiles/00000000-0000-4000-8000-000000000001")
        self.assertEqual(games["Lantern Hollow"]["dof"], "3dof")

    def test_assign(self):
        """Klammerzusatz muss passen, Doppelte bekommen nichts, eingebautes VR auch nicht, „ / “ trennt Spiele."""
        from app import flat2vr
        ports = flat2vr.parse_ports(json.dumps(F2_PORTS))
        uevr = flat2vr.parse_uevr(json.dumps(F2_UEVR))
        hit, amb = flat2vr.assign(collection.f2vr_items(F2_COL), ports, uevr, lambda q: collection.system_of([q]))
        got = {k: sorted(p["name"] for p in v.get("ports", [])) for k, v in hit.items()}
        self.assertEqual(got["steam:1"], ["Lantern Hollow VR"])
        self.assertNotIn("steam:2", got)                     # „Comet Chase (Remake)“ ist nicht „Comet Chase“
        self.assertEqual(got["gog:3"], ["Moon Rover Classic VR"])   # das von 1999
        self.assertNotIn("steam:4", got)                     # die Neuauflage von 2021 nicht
        self.assertEqual(got["retro:6"], ["Pixel Kart XR"])  # nur das SNES-Spiel
        self.assertNotIn("steam:5", got)
        self.assertNotIn("steam:7", got)                     # zwei verschiedene „Echo Valley“ (andere Jahre): keins
        self.assertNotIn("gog:8", got)
        self.assertNotIn("steam:9", got)                     # VR schon eingebaut
        self.assertEqual(got["steam:10"], ["Harbor Heist Duo", "Harbor Heist VR"])
        self.assertEqual(amb, 1)
        self.assertEqual((hit["steam:11"]["uevr"]["n"], hit["steam:1"]["uevr"]["dof"]), (2, "3dof"))

    def test_near(self):
        """0.11.9: ähnliche Namen kommen als Vorschlag, nie von allein; „passt“ ordnet zu, „falsch“ verwirft; dasselbe
        Spiel in zwei Launchern ist kein Doppelname."""
        from app import flat2vr
        ports = flat2vr.parse_ports(json.dumps(F2_PORTS + [f2_port("Glass Tower VR", ["Glass Tower"]),
                                                          f2_port("Dune Rally VR", ["Dune Rally"])]))
        uevr = flat2vr.parse_uevr(json.dumps(F2_UEVR + [uevr_profile("Rust Belt Racer", 90)]))
        col = json.loads(json.dumps(F2_COL))
        col["games"].update({
            "steam:12": {"name": "Glass Tower: Definitive Edition", "store": "Steam", "id": "3000312"},
            "steam:13": {"name": "Rust Belt Racer - Game of the Year Edition", "store": "Steam", "id": "3000313"},
            "steam:14": {"name": "Dune Rally", "store": "Steam", "id": "3000314"},
            "epic:15": {"name": "Dune Rally", "store": "Epic", "id": "d15"},
            "gog:16": {"name": "Glass Tower: Definitive Edition", "store": "GOG", "id": "g16"}})
        sys_of = lambda q: collection.system_of([q])
        near = []
        hit, amb = flat2vr.assign(collection.f2vr_items(col), ports, uevr, sys_of, near)
        self.assertEqual([p["name"] for p in hit["steam:14"]["ports"]], ["Dune Rally VR"])   # zwei Launcher, ein Spiel
        self.assertEqual([p["name"] for p in hit["epic:15"]["ports"]], ["Dune Rally VR"])
        self.assertEqual(amb, 1)
        got = {(x["key"], x["src"]): x["why"] for x in near}
        self.assertEqual(got, {
            ("steam:2", "Comet Chase Remake VR"): "Zusatz „Remake“",
            ("steam:7", "Echo Valley VR"): "der Name passt zu 2 Spielen",
            ("gog:8", "Echo Valley VR"): "der Name passt zu 2 Spielen",
            ("steam:12", "Glass Tower VR"): "ähnlicher Name (andere Fassung)",
            ("gog:16", "Glass Tower VR"): "ähnlicher Name (andere Fassung)",
            ("steam:13", "Rust Belt Racer"): "ähnlicher Name (andere Fassung)"})
        for k in ("steam:2", "steam:7", "gog:8", "steam:12", "steam:13"):
            self.assertNotIn(k, hit)
        self.assertNotIn(("steam:4", "Moon Rover Classic VR"), got)     # das Jahr passt zu einem anderen Spiel
        self.assertNotIn(("steam:9", "Sky Arena Plus"), got)             # VR schon eingebaut
        # Entscheidungen liegen in eingaben.json und gelten beim nächsten Abgleich
        store.save_json(collection.FILE, col)
        store.save_json(flat2vr.PORTS_FILE, {"v": flat2vr.V, "ports": ports})
        store.save_json(flat2vr.UEVR_FILE, {"v": flat2vr.V, "games": uevr})
        lst = collection.f2vr_near(store.load_json(collection.FILE, collection.EMPTY))
        self.assertEqual(len(lst), 5)
        x = next(y for y in lst if y["key"] == "steam:12")
        self.assertEqual((x["keys"], x["id"], x["kind"], x["store"]), (["steam:12", "gog:16"], "p:glass-tower-vr", "ports", "Steam, GOG"))
        self.assertEqual({y["store"] for y in lst if y["name"] == "Echo Valley"}, {"Steam", "GOG"})   # zwei Spiele, zwei Zeilen
        self.assertTrue(x["url"].startswith("https://example.org/"))
        self.assertEqual(next(y for y in lst if y["key"] == "steam:13")["id"], "u:rust belt racer")
        c = store.load_json(collection.FILE, collection.EMPTY)
        collection.settle_f2vr(c, ["steam:12", "gog:16"], "p:glass-tower-vr", True)
        collection.settle_f2vr(c, ["steam:7"], "p:echo-valley-vr", False)
        eingaben.save(c, ["steam:12", "gog:16", "steam:7"])
        self.assertEqual(store.load_json(eingaben.FILE, {})["games"]["steam:12"]["f2vr_ok"], {"p:glass-tower-vr": True})
        c = store.load_json(collection.FILE, collection.EMPTY)
        hit, _ = collection.f2vr_match(c)
        self.assertEqual([p["name"] for p in hit["steam:12"]["ports"]], ["Glass Tower VR"])
        self.assertNotIn("steam:7", hit)
        self.assertEqual(sorted(y["key"] for y in collection.f2vr_near(c)), ["gog:8", "steam:13", "steam:2"])
        self.assertEqual(collection.rows(c, None, ["steam:12"])["steam:12"]["f2vr"][0]["name"], "Glass Tower VR")
        # zurücknehmen: der Vorschlag ist wieder da
        collection.settle_f2vr(c, ["steam:12"], "p:glass-tower-vr", None)
        self.assertNotIn("f2vr_ok", c["games"]["steam:12"])
        with self.assertRaises(ValueError):
            collection.settle_f2vr(c, ["steam:12"], "x:etwas", True)

    def test_retro(self):
        """0.11.11: Source-Ports nennen das System oft nur in „required_files“; dann gilt der Name für die Spiele dieses
        Systems und nicht für die PC-Fassung. Ohne erkennbares System nur ein Vorschlag, mitgelieferte Daten nie."""
        from app import flat2vr
        self.assertEqual(flat2vr.needs("A legally obtained USA Orbit Racer N64 ROM (.z64)"), (["N64"], False, False))
        self.assertEqual(flat2vr.needs("Your own .gb/.gbc ROM"), (["GBC", "GB"], False, False))
        self.assertEqual(flat2vr.needs("Own disc image (SCUS-94000) as .cue + .bin"), (["PS1"], False, False))
        self.assertEqual(flat2vr.needs("ROM converted with a tool on a PC"), ([], False, False))
        self.assertEqual(flat2vr.needs("GameCube disc image; PC version also needs a patch"), (["GameCube"], True, False))
        self.assertEqual(flat2vr.needs("None; game data is bundled in the APK."), ([], False, True))
        sp = lambda name, game, req: f2_port(name, [game], category="source-port", required_files=req)
        ports = flat2vr.parse_ports(json.dumps(F2_PORTS + [
            sp("Comet Wing VR", "Comet Wing", "Supported clean SNES Comet Wing ROM (.sfc/.smc)"),
            sp("Orbit Racer VR", "Orbit Racer 64", "Own copy of Orbit Racer 64 (US) ROM"),
            sp("Free Arena VR", "Free Arena", "None; game data is bundled in the APK."),
            sp("Tower Siege VR", "Tower Siege", "Own copy of Tower Siege from Steam or GOG")]))
        self.assertEqual(next(p for p in ports if p["name"] == "Comet Wing VR")["sys"], ["SNES"])
        col = {"games": {
            "retro:snes:1": {"name": "Comet Wing", "system": "SNES", "src": "retro"},
            "steam:21": {"name": "Comet Wing", "store": "Steam", "id": "3000321"},          # PC-Fassung: Port verlangt das SNES-ROM
            "retro:n64:2": {"name": "Orbit Racer 64", "system": "N64", "src": "retro"},
            "retro:gba:3": {"name": "Free Arena", "system": "GBA", "src": "retro"},
            "retro:gba:4": {"name": "Tower Siege", "system": "GBA", "src": "retro"},
            "steam:24": {"name": "Tower Siege", "store": "Steam", "id": "3000324"}}}
        near = []
        hit, _ = flat2vr.assign(collection.f2vr_items(col), ports, [], lambda q: collection.system_of([q]), near)
        self.assertEqual([p["name"] for p in hit["retro:snes:1"]["ports"]], ["Comet Wing VR"])
        self.assertNotIn("steam:21", hit)
        self.assertEqual([p["name"] for p in hit["steam:24"]["ports"]], ["Tower Siege VR"])     # PC-Fassung verlangt
        for k in ("retro:n64:2", "retro:gba:3", "retro:gba:4"):
            self.assertNotIn(k, hit)
        self.assertEqual([(x["key"], x["src"], x["why"]) for x in near], [("retro:n64:2", "Orbit Racer VR", "System laut Index unklar")])
        # „passt“ ordnet zu
        col["games"]["retro:n64:2"]["f2vr_ok"] = {"p:orbit-racer-vr": True}
        hit, _ = flat2vr.assign(collection.f2vr_items(col), ports, [], lambda q: collection.system_of([q]))
        self.assertEqual([p["name"] for p in hit["retro:n64:2"]["ports"]], ["Orbit Racer VR"])

    def test_rules(self):
        """0.11.12 (aus einem Praxistest): Launcher mit Jahren bis 3 auseinander sind dasselbe Spiel; ein Jahreszusatz
        weit weg vom Spiel ist eine andere Fassung und kein Vorschlag; „Anniversary“ allein ist Teil des Namens;
        Automaten-Ports (MAME) und IWAD-Ports schlagen nichts für Handhelds vor."""
        from app import flat2vr
        self.assertEqual(flat2vr.needs("MAME romset neonbrawl.zip"), (["Arcade"], False, False))
        self.assertEqual(flat2vr.needs("IWAD from your own copy (DOOMX.WAD)"), ([], True, False))
        sp = lambda name, game, req: f2_port(name, [game], category="source-port", required_files=req)
        ports = flat2vr.parse_ports(json.dumps(F2_PORTS + [
            f2_port("Drift Club VR", ["Drift Club"]),
            f2_port("Star Hopper VR", ["Star Hopper (1996)"]),
            f2_port("Glow Ranger VR", ["Glow Ranger"]),
            sp("Neon Brawler VR", "Neon Brawler", "MAME romset neonbrawl.zip"),
            sp("Pit Warden Classic VR", "Pit Warden", "IWAD from your own copy (PITWARD.WAD)")]))
        col = {"games": {
            "steam:41": {"name": "Drift Club", "store": "Steam", "id": "3000341", "released": "2019-02-01"},
            "epic:42": {"name": "Drift Club", "store": "Epic", "id": "d42", "released": "2021-11-01"},
            "steam:43": {"name": "Star Hopper", "store": "Steam", "id": "3000343", "released": "2013-03-05"},
            "gog:44": {"name": "Star Hopper", "store": "GOG", "id": "s44", "released": "1997-01-01"},
            "steam:45": {"name": "Glow Ranger Anniversary", "store": "Steam", "id": "3000345"},
            "steam:46": {"name": "Glow Ranger Anniversary Edition", "store": "Steam", "id": "3000346"},
            "retro:gba:47": {"name": "Neon Brawler", "system": "GBA", "src": "retro"},
            "retro:snes:48": {"name": "Pit Warden", "system": "SNES", "src": "retro"},
            "gog:49": {"name": "Pit Warden", "store": "GOG", "id": "p49"}}}
        near = []
        hit, amb = flat2vr.assign(collection.f2vr_items(col), ports, [], lambda q: collection.system_of([q]), near)
        self.assertEqual(amb, 0)
        self.assertEqual([p["name"] for p in hit["steam:41"]["ports"]], ["Drift Club VR"])     # 2019 und 2021: ein Spiel
        self.assertEqual([p["name"] for p in hit["epic:42"]["ports"]], ["Drift Club VR"])
        self.assertEqual([p["name"] for p in hit["gog:49"]["ports"]], ["Pit Warden Classic VR"])  # IWAD: PC-Fassung
        for k in ("steam:43", "gog:44", "steam:45", "steam:46", "retro:gba:47", "retro:snes:48"):
            self.assertNotIn(k, hit)
        got = {(x["key"], x["src"]) for x in near}
        self.assertEqual(got, {("gog:44", "Star Hopper VR"), ("steam:46", "Glow Ranger VR")})   # 1997 nah an 1996, 2013 nicht
        self.assertFalse(flat2vr.same_game([{"store": "Steam", "year": "2013"}, {"store": "GOG", "year": "1997"}]))
        self.assertTrue(flat2vr.same_game([{"store": "Steam", "year": "2019"}, {"store": "Epic", "year": "2022"}]))
        self.assertFalse(flat2vr.same_game([{"store": "Steam", "ig": 1}, {"store": "Epic", "ig": 2}]))

    def fake(self, ports, uevr, status=200):
        calls = []

        def fetch(url, timeout=25, ua=None, headers=None, data=None, meta=None):
            calls.append((url, dict(headers or {})))
            if meta is not None:
                meta.update(status=status, etag="v1" if "ports" in url else "u1")
            if status == 304:
                return ""
            if "index.html" in url:                 # 0.11.12: VRMods-List
                return vrml_page(VRML_FILL + (self.vrml_cards if hasattr(self, "vrml_cards") else []))
            return json.dumps(ports if "ports.json" in url else uevr)
        fetch.calls = calls
        return fetch

    def test_sync(self):
        """Abruf mit ETag, einmal am Tag; unverändert kein neues Schreiben der Liste; weggefallene Ports mit dem
        Spiel, an dem sie hingen; die Sammlung bekommt Marken über view, und der Auftrag „VR-Mods“ lässt sie aus."""
        from app import flat2vr
        store.save_json(collection.FILE, F2_COL)
        log = []
        sources.fetch = net = self.fake(F2_PORTS, F2_UEVR)
        r = sync._flat2vr(log.append)
        self.assertTrue(r["ok"])
        self.assertEqual((r["ports"], r["uevr"], r["hit_ports"], r["hit_uevr"]), (28, 52, 4, 2))
        self.assertEqual(store.load_json(flat2vr.PORTS_FILE, {})["etag"], "v1")
        self.assertIn("Flat2VR, UEVR und VRMods-List: in deiner Sammlung 4 Spiele mit Port, 2 mit UEVR-Profil; 1 Name passt zu mehreren Spielen und bleibt offen; 3 ähnliche Namen unter „Zu erledigen“", log)
        # gleich danach: kein Abruf
        sources.fetch = net = self.fake(F2_PORTS, F2_UEVR)
        sync._flat2vr(log.append)
        self.assertEqual(net.calls, [])
        # nach einem Tag: „nur wenn geändert“, 304 lässt die Liste stehen
        for f in (flat2vr.PORTS_FILE, flat2vr.UEVR_FILE):
            d = store.load_json(f, {})
            store.save_json(f, dict(d, checked="2026-01-01T00:00:00+00:00"))
        before = store.load_json(flat2vr.PORTS_FILE, {})
        sources.fetch = net = self.fake(F2_PORTS, F2_UEVR, status=304)
        sync._flat2vr(log.append)
        self.assertEqual(net.calls[0][1].get("If-None-Match"), "v1")
        after = store.load_json(flat2vr.PORTS_FILE, {})
        self.assertEqual((after["ports"], after["at"]), (before["ports"], before["at"]))
        self.assertNotEqual(after["checked"], before["checked"])
        self.assertTrue(any("unverändert" in x for x in log))
        # ein Port fällt weg: das Protokoll nennt das Spiel, die Datei merkt es sich
        store.save_json(flat2vr.PORTS_FILE, dict(after, checked="2026-01-01T00:00:00+00:00"))
        sources.fetch = self.fake([p for p in F2_PORTS if p["name"] != "Lantern Hollow VR"], F2_UEVR)
        sync._flat2vr(log.append)
        self.assertIn("Flat2VR, UEVR und VRMods-List: Flat2VR Index führt „Lantern Hollow VR“ nicht mehr (hing an: Lantern Hollow)", log)
        self.assertEqual(store.load_json(flat2vr.PORTS_FILE, {})["removed"][-1]["games"], ["Lantern Hollow"])
        # eine kaputte Datei ersetzt die gute nicht
        store.save_json(flat2vr.PORTS_FILE, dict(store.load_json(flat2vr.PORTS_FILE, {}), checked="2026-01-01T00:00:00+00:00"))
        sources.fetch = self.fake([], F2_UEVR)
        sync._flat2vr(log.append)
        self.assertEqual(len(store.load_json(flat2vr.PORTS_FILE, {})["ports"]), 27)
        # Sammlung: Port gefüllt, UEVR als Hinweis; der Auftrag „VR-Mods prüfen“ lässt beide aus
        rows = {r["key"]: r for r in collection.view(store.load_json(collection.FILE, {}))["games"]}
        self.assertEqual([p["name"] for p in rows["steam:10"]["f2vr"]], ["Harbor Heist Duo", "Harbor Heist VR"])
        self.assertNotIn("games", rows["steam:10"]["f2vr"][0])
        self.assertEqual(rows["steam:11"]["uevr"]["n"], 2)
        self.assertNotIn("f2vr", rows["steam:1"])            # der Port ist weggefallen, das UEVR-Profil bleibt
        self.assertEqual(rows["steam:1"]["uevr"]["dof"], "3dof")
        left = {x["id"] for x in aufgaben.items("vrmod", empty(), games=list(rows.values()))}
        self.assertFalse({"steam:1", "steam:10", "steam:11"} & left)
        self.assertIn("steam:2", left)

    def test_vrml(self):
        """0.11.12: VRMods-List: Karten der Seite wie Ports; Werkzeuge fallen weg, Emulatoren nur als Vorschlag; der
        Abgleich liest die Seite mit, die Sammlung zeigt Mod, Ersteller und Komfort."""
        from app import flat2vr
        cards = [vrml_card("Lantern Hollow", "BetterLight by Kite Works", "motion 1st", "1 (Casual)"),
                 vrml_card("Glass Tower", "by Rook &amp; Mala", "3dof 3rd 1st", "3 (Intense)", "https://example.org/glass"),
                 vrml_card("Injector Kit", "by Someone", "tool"),
                 vrml_card("Generic Emulator VR Fork", "by Someone", "emulator"),
                 vrml_card("Orbit Racer 64", "by Me", "1st emulator"),
                 vrml_card("Bad Link", "by X", link="javascript:alert(1)")]
        mods = flat2vr.parse_vrmods(vrml_page(cards))
        self.assertEqual([m["games"][0] for m in mods], ["Lantern Hollow", "Glass Tower", "Orbit Racer 64", "Bad Link"])
        lh, gt, orb, bad = mods
        self.assertEqual((lh["name"], lh["by"], lh["ctl"], lh["comfort"], lh["persp"], lh["from"], lh["cat"]),
                         ("BetterLight", ["Kite Works"], "6dof", 1, ["1st"], "vrml", "mod"))
        self.assertEqual((gt["name"], gt["by"], gt["ctl"], gt["comfort"], gt["persp"]), ("VR-Mod", ["Rook & Mala"], "3dof", 3, ["1st", "3rd"]))
        self.assertEqual((orb["cat"], orb["by"]), ("source-port", []))
        self.assertEqual(bad["home"], "")
        self.assertIsNone(flat2vr.parse_vrmods("<html>keine Karten</html>"))
        # Abgleich: die Seite kommt mit, ihre Mods hängen an den Spielen
        col = json.loads(json.dumps(F2_COL))
        col["games"]["steam:30"] = {"name": "Glass Tower", "store": "Steam", "id": "3000330"}
        col["games"]["retro:n64:31"] = {"name": "Orbit Racer 64", "system": "N64", "src": "retro"}
        store.save_json(collection.FILE, col)
        self.vrml_cards = cards
        sources.fetch = self.fake(F2_PORTS, F2_UEVR)
        log = []
        r = sync._flat2vr(log.append)
        self.assertTrue(r["ok"])
        self.assertEqual(r["vrml"], 104)
        self.assertEqual(store.load_json(flat2vr.VRML_FILE, {})["mods"][100]["games"], ["Lantern Hollow"])
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, {}))["games"]}
        self.assertEqual([(p["name"], p["from"]) for p in rows["steam:1"]["f2vr"]], [("Lantern Hollow VR", None), ("BetterLight", "vrml")])
        self.assertEqual(rows["steam:30"]["f2vr"][0]["comfort"], 3)
        self.assertNotIn("f2vr", rows["retro:n64:31"])
        near = collection.f2vr_near(store.load_json(collection.FILE, {}))
        self.assertIn(("retro:n64:31", "System laut Index unklar"), [(x["key"], x["why"]) for x in near])

    def test_old_data(self):
        """Ohne die beiden Dateien bleibt die Sammlung wie bisher."""
        rows = collection.view(F2_COL)["games"]
        self.assertFalse(any("f2vr" in r or "uevr" in r for r in rows))


class TestSteamFassung(unittest.TestCase):
    """0.11.55: übersehene Steam-Fassungen, noch nicht erschienene Apps, „gehört mir nicht“."""

    def test_candidates(self):
        t = titles.new_title("Star Forge")
        hit = lambda a, n: {"appid": a, "name": n}
        # gleicher Kern und VR im Namen: sicher; ohne VR im Namen nur ein Vorschlag
        self.assertEqual(titles.steam_candidates(t, [hit("1", "Star Forge XR"), hit("2", "Star Forge XR Song Pack")])[0], hit("1", "Star Forge XR"))
        self.assertEqual(titles.steam_candidates(t, [hit("1", "Star Forge")]), (None, [hit("1", "Star Forge")]))
        # Anfang gleich: Vorschlag; fremde Namen und Verworfenes nicht
        more = [hit("3", "Star Forge - Immersive Edition"), hit("4", "Star Garden"), hit("5", "Star Forge VR")]
        self.assertEqual(titles.steam_candidates(dict(t, steam_wrong=["5"]), more), (None, more[:1]))
        self.assertEqual(titles.steam_candidates(titles.new_title("Zeta VR: Deluxe Edition"), [hit("6", "Zeta VR")])[0], hit("6", "Zeta VR"))
        # ein einzelnes Wort als Anfang reicht nicht, zwei sichere Treffer entscheidet niemand allein
        self.assertEqual(titles.steam_candidates(titles.new_title("Zeta"), [hit("7", "Zeta Book Two")]), (None, []))
        two = [hit("8", "Zeta VR"), hit("9", "Zeta XR")]
        self.assertEqual(titles.steam_candidates(titles.new_title("Zeta"), two), (None, two))

    def test_todo_and_task(self):
        d = empty()
        a, _ = titles.upsert(d, "Star Forge", "5555555555555501")
        b, _ = titles.upsert(d, "Desk Racer", "5555555555555502")
        c, _ = titles.upsert(d, "Quiet Garden", "5555555555555503")
        for k in (a, b, c):
            d["titles"][k].update(wish=True, opinion={"at": "2026-11-01", "fassung_grund": "Nur im Meta Store"})
        d["titles"][a]["sheet"] = {"gg": 9.0}
        d["titles"][b]["steam_near"] = [{"appid": "3000501", "name": "Desk Racer - Night Edition"}]
        rows = [x for x in titles.todo(d) if x["kind"] == "pcver"]
        self.assertEqual([x["key"] for x in rows], [b, a])
        text = aufgaben.tasks(d)["pcver"]
        self.assertIn("Desk Racer - Night Edition", text)
        self.assertNotIn("9.0", text)
        ans = json.dumps({"app": aufgaben.MARK, "liste": "pcver", "antworten": [
            {"id": a, "antwort": "keine", "grund": "nur für die Quest"}, {"id": b, "antwort": "3000502"}, {"id": c, "antwort": "keine"}]})
        res = aufgaben.apply(ans, d, dry=False)
        self.assertEqual((res["n"], len(res["skipped"])), (2, 1))
        self.assertEqual((d["titles"][a]["steam_none"]["why"], d["titles"][b]["steam_appid"]), ("nur für die Quest", "3000502"))
        self.assertNotIn("steam_near", d["titles"][b])
        left = titles.todo(d)
        self.assertEqual([x for x in left if x["kind"] == "pcver"], [])
        # Die Meinung kennt die Steam-Fassung noch nicht: neu recherchieren
        self.assertEqual([(x["key"], x["why"]) for x in left if x["kind"] == "opinion"], [(b, "Steam-Fassung erst nach der Recherche gefunden")])
        self.assertEqual((d["titles"][b]["steam_sure"], d["titles"][b]["steam_res"]), (False, "3000502"))
        # 0.11.64: gekauft im Meta Store mit Crossbuy: der Kauf gilt schon am PC, keine neue Recherche
        d["titles"][b].update(wish=False, owned={"meta": {"src": "meta"}})
        ask = lambda: [x["key"] for x in titles.todo(d) if x["kind"] == "opinion"]
        self.assertEqual(ask(), [b])
        d["titles"][b]["opinion"]["crossbuy"] = True
        self.assertEqual(ask(), [])

    def test_answers_in_any_order(self):
        """0.11.65: Behandelt die Meinung die Fassung schon, bleibt sie gültig, auch wenn die Kennung erst danach kommt."""
        ask = lambda d: [x["key"] for x in titles.todo(d) if x["kind"] == "opinion"]
        both = {"name": "Star Forge", "meta_id": "5555555555555501", "steam_appid": "3000501", "fassung": "pc", "mehrspieler": "keiner", "fazit": "gut"}
        for item, again in ((both, False), (dict(both, meta_id=""), True),
                            (dict(both, meta_id="", quellen=[{"url": "https://vrdb.app/game/5555555555555501"}]), False)):
            d = empty()
            k, _ = titles.upsert(d, "Star Forge", steam_appid="3000501")
            d["titles"][k]["wish"] = True
            imports.import_opinions(d, json.dumps({"app": imports.OPINION_MARK, "titles": [item]}), dry=False)
            self.assertEqual(ask(d), [])
            d["titles"][k]["opinion"]["at"] = "2026-11-01"
            k = titles.set_ids(d, k, meta_id="5555555555555501")
            self.assertEqual(ask(d), [k] if again else [])

    def test_other_version(self):
        """0.11.58: Eine Antwort trägt eine Fassung auch nach, wenn das Tool nicht danach fragt; Quest-Fassungen unter ähnlichem
        Namen sind Vorschläge unter „Ohne Meta-ID“."""
        d = empty()
        a, _ = titles.upsert(d, "Star Forge", steam_appid="3000501")
        b, _ = titles.upsert(d, "Desk Racer", "5555555555555502", "3000502")
        c, _ = titles.upsert(d, "Quiet Garden VR", steam_appid="3000503")
        for k in (a, b, c):
            d["titles"][k].update(wish=True, opinion={"at": "2026-11-01", "fassung_grund": "Nur bei Steam"})
        ans = lambda *x: json.dumps({"app": aufgaben.MARK, "liste": "meta", "antworten": [{"id": k, "antwort": v} for k, v in x]})
        res = aufgaben.apply(ans((a, "5555555555555501"), (b, "5555555555555509"), (c, "keine")), d, dry=False)
        self.assertEqual((res["n"], len(res["skipped"])), (1, 2))          # b hat schon eine Meta-ID, nach c fragt das Tool nicht
        self.assertEqual((d["titles"][a]["meta_id"], d["titles"][b]["meta_id"]), ("5555555555555501", "5555555555555502"))
        self.assertEqual([(x["key"], x["why"]) for x in titles.todo(d)], [(a, "Quest-Fassung erst nach der Recherche gefunden")])
        d["titles"][c].update(meta_miss=titles.now_iso(), meta_near=[{"meta_id": "5555555555555503", "name": "Quiet Garden: Act 1", "url": ""}])
        self.assertEqual([x["cands"][0]["name"] for x in titles.todo(d) if x["kind"] == "meta"], ["Quiet Garden: Act 1"])
        self.assertIn("5555555555555503", aufgaben.tasks(d)["meta"])
        titles.no_meta(d["titles"][c])
        self.assertFalse([x for x in titles.todo(d) if x["kind"] == "meta"])

    def test_meta_candidates(self):
        card = lambda i, n: {"meta_id": str(i), "name": n, "path": f"/game/x-{i}/"}
        def names(title, *cards):
            sure, near = titles.meta_candidates(titles.new_title(title), [card(i, n) for i, n in enumerate(cards)])
            return sure and sure["name"], [c["name"] for c in near]
        self.assertEqual(names("Star Forge", "Star Forge: Definitive Edition")[0], "Star Forge: Definitive Edition")
        self.assertEqual(names("Star Forge VR", "Star Forge: Oculus Quest Edition")[0], "Star Forge: Oculus Quest Edition")
        self.assertEqual(names("Star Forge", "Star Forge DX", "Star Forge - Demo", "Star Forge 2"), (None, ["Star Forge DX"]))
        self.assertEqual(names("ZETARO: VR vs. PC", "ZETARO", "Zetaro Nights"), (None, ["ZETARO"]))
        self.assertEqual(names("Quiet Garden", "Loud Garden"), (None, []))
        self.assertEqual(titles.meta_candidates(titles.new_title("Star Forge"), [dict(card(1, "Star Forge Act 2"), path="/add-on/x-1/"),
                                                                                 dict(card(2, "Star Forge Bundle"), path="/bundle/x-2/")]), (None, []))
        self.assertEqual(titles._kern("Star Forge - The Complete Edition"), ["star", "forge"])
        self.assertTrue(titles.named(titles.new_title("Max & Mia"))("Max and Mia"))

    def test_unreleased(self):
        from app import muster
        today = "2026-12-22"
        for s, want in (("Bald verfügbar", True), ("Q1 2027", True), ("24. Dez. 2026", True), ("3. März 2021", False), ("", False)):
            self.assertEqual(muster.unreleased(s, today), want, s)
        d = empty()
        k, _ = titles.upsert(d, "Star Forge", "5555555555555501", "3000501")
        t = d["titles"][k]
        now = "2026-12-22T01:00:00+00:00"
        t.update(wish=True, live={"meta": {"price": 9.0, "base": 9.0, "at": now}, "steam": {"price": 0.0, "base": 0.0, "at": now}},
                 sdet={"date": "Bald verfügbar"})
        at = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
        r = library.row(k, t, at=at, hist={}, data=d)
        self.assertEqual((r["steam_soon"], r["pc_best"], "steam" in r["live"]), ("Bald verfügbar", None, False))
        w = library.where_buy(r)
        self.assertEqual((w["shop"], w["why"][0]["text"]), ("meta", "bei Steam noch nicht erschienen"))
        # erschienen und kostenlos: 0 € bleibt
        t["sdet"] = {"date": "3. März 2021"}
        self.assertEqual(library.row(k, t, at=at, hist={}, data=d)["pc_best"]["price"], 0.0)

    def test_not_mine(self):
        from app import besitz
        d = empty()
        k, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        d["titles"][k]["steam_sure"] = True
        d["steam_play"] = {"3000030": [10, "", "Comet Chase"]}
        sn = [{"name": "Orbit Golf", "source": "Steam", "vr": True}]
        accounts.apply_sharenite(d, sn)
        self.assertEqual(besitz.settle(d, [k], mine=False), 1)
        self.assertEqual((d["titles"][k]["owned"], besitz.check(d)["doubt"]), ({}, []))
        accounts.apply_sharenite(d, sn)                          # trägt den Besitz nicht wieder ein
        self.assertEqual((d["titles"][k]["owned"], besitz.check(d)["doubt"]), ({}, []))
        accounts.apply_steam(d, [{"appid": "3000040", "name": "Orbit Golf"}], None, {"3000040": {"name": "Orbit Golf", "vr": True}})
        self.assertEqual(d["titles"][k]["owned"]["pc"]["src"], "steam")       # das Steam-Konto weiß es besser
        self.assertNotIn("own_no", d["titles"][k])


class TestAufgaben(unittest.TestCase):
    """0.10.24: Aufträge zu „Zu erledigen“ und ihre Antworten."""

    def ans(self, kind, *rows):
        return json.dumps({"app": aufgaben.MARK, "liste": kind, "antworten": list(rows)})

    def test_meta(self):
        d = empty()
        a, _ = titles.upsert(d, "Glass Tide", "", "")
        b, _ = titles.upsert(d, "Desk Racer", "", "")
        c, _ = titles.upsert(d, "Party Pack Bundle", "", "")
        for k in (a, b, c):
            d["titles"][k]["meta_miss"] = "2026-11-01T00:00:00+00:00"
        rows = aufgaben.items("meta", d)
        self.assertEqual({r["id"]: r.get("bundle", False) for r in rows}, {a: False, b: False, c: True})
        text = aufgaben.task("meta", rows, today="2026-11-03")
        self.assertIn('"liste": "meta"', text)
        self.assertIn(f'{{"id": "{c}", "name": "Party Pack Bundle", "bundle": true}}', text)
        self.assertNotIn("Herkunft", text)
        answer = self.ans("meta", {"id": a, "antwort": "5555555555555555", "grund": "Store-Seite", "quellen": ["https://example.org/x", "javascript:alert(1)"]},
                          {"id": b, "antwort": "keine", "grund": "nur am Bildschirm"},
                          {"id": c, "antwort": "", "enthalten": [{"name": "Ring Toss", "meta_id": "6666666666666666"}, {"name": "x", "meta_id": "abc"}]},
                          {"id": "gibt-es-nicht", "antwort": "1234567"})
        res = aufgaben.apply(answer, d)
        self.assertEqual((res["dry"], res["n"], res["skipped"]), (True, 3, ["gibt-es-nicht (nicht offen)"]))
        self.assertEqual(res["entries"][0]["quellen"], ["https://example.org/x"])
        self.assertEqual(d["titles"][a]["meta_id"], "")                 # Vorschau ändert nichts
        aufgaben.apply(answer, d, dry=False)
        self.assertEqual(d["titles"][a]["meta_id"], "5555555555555555")
        self.assertEqual(d["titles"][b]["meta_none"]["why"], "nur am Bildschirm")
        self.assertEqual(d["titles"][c]["contains"], ["meta-6666666666666666"])
        self.assertEqual([x for x in titles.todo(d) if x["kind"] == "meta"], [])

    def test_steam_and_pairs(self):
        d = empty()
        a, _ = titles.upsert(d, "Glass Tide", "", "3000041")
        b, _ = titles.upsert(d, "Cloud Harbor", "", "3000042")
        c, _ = titles.upsert(d, "Moon Diver", "", "3000043")
        for k in (a, b, c):
            d["titles"][k].update(steam_sure=False, steam_doubt="laut Steam ohne VR: x")
        m, _ = titles.upsert(d, "Sky Garden VR", "7777777777777777", "")
        p, _ = titles.upsert(d, "Sky Garden", "", "3000044")
        self.assertEqual(len(aufgaben.items("sug", d)), 1)
        aufgaben.apply(self.ans("steam", {"id": a, "antwort": "passt"}, {"id": b, "antwort": "falsch"},
                                {"id": c, "antwort": "3000050"}), d, dry=False)
        self.assertEqual((d["titles"][a]["steam_sure"], d["titles"][a]["steam_hand"]), (True, True))
        self.assertEqual((d["titles"][b]["steam_appid"], d["titles"][b]["steam_wrong"]), ("", ["3000042"]))
        self.assertEqual((d["titles"][c]["steam_appid"], d["titles"][c]["steam_sure"]), ("3000050", False))
        res = aufgaben.apply(self.ans("sug", {"id": f"{m}|{p}", "antwort": "dasselbe", "behalten": "Sky Garden"}), d, dry=False)
        self.assertEqual(res["entries"][0]["what"], "dasselbe, als „Sky Garden“")
        self.assertIn(p, d["titles"])
        self.assertNotIn(m, d["titles"])
        self.assertEqual(d["titles"][p]["meta_id"], "7777777777777777")
        with self.assertRaises(ValueError):
            aufgaben.apply(json.dumps({"app": "vr-navigator-meinungen", "titles": []}), d)

    def test_other_lists_via_act(self):
        d, seen = empty(), []
        near = [{"key": "retro:gb:x", "name": "Pixel Quest", "system": "GB", "near": "Pixel Quest DX"}]
        own = [{"key": "retro:gb:y", "name": "Brick Fall", "system": "GB", "diff": [{"f": "genre", "own": "Action", "other": "libretro: Puzzle; IGDB: Puzzle", "src": "libretro und IGDB"}]}]
        pc = [{"key": "lantern", "name": "Lantern Keep", "kind": "cand", "cands": [{"appid": "1", "name": "Lantern Keep"}, {"appid": "2", "name": "Lantern Keep"}]}]
        self.assertEqual(aufgaben.items("own", d, own=own)[0]["andere"], "libretro: Puzzle; IGDB: Puzzle")
        self.assertEqual(set(aufgaben.tasks(d, near, own, pc)), {"near", "own", "pcid"})
        act = lambda kind, key, val: seen.append((kind, key, val))
        aufgaben.apply(self.ans("near", {"id": "retro:gb:x", "antwort": "Dasselbe"}), d, near, own, pc, dry=False, act=act)
        aufgaben.apply(self.ans("own", {"id": "retro:gb:y", "antwort": "quellen"}), d, near, own, pc, dry=False, act=act)
        res = aufgaben.apply(self.ans("pcid", {"id": "lantern", "antwort": "3"}), d, near, own, pc, dry=False, act=act)
        self.assertEqual(res["skipped"], ["Lantern Keep (Steam 3 stand nicht zur Wahl)"])
        aufgaben.apply(self.ans("pcid", {"id": "lantern", "antwort": "2"}), d, near, own, pc, dry=False, act=act)
        self.assertEqual(seen, [("near", "retro:gb:x", True), ("own", "retro:gb:y", True), ("pcid", "lantern", "2")])

    def test_opinions_collection(self):
        # 0.10.25: erst Wünsche, dann deine VR-Sammlung mit nur einer Fassung; Zweitkauf aus der Recherche
        d = empty()
        w, _ = titles.upsert(d, "Glass Tide", "5555555555555555", "")
        d["titles"][w]["wish"] = True
        o, _ = titles.upsert(d, "Cloud Harbor", "7777777777777777", "3000042")
        d["titles"][o]["owned"] = {"pc": {"src": "steam", "label": "Steam"}}
        flat, _ = titles.upsert(d, "Paper Kite", "", "3000044")             # 0.11.30: keine Quest-Fassung bekannt
        d["titles"][flat]["owned"] = {"pc": {"src": "steam", "label": "Steam"}}
        both, _ = titles.upsert(d, "Moon Diver", "6666666666666666", "3000043")
        d["titles"][both]["owned"] = {"pc": {"src": "steam", "label": "Steam"}, "meta": {"src": "meta"}}
        task = imports.opinion_task(d)
        self.assertLess(task.index("Glass Tide"), task.index("Cloud Harbor"))
        self.assertIn('"gekauft": "Steam"', task)
        self.assertNotIn("Moon Diver", task)
        self.assertNotIn("Paper Kite", task)
        self.assertIn("zweitkauf", task)
        o2 = imports.parse_opinions({"app": imports.OPINION_MARK, "titles": [
            {"name": "Cloud Harbor", "steam_appid": "3000042", "zweitkauf": True, "zweitkauf_grund": "Quest-Fassung mit mehr Inhalt"},
            {"name": "Glass Tide", "zweitkauf": "ja"}]})
        self.assertEqual((o2[0]["zweitkauf"], o2[0]["zweitkauf_grund"], o2[1]["zweitkauf"]), (True, "Quest-Fassung mit mehr Inhalt", None))

    def test_second_purchase(self):
        # 0.10.26: Zweitkauf laut Recherche: andere Fassung in „Jetzt“, wenn sie nah am Tief reduziert ist
        d = empty()
        now = "2026-10-20T10:00:00+00:00"
        k, _ = titles.upsert(d, "Comet Chase", "5555555555555555", "3000030")
        d["titles"][k].update(owned={"meta": {"src": "meta"}}, opinion={"zweitkauf": True, "zweitkauf_grund": "PC-Fassung mit Mods"},
                              live={"steam": {"price": 12.0, "base": 40.0, "discount": 70, "at": now},
                                    "gg": {"retail": 12.0, "retail_low": 11.0, "at": now}})
        k2, _ = titles.upsert(d, "Orbit Golf", "6666666666666666", "3000040")
        d["titles"][k2].update(owned={"meta": {"src": "meta"}}, opinion={"zweitkauf": False},
                               live={"steam": {"price": 12.0, "base": 40.0, "discount": 70, "at": now}})
        self.assertEqual((library.second_shop(d["titles"][k]), library.second_shop(d["titles"][k2])), ("steam", ""))
        self.assertEqual(set(sync._targets(d)), {k})
        v = library.view(d, at=datetime(2026, 10, 20, 12, tzinfo=timezone.utc), hist={})
        self.assertEqual([(r["name"], r.get("second")) for r in v["now"]], [("Comet Chase", "steam")])
        self.assertTrue(v["now"][0]["buy"]["why"][0]["text"].endswith("PC-Fassung mit Mods"))

    def test_wheel_and_vrmod(self):
        # 0.10.26: Recherche zu Spielen der Sammlung, eingetragen über act
        games = [{"key": "steam:1", "name": "Dust Rally", "system": "PC", "wheel": {"src": [], "tags": ["Racing"]}},
                 {"key": "steam:2", "name": "Track Pro", "system": "PC", "wheel": {"src": ["SimHub"], "tags": []}},
                 {"key": "steam:3", "name": "Cave Story Remix", "system": "PC", "score": 70},
                 {"key": "steam:4", "name": "Sky Fort", "system": "PC", "score": 90},
                 {"key": "steam:5", "name": "Star Ride", "system": "PC", "vr": True},
                 {"key": "steam:6", "name": "Old Mill", "system": "PC", "vrmod": ["OpenXR"]}]
        d, seen = empty(), []
        self.assertEqual([x["id"] for x in aufgaben.items("wheel", d, games=games)], ["steam:1"])
        self.assertEqual([x["id"] for x in aufgaben.items("vrmod", d, games=games)], ["steam:4", "steam:3", "steam:1", "steam:2"])
        text = aufgaben.tasks(d, games=games)["vrmod"]
        self.assertIn("auch „nein“", text)
        act = lambda kind, key, val: seen.append((kind, key, val.get("v"), val.get("ok"), val.get("mod")))
        res = aufgaben.apply(self.ans("vrmod", {"id": "steam:4", "antwort": "ja", "mod": "UEVR"}, {"id": "steam:3", "antwort": "nein"}),
                             d, games=games, dry=False, act=act)
        self.assertEqual([e["what"] for e in res["entries"]], ["VR per Mod: UEVR", "kein VR-Mod"])
        aufgaben.apply(self.ans("wheel", {"id": "steam:1", "antwort": "teilweise"}, {"id": "steam:2", "antwort": "ja"}),
                       d, games=games, dry=False, act=act)
        self.assertEqual(seen, [("vrmod", "steam:4", None, True, "UEVR"), ("vrmod", "steam:3", None, False, ""),
                                ("wheel", "steam:1", "teilweise", None, None)])

    def test_uevr(self):
        # 0.11.5: Qualität der UEVR-Profile; neu gefragt nach dem Alter des Spiels (ab 0.11.50) oder mit jüngerem Profil im Hub
        u = {"n": 2, "dof": "6dof", "mc": True, "date": "2026-05-02"}
        games = [{"key": "steam:1", "name": "Quiet Garden", "system": "PC", "score": 80, "uevr": u},
                 {"key": "steam:2", "name": "Lantern Hollow", "system": "PC", "score": 90, "uevr": dict(u, n=1, dof="3dof", mc=False)},
                 {"key": "steam:3", "name": "Comet Chase", "system": "PC"},
                 {"key": "steam:4", "name": "Moon Rover", "system": "PC", "uevr": u,
                  "uevr_r": {"v": "gut", "at": "2026-11-01T10:00:00+00:00"}}]
        d = empty()
        rows = aufgaben.items("uevr", d, games=games)
        self.assertEqual([x["id"] for x in rows], ["steam:2", "steam:1"])           # besser bewertet zuerst
        self.assertEqual(rows[1], {"id": "steam:1", "name": "Quiet Garden", "profile": 2, "schlagwoerter": "6DOF, Motion Controls",
                                   "juengstes_profil": "2026-05-02"})
        g4 = games[3]
        self.assertFalse(aufgaben.uevr_due(g4, today="2026-12-14"))
        self.assertFalse(aufgaben.uevr_due(g4, today="2027-05-01"))                 # ab 0.11.50 nicht mehr nach 180 Tagen
        self.assertTrue(aufgaben.uevr_due(g4, today="2027-11-02"))                  # Erscheinen unbekannt: nach einem Jahr
        self.assertFalse(aufgaben.uevr_due(dict(g4, year="2015"), today="2028-06-01"))   # altes Spiel: erst nach drei Jahren
        self.assertTrue(aufgaben.uevr_due(dict(g4, year="2015"), today="2029-11-01"))
        self.assertTrue(aufgaben.uevr_due(dict(g4, uevr=dict(u, date="2026-12-01")), today="2026-12-14"))   # neues Profil
        text = aufgaben.tasks(d, games=games)["uevr"]
        self.assertIn("uevr-profiles.com", text)
        self.assertIn('"steuerung": "6dof"', text)
        seen = []
        act = lambda kind, key, val: seen.append((kind, key, val))
        res = aufgaben.apply(self.ans("uevr", {"id": "steam:2", "antwort": "Gut", "steuerung": "6DOF", "profil": "Mala v2",
                                               "probleme": "Menüs flach", "grund": "Berichte Okt. 2026", "quellen": ["https://example.org/a", "ftp://x"]},
                                      {"id": "steam:1", "antwort": "unklar"}, {"id": "steam:4", "antwort": "gut"},
                                      {"id": "steam:3", "antwort": "gut"}),
                             d, games=games, dry=False, act=act)
        self.assertEqual([e["what"] for e in res["entries"]], ["UEVR gut spielbar, 6DOF"])
        self.assertEqual(res["skipped"], ["Quiet Garden (unklar)", "steam:4 (nicht offen)", "steam:3 (nicht offen)"])
        (kind, key, rec), = seen
        self.assertEqual((kind, key, rec["v"], rec["ctl"], rec["profil"], rec["probleme"], rec["quellen"]),
                         ("uevr", "steam:2", "gut", "6dof", "Mala v2", "Menüs flach", ["https://example.org/a"]))
        # unbekannte Steuerung bleibt leer
        seen.clear()
        aufgaben.apply(self.ans("uevr", {"id": "steam:1", "antwort": "spielbar", "steuerung": "Tastatur"}), d, games=games, dry=False, act=act)
        self.assertEqual((seen[0][2]["v"], seen[0][2]["ctl"]), ("spielbar", ""))

    def test_folge_recherche(self):
        """0.11.52: kommt ein Spiel wieder, steht das alte Ergebnis im Auftrag und soll geprüft werden; „unklar“ und „nein“
        warten bis zur Wiedervorlage, statt im nächsten Auftrag wieder vorn zu stehen."""
        u = {"n": 1, "date": "2026-12-01"}
        old = {"v": "schlecht", "ctl": "gamepad", "probleme": "Menüs flach", "profil": "", "grund": "Berichte", "quellen": ["https://example.org/a"],
               "at": "2026-11-01T10:00:00+00:00"}
        games = [{"key": "steam:1", "name": "Quiet Garden", "system": "PC", "uevr": u, "uevr_r": old}]
        e, = aufgaben.items("uevr", empty(), games=games)
        self.assertEqual(e["bisher"], {"stand": "2026-11-01", "antwort": "schlecht", "steuerung": "gamepad", "probleme": "Menüs flach",
                                       "grund": "Berichte", "quellen": ["https://example.org/a"]})
        self.assertIn(aufgaben.REVIEW, aufgaben.task("uevr", [e]))
        self.assertNotIn(aufgaben.REVIEW, aufgaben.task("uevr", [{"id": "x", "name": "Neu"}]))
        # VR-Mods: „nein“ und „unklar“ kommen nach dem Alter des Spiels wieder, hinter den ungeprüften; „ja“ nicht
        today = titles.now_iso()
        games = [{"key": "steam:1", "name": "Sky Fort", "system": "PC", "score": 95, "vrmod_r": {"ok": False, "at": "2020-01-01", "grund": "nichts gefunden"}},
                 {"key": "steam:2", "name": "Star Ride", "system": "PC", "vrmod_r": {"ok": False, "unklar": True, "at": today}},
                 {"key": "steam:3", "name": "Old Mill", "system": "PC", "vrmod_r": {"ok": True, "at": "2020-01-01"}},
                 {"key": "steam:4", "name": "Dust Rally", "system": "PC"}]
        self.assertEqual(aufgaben.items("vrmod", empty(), games=games),
                         [{"id": "steam:4", "name": "Dust Rally"},
                          {"id": "steam:1", "name": "Sky Fort", "bisher": {"stand": "2020-01-01", "antwort": "nein", "grund": "nichts gefunden"}}])
        seen = []
        res = aufgaben.apply(self.ans("vrmod", {"id": "steam:4", "antwort": "unklar"}), empty(), games=games, dry=False, act=lambda *a: seen.append(a))
        self.assertEqual(res["entries"][0]["what"], "unklar, kommt später wieder")
        self.assertEqual((seen[0][2]["ok"], seen[0][2]["unklar"]), (False, True))

    def test_research_genre_kept(self):
        """0.11.56: kein Auftrag „Genre“ mehr; eine früher übernommene Antwort (0.11.52) gilt weiter."""
        self.assertNotIn("genre", aufgaben.TITLES)
        with self.assertRaises(ValueError):
            aufgaben.apply(self.ans("genre", {"id": "itch:2", "antwort": "Puzzle"}), empty(), games=[])
        r = {"genres": ["Puzzle", "Action"], "srcs": ["Playnite"]}
        collection.merge_research(r, {"g": ["Puzzle", "Abenteuer"]})
        self.assertEqual((r["genres"], r["gc"], r["srcs"]), (["Puzzle", "Abenteuer"], ["Puzzle"], ["Playnite", "Recherche"]))

    def test_flat_titles(self):
        """0.11.56: ein Spiel ohne VR verlässt die VR-Liste, bleibt in der PC-Sammlung und kommt nicht wieder."""
        d = empty()
        a, _ = titles.upsert(d, "Quiet Garden", "", "3000601")
        b, _ = titles.upsert(d, "Star Forge", "", "3000602")
        c, _ = titles.upsert(d, "Desk Racer", "", "3000603")
        w, _ = titles.upsert(d, "Moon Diver", "", "3000604")
        for k in (a, b, c, w):
            d["titles"][k]["owned"] = {"pc": {"src": "sharenite", "label": "Steam"}}
            titles.set_ids(d, k, steam_appid="")
        d["titles"][w]["wish"] = True
        flat = {"ok": True, "vr": False}
        col = {"games": {"steam:3000601": {"name": "Quiet Garden", "store": "Steam", "id": "3000601", "steam": flat},
                         "steam:3000602": {"name": "Star Forge", "store": "Steam", "id": "3000602", "steam": dict(flat, vr=True)},
                         "steam:3000603": {"name": "Ganz anderes Spiel", "store": "Steam", "id": "3000603", "steam": flat},
                         "steam:3000604": {"name": "Moon Diver", "store": "Steam", "id": "3000604", "steam": flat}}}
        self.assertEqual(collection.flat_titles(col, d), [])          # ob es eine Quest-Fassung gibt, ist noch offen
        for k in (a, b, c, w):
            d["titles"][k]["meta_miss"] = "2026-12-01T00:00:00+00:00"
        old = dict(d["titles"][a])
        self.assertEqual(collection.drop_flat(col, d), ["Quiet Garden"])
        self.assertEqual(sorted(d["titles"]), sorted([b, c, w]))      # VR laut Steam, fremde App und Wunsch bleiben
        self.assertIn("steam:3000601", col["games"])
        game = [{"name": "Quiet Garden", "vr": True, "source": "Steam", "console": False}]
        self.assertEqual(accounts.apply_sharenite(d, game), (0, []))
        self.assertIsNone(titles.find(d, "", "", "Quiet Garden"))
        titles.undrop(d, old)
        self.assertEqual(accounts.apply_sharenite(d, game), (0, ["Quiet Garden"]))
        # Antwort „kein VR“ aus dem Auftrag, etwa für ein Spiel aus einem anderen Laden
        res = aufgaben.apply(self.ans("meta", {"id": c, "antwort": "kein VR", "grund": "nur am Bildschirm"}), d, dry=False)
        self.assertEqual(res["entries"][0]["what"], "kein VR-Spiel, verlässt die VR-Liste")
        self.assertNotIn(c, d["titles"])
        self.assertEqual(d["no_vr"]["desk racer"]["why"], "nur am Bildschirm")

    def test_steam_doubt_waits_for_release(self):
        """0.11.56: Vor dem Erscheinen steht VR bei Steam oft noch nicht da; der Titel kommt erst danach in die Liste."""
        d = empty()
        a, _ = titles.upsert(d, "Star Forge", "5555555555555501", "3000611")
        d["titles"][a].update(steam_sure=False, steam_doubt="laut Steam ohne VR: Star Forge", sdet={"ok": True, "date": "Bald verfügbar"})
        self.assertEqual([x for x in titles.todo(d) if x["kind"] == "steam"], [])
        d["titles"][a]["sdet"]["date"] = "3. Nov. 2026"
        self.assertEqual([x["key"] for x in titles.todo(d) if x["kind"] == "steam"], [a])

    def test_steam_answer_is_not_asked_again(self):
        """0.11.57: Nennt die Recherche eine andere Steam-App, fragt der nächste Abgleich nicht wegen des Namens noch einmal;
        ohne VR schon. Der Auftrag nennt die Seite im Meta Store als Gegenstück."""
        d = empty()
        a, _ = titles.upsert(d, "Star Forge", "5555555555555501", "3000611")
        d["titles"][a].update(steam_sure=False, steam_doubt="Name bei Steam: Star Forge Arena")
        d["steam_apps"] = {"3000611": {"name": "Star Forge Arena", "vr": True}}
        x = next(x for x in titles.todo(d) if x["kind"] == "steam")
        self.assertEqual(x["steam"], "Star Forge Arena")
        task = aufgaben.items("steam", d)[0]
        self.assertEqual((task["meta_id"], task["meta_seite"]),
                         ("5555555555555501", "https://www.meta.com/de-de/experiences/star-forge/5555555555555501/"))
        aufgaben.apply(self.ans("steam", {"id": a, "antwort": "3000612", "grund": "umbenannt"}), d, dry=False)
        t = d["titles"][a]
        self.assertEqual((t["steam_appid"], t["steam_sure"], t["steam_res"]), ("3000612", False, "3000612"))
        self.assertEqual(titles.steam_verdict(t, {"name": "The Forge Legacy", "vr": True}), (True, ""))
        self.assertFalse(titles.steam_verdict(t, {"name": "The Forge Legacy", "vr": False})[0])
        self.assertFalse(titles.steam_verdict(dict(t, steam_appid="3000613"), {"name": "The Forge Legacy", "vr": True})[0])

    def test_vr_inside_the_name(self):
        """0.11.57: „Star Ride VR 2“ (Steam) und „Star Ride 2“ (Meta) sind ein Paar; die Suche bei QuestStoreDB findet es auch
        ohne „VR“, übernimmt aber keine ID, die schon ein anderer Titel trägt."""
        d = empty()
        m, _ = titles.upsert(d, "Star Ride 2", "4444444444444444")
        s, _ = titles.upsert(d, "Star Ride® VR 2", "", "3000620")
        titles.upsert(d, "Star Ride® VR 3", "", "3000621")
        sug = titles.suggestions(d)
        self.assertEqual([(x["a"], x["b"]) for x in sug], [(m, s)])
        self.assertEqual(([x["label"] for x in sug[0]["a_links"]], [x["url"] for x in sug[0]["b_links"]]),
                         (["Meta"], ["https://store.steampowered.com/app/3000620/"]))
        self.assertTrue(titles.names_match(d["titles"][m], "Star Ride® VR 2"))
        self.assertFalse(titles.names_match(d["titles"][m], "Star Ride® VR 3"))
        cards = [{"name": "Star Ride 2", "meta_id": "4444444444444444"}, {"name": "Star Ride", "meta_id": "4444444444444445"}]
        self.assertEqual(sync._pick(cards, d["titles"][s])["loose"], True)
        self.assertIsNone(sync._pick(cards * 2, d["titles"][s]))

    def test_spielerzahl_recherche(self):
        """0.11.91: Auftrag, Vorschau und Übernahme; zwei Websites bestätigen, eine bleibt violett; Tipps zu neuen Quellen."""
        from app import quellen
        store.DATA_DIR = tempfile.mkdtemp()
        store.save_data(empty())
        games = collection.parse("Name,Spiel-ID,Quelle,Plattformen,Features\n" + "".join(
            f"{n},{i},Steam,PC,{f} Multiplayer\n" for n, i, f in (("Far Bell", 3700401, "Online"), ("Brass Wall", 3700402, "Local"),
                                                                 ("Dim Harbor", 3700403, "Online"), ("Pale Coin", 3700404, "Online"))))
        for g in games.values():
            g["deku"] = {"slug": "x", "players": {"offline": [1, 1]}}
        store.save_json(collection.FILE, {"games": games})
        view = lambda: {r["key"]: r for r in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        todo = aufgaben.items("players", empty(), games=list(view().values()))
        self.assertEqual(todo[0]["name"], "Brass Wall")                 # violette zuerst
        self.assertEqual(len(todo), 4)
        self.assertEqual(next(x["bekannt"] for x in todo if x["name"] == "Far Bell"), "Online, ohne Zahl; DekuDeals: 1 an einem Gerät")
        self.assertIn('"quellen_tipps"', aufgaben.task("players", todo))
        self.assertNotIn('"quellen_tipps"', aufgaben.task("wheel", [{"id": "a", "name": "b"}]))
        ans = json.dumps({"app": aufgaben.MARK, "liste": "players", "antworten": [
            {"id": "steam:3700401", "antwort": "mehrspieler", "online": 4, "geraet": 1, "quellen": ["https://www.example.org/a", "https://example.com/b"]},
            {"id": "steam:3700402", "antwort": "mehrspieler", "geraet": "2", "quellen": ["https://example.org/c", "https://www.example.org/d"]},
            {"id": "steam:3700403", "antwort": "unklar"},
            {"id": "steam:3700404", "antwort": "mehrspieler", "online": 8}],
            "quellen_tipps": [{"seite": "example.org", "schnittstelle": "API", "grund": "nennt beide"}, "Unsinn"]})
        prev = server.import_todo(ans, dry=True)
        self.assertEqual((prev["n"], prev["skipped"]), (3, ["Pale Coin (ohne Quelle)"]))
        self.assertEqual(list(prev["tipps"]), ["example.org"])
        self.assertNotIn("r_players", json.dumps(store.load_json(eingaben.FILE, {})))
        self.assertEqual(store.load_json(quellen.TIPPS, {}), {})
        server.import_todo(ans, dry=False)
        rows = view()
        a, b, c = (rows[f"steam:370040{i}"] for i in (1, 2, 3))
        self.assertEqual((a["players"], a["pl_src"], a["plm"]["online"]), (4, collection.RECH_OK, [4, collection.RECH_OK]))
        self.assertEqual((b["players"], b["pl_src"]), (2, collection.RECH))       # zweimal dieselbe Website
        for r in (a, b):
            self.assertFalse(r.get("pl_doubt") or r.get("pl_local"))
        self.assertEqual((c["players"], bool(c["pl_local"])), (0, True))
        self.assertEqual([x["name"] for x in aufgaben.items("players", empty(), games=list(rows.values()))], ["Pale Coin"])
        f = {x["host"]: x for x in quellen.funde(rows.values(), store.load_json(quellen.TIPPS, {}))}
        self.assertEqual((f["example.org"]["n"], f["example.org"]["tool"], f["example.org"]["schnittstelle"]), (2, False, "API"))
        r = {"mp": ["multi", "online"], "mpc": [], "players": 0, "plm": {}, "pl_src": ""}
        collection.merge_players_r(r, {"v": "einzel", "quellen": ["https://example.org/a"]})
        self.assertEqual((r["mp"], r["solo_src"]), ([], collection.RECH))
        # nennt später eine Datenbank die Zahl, gilt sie
        r = {"mp": ["multi", "online"], "mpc": [], "players": 6, "plm": {"online": [6, "IGDB"]}, "pl_src": "IGDB"}
        collection.merge_players_r(r, {"v": "mehr", "on": 4, "quellen": ["https://example.org/a"]})
        self.assertEqual(r["plm"]["online"], [6, "IGDB"])

    def test_uevr_ueber_den_server(self):
        """Antwort einlesen: erst Vorschau, dann in eingaben.json; die Sammlung zeigt sie, der Auftrag lässt das Spiel aus."""
        from app import flat2vr
        store.DATA_DIR = tempfile.mkdtemp()
        store.save_data(empty())
        store.save_json(collection.FILE, F2_COL)
        store.save_json(flat2vr.UEVR_FILE, {"games": flat2vr.parse_uevr(json.dumps(F2_UEVR))})
        games = collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]
        due = [x["id"] for x in aufgaben.items("uevr", empty(), games=games)]
        self.assertIn("steam:1", due)
        text = self.ans("uevr", {"id": "steam:1", "antwort": "schlecht", "grund": "stürzt im zweiten Kapitel ab"})
        prev = server.import_todo(text, dry=True)
        self.assertEqual([e["what"] for e in prev["entries"]], ["UEVR schlecht spielbar"])
        self.assertNotIn("r_uevr", json.dumps(store.load_json(eingaben.FILE, {})))      # Vorschau schreibt nichts
        server.import_todo(text, dry=False)
        self.assertEqual(store.load_json(eingaben.FILE, {})["games"]["steam:1"]["r_uevr"]["v"], "schlecht")
        rows = {r["key"]: r for r in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        self.assertEqual(rows["steam:1"]["uevr_r"]["grund"], "stürzt im zweiten Kapitel ab")
        self.assertNotIn("steam:1", [x["id"] for x in aufgaben.items("uevr", empty(), games=list(rows.values()))])
        # ein neuer Playnite-Export oder Abgleich schreibt collection.json neu: die Recherche bleibt
        col = store.load_json(collection.FILE, collection.EMPTY)
        col["games"]["steam:1"].pop("r_uevr")
        store.save_json(collection.FILE, col)
        self.assertEqual(store.load_json(collection.FILE, collection.EMPTY)["games"]["steam:1"]["r_uevr"]["v"], "schlecht")

    def test_detect(self):
        self.assertEqual(imports.detect(json.dumps({"app": aufgaben.MARK, "liste": "meta"})), "todo")


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store.DATA_DIR = tempfile.mkdtemp()
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_collection_memo(self):
        # 0.8.14: die Sammlung bleibt berechnet, bis sich eine ihrer Dateien ändert
        store.save_json(collection.FILE, {"games": {}})
        a = server.collection_body()
        self.assertIs(server.collection_body(), a)
        col = store.load_json(collection.FILE, collection.EMPTY)
        col["games"]["pc:moon"] = {"name": "Moon Rover", "system": "PC"}
        store.save_json(collection.FILE, col)
        b = server.collection_body()
        self.assertIsNot(b, a)
        self.assertIn("Moon Rover", b[0].decode())
        self.assertEqual(gzip.decompress(b[1]), b[0])

    def test_collection_during_sync(self):
        """0.11.31: Während eines Abgleichs bekommt ein Abruf zum Lesen den letzten Stand, statt alles neu zu rechnen;
        nach einer eigenen Änderung, ohne Abgleich oder nach SYNC_STALE_S wird frisch gerechnet."""
        store.save_json(collection.FILE, {"games": {"pc:moon": {"name": "Moon Rover", "system": "PC"}}})
        a = server.collection_body()
        col = store.load_json(collection.FILE, collection.EMPTY)
        col["games"]["pc:star"] = {"name": "Star Hop", "system": "PC"}
        store.save_json(collection.FILE, col)
        real = sync.status_running
        sync.status_running = lambda: True
        try:
            with server.reading():
                self.assertIs(server.collection_body(), a)          # Abgleich schreibt: alter Stand, sofort
            with urllib.request.urlopen(self.base + "/api/collection") as r:
                self.assertNotIn("Star Hop", r.read().decode())
            server._wrote()                                         # eigene Änderung: frisch
            with server.reading():
                b = server.collection_body()
            self.assertIn("Star Hop", b[0].decode())
            for k in ("collection", "colview"):
                server._memo_at[k] -= server.SYNC_STALE_S + 1
            col["games"]["pc:glass"] = {"name": "Glass Tower", "system": "PC"}
            store.save_json(collection.FILE, col)
            with server.reading():
                self.assertIn("Glass Tower", server.collection_body()[0].decode())   # zu alt: frisch
        finally:
            sync.status_running = real
        col["games"]["pc:kite"] = {"name": "Paper Kite", "system": "PC"}
        store.save_json(collection.FILE, col)
        with server.reading():
            self.assertIn("Paper Kite", server.collection_body()[0].decode())       # ohne Abgleich: frisch

    def test_state_memo(self):
        # 0.10.15: der große Teil des Zustands bleibt berechnet, bis sich eine Datei ändert; Abgleich frisch
        server._warm(once=True)
        calls = []
        real = server._state_core
        server._state_core = lambda: calls.append(1) or real()
        try:
            a = server.state()
            self.assertEqual(calls, [])                  # schon vorab gerechnet
            self.assertIn("sync", a)
            d = store.load_data()
            d["marks"]["pc:moon"] = {"fav": True}
            store.save_data(d)
            b = server.state()
            self.assertEqual(calls, [1])
            self.assertEqual(b["marks"]["pc:moon"], {"fav": True})
            server.state()
            self.assertEqual(calls, [1])
        finally:
            server._state_core = real

    def test_versionshinweise(self):
        status, body = self.call("/api/neuigkeiten")
        self.assertEqual(status, 200)
        notes = json.loads(body)
        self.assertEqual(notes, json.loads(json.dumps(sources.NEUIGKEITEN)))
        self.assertEqual(notes[0][0], sources.VERSION)
        self.assertEqual(notes[0][0], json.loads(self.call("/api/state")[1])["version"])
        # 0.11.6: die ganze Geschichte ab 0.1.0, ohne Lücke, neueste zuerst; mit ?version= nur diese
        key = lambda v: tuple(map(int, v.split(".")))
        vs = [n[0] for n in notes]
        self.assertEqual(vs, sorted(set(vs), key=key, reverse=True))
        self.assertEqual(vs[-1], "0.1.0")
        for (a, b, _), c in zip(map(key, vs[1:]), vs[:-1]):
            c = key(c)
            self.assertTrue(c == (a, b, _ + 1) or (c[:2] > (a, b) and c[2] == 0), (a, b, _, c))
        for v, date, points in notes:
            self.assertRegex(date, r"^\d\d\.\d\d\.20\d\d$")
            self.assertTrue(points and all(p.strip() for p in points), v)
            self.assertNotIn("≈", " ".join(points))
        status, body = self.call("/api/neuigkeiten?version=" + sources.VERSION)
        self.assertEqual([n[0] for n in json.loads(body)], [sources.VERSION])
        self.assertEqual(json.loads(self.call("/api/neuigkeiten?version=9.9.9")[1]), [])

    def test_healthz(self):
        with tempfile.TemporaryDirectory() as data_dir, mock.patch.object(store, "DATA_DIR", data_dir):
            with mock.patch.object(store, "_load", side_effect=AssertionError("Datendatei gelesen")):
                status, raw = self.call("/healthz")
            self.assertEqual((status, json.loads(raw)), (200, {"ok": True, "why": "", "version": sources.VERSION}))
            self.assertFalse(os.listdir(data_dir))
            with mock.patch.object(betrieb.os, "access", return_value=False):
                status, raw = self.call("/healthz")
            self.assertEqual((status, json.loads(raw)["why"]), (503, "Datenordner nicht beschreibbar"))
        with mock.patch.dict(os.environ, {"ALLOWED_HOSTS": ""}):
            self.assertEqual(self.call("/healthz", host="unbekannt.example")[0], 421)

    def test_healthz_dienste(self):
        """0.11.96: /healthz prüft jeden Dienst im Hintergrund, nicht nur den Zeitplan, und nennt den beendeten."""
        namen = ["Abgleich", "Vorrechnen", "Sicherung", "Benachrichtigungen"]
        ende = threading.Event()
        try:
            with tempfile.TemporaryDirectory() as data_dir, mock.patch.object(store, "DATA_DIR", data_dir):
                for tot in [None] + namen:
                    laufend = [threading.Thread(target=ende.wait, name=n, daemon=True) for n in namen if n != tot]
                    for t in laufend:
                        t.start()
                    beendet = threading.Thread(target=int, name=tot, daemon=True)
                    beendet.start()
                    beendet.join()
                    with mock.patch.object(betrieb, "dienste", laufend + ([beendet] if tot else [])):
                        status, raw = self.call("/healthz")
                    self.assertEqual((status, json.loads(raw)), (503 if tot else 200, {
                        "ok": not tot, "why": f"Dienst läuft nicht mehr: {tot}" if tot else "", "version": sources.VERSION}))
        finally:
            ende.set()

    def test_dienste_beim_start(self):
        """main() trägt genau die gestarteten Dienste ein; ohne Zeitplan fehlt nur der Abgleich."""
        ende = threading.Event()
        halt = lambda *a, **k: ende.wait()
        with tempfile.TemporaryDirectory() as data_dir, mock.patch.object(store, "DATA_DIR", data_dir), \
                mock.patch.object(server, "ThreadingHTTPServer"), mock.patch.object(sync, "scheduler", halt), \
                mock.patch.object(server, "_warm", halt), mock.patch.object(server, "wartung", halt), \
                mock.patch.object(server.melden, "schleife", halt), mock.patch("builtins.print"):
            for auto, erwartet in (("1", ["Abgleich", "Vorrechnen", "Sicherung", "Benachrichtigungen"]),
                                   ("0", ["Vorrechnen", "Sicherung", "Benachrichtigungen"])):
                with mock.patch.object(betrieb, "dienste", []), mock.patch.dict(os.environ, {"AUTO_SYNC": auto}):
                    server.main()
                    self.assertEqual([t.name for t in betrieb.dienste], erwartet)
                    self.assertEqual(betrieb.gesund(), (True, ""))
            ende.set()

    def test_bilder_playstation(self):
        """0.11.43: PS4 und PS5 aus dem ROM-Ordner bekommen Bilder von IGDB (Plattform 48 und 167), Zeichen in Sony-Blau."""
        from app import bilder, probes, retro
        self.assertEqual((probes.IGDB_PLATFORMS["PS4"], probes.IGDB_PLATFORMS["PS5"]), (48, 167))
        self.assertEqual(retro.classify("PS4/Erfundenes Abenteuer [CUSA00001].pkg")[0], "PS4")
        self.assertEqual(retro.classify("PS5/Erfundenes Abenteuer.pkg")[0], "PS5")
        g = {"system": "PS5", "src": retro.SRC, "igdb": {"id": 1, "img": {"s": ["sc1abc"], "c": "co1abc"}}}
        self.assertEqual([p["k"] for p in bilder.pics(g)], ["szene", "huelle"])

    def test_bilder_wuensche(self):
        """0.11.34: der Bildspeicher holt auch die Bilder der Wünsche, nach denen der Sammlung; VR nur mit belegter
        Steam-Fassung, PC nur mit sicherer Steam-ID."""
        shot = lambda i: f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{i}/ss_w.600x338.jpg"
        lib = {"wishlist": [{"steam_sure": True, "info": {"screenshot": shot(1)}},
                            {"steam_sure": False, "info": {"screenshot": shot(2)}},
                            {"steam_sure": True, "steam_doubt": "anderes Spiel", "info": {"screenshot": shot(3)}}]}
        pcw = {"rows": [{"appid": "4", "screenshot": shot(4)}, {"appid": "5", "id_near": True, "screenshot": shot(5)},
                        {"appid": "", "screenshot": shot(6)}]}
        with mock.patch.object(sync.library, "view", return_value=lib), mock.patch.object(sync.pcwish, "view", return_value=pcw):
            rows = sync._wunsch_bilder({})
        head = lambda i: shot(i).replace("ss_w.600x338.jpg", "header.jpg")     # 0.11.48: Titelbild von Steam vorn
        self.assertEqual(sync.bildspeicher.wanted([{"screenshot": shot(0)}] + rows),
                         [head(0), head(1), head(4), shot(0), shot(1), shot(4)])

    def test_bilder_local(self):
        """0.11.19: Bilder lokal: Reihenfolge (erstes kleines Bild je Spiel, dann weitere, dann große), nur Bilder der
        bekannten Server, Speichern nach Inhalt, Abgleich mit Fehlversuchen, /bild aus dem Ordner oder Weiterleitung."""
        import http.client
        from app import bildspeicher
        cdn = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3000601/"
        rows = [{"key": "steam:3000601", "screenshot": cdn + "ss_1.600x338.jpg",
                 "shots": [[cdn + "ss_1.600x338.jpg", cdn + "ss_1.1920x1080.jpg"], [cdn + "ss_2.600x338.jpg", cdn + "ss_2.1920x1080.jpg"]]},
                {"key": "gog:x", "pic": {"t": "https://images.igdb.com/igdb/image/upload/t_screenshot_med/sc1.jpg",
                                         "f": "https://images.igdb.com/igdb/image/upload/t_1080p/sc1.jpg"}},
                {"key": "steam:guess", "screenshot": cdn + "ss_9.jpg", "guess": True},
                {"key": "evil", "pic": {"t": "https://example.org/x.jpg"}}]
        w = bildspeicher.wanted(rows)
        # 0.11.48: vorn das Titelbild von Steam (header.jpg), dann die Szenen
        self.assertEqual(w, [cdn + "header.jpg", "https://images.igdb.com/igdb/image/upload/t_screenshot_med/sc1.jpg",
                             cdn + "ss_1.600x338.jpg", cdn + "ss_2.600x338.jpg", cdn + "ss_1.1920x1080.jpg", cdn + "ss_2.1920x1080.jpg",
                             "https://images.igdb.com/igdb/image/upload/t_1080p/sc1.jpg"])
        self.assertFalse(bildspeicher.erlaubt("https://user:pw@images.igdb.com/a.jpg"))
        self.assertFalse(bildspeicher.erlaubt("http://images.igdb.com/a.jpg"))
        self.assertTrue(bildspeicher.erlaubt("https://cdn.akamai.steamstatic.com/a.jpg"))
        self.assertEqual(bildspeicher.speichern(w[0], b"<html>nein</html>"), 0)
        jpg = b"\xff\xd8\xff\xe0" + b"0" * 100
        # Abgleich: zwei Bilder je Lauf, eins fehlt bei der Quelle
        store.save_json(collection.FILE, {"games": {
            "steam:3000601": {"name": "Bildprobe", "store": "Steam", "id": "3000601", "system": "PC",
                              "steam": {"ok": True, "name": "Bildprobe", "screenshot": cdn + "ss_1.600x338.jpg",
                                        "shots": prices.pack_shots([[cdn + "ss_1.600x338.jpg", cdn + "ss_1.1920x1080.jpg"],
                                                                    [cdn + "ss_2.600x338.jpg", cdn + "ss_2.1920x1080.jpg"]])}}}})
        asked = []

        def fake(url, timeout=25, ua=None, headers=None, data=None, raw=False, meta=None):
            asked.append(url)
            if "ss_2.600" in url:
                raise sources.FetchError(url, 404)
            return jpg
        with mock.patch.object(sources, "fetch", fake), mock.patch.object(sync, "BILDER_MAX", 3), mock.patch.object(sync, "sleep", lambda s: None):
            logs = []
            with mock.patch.object(sync, "BILDER_LAUF", 1), mock.patch.object(sync, "progress") as step:
                r = sync._bilder(logs.append)
            self.assertEqual((r["saved"], r["ok"]), (2, True))
            # 0.11.63: Stand je Art [gesamt, offen], das fehlende Bild zählt nicht mit
            self.assertEqual((r["teile"], r["left"], r["runs"]), ([[1, 0], [1, 0], [2, 2]], 2, 2))
            self.assertIn("2 folgen in den nächsten Läufen (noch etwa 2 Läufe)", logs[-1])
            self.assertTrue(step.call_args[0][0].endswith(", 5 offen, davon jetzt"))
            self.assertEqual(asked, [cdn + "header.jpg", cdn + "ss_1.600x338.jpg", cdn + "ss_2.600x338.jpg"])
            asked.clear()
            sync._bilder(lambda m: None)            # der Fehlversuch wartet, weiter mit den großen
            self.assertEqual(asked, [cdn + "ss_1.1920x1080.jpg", cdn + "ss_2.1920x1080.jpg"])
            self.assertEqual(sync._bilder(lambda m: None)["teile"], [[1, 0], [1, 0], [2, 0]])
        self.assertEqual(bildspeicher.stand()["n"], 4)
        self.assertEqual(self.call("/api/betrieb")[0], 200)
        # /bild: gespeichert aus dem Ordner, sonst Weiterleitung, fremde Server nicht
        host, port = self.base.split("//")[1].split(":")

        def get(u):
            c = http.client.HTTPConnection(host, int(port))
            c.request("GET", "/bild?u=" + urllib.parse.quote(u, safe=""))
            res = c.getresponse()
            out = (res.status, res.getheader("Content-Type"), res.getheader("Location"), res.read())
            c.close()
            return out
        st, typ, loc, body = get(cdn + "ss_1.600x338.jpg")
        self.assertEqual((st, typ, body), (200, "image/jpeg", jpg))
        st, typ, loc, body = get(cdn + "ss_3.600x338.jpg")
        self.assertEqual((st, loc), (302, cdn + "ss_3.600x338.jpg"))
        self.assertEqual(get("https://example.org/x.jpg")[0], 404)
        # 0.11.32: fehlt bei der Quelle: /bild meldet es gleich, Sammlung und Einzelheiten zeigen das Bild nicht
        self.assertEqual(get(cdn + "ss_2.600x338.jpg")[:3], (404, "application/json; charset=utf-8", None))
        row = next(g for g in json.loads(self.call("/api/collection")[1])["games"] if g["key"] == "steam:3000601")
        self.assertEqual(row["screenshot"], cdn + "ss_1.600x338.jpg")
        det = json.loads(self.call("/api/details", {"keys": ["steam:3000601"]})[1])["games"]["steam:3000601"]
        self.assertEqual(det["shots"], [[cdn + "ss_1.600x338.jpg", cdn + "ss_1.1920x1080.jpg"]])     # ohne die fehlende
        self.assertEqual(bildspeicher.ohne_fehlende({"screenshot": cdn + "ss_2.600x338.jpg"}, bildspeicher.fehlend()), {})
        p1, p2 = {"t": "https://images.igdb.com/a.jpg"}, {"t": "https://images.igdb.com/b.jpg", "fb": "https://images.igdb.com/c.jpg"}
        self.assertEqual(bildspeicher.ohne_fehlende({"pic": p1, "pics": [p1, p2]}, {p1["t"], p2["t"]}), {"pic": p2, "pics": [p2]})
        r0 = {"pic": p1}
        self.assertIs(bildspeicher.ohne_fehlende(r0, {"https://images.igdb.com/z.jpg"}), r0)
        bildspeicher.fehlt([], "2026-12-16T00:00:00+00:00", [cdn + "ss_2.600x338.jpg"])     # später doch gespeichert
        self.assertNotIn(cdn + "ss_2.600x338.jpg", bildspeicher.fehlend())

    def test_bilder_steam_zuerst(self):
        """0.11.21: Ersatzbilder eines Steam-Spiels ohne gelesene Steam-Details werden nicht gespeichert (pic_wait),
        schon gespeicherte bleiben bis zur Klärung; danach räumt der Abgleich sie weg, je Lauf höchstens die Hälfte."""
        import shutil
        from app import bildspeicher, igdb
        shutil.rmtree(bildspeicher.ordner(), ignore_errors=True)             # ohne Bilder früherer Tests
        ig = igdb.compact({"id": 21, "name": "Comet Wait", "screenshots": [{"image_id": "scwait1"}]}, "PC")
        cdn = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3000701/"
        col = {"games": {"steam:3000701": {"name": "Comet Wait", "store": "Steam", "id": "3000701", "system": "PC",
                                           "igdb": dict(ig, at="2026-12-01", v=igdb.V)},
                         "gog:wait": {"name": "Gog Wait", "store": "GOG", "id": "wait", "system": "PC",
                                      "igdb": dict(ig, id=22, img={"s": ["scgog1"]}, at="2026-12-01", v=igdb.V)}}}
        store.save_json(collection.FILE, col)
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        self.assertTrue(rows["steam:3000701"]["pic_wait"])
        self.assertIn("igdb", rows["steam:3000701"]["pic"]["t"])          # angezeigt wird es trotzdem
        self.assertNotIn("pic_wait", rows["gog:wait"])
        alt = rows["steam:3000701"]["pic"]["t"]
        self.assertEqual(bildspeicher.wanted(list(rows.values()))[0], rows["gog:wait"]["pic"]["t"])
        self.assertNotIn(alt, bildspeicher.wanted(list(rows.values())))
        jpg = b"\xff\xd8\xff\xe0" + b"0" * 100
        bildspeicher.speichern(alt, jpg)                                      # aus einer früheren Version gespeichert
        self.assertEqual(bildspeicher.aufraeumen(list(rows.values())), 0)   # wartet noch auf Steam: bleibt
        # Steam-Details sind da und haben Bilder: das Ersatzbild wird nicht mehr gebraucht
        col["games"]["steam:3000701"]["steam"] = {"ok": True, "name": "Comet Wait", "screenshot": cdn + "ss_1.600x338.jpg", "at": "2026-12-16"}
        for i in range(3):
            bildspeicher.speichern(cdn + f"ss_{i + 1}.600x338.jpg", jpg)
        store.save_json(collection.FILE, col)
        rows = collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]
        self.assertNotIn("pic_wait", next(r for r in rows if r["key"] == "steam:3000701"))
        self.assertIn(cdn + "ss_1.600x338.jpg", bildspeicher.wanted(rows))
        self.assertEqual(bildspeicher.aufraeumen(rows), 0)                 # 0.11.36: erst nach GNADE_TAGE ohne Verwendung
        later = datetime.now(timezone.utc) + timedelta(days=bildspeicher.GNADE_TAGE + 1)
        self.assertEqual(bildspeicher.aufraeumen(rows, later), 2)          # Ersatzbild + 2 Szenen ohne Zeile, 4 gespeichert
        self.assertEqual(len(store.load_json(bildspeicher.FILE, {})["ungenutzt"]), 1)
        self.assertEqual(bildspeicher.aufraeumen(rows, later), 1)
        self.assertEqual(store.load_json(bildspeicher.FILE, {})["ungenutzt"], {})
        self.assertEqual(bildspeicher.aufraeumen([]), 0)                    # leere Sammlung: nichts löschen
        self.assertTrue(os.path.exists(bildspeicher.datei(cdn + "ss_1.600x338.jpg")[0]))

    def test_bilder_platz(self):
        """0.11.20: keine feste Grenze mehr: Reserve auf dem Datenträger, eigene Obergrenze in GB freiwillig."""
        from app import bildspeicher
        R = bildspeicher.RESERVE_MB
        self.assertEqual(bildspeicher.platz(0, 0, free_mb=R + 500), (500.0, ""))
        self.assertEqual(bildspeicher.platz(0, 0, free_mb=R - 1)[0], 0.0)
        self.assertIn("frei", bildspeicher.platz(0, 0, free_mb=R - 1)[1])
        self.assertEqual(bildspeicher.platz(2, 1500, free_mb=R + 10 ** 6), (548.0, ""))
        self.assertIn("Obergrenze", bildspeicher.platz(2, 2048, free_mb=R + 10 ** 6)[1])
        with mock.patch.object(bildspeicher, "frei_mb", lambda: None):       # Datenträger unbekannt: nur die eigene Grenze
            self.assertEqual(bildspeicher.platz(0, 0), (float("inf"), ""))
        self.assertEqual(self.call("/api/settings", {"bilder_gb": "viel"})[0], 400)
        self.assertEqual(self.call("/api/settings", {"bilder_gb": 30})[0], 200)
        self.assertEqual(sync.load_settings()["bilder_gb"], 30)
        self.assertEqual(json.loads(self.call("/api/betrieb")[1])["bilder"]["grenze_gb"], 30)
        self.assertEqual(self.call("/api/settings", {"bilder_gb": ""})[0], 200)
        self.assertEqual(sync.load_settings()["bilder_gb"], 0)
        # Abgleich: ist kein Platz, wird nichts angefragt; reicht er für ein Bild, hört der Lauf danach auf
        cdn = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/3000602/"
        store.save_json(collection.FILE, {"games": {"steam:3000602": {"name": "Platzprobe", "store": "Steam", "id": "3000602", "system": "PC",
            "steam": {"ok": True, "name": "Platzprobe", "screenshot": cdn + "ss_1.600x338.jpg",
                      "shots": prices.pack_shots([[cdn + "ss_1.600x338.jpg", cdn + "ss_1.1920x1080.jpg"],
                                                  [cdn + "ss_2.600x338.jpg", cdn + "ss_2.1920x1080.jpg"]])}}}})
        asked, logs = [], []

        def fake(url, timeout=25, ua=None, headers=None, data=None, raw=False, meta=None):
            asked.append(url)
            return b"\xff\xd8\xff\xe0" + b"0" * 100
        with mock.patch.object(sources, "fetch", fake), mock.patch.object(sync, "sleep", lambda s: None):
            with mock.patch.object(bildspeicher, "frei_mb", lambda: R - 5):
                r = sync._bilder(logs.append)
            self.assertEqual((asked, r["requests"]), ([], 0))
            self.assertIn("bleiben bei der Quelle", logs[-1])
            with mock.patch.object(bildspeicher, "frei_mb", lambda: R + 0.00001):
                r = sync._bilder(logs.append)
            self.assertEqual((asked, r["saved"]), ([cdn + "header.jpg"], 1))
            self.assertIn("kein Platz mehr", logs[-1])
            self.assertTrue(r["full"])
        # Hinweis in der Statuskarte, sobald der Bildspeicher voll ist
        v = {"data_ok": True, "has_data": False, "resting": [], "disk": {}}
        self.assertIn("Bildspeicher voll, 4 Bilder warten", betrieb.overall(v, {"sources": {"bilder": r}})[2])
        self.assertEqual(betrieb.overall(v, {"sources": {"bilder": {"ok": True, "saved": 3}}})[2], [])

    def call(self, path, body=None, ctype="application/json", host=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method="POST" if body is not None else "GET")
        if body is not None:
            req.add_header("Content-Type", ctype)
        if host:
            req.add_header("Host", host)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_flow(self):
        code, page = self.call("/")
        self.assertEqual(code, 200)
        self.assertIn(b"VR-Navigator", page)
        scripts = ui_scripts(page.decode("utf-8"))
        self.assertCountEqual(scripts, [f"js/{p.name}" for p in (STATIC / "js").glob("*.js")])
        self.assertEqual(scripts[-1], "js/app.js")  # Start erst nach den Ansichten
        for path in scripts:
            with self.subTest(path=path):
                self.assertEqual(self.call("/" + path)[0], 200)
        self.assertEqual(self.call("/../app/server.py")[0], 404)
        code, raw = self.call("/api/import", {"kind": "sheet", "text": SHEET, "dry": True})
        self.assertEqual(json.loads(raw)["n"], 4)
        self.assertEqual(json.loads(self.call("/api/state")[1])["counts"]["all"], 0)
        code, raw = self.call("/api/import", {"kind": "sheet", "text": SHEET, "dry": False})
        st = json.loads(raw)["state"]
        self.assertEqual(st["counts"]["wish"], 4)
        key = "meta-1111111111111111"
        code, raw = self.call("/api/title", {"key": key, "note": "Reddit: Quest-Fassung gleichwertig", "owned_meta": True})
        st = json.loads(raw)
        self.assertEqual(st["counts"]["meta"], 1)
        self.call("/api/title", {"key": key, "name": "Sky Garden Neu"})
        st = json.loads(self.call("/api/import", {"kind": "meta", "text": "Bestellnummer 9000000000000001\nGESAMT 1,99 €\nSky Garden\nGekauft", "dry": True})[1])
        self.assertEqual(st["new"], 0)
        self.call("/api/title", {"key": key, "name": "Sky Garden"})
        code, raw = self.call("/api/title", {"key": key, "steam_appid": "x1"})
        self.assertEqual(code, 400)
        code, raw = self.call("/api/title/new", {"name": "Neu", "link": "https://store.steampowered.com/app/42/"})
        self.assertIn("steam-42", [r["key"] for r in json.loads(raw)["wishlist"]])
        code, raw = self.call("/api/export")
        backup = json.loads(raw)
        self.assertEqual(len(backup["data"]["titles"]), 5)
        self.call("/api/title/delete", {"key": "steam-42"})
        code, raw = self.call("/api/restore", {"data": backup["data"]})
        self.assertEqual(json.loads(raw)["counts"]["all"], 5)

    def test_retro_import(self):
        text = ("ROMs/SNES/Star Hop (USA).sfc\nROMs/SNES/Pixel Kart (Europe) (En,De).sfc\n"
                "ROMs/GBA/Orbit Golf (Germany).gba\nROMs/snes_zip/Star Hop (USA).zip\n")
        n0 = json.loads(self.call("/api/collection")[1])["n"]
        code, body = self.call("/api/import", {"kind": "auto", "text": text, "dry": True})
        p = json.loads(body)
        self.assertEqual((code, p["kind"], p["n"], p["new"], p["systems"]), (200, "retro", 3, 3, {"SNES": 2, "GBA": 1}))
        self.assertEqual(json.loads(self.call("/api/collection")[1])["n"], n0)      # Vorschau speichert nichts
        p = json.loads(self.call("/api/import", {"kind": "retro", "text": text, "dry": False})[1])
        self.assertEqual(p["state"]["imports"]["retro"]["n"], 3)
        p = json.loads(self.call("/api/import", {"kind": "retro", "text": text.split("\n", 1)[1], "dry": False})[1])
        self.assertEqual((p["gone"], p["state"]["imports"]["retro"]["gone"]), (["Star Hop"], 1))
        code, body = self.call("/api/retro/gone", {"action": "drop"})
        self.assertEqual((code, json.loads(body)["changed"], json.loads(body)["collection"]["n"]), (200, 1, n0 + 2))
        self.assertEqual(self.call("/api/retro/gone", {"action": "nope"})[0], 400)
        self.assertEqual(self.call("/api/import", {"kind": "retro", "text": "nur Text", "dry": True})[0], 400)

    def test_f2vr_near(self):
        """0.11.9: ähnlicher Name zu einem VR-Port unter Zu erledigen: passt, falsch, zurück; fremde Eingaben gehen nicht."""
        from app import flat2vr
        col = {"games": {"steam:1": {"name": "Glass Tower: Definitive Edition", "store": "Steam", "id": "3000312"},
                         "steam:2": {"name": "Lantern Hollow", "store": "Steam", "id": "3000301"}}}
        store.save_json(collection.FILE, col)
        store.save_json(flat2vr.PORTS_FILE, {"v": flat2vr.V, "ports": flat2vr.parse_ports(json.dumps([f2_port("Glass Tower VR", ["Glass Tower"])]))})
        st = json.loads(self.call("/api/state")[1])
        self.assertEqual([(x["keys"], x["id"]) for x in st["f2vr_near"]], [(["steam:1"], "p:glass-tower-vr")])
        p = json.loads(self.call("/api/f2vr/near", {"keys": ["steam:1"], "id": "p:glass-tower-vr", "ok": True})[1])
        self.assertEqual(p["f2vr_near"], [])
        self.assertIsNone(p["rows"])            # PC-Spiel: die Oberfläche lädt die Sammlung neu (group_pc)
        rows = {r["key"]: r for r in json.loads(self.call("/api/collection")[1])["games"]}
        self.assertEqual(rows["steam:1"]["f2vr"][0]["name"], "Glass Tower VR")
        self.assertEqual(json.loads(self.call("/api/state")[1])["f2vr_near"], [])
        p = json.loads(self.call("/api/f2vr/near", {"keys": ["steam:1"], "id": "p:glass-tower-vr", "ok": None})[1])
        self.assertEqual(len(p["f2vr_near"]), 1)
        self.assertEqual(self.call("/api/f2vr/near", {"keys": ["steam:1"], "id": "javascript:x", "ok": True})[0], 400)
        self.assertEqual(self.call("/api/f2vr/near", {"keys": ["steam:9"], "id": "p:glass-tower-vr", "ok": True})[0], 400)

    def test_steamcol(self):
        """0.11.52: vermutete Steam-ID der Sammlung über Knopf und Auftrag, in eingaben.json; ebenso VR-Ports ähnlichen Namens."""
        from app import flat2vr
        store.save_json(collection.FILE, {"games": {
            "steam:3700910": {"name": "Quiet Garden", "system": "PC", "store": "Steam", "store_guess": True, "id": "3700910",
                              "steam": {"ok": True, "at": "2026-12-01", "name": "Stiller Hof"}},
            "steam:1": {"name": "Glass Tower: Definitive Edition", "store": "Steam", "id": "3000312"}}})
        store.save_json(flat2vr.PORTS_FILE, {"v": flat2vr.V, "ports": flat2vr.parse_ports(json.dumps([f2_port("Glass Tower VR", ["Glass Tower"])]))})
        st = json.loads(self.call("/api/state")[1])
        self.assertEqual([x["key"] for x in st["steamcol"]], ["steam:3700910"])
        self.assertIn("Stiller Hof", st["todo_tasks"]["steamcol"])
        self.assertIn("p:glass-tower-vr|steam:1", st["todo_tasks"]["f2vr"])
        self.assertNotIn("genre", st["research"])
        p = json.loads(self.call("/api/steamcol", {"key": "steam:3700910", "ok": True})[1])
        self.assertEqual(p["steamcol"], [])
        self.assertEqual(store.load_json(eingaben.FILE, {})["games"]["steam:3700910"]["steam_ok"], {"id": "3700910", "ok": True})
        self.assertEqual(json.loads(self.call("/api/state")[1])["steamcol"], [])
        self.assertEqual(len(json.loads(self.call("/api/steamcol", {"key": "steam:3700910", "ok": None})[1])["steamcol"]), 1)
        self.assertEqual(self.call("/api/steamcol", {"key": "steam:9", "ok": True})[0], 400)
        for kind, key, ans in (("steamcol", "steam:3700910", "falsch"), ("f2vr", "p:glass-tower-vr|steam:1", "passt")):
            server.import_todo(json.dumps({"app": aufgaben.MARK, "liste": kind, "antworten": [{"id": key, "antwort": ans}]}), dry=False)
        st = json.loads(self.call("/api/state")[1])
        self.assertEqual((st["steamcol"], st["f2vr_near"]), ([], []))
        rows = {r["key"]: r for r in json.loads(self.call("/api/collection")[1])["games"]}
        self.assertEqual(rows["steam:1"]["f2vr"][0]["name"], "Glass Tower VR")
        self.assertTrue(rows["steam:3700910"]["store_doubt"])

    def test_playnite_gone(self):
        """0.11.53: zwei Exporte nacheinander über den Server: Vorschau mit Vergleich, Fehlendes unter Zu erledigen, behalten
        und entfernen; ein umgezogenes Spiel behält Mein Stand und Recherchen."""
        store.save_json(collection.FILE, collection.EMPTY)
        head = "Name,Spiel-ID,Quelle,Plattformen,Genres\n"
        first = head + "".join(f"Spiel {n},{n},GOG,PC (Windows),Puzzle\n" for n in ("alpha", "beta", "gamma")) + "Paper Kite,777,Epic,PC (Windows),Puzzle\n"
        self.assertEqual(self.call("/api/import", {"kind": "playnite", "text": first, "dry": False})[0], 200)
        col, d = store.load_json(collection.FILE, collection.EMPTY), store.load_data()
        col["games"]["epic:777"]["r_wheel"] = {"v": "nein"}
        eingaben.save(col, ["epic:777"])
        d["marks"]["epic:777"] = {"s": "done"}
        store.save_data(d)
        second = head + "Spiel alpha,alpha,GOG,PC (Windows),Puzzle\nPaper Kite,888,Steam,PC (Windows),Puzzle\nSpiel neu,neu,GOG,PC (Windows),\n"
        n0 = len(store.load_json(collection.FILE, {})["games"])
        p = json.loads(self.call("/api/import", {"kind": "playnite", "text": second, "dry": True})[1])["collection"]["diff"]
        self.assertEqual([x["name"] for x in p["gone"]], ["Spiel beta", "Spiel gamma"])
        self.assertEqual([(x["name"], x["was"], x["store"]) for x in p["moved"]], [("Paper Kite", "Epic", "Steam")])
        self.assertEqual([x["name"] for x in p["new"]], ["Spiel neu"])
        self.assertEqual(len(store.load_json(collection.FILE, {})["games"]), n0)             # Vorschau speichert nichts
        st = json.loads(self.call("/api/import", {"kind": "playnite", "text": second, "dry": False})[1])["state"]
        self.assertEqual([x["key"] for x in st["playnite"]["gone"]], ["gog:beta", "gog:gamma"])
        self.assertEqual((st["marks"].get("steam:888"), st["marks"].get("epic:777")), ({"s": "done"}, None))
        col = store.load_json(collection.FILE, {})
        self.assertEqual(col["games"]["steam:888"]["r_wheel"], {"v": "nein"})
        self.assertNotIn("epic:777", col["games"])
        res = json.loads(self.call("/api/playnite/gone", {"action": "keep", "key": "gog:beta"})[1])
        self.assertEqual((res["changed"], [x["key"] for x in res["gone"]], res["collection"]), (1, ["gog:gamma"], None))
        res = json.loads(self.call("/api/playnite/gone", {"action": "drop", "all": True})[1])
        self.assertEqual((res["changed"], res["gone"]), (1, []))
        keys = [g["key"] for g in res["collection"]["games"]]
        self.assertIn("gog:beta", keys)
        self.assertNotIn("gog:gamma", keys)
        self.assertEqual(self.call("/api/playnite/gone", {"action": "drop", "key": "gog:beta"})[0], 400)
        self.assertEqual(self.call("/api/playnite/gone", {"action": "nope", "all": True})[0], 400)
        # derselbe Export noch einmal: nichts zu melden, Behaltenes kommt nicht wieder
        p = json.loads(self.call("/api/import", {"kind": "playnite", "text": second, "dry": True})[1])["collection"]["diff"]
        self.assertEqual([p[f + "_n"] for f in ("new", "gone", "moved", "changed", "account")], [0] * 5)

    def test_vrlink(self):
        """0.11.25: VR-Titel und Spiel trennen und wieder verbinden; getrennt behält der VR-Titel den gemeinsamen Stand."""
        store.save_json(collection.FILE, {"games": {"steam:3500001": {"name": "Orbit Golf", "store": "Steam", "id": "3500001"}}})
        d = store.load_data()
        k, _ = titles.upsert(d, "Orbit Golf", steam_appid="3500001")
        d["marks"]["steam:3500001"] = {"s": "started"}
        store.save_data(d)
        self.assertEqual(json.loads(self.call("/api/collection")[1])["vr_link"].get(k), "steam:3500001")
        p = json.loads(self.call("/api/vrlink", {"key": "steam:3500001", "title": k, "ok": False})[1])
        self.assertEqual(p["marks"]["vr:" + k], {"s": "started"})
        self.assertNotIn(k, json.loads(self.call("/api/collection")[1])["vr_link"])
        self.assertEqual(eingaben._games()["steam:3500001"]["vr_no"], [k])
        self.call("/api/vrlink", {"key": "steam:3500001", "title": k, "ok": True})
        self.assertEqual(json.loads(self.call("/api/collection")[1])["vr_link"].get(k), "steam:3500001")
        self.assertEqual(self.call("/api/vrlink", {"key": "steam:9", "title": k, "ok": False})[0], 400)
        # Wartung: der eigene Stand des VR-Titels zieht ans Spiel, dessen Stand gilt
        self.assertEqual(server.marks_merge(), 1)
        self.assertNotIn("vr:" + k, store.load_data()["marks"])

    def test_retro_de_ignore(self):
        """0.10.12: „DE fehlt“ unter Zu erledigen ignorieren, einzeln, je System oder alle, und wieder melden."""
        text = "ROMs/NES/Lantern Keep (USA).nes\nROMs/NES/Deep Dive (USA).nes\nROMs/GB/Sky Garden (USA).gb\n"
        self.call("/api/import", {"kind": "retro", "text": text, "dry": False})
        col = store.load_json(collection.FILE, collection.EMPTY)
        for g in col["games"].values():
            g["de"] = {"st": "missing", "alt": g["name"] + " (Europe) (En,De)", "guess": False, "via": "name"}
        store.save_json(collection.FILE, col)
        st = json.loads(self.call("/api/state")[1])
        self.assertEqual([(x["system"], x["name"]) for x in st["retro_de"]], [("NES", "Deep Dive"), ("NES", "Lantern Keep"), ("GB", "Sky Garden")])
        key = st["retro_de"][0]["key"]
        p = json.loads(self.call("/api/retro/de", {"key": key})[1])
        self.assertEqual((p["changed"], len(p["retro_de"])), (1, 2))
        self.assertEqual(list(p["rows"]), [key])            # 0.11.1: nur die geänderte Zeile
        self.assertTrue(p["rows"][key]["de"]["ign"])
        p = json.loads(self.call("/api/retro/de", {"all": True, "system": "GB"})[1])
        self.assertEqual((p["changed"], [x["name"] for x in p["retro_de"]]), (1, ["Lantern Keep"]))
        # erneut eingelesen: ignoriert bleibt ignoriert
        self.call("/api/import", {"kind": "retro", "text": text, "dry": False})
        col = store.load_json(collection.FILE, collection.EMPTY)
        self.assertEqual(sum(1 for g in col["games"].values() if g.get("de_ign")), 2)
        for g in col["games"].values():         # der nächste Abgleich ordnet die Fassungen wieder zu
            g["de"] = {"st": "missing", "alt": g["name"] + " (Europe) (En,De)", "guess": False, "via": "name"}
        store.save_json(collection.FILE, col)
        self.assertEqual([x["name"] for x in json.loads(self.call("/api/state")[1])["retro_de"]], ["Lantern Keep"])
        p = json.loads(self.call("/api/retro/de", {"key": key, "ign": False})[1])
        self.assertEqual((p["changed"], len(p["retro_de"])), (1, 2))
        p = json.loads(self.call("/api/retro/de", {"all": True})[1])
        self.assertEqual((p["changed"], p["retro_de"]), (2, []))
        p = json.loads(self.call("/api/retro/de", {"keys": [key, "retro:x:unbekannt"], "ign": False})[1])     # Rückgängig
        self.assertEqual((p["changed"], [x["key"] for x in p["retro_de"]]), (1, [key]))

    def test_collection(self):
        store.save_json(collection.FILE, collection.EMPTY)
        code, body = self.call("/api/import", {"kind": "auto", "text": COLLECTION, "dry": False})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["collection"]["n"], 4)
        code, body = self.call("/api/collection")
        self.assertEqual(json.loads(body)["n"], 4)
        backup = json.loads(self.call("/api/export")[1])
        self.assertEqual(len(backup["collection"]["games"]), 4)
        # Sicherung von vor 0.4.0 ohne Sammlung: die vorhandene bleibt
        self.assertEqual(self.call("/api/restore", {"data": backup["data"]})[0], 200)
        self.assertEqual(json.loads(self.call("/api/collection")[1])["n"], 4)
        backup["collection"]["games"] = {"x": {"name": "Erfunden"}, "y": "kaputt"}
        self.call("/api/restore", {"data": backup["data"], "collection": backup["collection"]})
        self.assertEqual(json.loads(self.call("/api/collection")[1])["n"], 1)

    def test_marks(self):
        # Mein Stand (0.6.0): je Spiel gespeichert, in der Sicherung, Zurücknehmen löscht den Eintrag
        code, body = self.call("/api/mark", {"key": "steam:3000001", "k": "s", "v": "started"})
        self.assertEqual((code, json.loads(body)["marks"]["steam:3000001"]), (200, {"s": "started"}))
        self.call("/api/mark", {"key": "steam:3000001", "k": "fav", "v": True})
        self.assertEqual(json.loads(self.call("/api/state")[1])["marks"]["steam:3000001"], {"s": "started", "fav": True})
        backup = json.loads(self.call("/api/export")[1])
        self.assertEqual(backup["data"]["marks"]["steam:3000001"]["s"], "started")
        # Ignorieren (0.10.2) nimmt den Favoriten zurück und umgekehrt
        self.call("/api/mark", {"key": "steam:3000001", "k": "ign", "v": True})
        self.assertEqual(json.loads(self.call("/api/state")[1])["marks"]["steam:3000001"], {"s": "started", "ign": True})
        self.call("/api/mark", {"key": "steam:3000001", "k": "fav", "v": True})
        self.assertEqual(json.loads(self.call("/api/state")[1])["marks"]["steam:3000001"], {"s": "started", "fav": True})
        self.call("/api/mark", {"key": "steam:3000001", "k": "s", "v": None})
        self.call("/api/mark", {"key": "steam:3000001", "k": "fav", "v": False})
        self.assertNotIn("steam:3000001", json.loads(self.call("/api/state")[1])["marks"])
        self.assertEqual(self.call("/api/mark", {"key": "x", "k": "s", "v": "nie"})[0], 400)
        self.assertEqual(self.call("/api/mark", {"key": "", "k": "s", "v": "done"})[0], 400)
        # Sicherung von vor 0.6.0 ohne marks lädt weiter
        del backup["data"]["marks"]
        self.assertEqual(self.call("/api/restore", {"data": backup["data"]})[0], 200)
        self.assertEqual(json.loads(self.call("/api/state")[1])["marks"], {})

    def test_abgleich_download(self):
        # Abgleichsdaten zum Nachprüfen: nie Schlüssel oder Konten
        sync.save_settings({"gg_key": "geheim-erfunden-1234", "sharenite": "https://www.sharenite.link/profiles/erfunden/games"})
        code, raw = self.call("/api/abgleich")
        self.assertEqual(code, 200)
        self.assertNotIn(b"geheim-erfunden", raw)
        self.assertNotIn(b"sharenite.link", raw)
        self.assertIn("hours", json.loads(raw)["settings"])
        sync.save_settings({"gg_key": "", "sharenite": ""})

    def test_diag_runs_in_background(self):
        """Verbindungstest (0.8.0): POST startet, GET liefert den Stand, ein zweiter Start läuft nicht doppelt."""
        gate, calls = threading.Event(), []

        def slow():
            calls.append(1)
            gate.wait(5)
            return ["Zeile eins"]
        old, sync.diagnose = sync.diagnose, slow
        try:
            first = json.loads(self.call("/api/diag", {})[1])
            self.assertTrue(first["running"])
            self.assertTrue(json.loads(self.call("/api/diag", {})[1])["running"])
            gate.set()
            for _ in range(50):
                d = json.loads(self.call("/api/diag")[1])
                if not d["running"]:
                    break
                threading.Event().wait(0.05)
            self.assertEqual(d["lines"], ["Zeile eins"])
            self.assertEqual(d["id"], first["id"])
            self.assertEqual(len(calls), 1)
        finally:
            sync.diagnose = old

    def test_itad_key(self):
        """IsThereAnyDeal-Schlüssel (0.9.0): bleibt auf dem Server."""
        fake = "ErfundenItad0123456789abcdef"
        sync.save_settings({"itad_key": fake})
        try:
            code, raw = self.call("/api/state")
            self.assertNotIn(fake.encode(), raw)
            self.assertTrue(json.loads(raw)["settings"]["itad_set"])
            self.assertNotIn(fake.encode(), self.call("/api/abgleich")[1])
        finally:
            sync.save_settings({"itad_key": ""})

    def test_nexus_key(self):
        """Nexus-Schlüssel (0.7.7): bleibt auf dem Server, die Oberfläche sieht nur, dass er da ist."""
        fake = "ErfundenNexus0123456789--AbCdEfGh+/=="
        with self.assertRaises(ValueError):
            sync.save_settings({"nexus_key": "kein Schlüssel!"})
        sync.save_settings({"nexus_key": fake})
        try:
            code, raw = self.call("/api/state")
            self.assertEqual(code, 200)
            self.assertNotIn(fake.encode(), raw)
            self.assertTrue(json.loads(raw)["settings"]["nexus_set"])
            self.assertNotIn(fake.encode(), self.call("/api/abgleich")[1])
        finally:
            sync.save_settings({"nexus_key": ""})
        self.assertFalse(server.settings_view()["nexus_set"])

    def test_delete_and_merge_can_be_undone(self):
        old_dir, store.DATA_DIR = store.DATA_DIR, tempfile.mkdtemp()
        try:
            self._undo()
        finally:
            store.DATA_DIR = old_dir

    def _undo(self):
        code, raw = self.call("/api/title/new", {"name": "Weg und zurück"})
        key = [r["key"] for r in json.loads(raw)["wishlist"] if r["name"] == "Weg und zurück"][0]
        self.call("/api/title", {"key": key, "note": "bleibt erhalten"})
        # Crossbuy: „ja“ von Hand gilt, „automatisch“ nimmt die eigene Angabe zurück
        self.call("/api/title", {"key": key, "crossbuy": True})
        self.assertEqual(library.crossbuy(store.load_data()["titles"][key])[:2], (True, "Hand"))
        self.call("/api/title", {"key": key, "crossbuy": None})
        self.assertIsNone(store.load_data()["titles"][key].get("crossbuy"))
        res = json.loads(self.call("/api/title/delete", {"key": key})[1])
        self.assertNotIn(key, [r["key"] for r in res["wishlist"]])
        self.assertEqual(res["undo"][key]["note"], "bleibt erhalten")
        res = json.loads(self.call("/api/title/restore", {"titles": res["undo"]})[1])
        self.assertIn(key, [r["key"] for r in res["wishlist"]])
        self.assertIsNone(json.loads(self.call("/api/title/delete", {"key": "gibt-es-nicht"})[1])["undo"])
        # Wunschliste abgleichen: eine Aktion für mehrere Titel, mit Rückgängig
        res = json.loads(self.call("/api/wishes", {"kind": "drop", "keys": [key]})[1])
        self.assertEqual(res["changed"], 1)
        self.assertNotIn(key, [r["key"] for r in res["wishlist"]])
        res = json.loads(self.call("/api/title/restore", {"titles": res["undo"]})[1])
        self.assertIn(key, [r["key"] for r in res["wishlist"]])
        self.assertIn("lists", res)
        # 0.11.55: „keine“ unter „Steam-Fassung finden“, zurückzunehmen
        self.call("/api/title", {"key": key, "steam_none": True})
        self.assertEqual(store.load_data()["titles"][key]["steam_none"]["why"], "von Hand")
        self.call("/api/title", {"key": key, "steam_none": False})
        self.assertNotIn("steam_none", store.load_data()["titles"][key])
        # 0.11.54: „geprüft“ beim Besitz, mit Rückgängig
        with store.lock:
            d = store.load_data()
            before = copy.deepcopy(d)
            d["titles"][key].update(steam_appid="3000077", steam_sure=True)
            d["steam_play"] = {"3000078": [1, "", "Anderes"]}
            d["sharenite_seen"] = {"at": "", "names": {titles.norm("Weg und zurück"): "Steam"}}
            store.save_data(d)
        res = json.loads(self.call("/api/besitz", {"keys": [key]})[1])
        self.assertEqual((res["changed"], [x for x in res["own_check"]["doubt"] if x["key"] == key]), (1, []))
        res = json.loads(self.call("/api/title/restore", {"titles": res["undo"]})[1])
        self.assertEqual([x["links"][0]["label"] for x in res["own_check"]["doubt"] if x["key"] == key], ["Steam"])
        res = json.loads(self.call("/api/besitz", {"keys": [key], "mine": False, "lite": True})[1])
        self.assertEqual(sorted(res), ["changed", "undo"])          # knapp: nur das Ergebnis, ohne den ganzen Zustand
        self.assertIn("pc", store.load_data()["titles"][key]["own_no"])
        with store.lock:
            store.save_data(before)
        # Zusammenführen: beide Einträge kommen zurück, wie sie waren
        self.call("/api/title/new", {"name": "Zwilling A"})
        st = json.loads(self.call("/api/title/new", {"name": "Zwilling B"})[1])
        a, b = (next(r["key"] for r in st["wishlist"] if r["name"] == n) for n in ("Zwilling A", "Zwilling B"))
        res = json.loads(self.call("/api/merge", {"keep": a, "gone": b})[1])
        self.assertNotIn(b, [r["key"] for r in res["wishlist"]])
        res = json.loads(self.call("/api/title/restore", {"titles": res["undo"]})[1])
        self.assertEqual({a, b} - {r["key"] for r in res["wishlist"]}, set())
        for bad in ({}, {"x": {}}, {"a": {"name": "1"}, "b": {"name": "2"}, "c": {"name": "3"}}, "nein"):
            self.assertEqual(self.call("/api/title/restore", {"titles": bad})[0], 400)

    def test_guards(self):
        self.assertEqual(self.call("/api/title", {"key": "x"}, ctype="text/plain")[0], 400)
        self.assertEqual(self.call("/api/state", host="evil.example.com")[0], 421)
        self.assertEqual(self.call("/api/import", {"kind": "nope", "text": ""})[0], 400)
        self.assertEqual(self.call("/api/restore", {"data": {"titles": {"a": {}}}})[0], 400)
        self.assertTrue(server.host_allowed("nas.local:8788"))
        self.assertTrue(server.host_allowed("10.0.0.5"))
        self.assertFalse(server.host_allowed("vr.example.com", extra=""))
        self.assertTrue(server.host_allowed("vr.example.com", extra=".example.com"))

    def test_settings_key_stays_on_server(self):
        code, raw = self.call("/api/settings", {"gg_key": "geheim-1234567890abcd", "hours": 1})
        self.assertEqual(code, 200)
        st = json.loads(raw)["settings"]
        self.assertTrue(st["gg_key_set"])
        self.assertEqual(st["hours"], 2)                  # untere Grenze
        self.assertNotIn("geheim", raw.decode())
        code, raw = self.call("/api/export")
        self.assertNotIn("geheim", raw.decode())
        self.assertEqual(self.call("/api/settings", {"hours": "viele"})[0], 400)
        self.call("/api/settings", {"gg_key": ""})
        # Steam-Schlüssel und Wunschlisten-Link bleiben ebenso auf dem Server
        code, raw = self.call("/api/settings", {"steam_key": "ab" * 16, "steam_id": "76561190000000001",
                                                "gg_wish": "https://gg.deals/wishlist/share/AbCdEfGh12345/",
                                                "sharenite": "https://www.sharenite.link/profiles/beispiel"})
        self.assertEqual(code, 200)
        st = json.loads(raw)["settings"]
        self.assertTrue(st["steam_key_set"] and st["gg_wish_set"])
        self.assertEqual(st["sharenite"], "https://www.sharenite.link/profiles/beispiel/games")
        self.assertNotIn("abababab", raw.decode())
        self.assertNotIn("AbCdEfGh", raw.decode())
        self.assertEqual(self.call("/api/settings", {"steam_key": "kurz"})[0], 400)
        self.assertEqual(self.call("/api/settings", {"gg_wish": "https://example.com/x"})[0], 400)
        self.call("/api/settings", {"steam_key": "", "steam_id": "", "gg_wish": "", "sharenite": ""})


# Erfundene Antworten im Aufbau der echten Quellen (QuestStoreDB, Steam, gg.deals)
def qsdb_game_html(name, meta_id, price, base, until="", hist=()):
    offers = [{"@type": "Offer", "priceCurrency": cur, "sku": meta_id, "price": price * f,
               **({"priceSpecification": {"price": base * f, "priceCurrency": cur}, "priceValidUntil": until}
                  if price != base else {})} for cur, f in (("USD", 1.2), ("EUR", 1))]
    ld = {"@graph": [{"@type": ["SoftwareApplication", "VideoGame"], "name": name,
                      "url": f"https://queststoredb.com/game/{titles.norm(name).replace(' ', '-')}-{meta_id}/",
                      "offers": offers, "softwareVersion": "1.2.3",
                      "aggregateRating": {"ratingValue": 4.2, "ratingCount": 80}},
                     {"@type": "BreadcrumbList"}]}
    pts = [{"x": x, "y": y, "f": f"{y:.2f}\u00a0\u20ac"} for x, y in hist]
    return (f'<html><script type="application/ld+json">{json.dumps(ld)}</script>'
            f'<script id="price-history-data" type="application/json">{json.dumps(pts)}</script></html>')


def qsdb_card(name, meta_id, price, base=None, kind="discount", tag="", end=None, path="game"):
    slug = titles.norm(name).replace(" ", "-")
    benefit = (f'<div class="app-price-benefit"><span>-{round((1 - price / base) * 100)}%</span>'
               f'<span>{tag}</span></div>') if base else ""
    timer = f'<span class="card-info-timer" data-countdown-timer="{end}"></span>' if end else ""
    return f"""<div class="card-image-container" data-x="1">
      <a href="https://www.meta.com/experiences/{meta_id}/"></a>
      <a href="/{path}/{slug}-{meta_id}/"><div class="card-title">
        <div>
          {name}
        </div></div></a></div>
      <div class="card-info-bar">{timer}
      <div class="app-price-container app-price-type-{kind}">{benefit}
        <div class="app-price-amount"><span class=" ">
          {price:.2f} €</span>
          <span>{f"{base:.2f} €" if base else ""}</span></div></div></div>"""


def qsdb_list(*cards, pages=1):
    nav = "".join(f'<a href="?sort=-sale_start_time&amp;page={i}">{i}</a>' for i in range(1, pages + 1))
    return "<html>" + "".join(cards) + nav + "</html>"


class TestPrices(unittest.TestCase):
    def test_best_of(self):
        """Bestpreis aus 18 Monaten (bis 0.9.6: 24): ein einmaliges Tief und das übliche Angebot daneben."""
        hist = [["2023-01-01", 5.0], ["2024-01-01", 30.0], ["2025-03-01", 15.0], ["2025-03-10", 30.0],
                ["2025-11-01", 12.0], ["2025-11-08", 30.0], ["2026-03-01", 15.2], ["2026-03-08", 30.0]]
        b = prices.best_of(hist, "2026-10-22")
        self.assertEqual((b["best"], b["best_at"], b["once"], b["usual"]), (12.0, "2025-11-01", True, 15.2))
        self.assertEqual(b["since"], "2025-04-22")         # das Tief von 2023 und das Angebot im März 2025 liegen davor
        self.assertIsNone(prices.best_of([], "2026-10-22"))
        lvl = lambda p: library._best({"meta": {"1": hist}}, "meta", "1", p, "2026-10-22")
        self.assertEqual(lvl(12.2)["level"], "best")
        self.assertEqual(lvl(15.0)["level"], "usual")
        self.assertEqual((lvl(30.0)["level"], lvl(30.0)["over"]), ("", 18.0))
        # QuestStoreDB-Verlauf und eigener Verlauf: je Tag ein Preis, der eigene gilt
        h = {"meta": {"1": [["2026-10-20", 9.0]]}}
        sync._merge_history(h, "meta", "1", [["2026-01-01", 20.0], ["2026-10-20", 8.0], ["2026-10-21", 9.0]])
        self.assertEqual(h["meta"]["1"], [["2026-01-01", 20.0], ["2026-10-20", 9.0]])

    def test_qsdb_game(self):
        g = prices.qsdb_game(qsdb_game_html("Sky Garden", "1111111111111111", 4.49, 8.99, "2026-11-02",
                                            [(1700000000000, 8.99), (1750000000000, 3.99), (1790000000000, 4.49)]))
        self.assertEqual((g["meta_id"], g["price"], g["base"], g["until"]), ("1111111111111111", 4.49, 8.99, "2026-11-02"))
        self.assertEqual((g["low"], g["low_at"]), (3.99, "2025-06-15"))
        self.assertEqual((g["rating"], g["ratings"], g["version"]), (4.2, 80, "1.2.3"))
        self.assertEqual(g["path"], "/game/sky-garden-1111111111111111/")
        g = prices.qsdb_game(qsdb_game_html("Deep Dive", "3333333333333333", 9.99, 9.99))
        self.assertEqual((g["price"], g["base"], g["until"], g["low"]), (9.99, 9.99, "", None))
        self.assertIsNone(prices.qsdb_game("<html>keine Daten</html>"))

    def test_qsdb_cards(self):
        html = qsdb_list(qsdb_card("Sky Garden", "1111111111111111", 4.49, 8.99, tag="lowest", end=1793170800),
                         qsdb_card("Paint Tool", "5555555555555555", 7.99, 9.99, kind="coupon", tag="coupon", path="app"),
                         qsdb_card("Moon Rover &amp; Friends", "6666666666666666", 12.0, path="bundle", kind="base"),
                         pages=7)
        c = prices.qsdb_cards(html)
        self.assertEqual(len(c), 3)
        self.assertEqual((c[0]["price"], c[0]["base"], c[0]["discount"], c[0]["tag"], c[0]["until"]),
                         (4.49, 8.99, 50, "lowest", "2026-10-28"))
        self.assertEqual((c[1]["kind"], c[1]["discount"]), ("coupon", 20))
        self.assertEqual((c[2]["name"], c[2]["price"], c[2]["base"], c[2]["discount"]), ("Moon Rover & Friends", 12.0, 12.0, 0))
        self.assertEqual(prices.qsdb_pages(html), 7)
        self.assertEqual(prices._num("12.50 $"), None)

    def test_steam(self):
        got = prices.steam_prices(json.dumps({
            "3000001": {"success": True, "data": {"price_overview": {"currency": "EUR", "initial": 1999, "final": 999, "discount_percent": 50}}},
            "3000002": {"success": True, "data": []},
            "3000003": {"success": False},
            "3000004": {"success": True, "data": {"price_overview": {"currency": "USD", "initial": 1, "final": 1}}}}))
        self.assertEqual(got, {"3000001": {"price": 9.99, "base": 19.99, "discount": 50},
                               "3000002": {"price": 0.0, "base": 0.0, "discount": 0}})
        hits = prices.steam_search(json.dumps({"items": [{"type": "app", "id": 3000001, "name": "Sky Garden"},
                                                         {"type": "sub", "id": 9, "name": "Paket"}]}))
        self.assertEqual(hits, [{"appid": "3000001", "name": "Sky Garden"}])

    def test_gg(self):
        got = prices.gg_prices(json.dumps({"success": True, "data": {
            "3000001": {"title": "Sky Garden", "url": "https://gg.deals/game/sky-garden/",
                        "prices": {"currentRetail": "7.49", "currentKeyshops": "5.10", "historicalRetail": "4.99",
                                   "historicalKeyshops": None, "currency": "EUR"}},
            "3000002": None}}))
        self.assertEqual(got["3000001"]["keyshops"], 5.1)
        self.assertIsNone(got["3000001"]["keyshops_low"])
        self.assertNotIn("3000002", got)
        with self.assertRaisesRegex(ValueError, "Invalid key"):
            prices.gg_prices(json.dumps({"success": False, "data": {"message": "Invalid key"}}))


# Erfundene Fassungsliste im Aufbau der libretro-DATs (No-Intro) und eine Retool-Liste dazu
RETRO_DAT = """clrmamepro (
	name "Nintendo - Game Boy Advance"
)

game (
	name "Moon Rover (USA)"
	region "USA"
	serial "AMRE"
	rom ( name "Moon Rover (USA).gba" size 4194304 crc 00000001 serial "AMRE" )
)

game (
	name "Mondfahrer (Germany)"
	region "Germany"
	serial "AMRD"
	rom ( name "Mondfahrer (Germany).gba" size 4194304 crc 00000002 serial "AMRD" )
)

game (
	name "Star Hop (USA)"
	rom ( name "Star Hop (USA).gba" size 4194304 crc 00000003 )
)

game (
	name "Sternhuepfer (Europe) (En,Fr,De)"
	rom ( name "Sternhuepfer (Europe) (En,Fr,De).gba" size 4194304 crc 00000004 )
)

game (
	name "Sternhuepfer (Europe) (En,Fr,De) (Beta)"
	rom ( name "Sternhuepfer (Europe) (En,Fr,De) (Beta).gba" size 4194304 crc 00000005 )
)

game (
	name "Pixel Kart (USA, Europe)"
	rom ( name "Pixel Kart (USA, Europe).gba" size 4194304 crc 00000006 serial "APKE" )
)

game (
	name "Legend of Pixels, The (Europe) (En,Fr,De)"
	rom ( name "Legend of Pixels, The (Europe) (En,Fr,De).gba" size 4194304 crc 00000007 )
)

game (
	name "Legend of Pixels, The (USA)"
	rom ( name "Legend of Pixels, The (USA).gba" size 4194304 crc 00000008 )
)
"""
RETRO_RETOOL = json.dumps({"description": {"name": "Nintendo - Game Boy Advance (No-Intro)", "lastUpdated": "2026-01-01"},
                           "variants": [{"group": "Star Hop", "titles": [{"searchTerm": "Star Hop"}, {"searchTerm": "Sternhuepfer"}]}]})


class FakeNet:
    """Attrappe für sources.fetch: Antworten nach Teil der Adresse, merkt sich jeden Abruf."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, url, timeout=25, ua=None, headers=None, data=None, meta=None):
        self.calls.append(url)
        self.bodies = getattr(self, "bodies", []) + [data]
        self.heads = getattr(self, "heads", []) + [headers]
        for part, ans in self.answers.items():
            if part in url:
                if isinstance(ans, int):
                    raise sources.FetchError(url, ans)
                return ans
        raise sources.FetchError(url, 404)


class TestSync(unittest.TestCase):
    def setUp(self):
        store.DATA_DIR = tempfile.mkdtemp()
        self._fetch, self._sleep = sources.fetch, sync.sleep
        sync.sleep = lambda s: None

    def tearDown(self):
        sources.fetch, sync.sleep = self._fetch, self._sleep

    def seed(self):
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        # Deep Dive: nur Name, wird über die Suchen gefunden
        k, _ = titles.upsert(d, "Deep Dive")
        d["titles"][k]["wish"] = True
        store.save_data(d)
        return d

    def test_gametdb(self):
        """0.10.13: GameTDB für GameCube, Wii, DS und 3DS. Erfundene Datenbank im Aufbau von GameTDB (gepackte XML):
        Treffer über die Spiel-ID aus dem Dateinamen, sonst über den Namen (auch „…, The“), deutsche Fassung vor
        Europa, keine Demo, GameCube und Wii getrennt; deutsche Beschreibung vor IGDB, Spieler bestätigt."""
        from app import gametdb
        wii = TDB_XML.encode()
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, "w") as z:
            z.writestr("wiitdb.xml", wii)
        blob = blob.getvalue()
        gc, w = gametdb.parse(blob, "GameCube"), gametdb.parse(blob, "Wii")
        self.assertEqual(sorted(e["id"] for e in gc), ["GSHD01", "GSHE01", "GSHP01"])
        self.assertEqual(sorted(e["id"] for e in w), ["RNTE01", "RNTP01"])          # ohne Demo und WiiWare
        star = next(e for e in gc if e["id"] == "GSHD01")
        self.assertEqual((star["de_t"], star["desc_lang"], star["genre"], star["players"], star["rating"], star["date"], star["langs"]),
                         ("Sternenhüpfer", "de", ["3D platformer", "action"], 2, ["USK", "6"], "2003-11-14", ["DE"]))
        idx = gametdb.index(gc)
        self.assertEqual(gametdb.find({"name": "Star Hop"}, idx)[0]["id"], "GSHD01")       # deutsche Fassung zuerst
        self.assertEqual(gametdb.find({"name": "Star Hop", "serial": "ID-GSHE"}, idx), (idx["id"]["GSHE01"], "id"))
        widx = gametdb.index(w)
        self.assertEqual(gametdb.find({"name": "Night Tram, The"}, widx)[0]["id"], "RNTP01")
        self.assertEqual(gametdb.find({"name": "Nachtbahn"}, widx)[0]["id"], "RNTP01")      # deutscher Titel
        self.assertEqual(gametdb.find({"name": "Comet Chase"}, widx), (None, ""))
        self.assertEqual(gametdb._code({"serial": "CTR-P-AMKP"}), "AMKP")
        # PS3 (0.10.13): Seriennummer aus dem Redump-Namen, GameTDB ohne Bindestrich, Europa vor Amerika
        info = retro.parse_name("Orbit Golf (Europe) (En,Fr,De) [BLES-01234].iso")
        self.assertEqual((info["serial"], retro._serial_full(info["serial"])), ("BLES-01234", "BLES-01234"))
        ps = [{"id": i, "en": "Orbit Golf", "de_t": "", "langs": []} for i in ("BLUS30123", "BLES01234", "BLJM60123")]
        pidx = gametdb.index(ps)
        self.assertEqual(gametdb.find({"name": "Orbit Golf"}, pidx)[0]["id"], "BLES01234")
        self.assertEqual(gametdb.find({"name": "Anders", "serial": "BLUS-30123"}, pidx), (pidx["id"]["BLUS30123"], "id"))
        self.assertEqual(gametdb.url("PS3"), "https://www.gametdb.com/ps3tdb.zip?LANG=DE")
        self.assertIn("PS3", retro.DATS)
        # Abgleich: holt die Datenbank einmal für Wii und GameCube, ordnet zu, beim zweiten Lauf nichts
        store.save_json(collection.FILE, {"games": {
            "name:gamecube:star hop": {"name": "Star Hop", "system": "GameCube", "mp": [], "players": 0, "genres": [],
                                        "igdb": {"id": 3, "name": "Star Hop", "genres": ["Platform"], "modes": ["Multiplayer"], "off": 2, "on": 0,
                                                 "desc": "A hop.", "year": "2003", "v": 2, "at": "2099-01-01"}},
            "retro:wii:the night tram": {"name": "Night Tram, The", "system": "Wii", "src": "retro", "mp": [], "players": 0, "genres": []},
            "retro:snes:orbit golf": {"name": "Orbit Golf", "system": "SNES", "src": "retro", "mp": [], "players": 0, "genres": []}}})
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None, raw=False):
            calls.append((url, raw))
            return blob
        sources.fetch = fake
        logs = []
        r = sync._gametdb(logs.append)
        self.assertTrue(r["ok"])
        self.assertEqual(calls, [("https://www.gametdb.com/wiitdb.zip?LANG=DE", True)])
        self.assertIn("GameTDB: Wii und GameCube gelesen; zugeordnet GameCube 1 von 1, Wii 1 von 1", "\n".join(logs))
        col = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual((col["name:gamecube:star hop"]["tdb"]["id"], col["retro:wii:the night tram"]["tdb"]["via"]), ("GSHD01", "name"))
        self.assertNotIn("tdb", col["retro:snes:orbit golf"])
        calls.clear()
        sync._gametdb(logs.append)
        self.assertEqual(calls, [])
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        s = rows["name:gamecube:star hop"]
        self.assertEqual((s["desc"], s["desc_lang"], s["desc_src"]), ("Ein Hüpfspiel im All.", "de", "GameTDB"))
        self.assertEqual((s["players"], s["pl_src"], s.get("pl_tdb")), (2, "IGDB", True))
        self.assertEqual((s["dtitle"], s["age"], s["rel"], s["tdb_id"]), ("Sternenhüpfer", ["USK", "6"], "2003-11-14", "GSHD01"))
        self.assertIn("Plattformer", s["gc"])
        n = rows["retro:wii:the night tram"]
        self.assertEqual((n["desc_lang"], n["players"], n["pl_src"], n["year"], n["year_src"], n["age"], n["dev"]),
                         ("en", 4, "GameTDB", "2009", "GameTDB", ["PEGI", "7"], "Kite Works"))
        # kaputtes Archiv: Fehler im Protokoll, kein Absturz
        store.save_json(gametdb.FILE, {})
        sources.fetch = lambda url, timeout=25, ua=None, headers=None, data=None, raw=False: b"<html>kein Archiv</html>"
        logs.clear()
        sync._gametdb(logs.append)
        self.assertIn("GameTDB: Wii und GameCube nicht lesbar (BadZipFile)", "\n".join(logs))

    def test_deku(self):
        """0.10.14: DekuDeals als zweite Quelle für PC und Konsolen. Erfundene Seiten im Aufbau von DekuDeals: Suche,
        dann Artikelseite mit Kasten „Details“; Treffer nur mit gleichem Name und passender Plattform."""
        from app import deku
        page = DEKU_ITEM
        info = deku.parse(page)
        self.assertEqual(info, {
            "name": "Harbor Heist", "genre": ["Action", "Adventure"],
            "players": {"offline": [1, 4], "local": [1, 4], "online": [1, 8]}, "mc": 82, "mcu": 7.4, "oc": 80,
            "hltb": {"main": 12.5, "extra": 20.0, "complete": 31.0}, "released": "2020-03-20", "dev": "Kite Works",
            "pub": "Lantern Games", "platforms": ["Steam", "PlayStation 5", "Switch"], "age": ["USK", "12"],
            "langs": ["English", "German", "French"]})
        self.assertEqual(deku.parse("<h3>DLC</h3>"), {})
        search = ('<a href="/items/harbor-heist-deluxe-edition">Harbor Heist Deluxe Edition</a>'
                  '<a href="/items/harbor-heist?format=digital">Harbor Heist</a><a href="/items/night-tram">Night Tram</a>')
        self.assertEqual(deku.search_slug(search, "Harbor Heist"), "harbor-heist")
        self.assertEqual(deku.search_slug(search, "Night Tram, The"), "night-tram")
        self.assertEqual(deku.search_slug("<p>nichts</p>", "Harbor Heist"), "")
        self.assertEqual(deku.plain("Night Tram, The (2019)"), "The Night Tram")
        pc = {"name": "Harbor Heist", "system": "PC"}
        self.assertTrue(deku.fits(info, pc))
        self.assertFalse(deku.fits(info, {"name": "Harbor Heist", "system": "Xbox One"}))      # andere Plattform
        self.assertFalse(deku.fits(info, {"name": "Rally Moth", "system": "PC"}))
        self.assertTrue(deku.fits(info, {"name": "Raub im Hafen", "system": "PS5", "igdb": {"name": "Harbor Heist"}}))
        self.assertTrue(deku.wanted(pc))
        self.assertFalse(deku.wanted({"name": "Star Hop", "system": "SNES", "src": "retro"}))
        self.assertFalse(deku.wanted({"name": "Star Hop", "system": "Switch", "src": "eshop"}))
        self.assertTrue(deku.wanted({"name": "Star Hop", "system": "PS5", "src": "retro"}))      # PS5 aus dem ROM-Ordner
        # Abgleich: Suche, dann Seite; ein Treffer, einer mit anderem Namen, einer ohne Suchtreffer; zweiter Lauf nichts
        store.save_json(collection.FILE, {"games": {
            "name:pc:harbor heist": {"name": "Harbor Heist", "system": "PC", "mp": [], "players": 4, "genres": ["Action"],
                                     "released": "2021-05-01",
                                     "igdb": {"id": 5, "name": "Harbor Heist", "genres": ["Adventure"], "modes": ["Multiplayer"],
                                              "off": 4, "on": 0, "hours": {"h": 9.0, "n": 3}, "v": 2, "at": "2099-01-01"}},
            "name:pc:rally moth": {"name": "Rally Moth", "system": "PC", "mp": [], "players": 0, "genres": []},
            "name:pc:orbit golf": {"name": "Orbit Golf", "system": "PC", "mp": [], "players": 0, "genres": []},
            "retro:snes:star hop": {"name": "Star Hop", "system": "SNES", "src": "retro", "mp": [], "players": 0, "genres": []}}})
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None, raw=False):
            calls.append(url)
            if "q=Harbor" in url:
                return search
            if "q=Rally" in url:
                return '<a href="/items/rally-moth-2">Rally Moth 2</a>'
            if "/items/harbor-heist" in url:
                return page
            if "/items/rally-moth-2" in url:
                return page.replace("Harbor Heist", "Rally Moth 2")
            return "<p>No results</p>"
        sources.fetch = fake
        logs = []
        r = sync._deku(logs.append)
        self.assertTrue(r["ok"])
        self.assertEqual(len(calls), 5)
        self.assertFalse(any("Star" in c for c in calls))
        self.assertIn("DekuDeals: 3 Spiele gelesen, 1 gefunden", "\n".join(logs))
        col = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual(col["name:pc:harbor heist"]["deku"]["slug"], "harbor-heist")
        self.assertEqual(col["name:pc:rally moth"]["deku"]["near"], "Rally Moth 2")
        self.assertTrue(col["name:pc:orbit golf"]["deku"]["none"])
        calls.clear()
        sync._deku(logs.append)
        self.assertEqual(calls, [])
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        h = rows["name:pc:harbor heist"]
        self.assertEqual((h["hours"], h["hours_src"], h["ihours"], h["hltb"]["complete"]), (12.5, "HowLongToBeat", 9.0, 31.0))
        self.assertEqual((h["mc"], h["mc_src"], h["oc"]), (82, "DekuDeals", 80))
        self.assertEqual((h["players"], h.get("pl_deku")), (8, None))      # DekuDeals sagt 8 online, Playnite 4 ohne Art: Höchstzahl 8 (0.11.93)
        self.assertEqual((h["year"], h["dyear"], h["age"], h["age_src"], h["sde"], h["sde_src"], h["deku_slug"]),
                         ("2021", "2020", ["USK", "12"], "DekuDeals", True, "DekuDeals", "harbor-heist"))
        self.assertIn("DekuDeals", h["srcs"])
        self.assertNotIn("DekuDeals", rows["name:pc:rally moth"]["srcs"])
        # bleibt beim neuen Einlesen erhalten
        self.assertIn("deku", col["name:pc:harbor heist"])

    def test_wiki(self):
        """0.10.16: Wikidata und deutsche Wikipedia für Retro-Spiele. Erfundene Antworten im Aufbau der APIs: Suche,
        Einträge, Bezeichnungen, Einleitungen; Treffer über die Plattform, sonst das Jahr; anderes Spiel gleichen Namens nicht."""
        from app import wiki

        def ent(q, de_label, en_label, plat, year, usk=None, players=None, article=None):
            claims = {"P400": [{"rank": "normal", "mainsnak": {"datavalue": {"value": {"entity-type": "item", "id": p}}}} for p in plat],
                      "P577": [{"rank": "normal", "mainsnak": {"datavalue": {"value": {"time": f"+{year}-03-01T00:00:00Z", "precision": 11}}}}]}
            if usk:
                claims["P914"] = [{"rank": "deprecated", "mainsnak": {"datavalue": {"value": {"id": "Q9006"}}}},
                                  {"rank": "normal", "mainsnak": {"datavalue": {"value": {"entity-type": "item", "id": usk}}}}]
            if players:
                claims["P1873"] = [{"rank": "normal", "mainsnak": {"datavalue": {"value": {"amount": f"+{players}", "unit": "1"}}}}]
            e = {"type": "item", "id": q, "labels": {"de": {"language": "de", "value": de_label}, "en": {"language": "en", "value": en_label}},
                 "claims": claims, "sitelinks": {}}
            if article:
                e["sitelinks"]["dewiki"] = {"site": "dewiki", "title": article}
            return e
        search_star = json.dumps({"search": [{"id": "Q100", "label": "Star Hop", "description": "1994 film"},
                                             {"id": "Q101", "label": "Star Hop", "description": "1993 video game"},
                                             {"id": "Q102", "label": "Star Hop", "description": "2010 video game"}]})
        search_tram = json.dumps({"search": [{"id": "Q200", "label": "The Night Tram", "description": "video game"}]})
        ents = json.dumps({"entities": {
            "Q101": ent("Q101", "Sternenhüpfer", "Star Hop", ["Q9001"], 1993, usk="Q9005", players=2, article="Sternenhüpfer (Videospiel)"),
            "Q102": ent("Q102", "Star Hop", "Star Hop", ["Q9003"], 2010),
            "Q200": ent("Q200", "The Night Tram", "The Night Tram", ["Q9003"], 2004, article="The Night Tram")}})
        labels = json.dumps({"entities": {"Q9001": {"id": "Q9001", "labels": {"en": {"language": "en", "value": "Super Nintendo Entertainment System"}}},
                                          "Q9003": {"id": "Q9003", "labels": {"en": {"language": "en", "value": "PlayStation 2"}}},
                                          "Q9005": {"id": "Q9005", "labels": {"de": {"language": "de", "value": "USK ab 6"}}}}})
        long = "Sternenhüpfer ist ein Jump ’n’ Run. " * 60
        extr = json.dumps({"batchcomplete": True, "query": {
            "normalized": [{"fromencoded": False, "from": "Sternenhüpfer_(Videospiel)", "to": "Sternenhüpfer (Videospiel)"}],
            "pages": [{"pageid": 1, "ns": 0, "title": "Sternenhüpfer (Videospiel)", "extract": long},
                      {"pageid": 2, "ns": 0, "title": "The Night Tram", "extract": "The Night Tram ist ein Rennspiel aus dem Jahr 2004."}]}})
        self.assertEqual(wiki.candidates(search_star), ["Q101", "Q102"])
        e = wiki.entities(ents)
        self.assertEqual((e["Q101"]["usk"], e["Q101"]["players"], e["Q101"]["years"], e["Q101"]["de"]), (["Q9005"], 2, ["1993"], "Sternenhüpfer (Videospiel)"))
        lab = wiki.label_map(labels)
        g = {"name": "Star Hop", "system": "SNES", "src": "retro"}
        self.assertEqual(wiki.pick(["Q101", "Q102"], e, g, lab)[0]["q"], "Q101")
        self.assertEqual(wiki.pick(["Q102", "Q101"], e, g, lab)[1], "plat")
        gba = {"name": "Night Tram, The", "system": "GBA", "src": "retro", "lr": {"year": "2004"}}
        self.assertEqual(wiki.pick(["Q200"], e, gba, lab)[1], "year")          # Konsolenfassung, dasselbe Jahr
        self.assertEqual(wiki.pick(["Q200"], e, dict(gba, lr={"year": "1999"}), lab), (None, ""))
        self.assertEqual(wiki.query_name(gba), "The Night Tram")
        ex = wiki.extracts(extr)
        self.assertLessEqual(len(ex["Sternenhüpfer (Videospiel)"]), wiki.DESC_MAX)
        self.assertTrue(ex["Sternenhüpfer (Videospiel)"].endswith("Run."))
        self.assertEqual(ex["Sternenhüpfer_(Videospiel)"], ex["Sternenhüpfer (Videospiel)"])
        # Abgleich: Suche je Spiel, Einträge und Bezeichnungen gebündelt, Einleitungen gebündelt; zweiter Lauf nichts
        store.save_json(collection.FILE, {"games": {
            "retro:snes:star hop": {"name": "Star Hop", "system": "SNES", "src": "retro", "mp": [], "players": 2, "genres": [],
                                    "igdb": {"id": 9, "name": "Star Hop", "desc": "A hop.", "year": "1993", "off": 2, "modes": ["Multiplayer"], "genres": [], "v": 2, "at": "2099-01-01"}},
            "retro:gba:the night tram": {"name": "Night Tram, The", "system": "GBA", "src": "retro", "mp": [], "players": 0, "genres": [],
                                         "lr": {"year": "2004"}},
            "retro:gb:orbit golf": {"name": "Orbit Golf", "system": "GB", "src": "retro", "mp": [], "players": 0, "genres": []},
            "name:pc:rally moth": {"name": "Rally Moth", "system": "PC", "mp": [], "players": 0, "genres": []}}})
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None, raw=False):
            calls.append(url)
            self.assertIn("github.com/GreenkeeperX/vr-navigator", (headers or {}).get("User-Agent", ""))
            if "wbsearchentities" in url:
                return search_star if "Star" in url else search_tram if "Night" in url else json.dumps({"search": []})
            if "wbgetentities" in url:
                return labels if "props=labels&" in url else ents
            if "de.wikipedia.org" in url:
                return extr
            raise AssertionError(url)
        sources.fetch = fake
        logs = []
        r = sync._wiki(logs.append)
        self.assertTrue(r["ok"])
        self.assertEqual(sum("wbsearchentities" in c for c in calls), 3)
        self.assertEqual(sum("wbgetentities" in c for c in calls), 2)
        self.assertEqual(sum("de.wikipedia.org" in c for c in calls), 1)
        self.assertFalse(any("Rally" in c for c in calls))
        self.assertIn("Wikidata: 3 Retro-Spiele gelesen, 2 gefunden, 2 mit deutscher Beschreibung", "\n".join(logs))
        col = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual(col["retro:snes:star hop"]["wiki"]["age"], ["USK", "6"])
        self.assertTrue(col["retro:gb:orbit golf"]["wiki"]["none"])
        self.assertEqual(store.load_json(wiki.FILE, {})["labels"]["Q9005"], "USK ab 6")
        calls.clear()
        sync._wiki(logs.append)
        self.assertEqual(calls, [])
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        s = rows["retro:snes:star hop"]
        self.assertEqual((s["desc_lang"], s["desc_src"], s["wp"], s["dtitle"], s["dtitle_src"], s["age"], s["age_src"], s.get("pl_wd")),
                         ("de", "Wikipedia", "Sternenhüpfer (Videospiel)", "Sternenhüpfer", "Wikidata", ["USK", "6"], "Wikidata", True))
        n = rows["retro:gba:the night tram"]
        self.assertEqual((n["desc"], n["wd"]), ("The Night Tram ist ein Rennspiel aus dem Jahr 2004.", "Q200"))
        self.assertNotIn("dtitle", n)                     # deutsche Bezeichnung wie die englische
        self.assertIn("Wikidata", s["srcs"])

    def test_run(self):
        self.seed()
        sync.save_settings({"gg_key": "geheim-1234567890abcd"})
        sources.fetch = net = FakeNet({
            "/on_sale/": qsdb_list(qsdb_card("Laser Tennis", "2222222222222222", 9.0, 30.0, end=1793170800)),
            "/game/sky-garden-1111111111111111/": qsdb_game_html("Sky Garden", "1111111111111111", 7.0, 7.0, hist=[(1700000000000, 3.5)]),
            "/game/laser-tennis-2222222222222222/": qsdb_game_html("Laser Tennis", "2222222222222222", 9.0, 30.0, "2026-10-28",
                                                                    [(1700000000000, 30.0), (1792000000000, 9.0)]),
            "q=Deep+Dive": qsdb_list(qsdb_card("Deep Dive", "3333333333333333", 19.99, kind="base"),
                                     qsdb_card("Deep Dive Demo", "3333333333333334", 0.0, kind="base")),
            "/game/deep-dive-3333333333333333/": qsdb_game_html("Deep Dive", "3333333333333333", 19.99, 19.99),
            "q=Sky+Garden": qsdb_list(qsdb_card("Sky Garden", "1111111111111111", 7.0, kind="base")),
            "all_apps": qsdb_list(),
            "storesearch/?term=Deep+Dive": json.dumps({"items": [{"type": "app", "id": 3000009, "name": "Deep Dive"}]}),
            "storesearch": json.dumps({"items": []}),
            "appdetails": json.dumps({"3000009": {"success": True, "data": {"price_overview": {
                "currency": "EUR", "initial": 1999, "final": 1499, "discount_percent": 25}}}}),
            "api.gg.deals": json.dumps({"success": True, "data": {"3000009": {"url": "https://gg.deals/game/deep-dive/",
                                        "prices": {"currentRetail": "14.99", "currentKeyshops": "11.00", "currency": "EUR"}}}}),
        })
        self.assertTrue(sync.run())
        d = store.load_data()
        by = {t["name"]: t for t in d["titles"].values()}
        lt = by["Laser Tennis"]["live"]["meta"]
        self.assertEqual((lt["price"], lt["base"], lt["discount"], lt["low"]), (9.0, 30.0, 70, 9.0))
        self.assertEqual(by["Sky Garden"]["live"]["meta"]["low"], 3.5)
        dd = by["Deep Dive"]
        self.assertEqual((dd["meta_id"], dd["steam_appid"]), ("3333333333333333", "3000009"))
        self.assertEqual(dd["links"]["qsdb"], "https://queststoredb.com/game/deep-dive-3333333333333333/")
        self.assertEqual(dd["links"]["gg"], "https://gg.deals/game/deep-dive/")
        self.assertEqual(dd["live"]["steam"]["price"], 14.99)
        self.assertEqual(dd["live"]["gg"]["keyshops"], 11.0)
        st = sync.status()
        self.assertTrue(all(x["ok"] for x in st["sources"].values()))
        self.assertFalse(any("geheim" in line for line in st["log"]))
        self.assertTrue(any("key=geheim" in u for u in net.calls))
        hist = store.load_json("history.json", {})
        self.assertEqual(hist["meta"]["2222222222222222"][-1][1], 9.0)
        self.assertEqual(hist["gg"]["3000009"][-1][1], 11.0)
        # Ansicht: Deep Dive bei Steam reduziert, Laser Tennis bei Meta
        v = library.view(d)
        self.assertEqual([r["name"] for r in v["now"]], ["Laser Tennis", "Deep Dive"])
        r = next(r for r in v["wishlist"] if r["name"] == "Deep Dive")
        # Das günstigste PC-Angebot zählt, auch aus einem Keyshop (Entscheidung 26.10.2026)
        self.assertEqual(r["pc_best"], {"price": 11.0, "src": "gg.deals Keyshop"})
        self.assertEqual(r["gap_now"], 8.99)
        # Bestpreis aus dem Verlauf: Meta mit dem Verlauf von QuestStoreDB, Steam aus dem eigenen
        v = library.view(store.load_data(), hist=store.load_json("history.json", {}))
        lt = next(r for r in v["wishlist"] if r["name"] == "Laser Tennis")
        self.assertEqual(lt["best"]["meta"]["best"], 9.0)
        self.assertEqual(lt["best"]["meta"]["level"], "best")
        self.assertLess(lt["best"]["meta"]["since"], (sync.now() - timedelta(days=500)).strftime("%Y-%m-%d"))
        dd2 = next(r for r in v["wishlist"] if r["name"] == "Deep Dive")
        self.assertEqual(dd2["best"]["steam"]["since"], sync.now().strftime("%Y-%m-%d"))
        # Zweiter Lauf: Titelseiten sind frisch, also nur Angebotsliste und Steam
        net.calls.clear()
        sync.run()
        self.assertFalse(any("queststoredb.com/game/" in u for u in net.calls))

    def test_search_404_is_miss(self):
        """0.9.7: 404 auf eine Suche heißt „nichts gefunden“. Es zählt nicht als Fehler, die nächste Schreibweise
        wird gesucht, und viele seltsame Namen beenden die Quelle nicht."""
        d = empty()
        k, _ = titles.upsert(d, "Star Ride (Tabelle)")
        t = d["titles"][k]
        sources.fetch = FakeNet({"%28Tabelle%29": 404, "q=Star+Ride": qsdb_list(qsdb_card("Star Ride", "4444444444444444", 12.0, kind="base"))})
        src = sync._Source("QuestStoreDB", lambda m: None, {})
        url = lambda name: f"{prices.QSDB}/all_apps/?" + urllib.parse.urlencode({"q": name})
        hit, n, miss = sync._search(src, t, url, lambda text: sync._pick(prices.qsdb_cards(text), t), 10)
        self.assertEqual((hit["meta_id"], n, miss, src.errors, src.stopped), ("4444444444444444", 2, False, 0, ""))
        for _ in range(sync.MAX_ERRORS + 1):
            self.assertEqual(sync._search(src, {"name": "Lantern Keep", "links": {}}, url, lambda text: None, 10)[2], True)
        self.assertEqual((src.errors, src.stopped), (0, ""))

    def test_search_by_link_name(self):
        """Tabellenname weicht vom Store ab: Suche unter dem Namen aus dem VRDB-Link, Treffer über
        die Meta-ID. Fehlschläge einer älteren Suche (search_v) zählen nicht."""
        d = empty()
        k, _ = titles.upsert(d, "Sternfahrt (Fassung aus der Tabelle)", meta_id="4444444444444444")
        t = d["titles"][k]
        t.update(wish=True, meta_miss=titles.now_iso(), steam_miss=titles.now_iso())
        t["links"]["vrdb"] = "https://vrdb.app/game/star-ride/4444444444444444"
        o, _ = titles.upsert(d, "Star Ride")
        d["titles"][o]["owned"] = {"meta": {"src": "meta"}}
        store.save_data(d)
        self.assertEqual(titles.store_names(t), ["Sternfahrt (Fassung aus der Tabelle)", "Sternfahrt", "star ride"])
        self.assertEqual([(x["a_name"], x["b_name"]) for x in titles.suggestions(d)],
                         [("Sternfahrt (Fassung aus der Tabelle)", "Star Ride")])
        del d["titles"][o]              # die Zuordnung gekaufter Titel prüft test_assign
        store.save_data(d)
        store.save_json("sync.json", {"started": "2026-10-20T10:00:00+00:00", "search_v": 1})
        sources.fetch = net = FakeNet({
            "q=star+ride": qsdb_list(qsdb_card("Star Ride", "4444444444444444", 12.0, kind="base")),
            "all_apps": qsdb_list(),
            "/game/star-ride-4444444444444444/": qsdb_game_html("Star Ride", "4444444444444444", 12.0, 12.0),
            "storesearch": json.dumps({"items": []}),
            "/on_sale/": qsdb_list(),
        })
        sync.run()
        searches = [u for u in net.calls if "all_apps" in u]
        self.assertEqual(len(searches), 3)          # voller Name, ohne Klammer, Name aus dem Link
        t = store.load_data()["titles"][k]
        self.assertEqual(t["live"]["meta"]["price"], 12.0)
        log = "\n".join(sync.status()["log"])
        self.assertIn("Suche geändert", log)
        self.assertIn("QuestStoreDB, Suche: 3 Anfragen, 1 Titel gefunden", log)
        self.assertIn("Abgleich nach Zeitplan", log)
        self.assertIn("Preise für 1 Wunschtitel", log)
        self.assertIn("Stand: 1 Wunschtitel, mit Preis bei Meta 1", log)
        # Nächster Lauf: neue Suche gilt, der Steam-Fehlschlag wartet seine 7 Tage ab
        net.calls.clear()
        sync.run()
        self.assertFalse(any("storesearch" in u for u in net.calls))
        self.assertIn("nächste Suche ab", "\n".join(sync.status()["log"]))
        # 0.11.55: ähnlicher Name bei Steam wird Vorschlag, wenn die App VR kann; „keine“ räumt ihn weg
        with store.lock:
            d = store.load_data()
            self.assertEqual(d["titles"][k]["steam_near"], [])
            d["titles"][k].pop("steam_near")
            store.save_data(d)
        sources.fetch = FakeNet({
            "/on_sale/": qsdb_list(), "all_apps": qsdb_list(),
            "/game/star-ride-4444444444444444/": qsdb_game_html("Star Ride", "4444444444444444", 12.0, 12.0),
            "storesearch": json.dumps({"items": [{"type": "app", "id": 3000801, "name": "Star Ride: Night Tour"},
                                                 {"type": "app", "id": 3000802, "name": "Star Ride Wallpaper"}]}),
            "appids=3000801": json.dumps({"3000801": {"success": True, "data": {"name": "Star Ride: Night Tour", "type": "game", "categories": [{"id": 54}]}}}),
            "appids=3000802": json.dumps({"3000802": {"success": True, "data": {"name": "Star Ride Wallpaper", "type": "game", "categories": []}}}),
        })
        sync.run()
        self.assertEqual(store.load_data()["titles"][k]["steam_near"], [{"appid": "3000801", "name": "Star Ride: Night Tour"}])
        self.assertIn("davon mit ähnlichem Namen (1)", "\n".join(sync.status()["log"]))

    def test_price_moves_in_log(self):
        d = empty()
        k, _ = titles.upsert(d, "Laser Tennis", meta_id="2222222222222222")
        d["titles"][k].update(wish=True, live={"meta": {"price": 10.0, "base": 10.0, "low": 9.0}})
        store.save_data(d)
        got = sync.apply({k: {"meta": {"price": 8.0, "base": 10.0}}})
        self.assertEqual(got["moves"]["down"], ["Laser Tennis (Meta 10,00 € → 8,00 €)"])
        self.assertEqual(got["moves"]["low"], ["Laser Tennis 8,00 €"])
        self.assertEqual(got["coverage"]["has"]["meta"], 1)

    def test_firm_steam_id_without_vr(self):
        """0.11.50: eine bestätigte Steam-ID (etwa aus einem Link) zeigt laut Steam keine VR-Fassung: sie kommt unter
        „Steam-ID prüfen“ statt still zu bleiben; von Hand gesetzte IDs bleiben unberührt."""
        d = empty()
        a, _ = titles.upsert(d, "Harbor Heist", steam_appid="3000050")
        b, _ = titles.upsert(d, "Laser Tennis", steam_appid="3000051")
        c, _ = titles.upsert(d, "Sky Garden", steam_appid="3000052")
        for k in (a, b, c):
            d["titles"][k]["steam_sure"] = True
            d["titles"][k]["owned"] = {"meta": {"src": "meta"}}
        d["titles"][c]["steam_hand"] = True
        store.save_data(d)
        sources.fetch = FakeNet({
            "appids=3000050&cc=de&l=german": steam_app_json(3000050, "Harbor Heist", False),
            "appids=3000051&cc=de&l=german": steam_app_json(3000051, "Laser Tennis VR", True),
            "appids=3000052&cc=de&l=german": steam_app_json(3000052, "Sky Garden", False),
            "all_apps": qsdb_list(), "/on_sale/": qsdb_list(), "storesearch": json.dumps({"items": []}),
        })
        sync.run()
        d = store.load_data()
        self.assertFalse(d["titles"][a]["steam_sure"])
        self.assertEqual(d["titles"][a]["steam_doubt"], "laut Steam ohne VR: Harbor Heist")
        self.assertEqual(d["titles"][a]["steam_appid"], "3000050")          # nichts gelöscht, nur vorgelegt
        self.assertTrue(d["titles"][b]["steam_sure"])
        self.assertTrue(d["titles"][c]["steam_sure"])                       # von Hand: bleibt
        self.assertEqual([x["key"] for x in titles.todo(d) if x["kind"] == "steam"], [a])

    def test_source_last_success(self):
        """0.11.50: je Quelle letzter Versuch (at) und zuletzt erfolgreich (ok_at) getrennt. Nur ein Erfolg mit Abruf
        erneuert ok_at; Fehler, Ruhezeit und Läufe ohne Abruf behalten ihn, Altstände ohne ok_at übernehmen at."""
        old = {"qsdb": {"at": "2026-12-01T10:00:00+00:00", "ok": True, "requests": 5},
               "steam": {"at": "2026-12-01T10:00:00+00:00", "ok": False, "requests": 3, "msg": "HTTP 500"},
               "vrdb": {"at": "2026-12-01T10:00:00+00:00", "ok": True, "requests": 2}}
        m = sync.merge_sources(old, {"qsdb": {"at": "2026-12-02T10:00:00+00:00", "ok": False, "requests": 1, "errors": 1, "msg": "HTTP 403"}})
        self.assertEqual(m["qsdb"]["ok_at"], "2026-12-01T10:00:00+00:00")       # Altstand: ok_at aus at
        self.assertNotIn("ok_at", m["steam"])                                    # war nie erfolgreich: unbekannt
        self.assertNotIn("ok_at", m["vrdb"])                                     # nicht gelaufen: unverändert
        m = sync.merge_sources(m, {"qsdb": {"at": "2026-12-03T10:00:00+00:00", "ok": False, "msg": "ruht", "requests": 0},
                                   "vrdb": {"at": "2026-12-03T10:00:00+00:00", "ok": True, "requests": 0}})
        self.assertEqual(m["qsdb"]["ok_at"], "2026-12-01T10:00:00+00:00")       # Ruhezeit: bleibt
        self.assertEqual(m["vrdb"]["ok_at"], "2026-12-01T10:00:00+00:00")       # nichts abgerufen: bleibt
        m = sync.merge_sources(m, {"qsdb": {"at": "2026-12-04T10:00:00+00:00", "ok": True, "requests": 4}})
        self.assertEqual(m["qsdb"]["ok_at"], "2026-12-04T10:00:00+00:00")
        self.assertEqual(sync.merge_sources(m, {"qsdb": m["qsdb"]}), m)          # derselbe Stand noch einmal: gleich
        self.assertEqual(sync.merge_sources(m, {"ggwish": {"at": "x", "ok": True, "manual": True, "requests": 0}})["ggwish"].get("ok_at"), None)
        # im echten Lauf: Erfolg, dann Fehler, der Erfolg bleibt stehen
        sources.fetch = FakeNet({"all_apps": qsdb_list(), "/on_sale/": qsdb_list(), "storesearch": json.dumps({"items": []})})
        self.seed()
        sync.run(only={"qsdb"})
        first = sync.status()["sources"]["qsdb"]
        self.assertTrue(first["ok"] and first["ok_at"])
        sources.fetch = FakeNet({"": 403})
        time.sleep(1.1)                                                          # sonst fällt eine falsche Zeit nicht auf
        sync.run(only={"qsdb"})
        now_ = sync.status()["sources"]["qsdb"]
        self.assertEqual((now_["ok"], now_["ok_at"]), (False, first["ok_at"]))

    def test_assign(self):
        """Zuordnung für gekaufte Titel: Meta-ID über die Suche (mit Zusammenführen), Steam-IDs
        „≈“ im Store prüfen, Namen lernen, Rest unter „Zu erledigen“."""
        d = empty()
        a, _ = titles.upsert(d, "Star Ride")
        d["titles"][a]["owned"] = {"meta": {"src": "meta"}}
        b, _ = titles.upsert(d, "Sternfahrt", meta_id="4444444444444444")
        for name in ("Nebula Drift", "Moon Rover Bundle"):
            k, _ = titles.upsert(d, name)
            d["titles"][k]["owned"] = {"meta": {"src": "meta"}}
        g, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        c, _ = titles.upsert(d, "Comet Chase", steam_appid="3000030")
        for k in (g, c):
            d["titles"][k]["owned"] = {"pc": {"src": "playnite", "label": "Steam"}}
        store.save_data(d)
        sources.fetch = net = FakeNet({
            "q=Star+Ride": qsdb_list(qsdb_card("Star Ride", "4444444444444444", 12.0, kind="base")),
            "all_apps": qsdb_list(),
            "appids=3000040&cc=de&l=german": steam_app_json(3000040, "Orbit Golf VR", True),
            "appids=3000030&cc=de&l=german": steam_app_json(3000030, "Comet Chase", False),
            "/on_sale/": qsdb_list(), "storesearch": json.dumps({"items": []}),
        })
        sync.run()
        d = store.load_data()
        by = {t["name"]: (k, t) for k, t in d["titles"].items()}
        k, t = by["Star Ride"]
        self.assertEqual(t["meta_id"], "4444444444444444")
        self.assertNotIn("Sternfahrt", by)
        self.assertIn("Sternfahrt", t["aliases"])
        self.assertTrue(t["links"]["qsdb"].endswith("4444444444444444/"))
        self.assertTrue(by["Orbit Golf"][1]["steam_sure"])
        self.assertIn("Orbit Golf VR", by["Orbit Golf"][1]["aliases"])
        self.assertEqual(by["Comet Chase"][1]["steam_doubt"], "laut Steam ohne VR: Comet Chase")
        todo = {x["name"]: x for x in library.view(d)["todo"] if x["kind"] != "opinion"}
        self.assertEqual(set(todo), {"Comet Chase", "Nebula Drift", "Moon Rover Bundle"})
        # 0.10.25: gekaufte Titel mit nur einer Fassung warten auf eine Meinung (lohnt die andere zusätzlich?)
        ops = {x["name"]: x["owned"] for x in library.view(d)["todo"] if x["kind"] == "opinion"}
        self.assertEqual(ops.get("Star Ride"), "Meta")
        self.assertEqual(todo["Comet Chase"]["kind"], "steam")
        self.assertTrue(todo["Moon Rover Bundle"]["why"].startswith("Bundle:"))
        log = "\n".join(sync.status()["log"])
        self.assertIn("Zuordnung, ungeprüfte Steam-IDs: 2, 2 Apps im Store gefragt; bestätigt (1): Orbit Golf", log)
        self.assertIn("gefunden (1): Star Ride, davon 1 mit einem vorhandenen Eintrag zusammengeführt", log)
        self.assertIn("3 Fälle unter „Zu erledigen“", log)
        # Zweiter Lauf: Fehlschläge warten, gefragte Apps kommen aus dem Speicher
        net.calls.clear()
        sync.run()
        # (Steam-Details der Sammlung, ab 0.8.9 auch für VR-Titel am PC, fragen mit „l=german&cc=de“ und sind hier nicht gemeint)
        self.assertFalse(any("all_apps" in u or "appdetails" in u and "l=german&cc=de" not in u for u in net.calls))
        # Von Hand: Steam-ID falsch, die Suche schlägt sie nicht wieder vor
        ck = by["Comet Chase"][0]
        server.edit_title({"key": ck, "steam_appid": ""})
        t = store.load_data()["titles"][ck]
        self.assertEqual(t["steam_wrong"], ["3000030"])
        self.assertNotIn("steam_doubt", t)
        gk = by["Orbit Golf"][0]
        d = store.load_data()
        d["titles"][gk]["steam_sure"] = False
        store.save_data(d)
        server.edit_title({"key": gk, "steam_sure": True})
        self.assertTrue(store.load_data()["titles"][gk]["steam_sure"])

    def test_locked_in_germany(self):
        """0.11.61: Zeigt der deutsche Store eine App nicht, klärt der US-Store Name und VR, auch für früher von Hand
        bestätigte Apps; der Titel sagt dann „nicht in DE“. Zeigt sie keiner, bleibt die Frage. Je App nur einmal."""
        d = empty()
        a, _ = titles.upsert(d, "Orbit Golf", steam_appid="3000040")
        b, _ = titles.upsert(d, "Comet Chase", steam_appid="3000030")
        c, _ = titles.upsert(d, "Star Ride", steam_appid="3000050")
        for k in (a, b, c):
            d["titles"][k]["owned"] = {"pc": {"src": "playnite", "label": "Steam"}}
        d["titles"][c].update(steam_sure=True, steam_hand=True)
        d["steam_apps"] = {"3000050": {"name": "", "vr": False, "at": "2026-12-01"}}
        store.save_data(d)
        gone = lambda i: json.dumps({str(i): {"success": False}})
        sources.fetch = net = FakeNet({
            "all_apps": qsdb_list(), "/on_sale/": qsdb_list(), "storesearch": json.dumps({"items": []}),
            "appids=3000040&cc=de&l=german": gone(3000040), "appids=3000040&cc=us": steam_app_json(3000040, "Orbit Golf", True),
            "appids=3000030&cc=de&l=german": gone(3000030), "appids=3000030&cc=us": gone(3000030),
            "appids=3000050&cc=de&l=german": gone(3000050), "appids=3000050&cc=us": steam_app_json(3000050, "Star Ride", True)})
        sync.run()
        d = store.load_data()
        self.assertTrue(d["titles"][a]["steam_sure"])
        self.assertEqual(d["titles"][b]["steam_doubt"], "Steam zeigt die App nicht, auch nicht im US-Store")
        self.assertEqual([x["key"] for x in titles.todo(d) if x["kind"] == "steam"], [b])
        self.assertEqual({k: library.row(k, d["titles"][k], data=d)["steam_locked"] for k in (a, b, c)}, {a: True, b: False, c: True})
        net.calls.clear()
        sync.run()
        self.assertFalse(any("cc=us" in u for u in net.calls))

    def test_assign_other_shop(self):
        """0.11.58: Für Meta-Käufe sucht das Tool die Steam-Fassung (nur mit VR), für PC-Käufe die Quest-Fassung unter
        ähnlichem Namen."""
        d = empty()
        key = {}
        for name in ("Star Ride", "Orbit Golf", "Comet Chase"):
            key[name], _ = titles.upsert(d, name, meta_id=str(4444444444444440 + len(key)))
            d["titles"][key[name]]["owned"] = {"meta": {"src": "meta"}}
        for name, sid in (("Max & Mia: Night Tour", "3000901"), ("Glass Tower", "3000902"), ("ZETARO: VR vs. PC", "3000903")):
            key[name], _ = titles.upsert(d, name, steam_appid=sid)
            d["titles"][key[name]].update(owned={"pc": {"src": "playnite", "label": "Steam"}}, steam_sure=True, steam_hand=True)
        store.save_data(d)
        shop = lambda *x: json.dumps({"items": [{"type": "app", "id": i, "name": n} for i, n in x]})
        sources.fetch = net = FakeNet({
            "term=Star+Ride": shop((3000801, "Star Ride")), "term=Orbit+Golf": shop((3000802, "Orbit Golf")),
            "term=Comet+Chase": shop((3000803, "Comet Chase: Reloaded"), (3000804, "Comet Chase 2")),
            "appids=3000801&cc=de&l=german": steam_app_json(3000801, "Star Ride", True),
            "appids=3000802&cc=de&l=german": steam_app_json(3000802, "Orbit Golf", False),
            "appids=3000803&cc=de&l=german": steam_app_json(3000803, "Comet Chase: Reloaded", True),
            "q=Max": qsdb_list(qsdb_card("Max and Mia: Night Tour", "5555555555555501", 12.0, kind="base")),
            "q=Glass+Tower": qsdb_list(qsdb_card("Glass Tower: Definitive Edition", "5555555555555502", 12.0, kind="base")),
            "q=ZETARO%3A": qsdb_list(),
            "q=ZETARO": qsdb_list(qsdb_card("ZETARO", "5555555555555503", 12.0, kind="base")),
            "all_apps": qsdb_list(), "/on_sale/": qsdb_list(),
        })
        sync.run()
        t = {n: store.load_data()["titles"][k] for n, k in key.items()}
        self.assertEqual((t["Star Ride"]["steam_appid"], t["Star Ride"]["steam_sure"]), ("3000801", True))
        self.assertEqual((t["Orbit Golf"]["steam_appid"], t["Orbit Golf"]["steam_near"]), ("", []))         # gleicher Name, aber ohne VR
        self.assertEqual(t["Comet Chase"]["steam_near"], [{"appid": "3000803", "name": "Comet Chase: Reloaded"}])
        self.assertEqual(t["Max & Mia: Night Tour"]["meta_id"], "5555555555555501")
        self.assertEqual(t["Glass Tower"]["meta_id"], "5555555555555502")
        self.assertEqual([x["name"] for x in t["ZETARO: VR vs. PC"]["meta_near"]], ["ZETARO"])
        kinds = {(x["name"], x["kind"]) for x in titles.todo(store.load_data()) if x["kind"] != "opinion"}
        self.assertEqual(kinds, {("Comet Chase", "pcver"), ("ZETARO: VR vs. PC", "meta")})
        self.assertIn("Steam, Suche für Meta-Käufe: 3 Anfragen, 1 App-IDs gefunden (Star Ride)", "\n".join(sync.status()["log"]))
        net.calls.clear()
        sync.run()
        self.assertFalse([u for u in net.calls if "storesearch" in u or "all_apps" in u])

    def test_reviews(self):
        col = json.loads(json.dumps(collection.EMPTY))
        pn(col, collection.parse(COLLECTION))
        col["games"]["steam:3000101"]["rev"] = {"n": 10, "pct": 90, "at": titles.now_iso()}   # frisch: kein Abruf
        store.save_json(collection.FILE, col)
        ans = json.dumps({"success": 1, "query_summary": {"num_reviews": 0, "review_score": 8, "review_score_desc": "Very Positive",
                                                          "total_positive": 276, "total_negative": 24, "total_reviews": 300}})
        net = FakeNet({"appreviews/3000103": ans})
        sources.fetch = net
        sync.run(only={"reviews"})
        self.assertEqual(len(net.calls), 1)
        self.assertIn("num_per_page=0", net.calls[0])
        g = store.load_json(collection.FILE, {})["games"]
        self.assertEqual((g["steam:3000103"]["rev"]["n"], g["steam:3000103"]["rev"]["pct"]), (300, 92))
        self.assertEqual(g["steam:3000101"]["rev"]["n"], 10)
        rows = {r["key"]: r for r in collection.view({"games": g})["games"]}
        q = rows["steam:3000103"]
        self.assertEqual((q["score"], q["score_src"], q["reviews"], q["guess"], q["gem"], q["gem_guess"]),
                         (92, "Steam", 300, True, 0.37, False))
        self.assertEqual((rows["steam:3000101"]["score"], rows["steam:3000101"]["reviews"]), (None, 10))   # unter 50 Rezensionen
        self.assertIn("reviews", store.load_json("sync.json", {})["sources"])
        self.assertIsNone(prices.steam_reviews('{"success": 2}'))
        self.assertEqual(prices.steam_reviews('{"success": 1, "query_summary": {"total_reviews": 0}}')["pct"], None)
        # 0.7.5: Store-Schnittstelle (IStoreBrowseService/GetItems)
        sb = {"response": {"store_items": [{"appid": 3000101, "success": 1, "reviews": {"summary_filtered": {
            "review_count": 1234, "percent_positive": 91, "review_score": 8, "review_score_label": "Very Positive"}}}]}}
        self.assertEqual(prices.steam_reviews(json.dumps(sb)), {"n": 1234, "pct": 91, "desc": "Very Positive"})
        self.assertEqual(prices.steam_reviews('{"response": {"store_items": [{"appid": 1, "success": 1}]}}'), {"n": 0, "pct": None, "desc": ""})
        self.assertIsNone(prices.steam_reviews('{"response": {"store_items": [{"appid": 1, "success": 2}]}}'))
        self.assertIn("IStoreBrowseService", sync.review_url("3000101", 3))

    def test_retro_source(self):
        """Fassungslisten je System der Retro-Liste, danach wöchentlich; „de“ je Spiel."""
        col = {"games": {}}
        retro.apply(col, retro.parse("GBA/Moon Rover (USA).gba\nGBA/Star Hop (USA).gba\nVB/Tiny Tennis (World).vb\n")[0], dry=False)
        store.save_json(collection.FILE, col)
        net = FakeNet({"no-intro/Nintendo%20-%20Game%20Boy%20Advance.dat": RETRO_DAT,
                       "Game%20Boy%20Advance%20%28No-Intro%29.json": RETRO_RETOOL})
        sources.fetch = net
        sync.run(only={"retro"})
        dats = [c for c in net.calls if "/no-intro/" in c or "retool" in c]
        self.assertEqual(len(dats), 3)                          # GBA: Liste und Retool; VB: Liste fehlt (404), Retool nicht gefragt
        self.assertEqual(len(net.calls) - len(dats), 10)        # 0.8.8: je System fünf Listen mit Spielinfos (hier alle 404)
        g = store.load_json(collection.FILE, {})["games"]
        self.assertEqual((g["retro:gba:moon rover"]["de"]["st"], g["retro:gba:star hop"]["de"]["via"]), ("missing", "retool"))
        self.assertTrue(store.load_json(retro.CACHE, {})["GBA"]["retool"])
        res = store.load_json("sync.json", {})["sources"]["retro"]
        self.assertEqual((res["read"], res["missing"]), (1, 2))
        net.calls.clear()
        sync.run(only={"retro"})
        self.assertEqual([c for c in net.calls if "Advance" in c], [])   # GBA frisch: nicht neu gelesen, Spielinfos auch nicht
        self.assertEqual(store.load_json(collection.FILE, {})["games"]["retro:gba:moon rover"]["lr"], {})
        self.assertEqual(store.load_json(collection.FILE, {})["games"]["retro:gba:moon rover"]["de"]["st"], "missing")

    def test_retro_meta(self):
        """Spielinfos aus der libretro-database (0.8.8): je System alle Listen, zusammengeführt je Fassung, die eigene
        Region zuerst; in der Sammlung Genre, Spieler, Erscheinen, Entwickler und Beschreibung mit Herkunft."""
        genre = 'clrmamepro (\n\tname "Nintendo - Game Boy Advance"\n)\n\ngame (\n\tcomment "Moon Rover (USA)"\n\tgenre "Platform"\n' \
                '\trom ( crc 00000001 )\n)\n\ngame (\n\tcomment "Moon Rover (Europe) (En,De)"\n\tgenre "Beat\'em Up"\n\trom ( crc 00000002 )\n)\n' \
                '\ngame (\n\tcomment "Moon Rover (Beta)"\n\tgenre "Racing"\n)\n'
        users = 'game (\n\tcomment "Moon Rover (Europe) (En,De)"\n\tusers 2\n\trom ( crc 00000002 )\n)\n'
        year = 'game (\n\tcomment "Moon Rover (Europe) (En,De)"\n\treleaseyear "2003"\n)\n'
        month = 'game (\n\tcomment "Moon Rover (Europe) (En,De)"\n\treleasemonth "7"\n)\n'
        dev = 'game (\n\tcomment "Moon Rover: Return (Europe)"\n\tdeveloper "Kite Works"\n)\n'
        # PS1 (Entwickler-Liste mit allem): Name statt comment, Beschreibung, Spuren im rom-Block
        ps1 = ('game (\n\tname "Harbor Heist (Europe)"\n\tdescription "A heist in the harbor."\n\tdeveloper "Paper Moon"\n'
               '\tpublisher "Paper Moon"\n\treleaseyear "1999"\n\treleasemonth "11"\n\treleaseday "8"\n\tusers "1"\n'
               '\tgenre "Action, Adventure"\n\trom (\n\t\tserial "SLES-00001"\n\t\tname "Harbor Heist (Europe).cue"\n\t)\n)\n')
        e = {}
        for t in (genre, users, year, month, dev):
            retro.parse_meta(t, e)
        self.assertNotIn("moon rover beta", e)                 # Beta zählt nicht
        self.assertEqual(e["moon rover europe en de"], {"n": "Moon Rover (Europe) (En,De)", "genre": "Beat'em Up", "users": "2",
                                                        "year": "2003", "month": "7"})
        idx = retro.meta_index(e)
        g = {"name": "Moon Rover", "system": "GBA", "regions": ["Europe"]}
        self.assertEqual(retro.meta_for(g, idx), {"n": "Moon Rover (Europe) (En,De)", "genre": ["Beat'em Up"], "users": 2, "rel": "2003-07"})
        self.assertEqual(retro.meta_for(dict(g, regions=["USA"]), idx)["genre"], ["Platform"])   # eigene Region zuerst
        self.assertEqual(retro.meta_for({"name": "Moon Rover - Return", "regions": []}, idx)["dev"], "Kite Works")
        self.assertEqual(retro.meta_for({"name": "Comet Chase", "regions": []}, idx), {})
        self.assertEqual(retro.meta_for({"name": "Moonrover", "regions": []}, idx)["n"], "Moon Rover (Europe) (En,De)")
        p = retro.meta_for({"name": "Harbor Heist", "regions": ["Europe"]}, retro.meta_index(retro.parse_meta(ps1)))
        self.assertEqual((p["rel"], p["users"], p["genre"], p["desc"], p["pub"]), ("1999-11-08", 1, ["Action", "Adventure"],
                                                                                 "A heist in the harbor.", "Paper Moon"))
        self.assertEqual([f for f, _ in retro.meta_urls("GBA")], list(retro.META_FIELDS))
        self.assertEqual(len(retro.meta_urls("DS")), 10)        # mit der DSiWare-Liste
        self.assertEqual(retro.meta_urls("Saturn"), [])
        # Sammlung: libretro allein bestätigt das Genre (niemand widerspricht), Spieler und Jahr mit Herkunft
        col = {"games": {}}
        retro.apply(col, retro.parse("GBA/Moon Rover (Europe) (En,De).gba\n")[0], dry=False)
        self.assertEqual(retro.mark_meta(col, {"GBA": idx}), (1, 1))
        r = collection.view(col)["games"][0]
        self.assertEqual((r["genres"], r["gc"], r["players"], r["pl_src"], r["year"], r["year_src"], r["rel"]),
                         (["Action"], ["Action"], 2, "libretro", "2003", "libretro", "2003-07"))
        self.assertEqual((r["srcs"], r["lname"]), (["Retro-Liste", "libretro"], "Moon Rover (Europe) (En,De)"))
        # mit IGDB: Genre bestätigt, wenn beide es nennen; IGDB-Spielerzahl gilt, gleiche Zahl ist bestätigt
        g = next(iter(col["games"].values()))
        g["igdb"] = {"id": 1, "genres": ["Platform"], "on": 0, "off": 2}
        r = collection.view(col)["games"][0]
        self.assertEqual((r["genres"], r["gc"], r["players"], r["pl_src"], r.get("pl_ok")),
                         (["Plattformer", "Action"], ["Plattformer"], 2, "IGDB", True))
        # Im Lauf: Listen je System; ein neues Spiel ohne Spielinfos lässt das System neu lesen
        store.DATA_DIR = tempfile.mkdtemp()
        for v in col["games"].values():
            v.pop("lr"), v.pop("igdb")
        store.save_json(collection.FILE, col)
        net = FakeNet({"metadat/genre/Nintendo%20-%20Game%20Boy%20Advance.dat": genre,
                       "metadat/maxusers/Nintendo%20-%20Game%20Boy%20Advance.dat": users,
                       "/no-intro/": 404, "retool": 404})
        sources.fetch = net
        sync.run(only={"retro"})
        g = store.load_json(collection.FILE, {})["games"]["retro:gba:moon rover"]
        self.assertEqual((g["lr"]["genre"], g["lr"]["users"]), (["Beat'em Up"], 2))
        self.assertEqual(store.load_json(retro.META_FILE, {})["GBA"]["n"], 2)
        net.calls.clear()
        sync.run(only={"retro"})
        self.assertEqual([c for c in net.calls if "maxusers" in c], [])     # frisch, alle Spiele haben Spielinfos

    def test_lang_by_dat(self):
        """Sprachen bestätigt (0.8.12), wenn die Datei genau so in der Fassungsliste steht; sonst aus der Region geschätzt."""
        games, _ = retro.parse("ROMs/GBA/Moon Rover (Europe).gba\nROMs/GBA/Star Hop (Europe) [b].gba\n")
        self.assertEqual(games["retro:gba:moon rover"]["dumps"], ["Moon Rover (Europe)"])
        idx = retro.build_index('game (\n\tname "Moon Rover (Europe)"\n)\ngame (\n\tname "Star Hop (Europe)"\n)\n')
        m, h = retro.match(games["retro:gba:moon rover"], idx), retro.match(games["retro:gba:star hop"], idx)
        self.assertTrue(m.get("dat"))
        self.assertFalse(h.get("dat"))
        col = {"games": {}}
        retro.apply(col, games, dry=False)
        retro.mark_languages(col, {"GBA": idx})
        rows = {r["key"]: r for r in collection.view(col)["games"]}
        self.assertEqual((rows["retro:gba:moon rover"]["lang_guess"], rows["retro:gba:moon rover"].get("lang_dat")), (False, True))
        self.assertTrue(rows["retro:gba:star hop"]["lang_guess"])

    def test_folder_lists(self):
        """Deine Ordner-Listen (0.8.8): Titel und Genre gelten zuerst, Reihe und Ordner in den Einzelheiten; ein ganz
        anderes Genre bei libretro steht unter „Zu erledigen“; „Liste gilt“ blendet es aus; Größe aus der Ordnerwahl."""
        lst = ("\ufeffDatei;Titel;Reihe;Sammelreihe;Genre;Untergruppe;Ordner\n"
               "Moon Rover (Europe) (En,De).gba;Mondfahrer;Mond;Weltraum;Puzzle;Knobelspiele;Puzzle\\Knobelspiele\n"
               "Legend of Pixels, The (USA).gba;Legend of Pixels, The;;;Jump & Run;;Jump & Run\n"
               "Star Hop (USA).gba;Star Hop;;;Action & Arcade;;Action & Arcade\n"
               "Comet Chase (USA).gba;Comet Chase;;;Sport;;Sport\n")
        path = "ROMs/Nintendo - Game Boy Advance/gba_zip/_Sortierung/gba_ordner.csv"
        self.assertTrue(retro.is_folder_list(path))
        self.assertFalse(retro.is_folder_list("ROMs/liste.csv"))
        rows = retro.parse_folder_list(path, lst)
        self.assertEqual([(k, s) for k, s, _ in rows][:2], [("retro:gba:moon rover", "GBA"), ("retro:gba:the legend of pixels", "GBA")])
        self.assertEqual(rows[0][2], {"title": "Mondfahrer", "series": "Mond", "coll": "Weltraum", "genre": "Puzzle",
                                      "sub": "Knobelspiele", "folder": "Puzzle\\Knobelspiele", "file": "Moon Rover (Europe) (En,De).gba"})
        text = ("ROMs/gba/Puzzle/Moon Rover (Europe) (En,De).gba\t4194304\nROMs/gba/Jump/Legend of Pixels, The (USA).gba\t8388608\n"
                "ROMs/gba/Star Hop (USA).gba\nROMs/gba/Extra/Orbit Golf (USA).gba\t1000\n")
        games, st = retro.parse(text)
        self.assertEqual((st["files"], games["retro:gba:moon rover"]["size"]), (4, 4194304))
        self.assertNotIn("size", games["retro:gba:star hop"])
        own = retro.apply_folder_lists(games, [(path, lst)])
        self.assertEqual((own["systems"], own["rows"], own["matched"], own["extra"], own["missing"]),
                         (["GBA"], 4, 3, ["Comet Chase"], ["Orbit Golf"]))
        col = {"games": {}}
        retro.apply(col, games, dry=False, own_systems=own["systems"])
        idx = retro.meta_index(retro.parse_meta(
            'game (\n\tcomment "Moon Rover (Europe) (En,De)"\n\tgenre "Racing"\n)\n'
            'game (\n\tcomment "Star Hop (USA)"\n\tgenre "Platform"\n)\n'))
        retro.mark_meta(col, {"GBA": idx})
        rows = {r["key"]: r for r in collection.view(col)["games"]}
        m = rows["retro:gba:moon rover"]
        self.assertEqual((m["name"], m["fname"], m["genres"][0], m["gc"][0]), ("Mondfahrer", "Moon Rover", "Puzzle", "Puzzle"))
        self.assertEqual(m["own"], {"series": "Mond", "coll": "Weltraum", "genre": "Puzzle", "sub": "Knobelspiele", "folder": "Puzzle\\Knobelspiele"})
        self.assertEqual((m["own_diff"], m["size"], m["srcs"][0]), ([{"own": "Puzzle", "other": "Racing", "src": "libretro"}], 4194304, "Ordner-Liste"))
        self.assertEqual(rows["retro:gba:the legend of pixels"]["name"], "The Legend of Pixels")     # Artikel nach vorn, kein zweiter Name
        self.assertNotIn("fname", rows["retro:gba:the legend of pixels"])
        self.assertNotIn("own_diff", rows["retro:gba:star hop"])                                     # Jump & Run passt zu Action
        # 0.8.12: libretro allein ist kein Fall für „Zu erledigen“, erst wenn IGDB dasselbe sagt; Party widerspricht nie
        self.assertEqual(retro.own_list(col), [])
        col["games"]["retro:gba:moon rover"]["igdb"] = {"id": 7, "genres": ["Racing", "Sport"]}
        col["games"]["retro:gba:star hop"]["igdb"] = {"id": 8, "genres": ["Puzzle"]}
        self.assertEqual([x["key"] for x in retro.own_list(col)], ["retro:gba:moon rover"])
        self.assertEqual(retro.own_list(col)[0]["diff"][0]["src"], "libretro und IGDB")
        party = {"own": {"genre": "Party & Minispiele"}, "lr": {"genre": ["Board"]}, "igdb": {"genres": ["Board game"]}}
        self.assertEqual(retro.own_conflicts(party), [])
        # 0.9.6 „Quellen gelten“: das Genre von libretro und IGDB statt deinem, deins steht nur noch in den Einzelheiten
        retro.settle_own(col, "retro:gba:moon rover", take=True)
        self.assertEqual(retro.own_list(col), [])
        m = {r["key"]: r for r in collection.view(col)["games"]}["retro:gba:moon rover"]
        self.assertEqual((m["own_taken"], m["genres"][0], "Puzzle" in m["genres"], "own_diff" in m), ("Puzzle", "Rennen", False, False))
        retro.settle_own(col, "retro:gba:moon rover")                       # „deins gilt“ wieder
        self.assertNotIn("own_taken", {r["key"]: r for r in collection.view(col)["games"]}["retro:gba:moon rover"])
        self.assertEqual(retro.own_list(col), [])
        with self.assertRaises(ValueError):
            retro.settle_own(col, "retro:gba:orbit golf")
        # Neue Liste ohne Ordner-Liste und ohne Größen: beides bleibt; mit einer neuen Ordner-Liste gilt die neue
        games, _ = retro.parse("ROMs/gba/Moon Rover (Europe) (En,De).gba\n")
        retro.apply(col, games, dry=False)
        g = col["games"]["retro:gba:moon rover"]
        self.assertEqual((g["own"]["title"], g["size"], bool(g["own_ok"]), "lr" in g), ("Mondfahrer", 4194304, True, True))
        games, _ = retro.parse("ROMs/gba/Moon Rover (Europe) (En,De).gba\n")
        retro.apply(col, games, dry=False, own_systems=["GBA"])
        self.assertNotIn("own", col["games"]["retro:gba:moon rover"])
        # Über den Server: Ordner-Listen mit dem Import, nur Dateien „…_ordner.csv“
        store.DATA_DIR = tempfile.mkdtemp()
        res = server.import_retro(empty(), text, True, server._lists({"lists": [{"path": path, "text": lst}, {"path": "x.csv", "text": lst}]}))
        self.assertEqual((res["own"]["matched"], res["own"]["extra_n"], res["size"]), (3, 1, 4194304 + 8388608 + 1000))

    def test_details(self):
        """Steam-Details gleichen Playnite ab: was beide sagen, ist bestätigt, der Rest bleibt mit ≈."""
        col = json.loads(json.dumps(collection.EMPTY))
        pn(col, collection.parse(COLLECTION))
        store.save_json(collection.FILE, col)
        app = {"3000101": {"success": True, "data": {
            "type": "game", "name": "Harbor Heist", "release_date": {"date": "12 Mar, 2019"},
            "genres": [{"id": "1", "description": "Action"}, {"id": "23", "description": "Indie"}],
            "categories": [{"id": 1}, {"id": 9}, {"id": 54}], "recommendations": {"total": 1234},
            "metacritic": {"score": 84}, "short_description": "Ein <b>Raubzug</b> im Hafen.", "developers": ["Kite Works"],
            "publishers": ["Paper Moon"], "supported_languages": "Englisch<strong>*</strong>, Deutsch, Französisch"}}}
        net = FakeNet({"appids=3000101&l=german": json.dumps(app), "appids=3000103&l=german": '{"3000103": {"success": false}}'})
        sources.fetch = net
        sync.run(only={"details"})
        self.assertEqual(len(net.calls), 2)
        g = store.load_json(collection.FILE, {})["games"]
        self.assertEqual((g["steam:3000101"]["steam"]["mp"], g["steam:3000101"]["steam"]["vr"]), (["multi", "coop"], True))
        self.assertFalse(g["steam:3000103"]["steam"]["ok"])
        rows = {r["key"]: r for r in collection.view({"games": g})["games"]}
        h = rows["steam:3000101"]
        self.assertEqual((h["src"], h["vr"], h["year"], h["year_ok"]), ("steam", True, "2019", True))
        self.assertEqual((h["mp"], h["mpc"]), (["multi", "online", "coop"], ["multi", "coop"]))   # Online nur laut Playnite
        self.assertEqual((h["genres"], h["gc"]), (["Shooter", "Action"], []))                      # Action nur laut Steam
        # Einzelheiten (0.7.1): Metacritic, Beschreibung ohne HTML, Sprachen, Steam vor Playnite bei den Firmen
        self.assertEqual((h["mc"], h["desc"], h["slangs"], h["sde"], h["pub"], h["sdate"]),
                         (84, "Ein Raubzug im Hafen.", 3, True, "Paper Moon", "12 Mar, 2019"))
        q = rows["steam:3000103"]                               # Steam kennt die App nicht: bleibt vermutet
        self.assertEqual((q["src"], q["guess"]), ("playnite", True))
        self.assertEqual(rows["epic:abc123def"]["src"], "playnite")
        # ein neuer Import behält die Details, ein zweiter Lauf fragt nicht erneut
        col = store.load_json(collection.FILE, {})
        pn(col, collection.parse(COLLECTION))
        self.assertTrue(col["games"]["steam:3000101"]["steam"]["ok"])
        store.save_json(collection.FILE, col)
        sync.run(only={"details"})
        self.assertEqual(len(net.calls), 2)
        # Einträge von vor 0.7.1 (ohne v) kommen erneut dran, auch wenn sie frisch sind
        col = store.load_json(collection.FILE, {})
        col["games"]["steam:3000101"]["steam"].pop("v")
        store.save_json(collection.FILE, col)
        sync.run(only={"details"})
        self.assertEqual(len(net.calls), 3)
        self.assertIsNone(prices.steam_details("kein json", "1"))

    def test_rating(self):
        """Steam-Wertung für Titel des Tools; was Entdecken schon hat, wird übernommen."""
        d = empty()
        a, _ = titles.upsert(d, "Comet Chase")
        b, _ = titles.upsert(d, "Harbor Heist")
        c, _ = titles.upsert(d, "Ohne Steam")
        d["titles"][a].update(wish=True, steam_appid="3000030", live={"meta": {"rating": 4.46, "ratings": 120, "price": 9.99}})
        d["titles"][b].update(wish=True, steam_appid="3000101")
        store.save_data(d)
        col = json.loads(json.dumps(collection.EMPTY))
        pn(col, collection.parse(COLLECTION))
        col["games"]["steam:3000101"]["rev"] = {"n": 400, "pct": 91, "at": titles.now_iso()}
        store.save_json(collection.FILE, col)
        ans = json.dumps({"success": 1, "query_summary": {"total_positive": 30, "total_negative": 10, "total_reviews": 40}})
        hist = json.dumps({"success": 1, "results": {"recent": [{"recommendations_up": 5, "recommendations_down": 15}]}})
        sources.fetch = net = FakeNet({"appreviews/3000030": ans, "appreviewhistogram/3000101": hist})
        sync.run(only={"rating"})
        self.assertEqual(len(net.calls), 1)                     # 3000101 kam aus der Sammlung
        t = store.load_data()["titles"]
        self.assertEqual((t[a]["rev"]["n"], t[a]["rev"]["app"], t[b]["rev"]["pct"]), (40, "3000030", 91))
        ra, rb, rc = (library.rating(t[k]) for k in (a, b, c))
        self.assertEqual(ra, {"meta": {"stars": 4.5, "n": 120}, "steam": {"pct": None, "n": 40}, "score": 90})
        self.assertEqual((rb["steam"], rb["score"]), ({"pct": 91, "n": 400}, 91))
        self.assertEqual(rc, {"meta": None, "steam": None, "score": None})
        sync.run(only={"rating"})                                # frisch: nur der Trend für 3000101 (0.8.21)
        self.assertEqual(len(net.calls), 2)
        self.assertIn("appreviewhistogram/3000101", net.calls[1])
        self.assertEqual(library.rating(store.load_data()["titles"][b])["steam"]["trend"]["dir"], "down")   # 25 % gegen 91 %
        sync.run(only={"rating"})                                # Trend frisch: kein Abruf
        self.assertEqual(len(net.calls), 2)
        d = store.load_data()
        d["titles"][a]["steam_appid"] = "3000031"                # andere Steam-ID: neu fragen
        store.save_data(d)
        sync.run(only={"rating"})
        self.assertEqual(len(net.calls), 3)

    def test_eshop_collection(self):
        """Switch-Sammlung aus dem eShopKompass (0.7.3): nur mit ESHOP_URL, genau diese eine Adresse im
        eigenen Netz, ersetzt nur die eigenen Einträge, Playnite-Switch-Spiele gleichen Namens fallen weg."""
        old = os.environ.pop("ESHOP_URL", None)
        try:
            sources.fetch = net = FakeNet({})
            sync.run(only={"eshop"})
            self.assertEqual(net.calls, [])                       # ohne Umgebungsvariable keine Anfrage
            os.environ["ESHOP_URL"] = "http://127.0.0.1:8787/"
            self.assertEqual(sources.eshop_url(), "http://127.0.0.1:8787/api/sammlung")
            self.assertEqual(sources.blocked_target("http://127.0.0.1:8787/api/sammlung"), "")
            self.assertEqual(sources.blocked_target("http://127.0.0.1:8787/api/export"), "Adresse nicht öffentlich")
            self.assertEqual(sources.blocked_target("http://127.0.0.1:8788/api/sammlung"), "Adresse nicht öffentlich")
            col = json.loads(json.dumps(collection.EMPTY))
            pn(col, {"name:moon racer": {"name": "Moon Racer", "system": "Switch", "mp": [], "genres": []},
                                     "steam:3000101": {"name": "Harbor Heist", "system": "PC", "store": "Steam", "id": "3000101",
                                                       "mp": [], "genres": []}})
            col["games"]["eshop:alt"] = {"name": "Alt", "system": "Switch", "src": "eshop"}
            store.save_json(collection.FILE, col)
            ans = {"app": "eshop-kompass", "version": "1.7.16", "games": [
                {"slug": "moon-racer", "title": "Moon Racer", "system": "Switch", "genres": ["Rennspiel"], "max": 4,
                 "offline": [1, 4], "online": [1, 8], "coop": False, "mc": 81, "hours": 6.5, "released": "2021-05-04",
                 "desc": "Rennen auf dem Mond.", "langs": ["english", "german"], "mine": {"s": "done", "fav": True},
                 "kv": {"players": {"offline": {"v": [1, 4], "ok": False, "alt": [1, 2]}}, "mcu": 7.9, "hltb": {"main": 6.5},
                        "url": "https://example.org/", "pack": {"title": "Moon Bundle", "filled": ["mc"]}}},
                {"slug": "pixel-garden-nintendo-switch-2-edition", "title": "Pixel Garden", "system": "Switch 2", "oc": 77,
                 "desc_lang": "en", "desc": "A garden.",
                 "img": {"wide": "https://fs-prod-cdn.nintendo-europe.com/media/images/2x1_pg.jpg",
                         "square": "https://example.org/sq.jpg",
                         "shots": ["https://img-eshop.cdn.nintendo.net/i/s1.jpg", "https://example.org/s2.jpg"]}},
                {"title": "ohne Slug"}, "kaputt"]}
            sources.fetch = net = FakeNet({"/api/sammlung": json.dumps(ans)})
            sync.run(only={"eshop"})
            self.assertEqual(net.calls, ["http://127.0.0.1:8787/api/sammlung"])
            col = store.load_json(collection.FILE, collection.EMPTY)
            self.assertNotIn("eshop:alt", col["games"])
            self.assertIn("steam:3000101", col["games"])
            v = collection.view(col)
            rows = {r["key"]: r for r in v["games"]}
            self.assertNotIn("name:moon racer", rows)            # dasselbe Spiel aus Playnite
            m = rows["eshop:moon-racer"]
            self.assertEqual((m["score"], m["score_src"], m["hours"], m["mine"], m["players"]), (81, "Metacritic", 6.5, {"s": "done", "fav": True}, 4))
            self.assertEqual(m["mp"], ["multi", "couch", "online"])
            p = rows["eshop:pixel-garden-nintendo-switch-2-edition"]
            self.assertEqual((p["system"], p["score"], p["score_src"], p["desc_lang"]), ("Switch 2", 77, "OpenCritic", "en"))
            # 0.11.41: Titelbild von Nintendo aus dem eShopKompass, nur Nintendos Bildserver
            self.assertEqual((p["pic"]["t"], p["pic"]["q"], p["pic"]["k"]),
                             ("https://fs-prod-cdn.nintendo-europe.com/media/images/2x1_pg.jpg", "Nintendo", "titel"))
            self.assertNotIn("square", col["games"]["eshop:pixel-garden-nintendo-switch-2-edition"]["img"])
            # 0.11.42: Szenen aus dem eShopKompass (1.7.44), nur Nintendos Bildserver, nach dem Titelbild
            self.assertEqual(col["games"]["eshop:pixel-garden-nintendo-switch-2-edition"]["img"]["shots"], ["https://img-eshop.cdn.nintendo.net/i/s1.jpg"])
            self.assertEqual([x["t"] for x in p["pics"]][1:], ["https://img-eshop.cdn.nintendo.net/i/s1.jpg"])
            self.assertEqual([x["t"] for x in collection.bilder.pics(col["games"]["eshop:pixel-garden-nintendo-switch-2-edition"])],
                             ["https://fs-prod-cdn.nintendo-europe.com/media/images/2x1_pg.jpg", "https://img-eshop.cdn.nintendo.net/i/s1.jpg"])
            self.assertNotIn("pic", m)
            self.assertTrue(bildspeicher.erlaubt(p["pic"]["t"]))
            # 0.7.5: Switch und Switch 2 in einem Reiter, sw1 merkt das Switch-1-Spiel
            self.assertEqual((dict(v["systems"]).get("Switch 2"), "Switch" in dict(v["systems"])), (2, False))
            self.assertEqual((m["system"], m.get("sw1"), p.get("sw1")), ("Switch 2", True, None))
            # 0.7.5: die Zeile der Ansicht „Spiele“ (kv), nur bekannte Felder
            self.assertEqual(m["kv"]["players"]["offline"]["alt"], [1, 2])
            self.assertEqual((m["kv"]["mcu"], m["kv"]["pack"]["title"], "url" in m["kv"], p["kv"]), (7.9, "Moon Bundle", False, {}))
            self.assertIn("eShopKompass: 2 Spiele (Switch 2: 1)", "\n".join(sync.status()["log"]))
            # Eine Antwort, die nicht vom eShopKompass kommt, ändert nichts
            sources.fetch = FakeNet({"/api/sammlung": json.dumps({"games": []})})
            sync.run(only={"eshop"})
            self.assertEqual(len([k for k in store.load_json(collection.FILE, collection.EMPTY)["games"] if k.startswith("eshop:")]), 2)
            # Ein neuer Playnite-Export lässt die Switch-Spiele aus dem eShopKompass stehen
            col = store.load_json(collection.FILE, collection.EMPTY)
            pn(col, {"name:other": {"name": "Other", "system": "Switch", "mp": [], "genres": []}})
            self.assertIn("eshop:moon-racer", col["games"])
        finally:
            os.environ.pop("ESHOP_URL", None)
            if old is not None:
                os.environ["ESHOP_URL"] = old

    def test_hosts_one_at_a_time(self):
        """0.10.21: Quellen laufen gleichzeitig, aber je Server geht nur ein Abruf zur Zeit hinaus, und zwischen dem
        Ende eines Abrufs und dem nächsten an denselben Server liegt die Pause, gleich von welcher Quelle. Ein anderer
        Server wartet nicht auf ihn. Ab 0.11.0 ohne echte Uhr: eine gemeinsame Testuhr, die nur Warten und Abrufe
        vorstellen, und ein Ereignis statt Zeitvergleich (vorher scheiterte der Test auf langsamen Rechnern)."""
        t = {"now": 100.0}
        tick = threading.Lock()

        def advance(dt):
            with tick:
                t["now"] += max(0.0, dt)
        old_clock, sync.clock = sync.clock, lambda: t["now"]
        sync.sleep = advance
        sync.HOSTS.reset()
        seen, lock, vrdb_first = [], threading.Lock(), threading.Event()
        steam_waited = []

        def fetch(url, **kw):
            host = urllib.parse.urlsplit(url).hostname
            if host == "store.steampowered.com" and not steam_waited:
                # der erste Steam-Abruf hält den Server, bis VRDB einmal abgerufen hat: wartete VRDB auf Steam, käme es nie
                steam_waited.append(vrdb_first.wait(5))
            a = t["now"]
            advance(0.02)
            with lock:
                seen.append((host, a, t["now"]))
            if host == "vrdb.app":
                vrdb_first.set()
            return "{}"
        sources.fetch = fetch
        log = lambda m: None
        srcs = [sync._Source("Steam-Rezensionen", log, pause=0.05), sync._Source("Steam-Details", log, pause=0.05),
                sync._Source("VRDB", log, pause=0.05)]
        urls = ["https://store.steampowered.com/appreviews/1", "https://store.steampowered.com/api/appdetails?appids=1",
                "https://vrdb.app/game/x/1"]

        def go(src, url):
            for _ in range(4):
                self.assertEqual(src.get(url), "{}")
        threads = [threading.Thread(target=go, args=x) for x in zip(srcs, urls)]
        try:
            for th in threads:
                th.start()
            for th in threads:
                th.join()
        finally:
            sync.clock = old_clock
        steam = sorted((a, b) for h, a, b in seen if h == "store.steampowered.com")
        vrdb = [x for x in seen if x[0] == "vrdb.app"]
        self.assertEqual((len(steam), len(vrdb)), (8, 4))
        for (a1, b1), (a2, b2) in zip(steam, steam[1:]):
            self.assertGreaterEqual(a2 - b1, 0.05 - 1e-9)      # nie gleichzeitig, immer mit Pause dazwischen
        self.assertEqual(steam_waited, [True])                 # VRDB wartet nicht, bis Steam durch ist

    def test_vrdb_and_players(self):
        """VRDB: Crossbuy, Version (mit Tag des Wechsels), Meta-Wertung als Anteil 4 und 5 Sterne.
        Steam: Spieler jetzt mit Spitze, letztes Update aus den Meldungen."""
        def vrdb_page(version, cb="Yes"):
            bar = lambda n, v: (f'<div aria-label="{round(v)}% of reviews are {n} stars" role="progressbar" value="{v}" '
                                f'aria-valuemin="0" aria-valuemax="100" aria-valuenow="{v}"></div>')
            return ("<html><body><script>var x = 1;</script><h2>Ratings and reviews</h2><span>4.3</span><span>Very Positive</span>"
                    f"<span>1,234 ratings</span>{bar(5, 60.4)}{bar(4, 20.2)}{bar(3, 9.1)}{bar(2, 4.3)}{bar(1, 6.0)}"
                    "<dl><dt>Game modes:</dt><dd>Multiplayer, Single User</dd><dt>Is Cross-Buy:</dt>"
                    f"<dd>{cb}</dd><dt>Version:</dt><dd>{version}</dd></dl></body></html>")
        d = empty()
        a, _ = titles.upsert(d, "Comet Chase", meta_id="1234567890123456", steam_appid="3000030")
        b, _ = titles.upsert(d, "Harbor Heist", meta_id="1234567890123457")
        c, _ = titles.upsert(d, "Nicht gewünscht", meta_id="1234567890123458")
        d["titles"][a].update(wish=True, links={"vrdb": "https://vrdb.app/game/comet-chase/1234567890123456"})
        d["titles"][b].update(owned={"meta": {"src": "meta"}})
        store.save_data(d)
        news = json.dumps({"appnews": {"appid": 3000030, "newsitems": [
            {"title": "Sommerfest im Spiel", "date": 1792000000, "feedname": "steam_community_announcements"},
            {"title": "Patch 1.2 ist da", "date": 1791000000, "feedname": "steam_community_announcements"},
            {"title": "Update 2.0", "date": 1793000000, "feedname": "pc_gamer"}]}})
        sources.fetch = net = FakeNet({"comet-chase/1234567890123456": vrdb_page("1.4.0_123"),
                                       "GetNumberOfCurrentPlayers": '{"response": {"player_count": 42, "result": 1}}',
                                       "GetNewsForApp": news})
        sync.run(only={"vrdb", "players"})
        # 0.10.21: beide laufen in eigenen Strängen gleichzeitig; ihre Zeilen stehen trotzdem je Quelle beisammen
        lines = [x[9:] for x in sync.status()["log"]]
        for name in ("VRDB:", "Steam-Spieler:"):
            at = [i for i, x in enumerate(lines) if x.startswith(name)]
            self.assertTrue(at and at == list(range(at[0], at[-1] + 1)), (name, lines))
        self.assertEqual((sync.STATE["parts"], sync.STATE["step"]), ([], ""))
        t = store.load_data()["titles"]
        self.assertEqual((t[a]["vrdb"]["crossbuy"], t[a]["vrdb"]["pos"], t[a]["vrdb"]["n"], {k: v for k, v in t[a]["meta_ver"].items() if k != "seen"}), (True, 81, 1234, {"v": "1.4.0_123", "since": ""}))
        self.assertTrue(t[a]["meta_ver"]["seen"])                # 0.10.2: erste Sicht, die Version ist mindestens so alt
        self.assertTrue(t[b]["vrdb"]["miss"])                    # Seite fehlt: erst in 14 Tagen wieder
        self.assertNotIn("vrdb", t[c])                           # weder Wunsch noch Besitz
        self.assertTrue(any("vrdb.app/game/harbor-heist/1234567890123457" in u for u in net.calls))
        self.assertEqual((t[a]["play"]["now"], t[a]["play"]["peak"], t[a]["news"]["title"]), (42, 42, "Patch 1.2 ist da"))
        r = library.row(a, t[a], data={"titles": t})
        self.assertEqual((r["crossbuy"], r["crossbuy_src"], r["rating"]["meta"]["pos"], r["rating"]["score"]), (True, "VRDB", 81, 81))
        self.assertEqual((r["measured"]["players"]["now"], r["measured"]["update"]["date"], r["measured"]["meta_ver"]["v"]),
                         (42, "2026-10-03", "1.4.0_123"))
        # neue Version: Tag des Wechsels; Spitze bleibt, auch wenn jetzt weniger spielen
        d = store.load_data()
        d["titles"][a]["vrdb"]["at"] = d["titles"][a]["play"]["at"] = "2000-01-01T00:00:00+00:00"
        store.save_data(d)
        net.answers.update({"comet-chase/1234567890123456": vrdb_page("1.5.0_130", "No"),
                            "GetNumberOfCurrentPlayers": '{"response": {"player_count": 7, "result": 1}}'})
        sync.run(only={"vrdb", "players"})
        t = store.load_data()["titles"]
        self.assertEqual(t[a]["meta_ver"], {"v": "1.5.0_130", "since": sync.now().strftime("%Y-%m-%d"), "seen": sync.now().strftime("%Y-%m-%d")})
        self.assertEqual((t[a]["play"]["now"], t[a]["play"]["peak"], t[a]["vrdb"]["crossbuy"]), (7, 42, False))
        # 404: Steam hat für die App keine Spielerzahl; zählt still, ohne Fehler, gilt als gefragt
        d = store.load_data()
        d["titles"][a]["play"]["at"] = "2000-01-01T00:00:00+00:00"
        store.save_data(d)
        net.answers["GetNumberOfCurrentPlayers"] = 404
        sync.run(only={"players"})
        st, t = sync.status(), store.load_data()["titles"]
        self.assertIsNone(t[a]["play"]["now"])
        self.assertEqual((t[a]["play"]["peak"], st["sources"]["players"]["errors"]), (42, 0))
        log = "\n".join(st["log"])
        self.assertIn("1 Apps ohne Zahl bei Steam", log)
        self.assertNotIn("HTTP 404", log)
        self.assertIn("Kurz: kein Wunschtitel im Angebot", st["log"][1])
        self.assertIsNone(prices.steam_players('{"response": {"result": 42}}'))
        self.assertEqual(prices.steam_news('{"appnews": {"newsitems": []}}'), {})

    def test_ggwish_manual(self):
        """gg.deals sperrt den Server: Wunschliste ab dann per Lesezeichen, unbekannte Namen
        sucht der Abgleich nach; ein neu gespeicherter Link versucht es wieder."""
        self.seed()
        sync.save_settings({"gg_wish": "https://gg.deals/wishlist/share/AbCdEf123/"})
        sources.fetch = net = FakeNet({"wishlist/share": 403, "/on_sale/": qsdb_list(), "all_apps": qsdb_list(),
                                       "storesearch/?term=Comet+Chase": json.dumps({"items": [{"type": "app", "id": 3000030, "name": "Comet Chase"}]}),
                                       "appids=3000030&cc=de&l=german": steam_app_json(3000030, "Comet Chase", True),
                                       "storesearch": json.dumps({"items": []}), "appdetails": "{}"})
        sync.run()
        st = sync.status()
        self.assertTrue(st["sources"]["ggwish"]["manual"])
        self.assertNotIn("ggwish", st.get("rest") or {})
        self.assertIn("Lesezeichen", "\n".join(st["log"]))
        d = store.load_data()
        d["gg_unknown"] = ["Comet Chase"]
        store.save_data(d)
        net.calls.clear()
        sync.run()
        self.assertFalse(any("wishlist/share" in u for u in net.calls))
        d = store.load_data()
        cc = next(t for t in d["titles"].values() if t["name"] == "Comet Chase")
        self.assertEqual((cc["steam_appid"], set(cc["wish_src"])), ("3000030", {"gg"}))
        self.assertEqual(d["gg_unknown"], [])
        # 0.11.0: der Server gg.deals ruht nach der Sperre, gleich welche Quelle fragt
        self.assertIn("gg.deals", ruhe.active())
        # nach einer Woche ist die Ruhe vorbei, und der Server versucht es wieder selbst
        ruhe.clear()
        st = store.load_json("sync.json", {})
        st["manual"]["ggwish"] = "2026-01-01T00:00:00+00:00"
        store.save_json("sync.json", st)
        net.calls.clear()
        sync.run()
        self.assertTrue(any("wishlist/share" in u for u in net.calls))
        self.assertIn("neuer Versuch", "\n".join(sync.status()["log"]))
        self.assertGreater(store.load_json("sync.json", {})["manual"]["ggwish"], "2026-01-02")
        sync.save_settings({"gg_wish": "https://gg.deals/wishlist/share/Neu1/"})
        self.assertNotIn("ggwish", store.load_json("sync.json", {}).get("manual") or {})

    def test_accounts_in_run(self):
        """Steam-Konto, gg.deals-Wunschliste und Sharenite vor den Preisen."""
        self.seed()
        sync.save_settings({"steam_id": "76561190000000001", "steam_key": "cd" * 16,
                            "gg_wish": "https://gg.deals/wishlist/share/AbCdEf123/",
                            "sharenite": "https://www.sharenite.link/profiles/beispiel/games"})
        sources.fetch = net = FakeNet({
            "GetOwnedGames": steam_owned_json(("3000005", "Sky Garden"), ("3000020", "Star Ride"), ("3000021", "Flat Racer")),
            "GetWishlist": steam_wish_json("3000030"),
            "appids=3000005&cc=de&l=german": steam_app_json(3000005, "Sky Garden", True),
            "appids=3000020&cc=de&l=german": steam_app_json(3000020, "Star Ride", True),
            "appids=3000021&cc=de&l=german": steam_app_json(3000021, "Flat Racer", False),
            "appids=3000030&cc=de&l=german": steam_app_json(3000030, "Comet Chase", True),
            "appids=3000040&cc=de&l=german": steam_app_json(3000040, "Orbit Golf", True),
            "wishlist/share/AbCdEf123/?page=2": gg_wish_html("Laser Tennis"),
            "wishlist/share/AbCdEf123/": gg_wish_html("Laser Tennis", "Orbit Golf", "Flat Racer", pages=2),
            "storesearch/?term=Orbit+Golf": json.dumps({"items": [{"type": "app", "id": 3000040, "name": "Orbit Golf"}]}),
            "tag_ids%5B%5D=t-vr&sort=name_asc&page=1": sharenite_html([("Nebula Drift", "GOG", ["VR"])]),
            "sharenite.link/profiles/beispiel/games?sort=name_asc": sharenite_html([("Flat Racer", "Steam", [])], total=300,
                                                                                   vr_tags=[("t-vr", "VR")]),
            "/on_sale/": qsdb_list(), "all_apps": qsdb_list(), "storesearch": json.dumps({"items": []}),
            "appdetails": "{}",
        })
        sync.run(by_hand=True)
        d = store.load_data()
        by = {t["name"]: t for t in d["titles"].values()}
        self.assertEqual(by["Sky Garden"]["owned"]["pc"]["label"], "Steam")
        self.assertTrue(by["Star Ride"]["steam_sure"])
        self.assertNotIn("Flat Racer", by)
        self.assertEqual(by["Comet Chase"]["wish_src"].keys(), {"steam"})
        self.assertEqual(set(by["Orbit Golf"]["wish_src"]), {"gg"})
        self.assertIn("gg", by["Laser Tennis"]["wish_src"])
        self.assertEqual(by["Nebula Drift"]["owned"]["pc"], dict(by["Nebula Drift"]["owned"]["pc"], src="sharenite", label="GOG"))
        log = "\n".join(sync.status()["log"])
        self.assertIn("Steam-Konto, Besitz: 3 Spiele, davon 2 VR-Titel, 0 nie gespielt", log)
        self.assertEqual(store.load_data()["steam_play"], {})     # die Testantwort nennt keine Spielzeit
        self.assertIn("gg.deals-Wunschliste: 3 Spiele auf 2 Seiten", log)
        self.assertIn("Sharenite: 300 Spiele im Profil, 1 mit VR-Schlagwort", log)
        self.assertFalse(any("cdcdcdcd" in line or "AbCdEf123" in line for line in sync.status()["log"]))
        self.assertTrue(all(sync.status()["sources"][k]["ok"] for k in ("steamacc", "ggwish", "sharenite")))
        # Zweiter Lauf nach Zeitplan: Sharenite ruht, Comet Chase fällt von der Steam-Wunschliste
        net.answers["GetWishlist"] = steam_wish_json("3000005")
        net.calls.clear()
        sync.run()
        self.assertFalse(any("sharenite" in u for u in net.calls))
        by = {t["name"]: t for t in store.load_data()["titles"].values()}
        self.assertFalse(by["Comet Chase"]["wish"])
        self.assertIn("von deiner (1): Comet Chase", "\n".join(sync.status()["log"]))
        # Steam-Wunschliste abgeschaltet: nicht mehr abgefragt, Steam zählt nicht mehr als Quelle;
        # ein Wunsch nur von dort bleibt, steht aber ohne Quelle zum Nachtragen bei gg.deals da
        def by_name(n):
            return next(t for t in store.load_data()["titles"].values() if t["name"] == n)
        net.answers["GetWishlist"] = steam_wish_json("3000030")
        sync.run(by_hand=True)
        self.assertEqual(set(by_name("Comet Chase")["wish_src"]), {"steam"})
        sync.save_settings({"steam_wish": False})
        t = by_name("Comet Chase")
        self.assertTrue(t["wish"])
        self.assertNotIn("wish_src", t)
        settings = sync.load_settings()
        got = {x["name"]: x for x in lists.check(store.load_data(), settings)}
        self.assertIn("nur von der Steam-Wunschliste", got["Comet Chase"]["why"])
        self.assertEqual([l["label"] for l in got["Comet Chase"]["links"]], ["gg.deals"])
        net.calls.clear()
        sync.run(by_hand=True)
        self.assertFalse(any("GetWishlist" in u for u in net.calls))
        self.assertTrue(any("GetOwnedGames" in u for u in net.calls))
        self.assertIn("Wunschliste nicht gelesen", "\n".join(sync.status()["log"]))

    def test_blocked_source_stops(self):
        self.seed()
        sources.fetch = net = FakeNet({"queststoredb.com": 429, "storesearch": json.dumps({"items": []}),
                                       "appdetails": "{}"})
        sync.run()
        st = sync.status()["sources"]
        self.assertFalse(st["qsdb"]["ok"])
        self.assertTrue(st["steam"]["ok"])
        self.assertEqual(sum("queststoredb.com" in u for u in net.calls), 1)
        self.assertTrue(st["qsdb"]["until"])
        # Suche ohne Treffer: eine Woche Ruhe; QuestStoreDB ruht nach der Sperre auch im nächsten Lauf
        net.calls.clear()
        sync.run()
        self.assertFalse(any("storesearch" in u for u in net.calls))
        self.assertFalse(any("queststoredb.com" in u for u in net.calls))
        st = sync.status()
        self.assertEqual(st["sources"]["qsdb"]["msg"], "ruht")
        self.assertTrue(any("ruht nach einer Sperre" in line for line in st["log"]))
        self.assertFalse(st["ok"])

    def test_challenge_page_counts_as_block(self):
        self.seed()
        page = "<html><title>Just a moment...</title><script>window._cf_chl_opt={}</script></html>"
        sources.fetch = net = FakeNet({"queststoredb.com": page, "storesearch": json.dumps({"items": []}),
                                       "appdetails": "{}"})
        sync.run()
        st = sync.status()["sources"]["qsdb"]
        self.assertEqual((st["ok"], st["msg"], st["blocked"]), (False, "Prüfseite von Cloudflare", True))
        self.assertEqual(sum("queststoredb.com" in u for u in net.calls), 1)
        self.assertEqual(sources.challenge("<script src='/cdn-cgi/challenge-platform/x.js'></script>"), "")

    def test_network_error_gets_second_try(self):
        calls = []

        def flaky(url, timeout=25, ua=None, headers=None):
            calls.append(url)
            if len(calls) == 1:
                raise sources.FetchError(url, 0, "Zeitüberschreitung")
            return "ok"
        sources.fetch = flaky
        lines = []
        src = sync._Source("Test", lines.append)
        self.assertEqual(src.get("https://example.com/a"), "ok")
        self.assertEqual(len(calls), 2)
        self.assertIn("zweiter Versuch", lines[0])

    def test_due_after_boot_and_failure(self):
        from datetime import datetime, timedelta, timezone
        at = datetime(2026, 10, 21, 12, tzinfo=timezone.utc)
        self.assertEqual(sync.BOOT_WAIT_S, 300)                              # Ruhe nach dem Start: 5 min
        self.assertTrue(sync.due(at=at))                                     # noch nie gelaufen
        store.save_json("sync.json", {"started": (at - timedelta(hours=2)).isoformat(), "ok": True})
        self.assertFalse(sync.due(at=at))                                    # Zeitplan: erst nach 6 h
        self.assertTrue(sync.due(at=at, boot=True))                          # nach dem Start gleich
        store.save_json("sync.json", {"started": (at - timedelta(minutes=10)).isoformat(), "ok": False})
        self.assertFalse(sync.due(at=at, boot=True))                         # gerade fehlgeschlagen
        store.save_json("sync.json", {"started": (at - timedelta(minutes=10)).isoformat(), "ok": True})
        self.assertFalse(sync.due(at=at, boot=True))                         # gerade erst gelaufen

    def test_self_check(self):
        w = sync.self_check({"qsdb": {"ok": True, "sale": 0, "pages": 3, "parsed": 0},
                             "steam": {"ok": True, "ids": 4, "found": 0}},
                            {"qsdb": {"sale": 90}}, {"jumps": 2})
        text = " | ".join(w)
        self.assertIn("keine Angebote erkannt (zuletzt 90)", text)
        self.assertIn("auf 3 Titelseiten kein Preis lesbar", text)
        self.assertIn("Steam: kein Preis für 4 App-IDs", text)
        self.assertIn("2 Normalpreise", text)
        self.assertEqual(sync.self_check({"qsdb": {"ok": True, "sale": 12, "pages": 2, "parsed": 2}}, {}, {}), [])

    def test_igdb_order(self):
        """IGDB-Namen (0.8.9): abwechselnd Retro und die übrigen; Bekanntes zuletzt. VR-Spiele ohne Steam-ID fragt ab
        0.11.28 der VR-Titel."""
        g = lambda n, **x: dict({"name": n, "mp": [], "players": 0, "genres": []}, **x)
        store.save_json(collection.FILE, {"games": {
            "gog:a": g("Alpha Pc", store="GOG"), "gog:b": g("Beta Pc", store="GOG"), "gog:c": g("Gamma Pc", store="GOG"),
            "retro:gba:a": g("Alpha Retro", system="GBA", src="retro"), "retro:gba:b": g("Beta Retro", system="GBA", src="retro"),
            "pcvr:t1": g("Comet Chase VR", src="pcvr", store="Meta (Crossbuy)"),
            "gog:old": g("Old Pc", store="GOG", igdb={"none": True, "at": "2020-01-01", "v": 0})}})
        asked = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            m = re.search(r'search "([^"]+)"|name ~ "([^"]+)"', (data or b"").decode())
            if m and url.endswith("games"):
                n = m.group(1) or m.group(2)
                if not asked or asked[-1] != n:
                    asked.append(n)
            return "[]"
        sources.fetch = fake
        sync._igdb(dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30), lambda x: None)
        firsts = []
        for n in asked:
            base = re.sub(r"\W+", " ", n).strip().lower()
            if not firsts or firsts[-1] != base:
                firsts.append(base)
        # ab 0.11.28 fragt das VR-Spiel ohne Steam-ID der VR-Titel (_vr_info), die Sammlung nicht mehr
        self.assertEqual([f.split()[0] for f in firsts][:6], ["alpha", "alpha", "beta", "beta", "gamma", "old"])
        self.assertEqual(firsts[0:2], ["alpha retro", "alpha pc"])

    def test_igdb_sync(self):
        """IGDB im Abgleich (0.8.0): Steam-Spiele gebündelt über die Steam-ID, andere über den Namen, ein
        falscher Treffer zählt nicht, Spielzeit dazu; die Zeile bekommt Werte nach Rangfolge."""
        from app import igdb
        store.save_json(collection.FILE, {"games": {
            "steam:3000101": {"name": "Harbor Heist", "store": "Steam", "id": "3000101", "mp": [], "players": 0, "genres": ["Action"]},
            "steam:3000102": {"name": "Unknown Moth", "store": "Steam", "id": "3000102", "mp": [], "players": 0, "genres": []},
            "name:ps1:moon wars masters of randern": {"name": "Moon Wars: Masters of Rändern", "system": "PS1", "mp": [], "players": 0, "genres": []},
            "name:ps2:star hop": {"name": "Star Hop", "system": "PS2", "mp": [], "players": 0, "genres": []},
            "eshop:orbit-golf": {"name": "Orbit Golf", "system": "Switch 2", "src": "eshop", "id": "orbit-golf"}}, "n": 5})
        harbor = {"id": 5, "name": "Harbor Heist", "genres": [{"name": "Shooter"}, {"name": "Adventure"}], "game_modes": [{"name": "Multiplayer"}],
                  "multiplayer_modes": [{"onlinemax": 4, "onlinecoop": True}], "aggregated_rating": 81.4, "aggregated_rating_count": 5,
                  "summary": "A heist.", "first_release_date": 1552348800,
                  "involved_companies": [{"developer": True, "company": {"name": "Kite Works"}}]}
        moon = {"id": 7, "name": "Moon Wars: Masters of Rändern", "genres": [{"name": "Fighting"}], "multiplayer_modes": [{"offlinemax": 2}],
                "total_rating": 55.2, "total_rating_count": 14}
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            body = (data or b"").decode()
            calls.append((url, body, dict(headers or {})))
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            if url.endswith("external_games"):
                return json.dumps([{"game": 5, "uid": "3000101"}])
            if url.endswith("game_time_to_beats"):
                return json.dumps([{"game_id": 5, "normally": 25200, "completely": 36000, "count": 12}])
            if "where id = (5)" in body:
                return json.dumps([harbor])
            if "Masters of R" in body and "name ~" in body:
                return json.dumps([moon])
            if "Star Hop" in body:
                return json.dumps([{"id": 9, "name": "Star Hop Galaxy Racing Deluxe"}])
            return "[]"
        sources.fetch = fake
        settings = dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30)
        logs = []
        r = sync._igdb(settings, logs.append)
        self.assertTrue(r["ok"])
        self.assertEqual(sum(1 for u, b, h in calls if u.endswith("external_games")), 1)
        self.assertIn('"3000101","3000102"', next(b for u, b, h in calls if u.endswith("external_games")))
        self.assertFalse(any("Orbit Golf" in b for u, b, h in calls))
        self.assertEqual(next(h for u, b, h in calls if "api.igdb" in u)["Authorization"], "Bearer tok")
        col = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual(col["steam:3000101"]["igdb"]["hours"]["h"], 7.0)
        self.assertTrue(col["steam:3000102"]["igdb"]["none"])
        self.assertEqual(col["name:ps1:moon wars masters of randern"]["igdb"]["id"], 7)
        self.assertTrue(col["name:ps2:star hop"]["igdb"]["none"])       # falsches Spiel zählt nicht
        self.assertIn("4 Spiele gelesen, 2 gefunden (1 über die Steam-ID), 1 mit Spielzeit", "\n".join(logs))
        self.assertNotIn("a" * 30, "\n".join(logs))
        # zweiter Lauf: nichts zu tun
        calls.clear()
        sync._igdb(settings, logs.append)
        self.assertEqual(calls, [])
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        h, m = rows["steam:3000101"], rows["name:ps1:moon wars masters of randern"]
        self.assertEqual((h["score"], h["score_src"], h["score_alt"]), (81, "IGDB Kritik", True))
        self.assertEqual((h["hours"], h["players"], h["pl_src"]), (7.0, 4, "IGDB"))
        self.assertEqual(h["genres"], ["Action", "Shooter", "Abenteuer"])
        self.assertEqual(h["gc"], [])
        self.assertIn("online", h["mp"])
        self.assertEqual((h["desc"], h["desc_src"], h["year"], h["dev"]), ("A heist.", "IGDB", "2019", "Kite Works"))
        self.assertEqual(h["rel"], "2019-03-12")        # 0.10.12: genauer Tag von IGDB
        self.assertEqual((m["score"], m["score_src"], m.get("score_alt")), (55, "IGDB gesamt", True))
        self.assertEqual((m["genres"], m["gc"], m["players"]), (["Kampfspiel"], ["Kampfspiel"], 2))
        self.assertIn("couch", m["mpc"])
        self.assertEqual(rows["name:ps2:star hop"].get("ig"), None)
        # Ohne Schlüssel bei Twitch: Problem, keine IGDB-Anfrage
        store.save_json(collection.FILE, {"games": {"name:ps2:x": {"name": "X Game", "system": "PS2"}}})
        calls.clear()
        sources.fetch = lambda url, timeout=25, ua=None, headers=None, data=None: (calls.append(url), "{}")[1]
        r = sync._igdb(settings, logs.append)
        self.assertFalse(r["ok"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(igdb.pick([{"name": "Portal 2"}], "Portal"), None)

    def test_igdb_own_title(self):
        """0.8.16: Findet IGDB eine Retro-Datei nicht unter ihrem Namen, sucht der Abgleich mit deinem Titel aus der
        Ordner-Liste und vergleicht ihn mit den anderen Namen bei IGDB. Ältere „kein Treffer“ kommen dafür wieder dran."""
        from app import igdb
        k = "name:snes:sternenjaeger"
        store.save_json(collection.FILE, {"games": {
            k: {"name": "Sternenjaeger (Germany)", "system": "SNES", "src": retro.SRC, "own": {"title": "Sternenjäger, Die"},
                "igdb": {"none": True, "at": titles.now_iso(), "v": igdb.V}}}})
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            body = (data or b"").decode()
            calls.append(body)
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            if "Die Sternenjäger" in body:
                return json.dumps([{"id": 11, "name": "Star Hunters", "alternative_names": [{"name": "Die Sternenjäger"}]}])
            return "[]"
        sources.fetch = fake
        settings = dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30)
        sync._igdb(settings, lambda m: None)
        g = store.load_json(collection.FILE, collection.EMPTY)["games"][k]
        self.assertEqual(g["igdb"]["id"], 11)
        # gefunden oder mit dem eigenen Titel schon gesucht: der nächste Lauf fragt nicht noch einmal
        calls.clear()
        sync._igdb(settings, lambda m: None)
        self.assertEqual(calls, [])
        # ein anderer Name allein reicht ohne alt nicht
        self.assertIsNone(igdb.pick([{"name": "Star Hunters", "alternative_names": [{"name": "Die Sternenjäger"}]}], "Die Sternenjäger"))

    def test_meta_growth_and_research_players(self):
        """0.10.1: Wachstum der Meta-Bewertungen je Quelle aus eigenen Messungen; Spielerzahl aus der Recherche nur, wo
        keine Datenbank eine nennt, gekennzeichnet."""
        from app import trend
        t = {}
        trend.note_meta_n(t, "vrdb", 1000, "2026-09-01")
        trend.note_meta_n(t, "vrdb", 1000, "2026-09-05")                 # unverändert: kein neuer Punkt
        self.assertIsNone(trend.meta_growth(t["mrh"], "2026-09-10"))
        trend.note_meta_n(t, "vrdb", 1060, "2026-10-01")
        trend.note_meta_n(t, "qsdb", 300, "2026-09-25")
        trend.note_meta_n(t, "qsdb", 310, "2026-10-01")                 # nur 6 Tage: zählt nicht
        trend.note_meta_n(t, "vrdb", True, "2026-10-02")                 # kein Zähler
        self.assertEqual(t["mrh"]["vrdb"], [["2026-09-01", 1000], ["2026-10-01", 1060]])
        self.assertEqual(trend.meta_growth(t["mrh"], "2026-10-02"), {"per30": 60, "days": 30, "since": "2026-09-01", "src": "vrdb"})
        t2 = {"name": "Star Ride", "vrdb": {"stars": 4.2, "pos": 81, "n": 1060}, "mrh": t["mrh"]}
        self.assertEqual(library.rating(t2)["meta"]["grow"]["per30"], 60)
        # Recherche: Spieler online, wo IGDB nichts nennt
        o = imports.parse_opinions({"app": imports.OPINION_MARK, "titles": [{"name": "Star Ride", "spieler_online": 8, "spieler_lokal": "4"}]})[0]
        self.assertEqual((o["spieler_online"], o["spieler_lokal"]), (8, None))
        inf = library.info({"name": "Star Ride", "opinion": {"spieler_online": 8}})
        self.assertEqual((inf["players"], inf["pl_src"], inf["plm"]), (8, "Recherche", {"online": [8, "Recherche"]}))
        self.assertIn("online", inf["mp"])
        self.assertTrue(any("spieler_online" in f for f in imports.OPINION_FIELDS))

    def test_active_order(self):
        """0.10.1: Aktiv in der Sammlung zuerst für Mehrspieler-Spiele, darunter nach Rezensionen."""
        games = [{"mp": [], "rev": {"n": 900}}, {"mp": ["online"], "rev": {"n": 5}}, {"steam": {"mp": ["coop"]}, "rev": {"n": 50}}, {},
                 # 0.11.10: gut bewertet (Steam ab 85 % bei mindestens 50 Rezensionen) vor mehr Rezensionen
                 {"mp": ["online"], "rev": {"n": 60, "pct": 90}}, {"mp": ["coop"], "rev": {"n": 40, "pct": 99}}, {"rev": {"n": 70, "pct": 95}}]
        self.assertEqual(sorted(range(7), key=lambda i: sync._mp_first(games[i])), [4, 2, 5, 1, 6, 0, 3])

    def test_active(self):
        """Aktiv für PC (0.8.23): Steam-Spieler gerade eben, erst für die PC-Wunschliste, mit dem Rest für die Steam-Spiele
        der Sammlung; nach ACTIVE_DAYS neu, 404 gilt als gefragt; die Zeilen beider Ansichten bekommen active."""
        from app import collection, pcwish
        pcwish.replace([{"slug": "harbor-heist", "name": "Harbor Heist"}], "Datei")
        pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
        pw["items"]["harbor-heist"]["appid"] = "3000101"
        store.save_json(pcwish.FILE, pw)
        col = {"games": {"steam:3000301": {"name": "Rally Moth", "system": "PC", "store": "Steam", "id": "3000301"},
                         "steam:3000302": {"name": "Quiet Lake", "system": "PC", "store": "Steam", "id": "3000302"},
                         "gog:x": {"name": "Paper Fort", "system": "PC", "store": "GOG", "id": "x"}}}
        store.save_json(collection.FILE, col)
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            calls.append(url)
            if "appid=3000302" in url:
                raise sources.FetchError(url, 404)
            return '{"response": {"player_count": 17, "result": 1}}'
        sources.fetch = fake
        logs = []
        r = sync._active(logs.append)
        self.assertTrue(r["ok"])
        self.assertEqual(len(calls), 3)                             # Wunsch, zwei Steam-Spiele; GOG nicht
        self.assertIn("Aktive Spieler PC: 1 Wünsche, 2 Spiele der Sammlung, alle aktuell", "\n".join(logs))
        e = store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]["harbor-heist"]
        self.assertEqual(e["play"]["now"], 17)
        self.assertEqual(pcwish.view(store.load_data())["rows"][0]["active"]["now"], 17)
        rows = {x["key"]: x for x in collection.view(store.load_json(collection.FILE, collection.EMPTY))["games"]}
        self.assertEqual(rows["steam:3000301"]["active"]["now"], 17)
        self.assertNotIn("active", rows["steam:3000302"])           # 404: keine Zahl, aber gefragt
        calls.clear()
        sync._active(logs.append)                                   # alles frisch: kein Abruf
        self.assertEqual(calls, [])
        # 0.11.28: Spiele, deren VR-Titel die Steam-Spieler messen, fragt _active nicht
        col = store.load_json(collection.FILE, collection.EMPTY)
        col["games"]["steam:3000303"] = {"name": "Sky Wharf", "system": "PC", "store": "Steam", "id": "3000303"}
        store.save_json(collection.FILE, col)
        data = store.load_data()
        data["titles"]["sky-wharf"] = {"name": "Sky Wharf", "steam_appid": 3000303, "owned": {"pc": {"src": "steam", "label": "Steam"}}}
        store.save_data(data)
        sync._active(logs.append)
        self.assertEqual(calls, [])

    def test_active_spare(self):
        """0.11.10: Sind alle VR-Titel bei den Steam-Spielern aktuell, nimmt Aktiv PC den Rest ihres Kontingents für die
        Sammlung dazu; nach einer Sperre nicht, und nur im selben Lauf."""
        from app import collection
        col = {"games": {f"steam:30004{i:02d}": {"name": f"Lantern Duel {i}", "system": "PC", "store": "Steam", "id": f"30004{i:02d}"}
                         for i in range(5)}}
        store.save_json(collection.FILE, col)
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            calls.append(url)
            return '{"response": {"player_count": 3, "result": 1}}'
        sources.fetch = fake
        logs = []
        old = sync.ACTIVE_MAX
        try:
            sync.ACTIVE_MAX = 2
            sync._spare.clear()
            sync._active(logs.append)                   # ohne freies Kontingent: zwei
            self.assertEqual(len(calls), 2)
            store.save_json(collection.FILE, col)
            calls.clear()
            sync._players(logs.append)                  # keine VR-Titel: alles frei
            self.assertEqual(sync._spare, {"players": sync.PLAYERS_MAX})
            sync._active(logs.append)
            self.assertEqual(len(calls), 5)
            self.assertIn("Aktive Spieler PC: 0 Wünsche, 5 Spiele der Sammlung (bis zu 80 mehr, weil die VR-Titel aktuell sind), alle aktuell", "\n".join(logs))
            self.assertEqual(sync._spare, {})           # verbraucht
        finally:
            sync.ACTIVE_MAX = old

    def test_pcwish_info(self):
        """Spielinfos der PC-Wunschliste (0.8.11): Steam-Details, Rezensionen und IGDB über die Steam-ID, nur für Spiele
        mit Steam-ID; die Zeile bekommt Wertung, Spielzeit, Genre und Spieler nach den Regeln der Sammlung."""
        from app import pcwish
        pcwish.replace([{"slug": "harbor-heist", "name": "Harbor Heist"}, {"slug": "rally-moth", "name": "Rally Moth"},
                        {"slug": "harbor-heist-soundtrack", "name": "Harbor Heist Soundtrack", "kind": "dlc"}], "Datei")
        pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
        pw["items"]["harbor-heist"]["appid"] = "3000101"
        pw["items"]["dlc:harbor-heist-soundtrack"]["appid"] = "3000199"
        store.save_json(pcwish.FILE, pw)
        app = {"3000101": {"success": True, "data": {
            "type": "game", "name": "Harbor Heist", "release_date": {"date": "12 Mar, 2019"},
            "genres": [{"id": "1", "description": "Action"}], "categories": [{"id": 1}, {"id": 9}],
            "short_description": "Ein Raubzug im Hafen.", "developers": ["Kite Works"]}}}
        rev = json.dumps({"success": 1, "query_summary": {"review_score_desc": "Very Positive", "total_positive": 276,
                                                          "total_negative": 24, "total_reviews": 300}})
        harbor = {"id": 5, "name": "Harbor Heist", "genres": [{"name": "Shooter"}], "game_modes": [{"name": "Multiplayer"}],
                  "multiplayer_modes": [{"onlinemax": 4, "onlinecoop": True}], "first_release_date": 1552348800}
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            calls.append(url)
            if "appdetails" in url:
                return json.dumps(app)
            if "appreviews" in url:
                return rev
            if "appreviewhistogram" in url:
                return json.dumps({"success": 1, "results": {"rollups": [], "recent": [
                    {"date": 1, "recommendations_up": 6, "recommendations_down": 4},
                    {"date": 2, "recommendations_up": 6, "recommendations_down": 4}]}})
            if "GetNewsForApp" in url:
                return json.dumps({"appnews": {"newsitems": [{"date": 1767225600, "feedname": "steam_community_announcements",
                                                              "title": "Patch 1.4"}]}})
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            if url.endswith("external_games"):
                return json.dumps([{"game": 5, "uid": "3000101"}])
            if url.endswith("game_time_to_beats"):
                return json.dumps([{"game_id": 5, "normally": 25200, "count": 3}])
            if url.endswith("games"):
                return json.dumps([harbor])
            raise sources.FetchError(url, 404)
        sources.fetch = fake
        settings = dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30)
        logs = []
        r = sync._pcwish_info(settings, logs.append)
        self.assertTrue(r["ok"])
        self.assertFalse(any("3000199" in u for u in calls))        # DLC bekommt keine Spielinfos
        self.assertEqual(sum(1 for u in calls if "appdetails" in u), 1)
        self.assertIn("PC-Wunschliste, Spielinfos: 1 Spiele bei Steam gelesen, IGDB 1 von 1 gefunden", "\n".join(logs))
        self.assertNotIn("a" * 30, "\n".join(logs))
        e = store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]["harbor-heist"]
        self.assertEqual((e["steam"]["ok"], e["rev"]["n"], e["igdb"]["id"], e["igdb"]["hours"]["h"]), (True, 300, 5, 7.0))
        calls.clear()
        sync._pcwish_info(settings, logs.append)                    # alles frisch: kein Abruf
        self.assertEqual(calls, [])
        v = pcwish.view(store.load_data(), {"games": {}})
        rows = {x["key"]: x for x in v["rows"]}
        h = rows["harbor-heist"]
        self.assertEqual((h["score"], h["score_src"], h["reviews"]), (92, "Steam", 300))
        self.assertEqual(h["spct"], 92)                              # 0.9.8: Steam in Prozent für die Einzelheiten
        self.assertEqual((h["hours"], h["players"], h["pl_src"], h["dev"], h["desc"]), (7.0, 4, "IGDB", "Kite Works", "Ein Raubzug im Hafen."))
        self.assertEqual((h["genres"], h["gc"]), (["Action", "Shooter"], ["Action"]))   # Shooter nur laut IGDB
        # 0.8.18: Trend aus dem Bewertungsdiagramm (60 % der letzten 20 gegen 92 %), Pflege aus den Neuigkeiten
        self.assertEqual((h["trend"]["dir"], h["trend"]["recent"], h["trend"]["n"], h["trend"]["src"]), ("down", 60, 20, "steam"))
        self.assertEqual(h["care"]["date"], "2026-01-01")
        self.assertEqual(e["rev"]["hist"], [[e["rev"]["at"][:10], 300, 276]])
        self.assertIn("online", h["mp"])
        self.assertFalse(h["vr"])
        self.assertEqual(h["srcs"], ["Steam", "IGDB"])
        self.assertNotIn("score", rows["rally-moth"])               # ohne Steam-ID keine Spielinfos
        self.assertEqual(v["info"], 1)
        self.assertIn("PCWISH_INFO", sync.FAST_LIMITS)
        self.assertIn("pcinfo", sync.NAMES)

    def test_vr_per_mod(self):
        """VR per Mod (0.8.1): PCGamingWiki über die Steam-ID, Nexus-Spieleliste einmal, dann Mods je Spiel."""
        from app import mods
        store.save_json(collection.FILE, {"games": {
            "steam:3000101": {"name": "Harbor Heist", "store": "Steam", "id": "3000101", "rev": {"n": 900}},
            "steam:3000102": {"name": "Rally Moth", "store": "Steam", "id": "3000102", "rev": {"n": 50}},
            "steam:3000103": {"name": "Comet Chase VR", "store": "Steam", "id": "3000103", "steam": {"ok": True, "vr": True}},
            "gog:77": {"name": "Paper Lantern Legacy", "store": "GOG", "id": "77"},
            "name:ps2:star hop": {"name": "Star Hop", "system": "PS2"}}, "n": 5})
        wiki = {"3000101": ("Harbor_Heist", "{{VR support\n|htc vive = hackable\n|oculus rift = hackable\n|vorpx = true\n|steamvr = false\n"
                                            "|play area seated = true\n|play area standing = limited\n|play area room-scale = false\n}}\n"),
                "3000102": ("Rally_Moth", "{{VR support\n|htc vive = false\n}}\n{{Network/Multiplayer\n|local play = true\n"
                            "|local play players = 2-4\n|local play modes = Co-op\n|local play notes = \n|lan play = false\n"
                            "|lan play players = \n|online play = true\n|online play players = 8\n|online play modes = Versus\n"
                            "|crossplay = true\n|crossplay platforms = Xbox, PlayStation\n}}\n")}
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            calls.append((url, (data or b"").decode(), dict(headers or {})))
            if "appid.php" in url:
                gid = url.split("appid=")[1]
                return f'<script>RLCONF={{"wgPageName":"{wiki[gid][0]}"}};</script>' if gid in wiki else "<html></html>"
            if "action=parse" in url:
                page = next(v for v in wiki.values() if v[0].replace("_", "+") in url or v[0].replace("_", " ") in urllib.parse.unquote_plus(url))
                return json.dumps({"parse": {"wikitext": {"*": page[1]}}})
            if "nexusmods" in url:
                q = json.loads(data)
                if "games(" in q["query"]:
                    # Nexus liefert weniger als erbeten (0.8.5): hier ein Spiel je Seite
                    nodes = [{"id": 1, "domainName": "harborheist", "name": "Harbor Heist", "modCount": 42},
                             {"id": 2, "domainName": "paperlantern", "name": "Paper Lantern", "modCount": 3}]
                    o = q["variables"]["o"]
                    return json.dumps({"data": {"games": {"totalCount": 2, "nodes": nodes[o:o + 1]}}})
                return json.dumps({"data": {"top": {"nodes": [{"name": "Better Boats", "endorsements": 310, "modId": 1}]},
                                            "vr": {"totalCount": 2, "nodes": [{"name": "VRAM Saver", "endorsements": 50, "modId": 3},
                                                                              {"name": "Harbor VR Fix", "endorsements": 12, "modId": 2}]},
                                            "vx": {"nodes": []}}})
            raise sources.FetchError(url, 404)
        sources.fetch = fake
        logs = []
        self.assertTrue(sync._pcgw(logs.append)["ok"])
        self.assertTrue(any("3000103" in u for u, d, h in calls))        # ab 0.9.5 auch mit eingebautem VR (Spielerzahlen)
        self.assertIn("PCGamingWiki: 3 Spiele gelesen, 2 mit Seite, 1 mit VR per Mod, 1 mit Spielerzahl", "\n".join(logs))
        self.assertTrue(sync._nexus(dict(sync.SETTINGS, nexus_key="k" * 30), logs.append)["ok"])
        self.assertEqual([json.loads(d)["variables"]["o"] for u, d, h in calls if "games(" in d], [0, 1])
        self.assertTrue(all(h.get("apikey") == "k" * 30 for u, d, h in calls if "nexusmods" in u))
        col = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual(col["gog:77"]["nexus"]["dom"], "paperlantern")     # „Legacy“ fällt beim Vergleich weg
        self.assertTrue(col["steam:3000102"]["nexus"]["none"])
        self.assertNotIn("nexus", col["name:ps2:star hop"])
        self.assertEqual([m["name"] for m in col["steam:3000101"]["nexus"]["vr"]], ["Harbor VR Fix"])   # VRAM zählt nicht
        rows = {x["key"]: x for x in collection.view({"games": col})["games"]}
        self.assertEqual(rows["steam:3000101"]["vrmod"], ["HTC Vive", "Oculus Rift"])
        self.assertTrue(rows["steam:3000101"]["vorpx"])
        self.assertEqual(rows["gog:77"]["nexus"]["n"], 3)
        self.assertNotIn("vrmod", rows["steam:3000102"])
        # Spieler je Art (0.9.5): PCGamingWiki „Network/Multiplayer“, Koop nur lokal
        m = rows["steam:3000102"]
        self.assertEqual((m["plm"], m["players"], m["pl_src"]), ({"couch": [4, "PCGamingWiki"], "online": [8, "PCGamingWiki"]}, 8, "PCGamingWiki"))
        self.assertEqual(m["mp"], ["multi", "couch", "online", "coop"])
        # mit IGDB: gleiche Zahl bestätigt, verschiedene: PCGamingWiki gilt, IGDB bleibt für den Tooltip
        r = {"mp": ["multi", "online"], "mpc": [], "players": 16, "pl_src": "IGDB", "srcs": ["Steam", "IGDB"],
             "plm": {"online": [16, "IGDB"], "couch": [4, "IGDB"]}}
        collection.merge_pcgw(r, {"page": True, "mp": ["couch", "online"], "pl": {"couch": 4, "online": 8}})
        self.assertEqual(r["plm"], {"online": [8, "PCGamingWiki", 16], "couch": [4, "IGDB, PCGamingWiki"]})
        self.assertEqual((r["players"], r["pl_src"], r["mpc"]), (8, "PCGamingWiki", ["multi", "online"]))
        self.assertEqual(mods.V, 4)
        # Spielfläche (0.11.7): Felder „play area …“ mit Bindestrich im Namen
        self.assertEqual(rows["steam:3000101"]["pa"], {"m": ["sit", "stand"], "src": "PCGamingWiki"})
        self.assertNotIn("pa", rows["steam:3000102"])
        # Crossplay (0.10.0): PCGamingWiki mit Plattformen; mit Steam bestätigt, Widerspruch bleibt sichtbar
        self.assertEqual(m["xp"], {"on": True, "with": ["Xbox", "PlayStation"], "src": "PCGamingWiki"})
        self.assertEqual(mods.xp_platforms("PlayStation<br>Xbox; Mac OS"), ["PlayStation", "Xbox", "Mac OS"])
        r = {"mp": [], "mpc": [], "xp": {"on": True, "with": [], "src": "Steam"}}
        collection.merge_pcgw(r, {"page": True, "xp": True, "xpw": ["Xbox"]})
        self.assertEqual(r["xp"]["src"], "PCGamingWiki, Steam")
        r = {"mp": [], "mpc": [], "xp": {"on": True, "with": [], "src": "Steam"}}
        collection.merge_pcgw(r, {"page": True, "xp": False})
        self.assertEqual(r["xp"], {"on": True, "with": [], "src": "Steam", "doubt": "PCGamingWiki: kein Crossplay"})
        r = {"mp": [], "mpc": []}
        collection.merge_pcgw(r, {"page": True, "xp": None})
        self.assertNotIn("xp", r)
        # Alte Einträge (v 1) liest der Abgleich neu
        calls.clear()
        c = store.load_json(collection.FILE, collection.EMPTY)
        c["games"]["steam:3000101"]["pcgw"]["v"] = 1
        store.save_json(collection.FILE, c)
        sync._pcgw(logs.append)
        self.assertEqual(sum(1 for u, d, h in calls if "appid.php" in u), 1)
        # zweiter Lauf: Liste aus dem Zwischenspeicher, nichts mehr zu tun
        calls.clear()
        sync._nexus(dict(sync.SETTINGS), logs.append)
        self.assertEqual(calls, [])

    def test_sim_racing(self):
        """Sim-Racing (0.8.3): Liste der Rennsimulationen bestätigt, Steam-Schlagwörter (gebündelt) sind ein Hinweis."""
        from app import wheel
        store.save_json(collection.FILE, {"games": {
            "steam:3200001": {"name": "Rally Moth", "store": "Steam", "id": "3200001"},
            "steam:3200002": {"name": "Truck Lanes", "store": "Steam", "id": "3200002"},
            "steam:3200003": {"name": "Harbor Heist", "store": "Steam", "id": "3200003"},
            "gog:88": {"name": "Moon Racer Edition", "store": "GOG", "id": "88"},
            "name:ps4:rally moth": {"name": "Rally Moth", "system": "PS4"}}, "n": 5})
        raw = "Erfundene Einleitung.\nThis is a Wiki post now, anyone can edit.\n" + "\n".join(
            ["Rally Moth", "Moon Racer Edition"] + [f"Erfundene Rennsimulation {i}" for i in range(20)])
        tags = {"response": {"tags": [{"tagid": 599, "name": "Simulation"}, {"tagid": 1644, "name": "Driving"}, {"tagid": 19, "name": "Action"}]}}
        # SimHub (0.8.5): Bilder mit der Steam-ID im Namen, Namen darunter; Flugsimulationen zählen nicht
        simhub = ('<h2>Supported Games</h2><h3>Racing</h3>'
                  '<figure><img src="https://www.simhubdash.com/wp-content/uploads/2020/03/3200009-300x140.jpg" alt=""><figcaption>Comet Kart VR (PC only)</figcaption></figure>'
                  + "".join(f'<figure><img src="https://www.simhubdash.com/wp-content/uploads/2019/01/39000{i:02d}-300x140.jpg"><figcaption>Erfundenes Rennen {i}</figcaption></figure>' for i in range(20))
                  + '<h3>Flight simulators</h3><figure><img src="https://www.simhubdash.com/wp-content/uploads/2019/01/3200003-300x140.jpg"><figcaption>Harbor Heist</figcaption></figure>')
        data = store.load_data()
        data["titles"]["comet"] = dict(titles.new_title("Comet Kart VR"), steam_appid="3200009", wish=True)
        store.save_data(data)
        items = {"response": {"store_items": [{"appid": 3200001, "tags": [{"tagid": 19, "weight": 10}]},
                                              {"appid": 3200002, "tags": [{"tagid": 1644, "weight": 300}, {"tagid": 599, "weight": 200}]},
                                              {"appid": 3200003, "tagids": [19]}]}}
        calls = []

        def fake(url, timeout=25, ua=None, headers=None):
            calls.append(url)
            if "granitedevices" in url:
                return raw
            if "simhubdash" in url:
                return simhub
            if "GetTagList" in url:
                return json.dumps(tags)
            if "GetItems" in url:
                return json.dumps(items)
            raise sources.FetchError(url, 404)
        sources.fetch = fake
        logs = []
        self.assertTrue(sync._wheel(logs.append)["ok"])
        self.assertEqual(sum("GetItems" in u for u in calls), 1)                 # alle vier Apps in einer Anfrage
        self.assertIn("3200009", next(u for u in calls if "GetItems" in u))      # auch der VR-Titel
        self.assertIn("Listen der Rennspiele mit 22 (Simucube-Forum) und 21 Spielen (SimHub, 21 mit Steam-ID), darin 1 VR-Titel und 2 Spiele der Sammlung", "\n".join(logs))
        self.assertIn("Steam-Schlagwörter für 4 Spiele gelesen, 1 mit Hinweis auf Sim-Racing", "\n".join(logs))
        col = store.load_json(collection.FILE, collection.EMPTY)["games"]
        self.assertEqual(col["steam:3200002"]["stag"]["tags"], ["Driving", "Simulation"])
        rows = {x["key"]: x for x in collection.view({"games": col})["games"]}
        self.assertEqual(rows["steam:3200001"]["wheel"], {"src": ["Simucube-Forum"], "tags": []})
        self.assertEqual(rows["steam:3200002"]["wheel"], {"src": [], "tags": ["Driving", "Simulation"]})
        self.assertEqual(rows["gog:88"]["wheel"]["src"], ["Simucube-Forum"])
        self.assertNotIn("wheel", rows["steam:3200003"])                        # nur unter „Flight simulators“
        lib = {r["key"]: r for r in library.view(store.load_data())["wishlist"]}
        self.assertEqual(lib["comet"]["wheel"]["src"], ["SimHub"])               # VR-Titel über die Steam-ID
        self.assertNotIn("wheel", rows["steam:3200003"])
        self.assertNotIn("wheel", rows["name:ps4:rally moth"])                  # nur PC
        self.assertEqual(wheel.hint(["Racing", "Action"]), [])                  # Rennen allein reicht nicht
        self.assertEqual(wheel.hint(["Open World", "Action", "Automobile Sim", "Shooter"]), [])   # Autos allein reichen nicht
        self.assertEqual(wheel.hint(["Racing", "Automobile Sim"]), ["Racing", "Automobile Sim"])
        raw2 = ("Erfundener Name | 2021-12-15 11:01:45 UTC | #1\n\nHi,\nRally Moth \nMoon Racer Edition\n\n-------------------------\n\n"
                "Anderer Name | 2022-01-02 10:00:00 UTC | #2\n\nPixel Kart\n")
        self.assertEqual(wheel.game_list(raw2), ["Rally Moth", "Moon Racer Edition"])     # nur der erste Beitrag
        # zweiter Lauf: alles aktuell, kein Abruf
        calls.clear()
        sync._wheel(logs.append)
        self.assertEqual(calls, [])
        # Liste mit altem Leser (0.8.6): beide Listen gleich neu, nicht erst nach 30 Tagen
        wl = store.load_json(wheel.LIST_FILE, {})
        wl.pop("v")
        store.save_json(wheel.LIST_FILE, wl)
        sync._wheel(logs.append)
        self.assertEqual(sum(wheel.LIST in u or wheel.SIMHUB in u for u in calls), 2)
        self.assertEqual(store.load_json(wheel.LIST_FILE, {})["v"], wheel.V)

    def test_fast_run(self):
        """Beschleunigt auffüllen (0.8.6): Grenzen je Lauf mal FAST nur in diesem Lauf, danach wie vorher."""
        seen, old = [], sync._details
        sync._details = lambda log: seen.append((sync.DETAILS_MAX, sync.IGDB_NAMES)) or {"ok": True, "at": "x"}
        try:
            self.assertTrue(sync.run(only={"details"}, by_hand=True, fast=True))
            self.assertIn("beschleunigt", store.load_json("sync.json", {})["log"][0])
            self.assertTrue(sync.run(only={"details"}, by_hand=True))
        finally:
            sync._details = old
        self.assertEqual(seen[0], (120 * sync.FAST, 120 * sync.FAST))
        self.assertEqual(seen[1], (120, 120))

    def test_pc_wishlist(self):
        """PC-Wunschliste (0.8.2): ganze gg.deals-Liste, Steam-ID aus der Sammlung oder der Steam-Suche, Preise über
        die gg.deals-API; eine neue Liste behält, was schon bekannt ist."""
        from app import pcwish
        store.save_json(collection.FILE, {"games": {"steam:3100001": {"name": "Harbor Heist", "store": "Steam", "id": "3100001"}}})
        sync.save_settings({"gg_key": "geheim-1234567890abcd"})
        added, gone = pcwish.replace([{"slug": "harbor-heist", "name": "Harbor Heist"}, {"slug": "rally-moth", "name": "Rally Moth"},
                                      {"slug": "night-tram", "name": "Night Tram"}], "Lesezeichen")
        self.assertEqual((len(added), gone), (3, []))
        gg = {"success": True, "data": {
            "3100001": {"url": "https://gg.deals/game/harbor-heist/", "prices": {"currentRetail": "20.00", "currentKeyshops": "15.50",
                                                                                 "historicalRetail": "18.00", "historicalKeyshops": "15.00", "currency": "EUR"}},
            "3100002": {"url": "https://gg.deals/game/rally-moth/", "prices": {"currentRetail": "9.99", "currentKeyshops": None,
                                                                               "historicalRetail": "4.99", "historicalKeyshops": None, "currency": "EUR"}}}}
        net = FakeNet({"storesearch/?term=Rally": json.dumps({"items": [{"id": 3100002, "name": "Rally Moth", "type": "app"}]}),
                       "storesearch/?term=Night": json.dumps({"items": [{"id": 3100009, "name": "Night Tram Deluxe", "type": "app"}]}),
                       "api.gg.deals": json.dumps(gg)})
        sources.fetch = net
        logs = []
        self.assertTrue(sync._pcwish(sync.load_settings(), logs.append)["ok"])
        # 0.8.24: „Night Tram Deluxe“ passt nur in der Grundform: übernommen, aber zum Bestätigen
        self.assertIn("3 Spiele, 3 Steam-IDs neu zugeordnet (2 Steam-Suchen, 1 nach der Grundform des Namens), 2 mit Preis von gg.deals", "\n".join(logs))
        self.assertNotIn("geheim-1234567890abcd", "\n".join(logs))
        self.assertFalse(any("Harbor" in u for u in net.calls if "storesearch" in u))     # aus der Sammlung
        v = {r["slug"]: r for r in pcwish.view(store.load_data())["rows"]}
        self.assertEqual((v["harbor-heist"]["best"], v["harbor-heist"]["best_from"], v["harbor-heist"]["low"]), (15.5, "Keyshop", 15.0))
        self.assertTrue(v["harbor-heist"]["near"])
        self.assertTrue(v["harbor-heist"]["owned"])
        self.assertEqual(v["rally-moth"]["over"], 1.002)
        self.assertEqual((v["night-tram"]["appid"], v["night-tram"]["id_near"]), ("3100009", "Night Tram Deluxe"))
        pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
        self.assertEqual([(x["key"], x["kind"]) for x in pcwish.id_todo(pw)], [("night-tram", "near")])
        pcwish.settle_id(pw, "night-tram", "")                     # falsch: weg und nicht wieder vorgeschlagen
        self.assertEqual((pw["items"]["night-tram"].get("appid"), pw["items"]["night-tram"]["no_ids"]), (None, ["3100009"]))
        self.assertEqual(pcwish.pick("Night Tram", [{"appid": "3100009", "name": "Night Tram Deluxe"}], {"3100009"}), {})
        # Mehrere Treffer: Vorschläge zur Wahl, nie von allein; ein Emoji im Namen stört die Suche nicht
        two = [{"appid": "1", "name": "Lantern Keep"}, {"appid": "2", "name": "Lantern Keep"}]
        self.assertEqual(pcwish.pick("Lantern Keep", two), {"cands": two})
        self.assertEqual(pcwish.search_term("Road Trip 🛣️"), "Road Trip")
        self.assertEqual(pcwish.pick("Moon Rover 2 / Mondfahrer 2", [{"appid": "7", "name": "Moon Rover 2"}]), {"appid": "7", "how": "near"})
        self.assertEqual(pcwish.pick("Moon Rover 2", [{"appid": "8", "name": "Moon Rover"}]), {})       # andere Zahl
        pw["items"]["night-tram"]["cand"] = [{"appid": "3100010", "name": "Night Tram: Depot"}]
        pcwish.settle_id(pw, "night-tram", "3100010")
        self.assertEqual((pw["items"]["night-tram"]["appid"], "cand" in pw["items"]["night-tram"]), ("3100010", False))
        with self.assertRaises(ValueError):
            pcwish.settle_id(pw, "night-tram", "999")
        # neue Liste: Bekanntes bleibt, Fehlendes fällt weg
        added, gone = pcwish.replace([{"slug": "rally-moth", "name": "Rally Moth"}], "Server")
        self.assertEqual((added, sorted(gone)), ([], ["Harbor Heist", "Night Tram"]))
        self.assertEqual(store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]["rally-moth"]["appid"], "3100002")
        sync.save_settings({"gg_key": ""})

    def test_itad(self):
        """IsThereAnyDeal (0.9.0): ITAD-Kennung je Steam-ID, dann Preise je Laden; nah am Tief gemessen am Tief der
        Händler, der Schlüssel nur in der Kopfzeile."""
        from app import itad, pcwish
        fake = "ErfundenItad0123456789abcdef"
        sync.save_settings({"itad_key": fake, "gg_key": ""})
        pcwish.replace([{"slug": "harbor-heist", "name": "Harbor Heist"}, {"slug": "rally-moth", "name": "Rally Moth"}], "Lesezeichen")
        with store.lock:
            pw = store.load_json(pcwish.FILE, pcwish.EMPTY)
            pw["items"]["harbor-heist"].update(appid="3100001", gg={"retail": 20.0, "retail_low": 10.0, "keyshops": 6.0, "keyshops_low": 5.0})
            pw["items"]["rally-moth"]["appid"] = "3100002"
            store.save_json(pcwish.FILE, pw)
        eur = lambda v: {"amount": v, "amountInt": int(v * 100), "currency": "EUR"}
        prices = [{"id": "uuid-harbor", "historyLow": {"all": eur(9.99), "y1": eur(10.49), "m3": eur(14.99)}, "deals": [
            {"shop": {"id": 61, "name": "Steam"}, "price": eur(20.0), "regular": eur(40.0), "cut": 50, "storeLow": eur(10.0),
             "url": "https://itad.link/abc/", "expiry": "2026-11-03T18:00:00+01:00"},
            {"shop": {"id": 35, "name": "GOG"}, "price": eur(10.29), "regular": eur(40.0), "cut": 74, "storeLow": eur(9.99),
             "url": "https://itad.link/def/", "expiry": None},
            {"shop": {"id": 99, "name": "Fremd"}, "price": {"amount": 5, "currency": "USD"}, "regular": None, "cut": 0}]}]
        hist = [{"timestamp": "2026-03-01T10:00:00+01:00", "shop": {"id": 35, "name": "GOG"}, "deal": {"price": eur(40.0), "regular": eur(40.0), "cut": 0}},
                {"timestamp": "2026-06-20T19:00:00+02:00", "shop": {"id": 35, "name": "GOG"}, "deal": {"price": eur(9.99), "regular": eur(40.0), "cut": 75}},
                {"timestamp": "2026-07-04T19:00:00+02:00", "shop": {"id": 35, "name": "GOG"}, "deal": {"price": eur(40.0), "regular": eur(40.0), "cut": 0}},
                {"timestamp": "2026-07-04T20:00:00+02:00", "shop": {"id": 35, "name": "GOG"}, "deal": {"price": eur(40.0), "regular": eur(40.0), "cut": 0}}]
        net = FakeNet({"lookup/id/shop/61": json.dumps({"app/3100001": "uuid-harbor", "app/3100002": None}),
                       "games/prices/v3": json.dumps(prices), "games/history/v2?id=uuid-harbor": json.dumps(hist)})
        sources.fetch = net
        logs = []
        self.assertTrue(sync._itad(sync.load_settings(), logs.append)["ok"])
        self.assertIn("IsThereAnyDeal: 1 Spiele neu zugeordnet (2 gefragt), Preise für 1 Spiele aus 2 Angeboten der Läden, "
                      "Verlauf je Laden für 1 Spiele nachgeholt", "\n".join(logs))
        # 0.9.1: Verlauf je Laden rückwirkend, je Tag der letzte Wert, nur Änderungen; danach eigene Aufzeichnung
        sh = store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]["harbor-heist"]["sh"]
        self.assertEqual(sh["GOG"][:3], [["2026-03-01", 40.0], ["2026-06-20", 9.99], ["2026-07-04", 40.0]])
        self.assertEqual(sh["GOG"][-1][1], 10.29)
        self.assertEqual(sh["Steam"][-1][1], 20.0)
        self.assertTrue(all(fake not in u for u in net.calls))
        self.assertEqual(net.heads[0]["ITAD-API-Key"], fake)
        self.assertEqual(json.loads(net.bodies[0]), ["app/3100001", "app/3100002"])
        self.assertEqual(json.loads(net.bodies[1]), ["uuid-harbor"])
        v = {r["slug"]: r for r in pcwish.view(store.load_data())["rows"]}
        sh = v["harbor-heist"]["shops"]
        self.assertEqual([(s["s"], s["p"], s["c"], s["near"]) for s in sh], [("GOG", 10.29, 74, True), ("Steam", 20.0, 50, False)])
        self.assertEqual(v["harbor-heist"]["shops_low"], 9.99)        # Tief der Händler, nicht der Keyshop
        self.assertEqual((v["harbor-heist"]["cut"], v["harbor-heist"]["cut_shop"]), (74, "GOG"))   # 0.9.7: Rabattmarke
        self.assertNotIn("cut", v["rally-moth"])
        self.assertNotIn("shops", v["rally-moth"])
        e = store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]["rally-moth"]
        self.assertTrue(e["itad_tried"] and not e.get("itad_id"))
        # Zweiter Lauf: keine neue Zuordnung (erst nach MISS_DAYS), nur Preise
        net.calls.clear()
        sync._itad(sync.load_settings(), logs.append)
        self.assertEqual([u for u in net.calls if "lookup" in u or "history" in u], [])     # Verlauf nur einmal
        with self.assertRaises(ValueError):
            itad.prices(json.dumps({"error": "x"}))
        with self.assertRaises(ValueError):
            sync.save_settings({"itad_key": "kein Schlüssel!"})
        sync.save_settings({"itad_key": ""})

    def test_mitspieler(self):
        """0.11.83: Preise für Mitspieler: Mehrspielerspiele der Sammlung mit Steam-ID (Online, Koop, LAN, MMO; nur lokal zählt
        nicht), gg.deals und IsThereAnyDeal gebündelt, höchstens alle MP_HOURS; Zeile mpp, Reiter Mitspieler (mates),
        Preisverlauf über ?mp=."""
        from app import collection, mitspieler, server
        fake = "ErfundenItad0123456789abcdef"
        sync.save_settings({"itad_key": fake, "gg_key": "erfunden-gg"})
        games = {"steam:3200001": {"name": "Comet Kart", "store": "Steam", "id": "3200001", "mp": ["online", "couch"], "genres": []},
                 "steam:3200002": {"name": "Lantern Couch", "store": "Steam", "id": "3200002", "mp": ["couch", "split"], "genres": []},
                 "steam:3200003": {"name": "Quiet Garden", "store": "Steam", "id": "3200003", "mp": [], "genres": []},
                 "gog:moon": {"name": "Moon Harbor", "store": "GOG", "id": "moon", "mp": ["coop"], "genres": []}}
        store.save_json(collection.FILE, {"games": games})
        # 0.11.85: erst die Mehrspielerspiele, dann der Rest mit Steam-ID
        self.assertEqual(mitspieler.wanted(store.load_json(collection.FILE, collection.EMPTY)),
                         ({"steam:3200001": "3200001"}, {"steam:3200002": "3200002", "steam:3200003": "3200003"}))
        eur = lambda v: {"amount": v, "amountInt": int(v * 100), "currency": "EUR"}
        gg = {"success": True, "data": {"3200001": {"title": "Comet Kart", "url": "https://gg.deals/game/comet-kart/", "prices": {
            "currentRetail": "12.49", "currentKeyshops": "8.10", "historicalRetail": "9.99", "historicalKeyshops": "7.50", "currency": "EUR"}}}}
        prices = [{"id": "uuid-comet", "historyLow": {"all": eur(9.99)}, "deals": [
            {"shop": {"id": 61, "name": "Steam"}, "price": eur(12.49), "regular": eur(24.99), "cut": 50, "storeLow": eur(9.99),
             "url": "https://itad.link/comet/", "expiry": None}]}]
        net = FakeNet({"by-steam-app-id": json.dumps(gg), "lookup/id/shop/61": json.dumps({"app/3200001": "uuid-comet"}),
                       "games/prices/v3": json.dumps(prices), "games/history/v2?id=uuid-comet": json.dumps([])})
        sources.fetch = net
        logs = []
        self.assertTrue(sync._mitspieler(sync.load_settings(), logs.append)["ok"])
        self.assertIn("Preise für Mitspieler: 1 von 1 Mehrspielerspielen abgefragt, danach 2 übrige PC-Spiele, 1 mit Preis von gg.deals, 1 mit Preisen je Laden, 1 nah am Tief", "\n".join(logs))
        self.assertTrue(all("erfunden-gg" not in c for c in logs))
        e = store.load_json(mitspieler.FILE, mitspieler.EMPTY)["items"]["steam:3200001"]
        self.assertEqual((e["gg"]["keyshops"], e["itad_id"], e["ph"][-1][1]), (8.1, "uuid-comet", 8.1))
        c = mitspieler.cell(e)
        self.assertEqual((c["best"], c["from"], c["low"], c["over"], "cut" in c), (8.1, "Keyshop", 7.5, 0.08, False))   # Rabatt nur vom Laden
        # Zweiter Lauf: jünger als MP_HOURS, kein Abruf
        net.calls.clear()
        sync._mitspieler(sync.load_settings(), logs.append)
        self.assertEqual(net.calls, [])
        # Sammlung und Zustand: mpp an der Zeile, Liste für „Jetzt“, Preisverlauf
        server._memo.clear()
        rows = {r["key"]: r for r in server.collection_view()["games"]}
        self.assertEqual(rows["steam:3200001"]["mpp"]["best"], 8.1)
        self.assertNotIn("mpp", rows["steam:3200002"])
        # 0.11.86: der Zustand nennt nur die Anzahl, die Zeilen holt der Reiter (/api/mates)
        mates = lambda: json.loads(server.mates_body()[0])["rows"]
        self.assertEqual([m["name"] for m in mates()], ["Comet Kart"])
        self.assertEqual((server.state()["mates_n"], "mates" in server.state()), (1, False))
        slim = next(r for r in json.loads(server.collection_body()[0])["games"] if r["key"] == "steam:3200001")["mpp"]
        self.assertEqual((slim["best"], slim["mate"], [k for k in ("key", "retail_low", "keyshops_low") if k in slim]), (8.1, True, []))
        # 0.11.85: gebaut wie eine Zeile der PC-Wunschliste, damit der Reiter dieselbe Tabelle und Einzelheiten zeigt
        m = mates()[0]
        self.assertEqual((m["best"], m["best_from"], m["low"], m["over"], m["near"], m["appid"], m["mpk"], m["shops"][0]["s"]),
                         (8.1, "Keyshop", 7.5, 0.08, True, "3200001", "steam:3200001", "Steam"))
        self.assertIn("steam:3200001", server.collection.rows(store.load_json(collection.FILE, collection.EMPTY), store.load_data(), ["steam:3200001"]))
        # Nur noch lokal: behält seinen Preis, steht aber nicht mehr unter Mitspieler
        games["steam:3200001"]["mp"] = ["couch"]
        store.save_json(collection.FILE, {"games": games})
        server._memo.clear()
        self.assertEqual((mates(), server.state()["mates_n"]), ([], 0))
        self.assertFalse({r["key"]: r for r in server.collection_view()["games"]}["steam:3200001"]["mpp"]["mate"])
        # Nicht mehr in der Sammlung: fällt beim nächsten fälligen Lauf weg
        del games["steam:3200001"]
        games["steam:3200004"] = {"name": "Signal Tower", "store": "Steam", "id": "3200004", "mp": ["lan"], "genres": []}
        store.save_json(collection.FILE, {"games": games})
        sync._mitspieler(sync.load_settings(), logs.append)
        self.assertNotIn("steam:3200001", store.load_json(mitspieler.FILE, mitspieler.EMPTY)["items"])
        sync.save_settings({"itad_key": "", "gg_key": ""})

    def test_mitspieler_auswahl(self):
        """0.11.85: Einzelspieler laut Steam steht nie unter Mitspieler, auch wenn der Import „Mehrspieler“ sagt; nur lokale
        Spiele und zweifelhafte Steam-IDs auch nicht."""
        from app import mitspieler, pcwish
        for mp, need in ((["multi", "online", "couch"], True), (["coop"], True), (["multi"], True), (["mmo"], True), (["multi", "lan", "split"], True),
                         (["multi", "coop", "couch"], False), (["split"], False), ([], False)):
            self.assertEqual(mitspieler.needs_copy(mp), need, mp)
        solo = {"mp": ["multi", "online"], "store": "Steam", "id": "1", "steam": {"ok": True, "solo": True, "mp": []}}
        wiki = {"mp": [], "store": "Steam", "id": "2", "pcgw": {"page": "X", "mp": ["online"]}}
        self.assertEqual(mitspieler.wanted({"games": {"a": solo, "b": wiki}}), ({"b": "2"}, {"a": "1"}))
        mp = {"items": {k: {"name": k, "appid": "9", "gg": {"retail": 5.0, "retail_low": 5.0}} for k in "abcd"}}
        rows = mitspieler.attach([{"key": "a", "name": "Einzel", "mp": []}, {"key": "b", "name": "Zusammen", "mp": ["multi", "online"]},
                                  {"key": "c", "name": "Fremd", "mp": ["online"], "store_doubt": True}, {"key": "x", "aliases": ["d"], "name": "Zweitfassung", "mp": ["lan"]}], mp)
        self.assertEqual([bool(r.get("mpp")) for r in rows], [True, True, False, True])
        self.assertEqual([(m["name"], m["key"], m["mpk"]) for m in pcwish.mates(rows, mp)], [("Zusammen", "b", "b"), ("Zweitfassung", "x", "d")])

    def test_mitspieler_reihenfolge(self):
        """0.11.85: Mehrspielerspiele vor dem Rest, vom Rest höchstens MP_REST je Lauf und die am längsten nicht gefragten zuerst;
        antwortet gg.deals nicht, gilt nichts als abgefragt."""
        from app import collection, mitspieler
        sync.save_settings({"itad_key": "", "gg_key": "erfunden-gg"})
        games = {f"r{i}": {"name": f"Rest {i}", "store": "Steam", "id": str(3300000 + i), "mp": [], "genres": []} for i in range(5)}
        games["m"] = {"name": "Runde", "store": "Steam", "id": "3300099", "mp": ["online"], "genres": []}
        store.save_json(collection.FILE, {"games": games})
        store.save_json(mitspieler.FILE, {"items": {"r0": {"at": "2026-01-02T00:00:00+00:00"}, "r1": {"at": "2026-01-01T00:00:00+00:00"}}})
        old, sync.MP_REST = sync.MP_REST, 4
        try:
            net = FakeNet({"by-steam-app-id": json.dumps({"success": True, "data": {}})})
            sources.fetch = net
            logs = []
            sync._mitspieler(sync.load_settings(), logs.append)
            self.assertIn("ids=3300099%2C3300002%2C3300003%2C3300004%2C3300001&", net.calls[0])
            self.assertIn("1 übrige PC-Spiele noch offen", logs[-1])
            net.calls.clear()
            sync._mitspieler(sync.load_settings(), logs.append)
            self.assertIn("ids=3300000&", net.calls[0])
            store.save_json(mitspieler.FILE, {"items": {}})
            sources.fetch = FakeNet({"by-steam-app-id": "kaputt"})
            sync._mitspieler(sync.load_settings(), logs.append)
            self.assertFalse(any(e.get("at") for e in store.load_json(mitspieler.FILE, mitspieler.EMPTY)["items"].values()))
        finally:
            sync.MP_REST = old
            sync.save_settings({"gg_key": ""})

    def test_itad_title(self):
        """0.10.1: PC-Wünsche ohne Steam-ID sucht IsThereAnyDeal nach dem Namen; nur ein passender Name zählt."""
        from app import itad, pcwish
        self.assertEqual(itad.title_match(json.dumps({"found": True, "game": {"id": "u1", "slug": "lantern-keep", "title": "Lantern Keep"}}), "Lantern Keep"), "u1")
        self.assertEqual(itad.title_match(json.dumps({"found": True, "game": {"id": "u2", "slug": "lantern-keep-2", "title": "Lantern Keep 2"}}), "Lantern Keep"), "")
        self.assertEqual(itad.title_match(json.dumps({"found": True, "game": {"id": "u3", "slug": "lantern-keep", "title": "LANTERN KEEP™"}}), "Lantern Keep", "lantern-keep"), "u3")
        self.assertEqual(itad.title_match(json.dumps({"found": False}), "Lantern Keep"), "")
        self.assertIn("title=Lantern+Keep", itad.title_url("Lantern Keep"))
        sync.save_settings({"itad_key": "ErfundenItad0123456789abcdef", "gg_key": ""})
        pcwish.replace([{"slug": "lantern-keep", "name": "Lantern Keep"}, {"slug": "sky-garden", "name": "Sky Garden"},
                        {"slug": "sky-garden-dlc", "name": "Sky Garden DLC", "kind": "dlc"}], "Lesezeichen")
        eur = lambda v: {"amount": v, "amountInt": int(v * 100), "currency": "EUR"}
        prices = [{"id": "uuid-lantern", "deals": [{"shop": {"id": 35, "name": "GOG"}, "price": eur(7.99), "regular": eur(15.99), "cut": 50}]}]
        net = FakeNet({"lookup/v1?title=Lantern": json.dumps({"found": True, "game": {"id": "uuid-lantern", "slug": "lantern-keep", "title": "Lantern Keep"}}),
                       "lookup/v1?title=Sky": json.dumps({"found": False}),
                       "games/prices/v3": json.dumps(prices), "games/history/v2": json.dumps([])})
        sources.fetch = net
        logs = []
        sync._itad(sync.load_settings(), logs.append)
        self.assertIn("ohne Steam-ID nach dem Namen 1 von 2 gefunden", "\n".join(logs))
        self.assertFalse(any("DLC" in u for u in net.calls))
        items = store.load_json(pcwish.FILE, pcwish.EMPTY)["items"]
        self.assertEqual(items["lantern-keep"]["itad_id"], "uuid-lantern")
        self.assertEqual(items["lantern-keep"]["itad"]["shops"][0]["s"], "GOG")
        self.assertTrue(items["sky-garden"]["itad_tried"])
        net.calls.clear()
        sync._itad(sync.load_settings(), logs.append)
        self.assertEqual([u for u in net.calls if "title=" in u], [])        # nicht gefunden: erst nach MISS_DAYS
        sync.save_settings({"itad_key": ""})

    def test_verlauf(self):
        """Preisverlauf (0.9.1): Normalpreis, Angebote, Dauer, typischer Angebotspreis; VR aus history.json, PC aus ph und sh."""
        from app import verlauf
        pts = [["2026-01-01", 30.0], ["2026-02-01", 15.0], ["2026-02-11", 30.0], ["2026-05-01", 12.0], ["2026-05-08", 30.0],
               ["2026-08-01", 9.0]]
        s = verlauf.series("Steam", pts, "2026-08-10")
        self.assertEqual((s["regular"], s["low"], s["low_at"], s["sale_count"], s["typical_days"]), (30.0, 9.0, "2026-08-01", 3, 10))
        self.assertEqual(s["typical"], 9.0)                       # Median 12, das letzte Angebot war tiefer
        self.assertEqual(s["sales"][-1]["end"], None)
        self.assertEqual(s["sales"][0]["pct"], 50)
        self.assertEqual(verlauf.series("x", [["2026-01-01", 5.0]], "2026-01-10")["sale_count"], 0)
        self.assertIsNone(verlauf.series("x", [], "2026-01-10"))
        # älter als 18 Monate: der letzte Wert davor beginnt den Zeitraum
        old = verlauf.series("x", [["2020-01-01", 7.0], ["2026-01-01", 20.0]], "2026-08-10")
        self.assertEqual((old["since"], old["points"][0][1], old["full"]), ("2025-02-10", 7.0, True))
        t = {"name": "Laser Tennis", "meta_id": "2222222222222222", "steam_appid": "3000001",
             "live": {"meta": {"base": 30.0}, "steam": {"base": 25.0}}}
        v = verlauf.vr(t, {"meta": {"2222222222222222": pts}, "steam": {"3000001": [["2026-07-01", 25.0]]}}, "2026-08-10")
        self.assertEqual([x["name"] for x in v["series"]], ["Meta", "Steam"])
        self.assertEqual((v["best"], v["typical"]), (9.0, 9.0))
        e = {"name": "Harbor Heist", "ph": [["2026-07-01", 12.0]], "itad": {"shops": [{"s": "GOG", "p": 10.0, "r": 40.0}]},
             "sh": {"GOG": [["2026-06-01", 40.0], ["2026-07-01", 10.0]]}}
        v = verlauf.pc(e, "2026-08-10")
        self.assertEqual([(x["name"], x["regular"]) for x in v["series"]], [("gg.deals (Händler und Keyshops)", 12.0), ("GOG", 40.0)])
        verlauf.record_shops(e, {"shops": [{"s": "GOG", "p": 10.0}, {"s": "Steam", "p": 30.0}]}, "2026-08-10")
        self.assertEqual((e["sh"]["GOG"][-1], e["sh"]["Steam"]), (["2026-07-01", 10.0], [["2026-08-10", 30.0]]))

    def test_diagnose(self):
        self.seed()
        sync.save_settings({"gg_key": "geheim-1234567890abcd"})
        sale = qsdb_list(qsdb_card("Laser Tennis", "2222222222222222", 9.0, 30.0, end=1793170800), pages=3)
        answers = [
            ("/on_sale/", 200, sale),
            ("all_apps", 200, qsdb_list(qsdb_card("Laser Tennis", "2222222222222222", 9.0, 30.0))),
            ("/game/laser-tennis", 200, qsdb_game_html("Laser Tennis", "2222222222222222", 9.0, 30.0, "2026-10-28",
                                                        [(1700000000000, 30.0), (1792000000000, 9.0)])),
            ("appdetails", 200, json.dumps({"10": {"success": True, "data": []}})),
            ("storesearch", 200, json.dumps({"items": []})),
            ("api.gg.deals", 403, "<html><title>Just a moment...</title>cf_chl_opt</html>"),
        ]
        seen = []

        def fake_request(url, ua=None, timeout=25, encoding="", headers=None, data=None):
            seen.append(url)
            for part, code, text in answers:
                if part in url:
                    return {"url": url, "status": code, "text": text, "enc": "gzip", "server": "nginx", "error": ""}
            return {"url": url, "status": 0, "text": "", "enc": "", "server": "", "error": "unbekannt"}
        old = sources.request
        sources.request = fake_request
        try:
            lines = sync.diagnose()
        finally:
            sources.request = old
        text = "\n".join(lines)
        self.assertIn("1 Angebote erkannt, 3 Seiten", text)
        self.assertIn("1 Treffer für „Sky Garden“, keiner passt eindeutig", text)
        self.assertIn("Tief 9.0 € am", text)
        self.assertIn("App 10: kostenlos oder ohne Preis", text)
        self.assertIn("gg.deals, Preise: HTTP 403", text)
        self.assertIn("Prüfseite von Cloudflare", text)
        self.assertNotIn("geheim", text)
        self.assertTrue(any("key=geheim" in u for u in seen))

    def test_probe_gametdb(self):
        """0.10.12: GameTDB für GameCube und Wii, Titelliste auf Deutsch und eine Spielseite; Treffer über die
        Spiel-ID aus dem Dateinamen, sonst über den Namen."""
        from app import probes
        listing = "TITLES = https://www.gametdb.com (type: Wii language: DE)\nGSHP01 = Sternenhüpfer\nRNTP01 = Nachtbahn\nRNTE01 = Night Tram\nDOGE01 = Orbit Golf\n"
        page = ("<html><body><h2>Synopsis</h2><p>Ein Spiel.</p><table><tr><td>developer</td><td>Kite Works</td></tr>"
                "<tr><td>genre</td><td>platformer</td></tr><tr><td>rating</td><td>USK 6</td></tr>"
                "<tr><td>languages</td><td>EN DE</td></tr><tr><td>input</td><td>1 players</td></tr></table></body></html>")
        self.assertEqual(probes.gametdb_ids(listing), {"GSHP01": "Sternenhüpfer", "RNTP01": "Nachtbahn", "RNTE01": "Night Tram", "DOGE01": "Orbit Golf"})
        self.assertEqual(probes.gametdb_page(page), "Beschreibung ja, Genre ja, Spieler ja, USK ja, PEGI nein, Sprachen ja, Entwickler ja, Erscheinen nein")
        for col, want in (({"games": {"retro:wii:night tram": {"name": "Night Tram", "system": "Wii", "src": "retro", "serial": "ID-RNTP"}}}, "Wii/RNTP01"),
                          ({"games": {"name:gamecube:orbit golf": {"name": "Orbit Golf", "system": "GameCube"}}}, "Wii/DOGE01"),
                          ({"games": {"name:gamecube:comet chase": {"name": "Comet Chase", "system": "GameCube"}}}, "Wii/" + probes.GAMETDB_SAMPLE)):
            urls, lines = [], []

            def probe(name, url, info):
                urls.append(url)
                lines.append(f"{name}: {info(listing if url == probes.GAMETDB_LIST else page)}")
            probes.gametdb(probe, lines, col)
            self.assertEqual(urls, [probes.GAMETDB_LIST, probes.GAMETDB + want])
        self.assertIn("4 Spiele, davon etwa 2 GameCube; „Comet Chase“ (GameCube) nicht gefunden (über den Namen)", lines[0])

    def test_probes(self):
        """Proben der neuen Quellen (0.7): erfundene Antworten im echten Aufbau, nichts wird gespeichert,
        der IGDB-Schlüssel steht nie im Ergebnis."""
        from app import probes
        col = {"games": {
            "steam:3000101": {"name": "Harbor Heist", "store": "Steam", "id": "3000101", "rev": {"n": 900}, "genres": ["Action", "Abenteuer", "Racing"]},
            "steam:3000102": {"name": "Tiny Tennis", "store": "Steam", "id": "3000102", "rev": {"n": 5}},
            "steam:3000103": {"name": "Rally Moth", "store": "Steam", "id": "3000103", "rev": {"n": 50}, "genres": ["Rennen"]},
            "name:orbit golf": {"name": "Orbit Golf", "system": "PS4", "store": "PlayStation"},
            "retro:snes:star hop": {"name": "Star Hop", "system": "SNES", "src": "retro", "regions": ["Europe"]},
            "retro:snes:pixel hack": {"name": "Pixel Hack", "system": "SNES", "src": "retro", "regions": ["USA"], "flags": ["hack"]}}}
        self.assertEqual([x and x["name"] for x in probes.samples(col).values()], ["Rally Moth", "Harbor Heist", "Orbit Golf", "Star Hop", "Orbit Golf"])
        self.assertEqual(probes.search_name("Moon Räcer: Édition Spéciale (Europe)"), "Moon Racer: Edition Speciale")
        details = {"3000101": {"success": True, "data": {"name": "Harbor Heist", "metacritic": {"score": 84},
                   "genres": [{"description": "Action"}], "categories": [{"description": "VR-Unterstützung"}],
                   "release_date": {"date": "12. März 2019"}, "developers": ["Kite Works"], "publishers": ["Paper Moon"],
                   "supported_languages": "Englisch, Deutsch", "short_description": "Ein <b>Raubzug</b> im Hafen."}}}
        deku = ('<html><head><meta content="Golf im Orbit." property="og:description"></head><body>'
                '<li>Genres: Sports</li><li>Metacritic: 81 7.9</li><li>How Long To Beat: Main Story 6 hours</li></body></html>')
        meta = 'clrmamepro ( name "x" )\n\ngame (\n\tcomment "Star Hop (Europe)"\n\tgenre "Platform"\n)\n\ngame (\n\tcomment "Moon Rover (USA)"\n\tgenre "Racing"\n)\n'
        answers = [("appdetails", 200, json.dumps(details)),
                   ("api/appid.php?appid=3000101", 200, '<script>RLCONF={"wgPageName":"Harbor_Heist","wgTitle":"Harbor Heist"};</script>'),
                   ("action=parse", 200, json.dumps({"parse": {"wikitext": {"*": "==VR support==\n{{VR support\n|native 3d = false\n|vorpx = true\n|vorpx modes = G3D\n|vorpx notes = \n|3rd space gaming vest =\n|3rd space gaming vest notes =\n|openxr = \n|steamvr = false\n}}\n"
                                                                                  "==Input==\n{{Input\n|controller support = true\n|steering wheel support = [[Glossary:Wheel|true]]<ref>Test</ref>\n|steering wheel support notes = nur Logitech\n|force feedback = unknown\n}}\n"}}})),
                   ("api/appid.php?appid=3000103", 200, '<script>RLCONF={"wgPageName":"Rally_Moth","wgTitle":"Rally Moth"};</script>'),
                   ("dekudeals.com/search", 200, '<a href="/items/orbit-golf-deluxe-party">Orbit Golf Deluxe Party</a>'
                                                 '<a class="main-link" href="https://www.dekudeals.com/items/orbit-golf?format=digital">Orbit Golf</a>'),
                   ("api.nexusmods.com", 200, None),
                   ("GetTagList", 200, json.dumps({"response": {"tags": [{"tagid": 699, "name": "Racing"}, {"tagid": 599, "name": "Simulation"},
                                                                         {"tagid": 19, "name": "Action"}]}})),
                   ("GetItems", 200, json.dumps({"response": {"store_items": [
                       {"appid": 3000103, "tags": [{"tagid": 599, "weight": 80}, {"tagid": 699, "weight": 120}]},
                       {"appid": 3000101, "tagids": [19]}]}})),
                   ("granitedevices", 200, "Hier eine Liste der Simulationen.\nThis is a Wiki post now, anyone can edit.\n\n"
                                           + "\n".join(["Rally Moth", "Moon Racer Edition"] + [f"Erfundene Rennsimulation {i}" for i in range(20)])),
                   ("simhubdash", 200, '<h3>Racing</h3><figure><img src="/wp-content/uploads/2018/09/3000103-300x140.jpg"><figcaption>Rally Moth (PC only)</figcaption></figure><h3>Flight simulators</h3>'),
                   ("dekudeals.com/items/orbit-golf", 200, deku),
                   ("howlongtobeat", 200, "<input placeholder='search'>"),
                   ("wbsearchentities", 200, json.dumps({"search": [{"id": "Q1", "description": "Band"}, {"id": "Q7", "description": "1994 video game"}]})),
                   ("wbgetentities", 200, json.dumps({"entities": {"Q7": {"claims": {
                       "P914": [{"mainsnak": {"datavalue": {"value": {"id": "Q20"}}}}],
                       "P1873": [{"mainsnak": {"datavalue": {"value": {"amount": "+2"}}}}],
                       "P5794": [{"mainsnak": {"datavalue": {"value": "star-hop"}}}]},
                       "sitelinks": {"dewiki": {"title": "Star Hop (Spiel)"}}}}})),
                   ("de.wikipedia.org", 200, json.dumps({"extract": "Star Hop ist ein Jump ’n’ Run."})),
                   ("metadat/", 200, meta),
                   ("id.twitch.tv", 200, json.dumps({"access_token": "tok"})),
                   ("v4/external_games", 200, json.dumps([{"game": 5, "uid": "3000101"}])),
                   ("v4/games", 200, json.dumps([{"id": 5, "name": "Harbor Heist", "genres": [{"name": "Shooter"}],
                                                  "aggregated_rating": 82.4, "aggregated_rating_count": 6,
                                                  "summary": "A heist.", "involved_companies": [{"developer": True, "company": {"name": "Kite Works"}}]}])),
                   ("game_time_to_beats", 200, json.dumps([{"hastily": 18000, "normally": 25200, "completely": 36000, "count": 12}]))]
        seen, lines = [], []

        def nexus_answer(data):
            q = json.loads(data)
            if "games(count" in q["query"]:
                return {"data": {"games": {"totalCount": 2, "nodes": [{"domainName": "harborheist"}, {"domainName": "starhop"}]}}}
            if "games(" in q["query"]:
                found = q["variables"]["n"] == "*Harbor Heist*"
                return {"data": {"games": {"nodes": [{"id": 9, "domainName": "harborheist", "name": "Harbor Heist", "modCount": 42}] if found else []}}}
            return {"data": {"top": {"totalCount": 42, "nodes": [{"name": "Better Boats", "endorsements": 310, "downloads": 9000, "modId": 1}]},
                             "vr": {"totalCount": 1, "nodes": [{"name": "Harbor VR Fix", "endorsements": 12, "downloads": 400, "modId": 2}]}}}

        heads = []

        def fake_request(url, ua=None, timeout=25, encoding="", headers=None, data=None):
            seen.append((url, data))
            heads.append((url, dict(headers or {})))
            for part, code, text in answers:
                if part in url:
                    if text is None:
                        text = json.dumps(nexus_answer(data))
                    return {"url": url, "status": code, "text": text, "enc": "", "server": "x", "error": ""}
            return {"url": url, "status": 0, "text": "", "enc": "", "server": "", "error": "unbekannt"}

        def probe(name, url, info, headers=None, shown=None):
            r = sources.request(url, headers=headers)
            lines.append(f"{name}: {info(r['text'])}")
            return r["text"]
        old = sources.request
        sources.request = fake_request
        try:
            probes.run(probe, lines, col, {"igdb_id": "a" * 30, "igdb_secret": "b" * 30, "nexus_key": "n" * 40}, lambda s: None)
        finally:
            sources.request = old
        text = "\n".join(lines)
        self.assertIn("Metacritic 84", text)
        self.assertIn("VR ['VR-Unterstützung']", text)
        self.assertIn("Beschreibung 21 Zeichen: „Ein Raubzug im Hafen.“", text)
        self.assertIn("Seite „Harbor Heist“", text)
        self.assertIn("native 3d false; vorpx true; vorpx modes G3D; steamvr false", text)
        self.assertNotIn("vest", text)
        self.assertEqual(sum("action=parse" in u for u, d in seen), 1)
        self.assertNotIn("PCGamingWiki, Lenkrad", text)
        self.assertIn("Steam, Schlagwörter (Liste): 3 Schlagwörter; Racing 699, Driving fehlt, Simulation 599", text)
        self.assertIn("„Rally Moth“: Racing, Simulation → Hinweis Sim-Racing; „Harbor Heist“: Action → kein Hinweis", text)
        self.assertIn("Liste der Rennsimulationen (Simucube-Forum): 22 Spiele, etwa Rally Moth, Moon Racer Edition", text)
        self.assertIn("Rennspiel „Rally Moth“ drin", text)
        self.assertIn("SimHub, unterstützte Rennspiele: 1 Rennspiele, 1 mit Steam-ID im Bild, etwa Rally Moth (PC only); Rennspiel „Rally Moth“ drin", text)
        self.assertTrue(all(h.get("apikey") == "n" * 40 for u, h in heads if "nexusmods" in u))
        self.assertNotIn("n" * 40, text)
        self.assertIn("Nexus Mods (mit Schlüssel), Spiel „Harbor Heist“: „Harbor Heist“, 42 Mods, Seite https://www.nexusmods.com/games/harborheist", text)
        self.assertIn("Nexus Mods, Spieleliste: 2 auf Seite 1, 2 insgesamt", text)
        self.assertIn("Nexus Mods, beliebt: „Better Boats“ (310 Empfehlungen, 9000 Downloads)", text)
        self.assertIn("Nexus Mods, mit VR im Namen (1): „Harbor VR Fix“", text)
        self.assertTrue(any("page=Harbor+Heist" in u for u, d in seen))
        self.assertFalse(any("uevr" in u or "cargo" in u for u, d in seen))
        self.assertIn("IGDB, PC über Steam-ID", text)
        self.assertIn("GameTDB: kein GameCube- oder Wii-Spiel in der Sammlung, nicht angefragt", text)
        # 0.10.13: Wikidata und die deutsche Wikipedia am Retro-Spiel, mit Kontakt in der Kennung
        self.assertIn("Wikidata, Suche: „Star Hop“: Q7 (1994 video game)", text)
        self.assertIn("Wikidata, Spiel: USK Q20; Spieler +2; IGDB star-hop; deutscher Artikel „Star Hop (Spiel)“", text)
        self.assertIn("Wikipedia (deutsch), Zusammenfassung: 30 Zeichen", text)
        self.assertTrue(any("Star_Hop_%28Spiel%29" in u for u, d in seen))
        self.assertTrue(all("github.com" in h.get("User-Agent", "") for u, h in heads if "wikidata" in u or "wikipedia" in u))
        self.assertFalse(any("gametdb" in u for u, d in seen))
        self.assertIn("DekuDeals, Suche (PS4)", text)
        self.assertIn("erster Treffer „orbit-golf“", text)
        self.assertIn("Metacritic: 81 (Nutzer 7.9)", text)
        self.assertIn("Beschreibung „Golf im Orbit.“", text)
        self.assertIn("2 Einträge; zu „Star Hop“", text)
        self.assertIn("Spielzeit eilig 5,0 h, normal 7,0 h, komplett 10,0 h (12 Angaben)", text)
        self.assertIn("Entwickler ['Kite Works']", text)
        self.assertNotIn("a" * 30, text)
        self.assertTrue(any("game_id = 5" in (d or b"").decode() for u, d in seen))
        # 0.7.5: findet die Suche nichts, der Name als Teilstück bis zum ersten Sonderzeichen
        seen.clear(); lines.clear()
        answers[:] = [a for a in answers if a[0] not in ("v4/games", "v4/external_games")] + [("v4/games", 200, "[]")]
        sources.request = fake_request
        try:
            probes.igdb(lines, {"igdb_id": "a" * 30, "igdb_secret": "b" * 30}, [("Konsole", "Moon Wars: Masters of Rändern", None, "PS1")], lambda s: None)
        finally:
            sources.request = old
        bodies = [(d or b"").decode() for u, d in seen if "v4/games" in u]
        self.assertIn('where name ~ *"Masters of R"* & platforms = (7); limit 2;', bodies[-1])
        self.assertIn("keine Treffer", lines[-1])

    def test_review_form_fallback(self):
        """Schickt Steam bei den Rezensionen eine Seite statt Daten, gilt die nächste Form der Adresse (0.7.4)."""
        asked, logs = [], []

        class Src:
            name = "Steam-Wertungen"
            log = staticmethod(logs.append)

            def get(self, url, shown=None):
                asked.append(url)
                return '{"success": 1}' if "filter=all" in url else "<html>Willkommen bei Steam!</html>"
        old = dict(sync._rev_q)
        try:
            self.assertEqual(sync._rev_get(Src(), "3000101", "x"), '{"success": 1}')
            self.assertEqual(len(asked), 2)
            self.assertEqual(sync._rev_q["i"], 1)
            self.assertIn("Form 2", logs[0])
            sync._rev_get(Src(), "3000102", "x")
            self.assertEqual(len(asked), 3)
            self.assertEqual(len(logs), 1)
            pages = Src()
            pages.get = lambda url, shown=None: asked.append(url) or "<html></html>"
            sync._rev_get(pages, "3000103", "x")
            sync._rev_get(pages, "3000104", "x")
            self.assertEqual(len(asked), 3 + 4 + 1)
        finally:
            sync._rev_q.update(old)

    def test_sale_ended_and_due(self):
        from datetime import datetime, timezone
        t = titles.new_title("Sky Garden")
        t["live"] = {"meta": {"price": 4.0, "base": 8.0, "discount": 50, "until": "2026-01-01", "low": 4.0,
                              "at": "2026-01-01T00:00:00+00:00"}}
        r = library.row("x", t, at=datetime(2026, 1, 5, tzinfo=timezone.utc))
        self.assertEqual((r["live"]["meta"]["price"], r["live"]["meta"]["discount"]), (8.0, 0))
        self.assertTrue(r["live"]["meta"]["stale"])
        self.assertFalse(r["live"]["meta"]["at_low"])
        self.assertTrue(sync.due())
        sync.save_settings({"auto": False})
        self.assertFalse(sync.due())

    def test_merge_keeps_newer_live(self):
        d = empty()
        a, _ = titles.upsert(d, "Sky Garden", meta_id="1111111111111111")
        b, _ = titles.upsert(d, "Sky Garden VR", steam_appid="3000001")
        d["titles"][a]["live"] = {"meta": {"price": 5.0, "at": "2026-10-01T00:00:00+00:00"}}
        d["titles"][b]["live"] = {"steam": {"price": 6.0, "at": "2026-10-02T00:00:00+00:00"},
                                  "meta": {"price": 4.0, "at": "2026-10-03T00:00:00+00:00"}}
        titles.merge(d, a, b)
        self.assertEqual(d["titles"][a]["live"]["meta"]["price"], 4.0)
        self.assertEqual(d["titles"][a]["live"]["steam"]["price"], 6.0)


# Erfundene Antworten im Aufbau von Steam Web API, gg.deals-Wunschliste und Sharenite
def steam_owned_json(*games):
    return json.dumps({"response": {"game_count": len(games), "games": [{"appid": int(a), "name": n} for a, n in games]}})


def steam_wish_json(*appids):
    return json.dumps({"response": {"items": [{"appid": int(a), "priority": i} for i, a in enumerate(appids)]}})


def steam_app_json(appid, name, vr):
    cats = [{"id": 2, "description": "Einzelspieler"}] + ([{"id": 54, "description": "Nur VR"}] if vr else [])
    return json.dumps({str(appid): {"success": True, "data": {"type": "game", "name": name, "categories": cats}}})


def gg_wish_html(*names, pages=1):
    rows = "".join(f'<div class="game-item"><a href="/game/{titles.norm(n).replace(" ", "-")}/"><img alt=""></a>'
                   f'<a class="title" href="https://gg.deals/game/{titles.norm(n).replace(" ", "-")}/"><span>{n}</span></a></div>'
                   for n in names)
    nav = "".join(f'<a href="?page={i}">{i}</a>' for i in range(2, pages + 1))
    return f"<html><body>{rows}{nav}</body></html>"


def sharenite_html(games, total=None, vr_tags=()):
    opts = '<select name="tag_ids[]" multiple><option value="__none__">No tags</option>' + "".join(
        f'<option value="{v}">{label}</option>' for v, label in vr_tags) + '<option value="t-x">Puzzle</option></select>'
    rows = ""
    for i, (name, src, tags, *plat) in enumerate(games):
        pills = f'<span class="games-value-pill games-value-pill--source">{src}</span>' + "".join(
            f'<span class="games-value-pill games-value-pill--tag">{t}</span>' for t in tags) + "".join(
            f'<span class="games-value-pill games-value-pill--platform">{p}</span>' for p in (plat[0] if plat else []))
        rows += (f'<tr id="game_{i:04d}"><td><div class="d-flex"><strong>{name}</strong></div></td>'
                 f'<td class="d-lg-table-cell d-xxl-none"><div class="games-meta-stack">{pills}'
                 f'<span class="games-value-pill games-value-pill--category games-value-pill--muted">No categories</span></div></td>'
                 f'<td class="d-none d-xxl-table-cell">{pills}</td></tr>')
    return f'<html>{opts}<p class="games-list-total">Total games listed: {total or len(games)}</p><table><tbody>{rows}</tbody></table></html>'


class TestAccounts(unittest.TestCase):
    def test_vr_info(self):
        """VR-Titel, Spielinfos (0.9.4): Steam-Details und IGDB je VR-Titel mit der Steam-ID, für die sie gelten;
        ändert sich die ID, zählen sie nicht mehr. Alte Titel ohne sdet und igdb geben leere Infos."""
        from app import library
        data = store.load_data()
        data["titles"]["rally-moth"] = {"name": "Rally Moth", "steam_appid": 3000201}
        data["titles"]["night-tram"] = {"name": "Night Tram"}
        store.save_data(data)
        app = {"3000201": {"success": True, "data": {
            "type": "game", "name": "Rally Moth", "release_date": {"date": "2 May, 2024"},
            "genres": [{"id": "9", "description": "Racing"}], "categories": [{"id": 1}, {"id": 2}]}}}
        moth = {"id": 7, "name": "Rally Moth", "genres": [{"name": "Racing"}], "game_modes": [{"name": "Multiplayer"}],
                "multiplayer_modes": [{"onlinemax": 8, "onlinecoop": True, "onlinecoopmax": 4}], "first_release_date": 1714608000}
        calls = []

        def fake(url, timeout=25, ua=None, headers=None, data=None):
            calls.append((url, data))
            if "appdetails" in url:
                return json.dumps(app)
            if "twitch" in url:
                return json.dumps({"access_token": "tok"})
            if url.endswith("external_games"):
                return json.dumps([{"game": 7, "uid": "3000201"}])
            if url.endswith("game_time_to_beats"):
                return json.dumps([])
            if url.endswith("games"):
                return json.dumps([moth] if b"where id" in (data or b"") else [])
            raise sources.FetchError(url, 404)
        sources.fetch = fake
        settings = dict(sync.SETTINGS, igdb_id="a" * 30, igdb_secret="b" * 30)
        logs = []
        self.assertTrue(sync._vr_info(settings, logs.append)["ok"])
        self.assertIn("VR-Titel, Spielinfos: 1 bei Steam gelesen", "\n".join(logs))
        self.assertNotIn("b" * 30, "\n".join(logs))
        t = store.load_data()["titles"]
        self.assertEqual((t["rally-moth"]["sdet"]["app"], t["rally-moth"]["igdb"]["id"], t["rally-moth"]["igdb"]["app"]),
                         ("3000201", 7, "3000201"))
        self.assertTrue(t["night-tram"]["igdb"]["none"])             # Namenssuche ohne Treffer
        inf = library.info(t["rally-moth"])
        self.assertEqual((inf["players"], inf["genres"][0]), (8, "Rennen"))
        self.assertEqual(inf["plm"], {"online": [8, "IGDB"], "coop_on": [4, "IGDB"]})      # 0.9.5: Koop online bis 4
        calls.clear()
        sync._vr_info(settings, logs.append)                       # alles frisch: kein Abruf bei Steam
        self.assertFalse(any("appdetails" in u for u, _ in calls))
        t["rally-moth"]["steam_appid"] = 3000202                    # andere Steam-ID: Infos gelten nicht mehr
        self.assertNotIn("players", library.info(t["rally-moth"]))
        # 0.11.28: führt die Sammlung das Spiel bei Steam, ruft sie ab; der VR-Titel fragt nicht noch einmal
        from app import collection
        data = store.load_data()
        data["titles"]["sky-wharf"] = {"name": "Sky Wharf", "steam_appid": 3000203}
        store.save_data(data)
        store.save_json(collection.FILE, {"games": {"steam:3000203": {"name": "Sky Wharf", "store": "Steam", "id": "3000203"}}})
        calls.clear()
        sync._vr_info(settings, logs.append)
        self.assertFalse(any("3000203" in u or b"3000203" in (d or b"") for u, d in calls))
        self.assertNotIn("sdet", store.load_data()["titles"]["sky-wharf"])
        self.assertEqual(library.info({"name": "Comet Chase"}).get("genres", []), [])

    def test_steam_play(self):
        """Spielzeit (0.9.3): Minuten und zuletzt gespielt aus GetOwnedGames, in der Zeile des VR-Titels und
        im Spiel der Sammlung; nie gespielt heißt 0 Minuten, ohne Angabe fehlt die App."""
        text = json.dumps({"response": {"games": [
            {"appid": 3000001, "name": "Harbor Heist", "playtime_forever": 754, "rtime_last_played": 1767225600},
            {"appid": 3000002, "name": "Rally Moth", "playtime_forever": 0, "rtime_last_played": 0},
            {"appid": 3000003, "name": "Night Tram"}]}})
        owned = accounts.steam_owned(text)
        self.assertEqual([(g["min"], g["last"]) for g in owned], [(754, "2026-01-01"), (0, ""), (None, "")])
        self.assertEqual(accounts.steam_play(owned), {"3000001": [754, "2026-01-01", "Harbor Heist"], "3000002": [0, "", "Rally Moth"]})
        d = empty()
        a, _ = titles.upsert(d, "Harbor Heist", steam_appid="3000001")
        d["steam_play"] = accounts.steam_play(owned)
        r = library.row(a, d["titles"][a], data=d)
        self.assertEqual((r["pt"], r["lp"]), (754, "2026-01-01"))
        self.assertIsNone(library.row(a, d["titles"][a])["pt"])
        col = {"games": {"s:3000002": {"name": "Rally Moth", "system": "PC", "store": "Steam", "id": "3000002"},
                         "s:3000009": {"name": "Lantern Keep", "system": "PC", "store": "Steam", "id": "3000009"}}}
        rows = {g["name"]: g for g in collection.view(col, d)["games"]}
        self.assertEqual((rows["Rally Moth"]["pt"], rows["Rally Moth"]["lp"]), (0, ""))
        self.assertNotIn("pt", rows["Lantern Keep"])
        # Alte Daten ohne steam_play laden weiter
        self.assertNotIn("pt", collection.view(col, empty())["games"][0])

    def test_sync_steam(self):
        """Spiele aus dem Steam-Konto, die Playnite nicht kennt (0.9.7), kommen als „steam:<App-ID>“ in die Sammlung;
        kennt Playnite sie später, fällt der Eintrag weg. Ein Eintrag ohne Launcher fällt weg, wenn es dasselbe Spiel
        mit Launcher gibt."""
        d = empty()
        a, _ = titles.upsert(d, "Comet Chase", steam_appid="3000005")         # VR-Titel: kommt über pcvr, nicht hier
        d["steam_play"] = {"3000001": [10, "2026-01-01", "Harbor Heist"], "3000002": [0, ""], "3000005": [3, "", "Comet Chase"],
                           "3000006": [0, ""]}
        d["steam_apps"] = {"3000002": {"name": "Rally Moth"}}
        col = {"games": {"steam:3000001": {"name": "Harbor Heist", "system": "PC", "store": "Steam", "id": "3000001"},
                         "name:night tram": {"name": "Night Tram", "store": "", "id": ""},
                         "epic:abc": {"name": "Night Tram", "store": "Epic", "id": "abc"}}}
        self.assertEqual(collection.sync_steam(col, d), (1, 0))           # 3000006 ohne Namen: nicht übernommen
        g = col["games"]["steam:3000002"]
        self.assertEqual((g["name"], g["src"], g["store"]), ("Rally Moth", "steamacct", "Steam"))
        rows = {r["key"]: r for r in collection.view(col, d)["games"]}
        self.assertEqual(rows["steam:3000002"]["srcs"][0], "Steam-Konto")
        self.assertNotIn("name:night tram", rows)
        self.assertIn("epic:abc", rows)
        # Playnite kennt die App jetzt: der Eintrag aus dem Konto bleibt nicht doppelt
        pn(col, {"steam:3000002": {"name": "Rally Moth", "system": "PC", "store": "Steam", "id": "3000002"},
                                 "steam:3000001": {"name": "Harbor Heist", "system": "PC", "store": "Steam", "id": "3000001"}})
        self.assertNotIn("src", col["games"]["steam:3000002"])
        self.assertEqual(collection.sync_steam(col, d), (0, 0))
        # Nicht mehr im Konto: fällt weg; ohne gelesenes Konto bleibt alles
        col["games"]["steam:3000009"] = {"name": "Sky Garden", "store": "Steam", "id": "3000009", "src": "steamacct"}
        self.assertEqual(collection.sync_steam(col, empty()), (0, 0))
        self.assertEqual(collection.sync_steam(col, d), (0, 1))

    def test_gg_collection(self):
        """gg.deals-Sammlung über das Lesezeichen (0.9.9): Launcher aus der Karte, ohne den Namen des Spiels; in die
        Sammlung PC kommt nur, was keine andere Quelle unter demselben Namen führt, und es bleibt beim Playnite-Import."""
        self.assertEqual(imports.gg_launchers("Steamy Night Tram | svg-icon-epic | Owned on Epic", "Steamy Night Tram"), ["Epic"])
        self.assertEqual(imports.gg_launchers("x | icon_gog | Battle.net"), ["GOG", "Battle.net"])
        self.assertEqual(imports.gg_launchers("Owned"), [])
        old_dir, store.DATA_DIR = store.DATA_DIR, tempfile.mkdtemp()
        try:
            store.save_json(collection.FILE, {"games": {"steam:3000001": {"name": "Harbor Heist", "system": "PC", "store": "Steam", "id": "3000001"}}})
            payload = json.dumps({"kind": "gg-sammlung", "hv": 9, "items": [
                {"kind": "game", "slug": "harbor-heist", "name": "Harbor Heist", "ctx": "Harbor Heist | svg-icon-steam"},
                {"kind": "game", "slug": "rally-moth", "name": "Rally Moth", "ctx": "Rally Moth | Owned on GOG"},
                {"kind": "game", "slug": "steamy-night-tram", "name": "Steamy Night Tram", "ctx": "Steamy Night Tram | svg-icon-epic"},
                {"kind": "game", "slug": "orbit-golf", "name": "Orbit Golf", "ctx": "Orbit Golf"},
                {"kind": "dlc", "slug": "orbit-golf-moon", "name": "Orbit Golf: Moon", "ctx": ""}]})
            self.assertEqual(imports.detect(payload), "meta")
            d = empty()
            res = imports.import_meta(d, payload, dry=True)
            self.assertEqual(res["ggc"], {"n": 4, "fresh": 3, "known": 1, "stores": {"Steam": 1, "GOG": 1, "Epic": 1, "?": 1}, "console": 0})
            self.assertNotIn("ggcoll", d["imports"])
            self.assertNotIn("gg:rally-moth", store.load_json(collection.FILE, collection.EMPTY)["games"])
            res = imports.import_meta(d, payload, dry=False)
            self.assertEqual((res["ggc"]["added"], res["ggc"]["gone"]), (3, 0))
            col = store.load_json(collection.FILE, collection.EMPTY)
            self.assertNotIn("gg:harbor-heist", col["games"])
            g = col["games"]["gg:steamy-night-tram"]
            self.assertEqual((g["store"], g["src"]), ("Epic", "ggcoll"))
            rows = {r["key"]: r for r in collection.view(col, d)["games"]}
            self.assertEqual(rows["gg:rally-moth"]["srcs"][0], "gg.deals-Sammlung")
            self.assertEqual(rows["gg:rally-moth"]["url"], "https://gg.deals/game/rally-moth/")
            self.assertEqual(rows["gg:orbit-golf"]["store"], "")
            # Playnite-Export ohne diese Spiele: sie bleiben; kennt Playnite eins, fällt der gg-Eintrag weg
            col["games"]["gg:rally-moth"]["r_wheel"] = {"v": "nein"}
            pn(col, {"gog:1": {"name": "Rally Moth", "system": "PC", "store": "GOG", "id": "1"}})
            self.assertIn("gg:orbit-golf", col["games"])
            self.assertNotIn("gg:rally-moth", {r["key"] for r in collection.view(col, d)["games"]})
            # Harbor Heist steht nicht mehr im Export: nach „entfernen“ kommt es aus der gg.deals-Sammlung
            self.assertEqual([x["gg"] for x in playnite.gone_list(col, d) if x["name"] == "Harbor Heist"], [True])
            playnite.settle(col, "drop")
            d["marks"]["gg:rally-moth"] = {"s": "done"}
            self.assertEqual(collection.sync_gg(col, d), (1, 1))
            self.assertEqual((col["games"]["gog:1"]["r_wheel"], d["marks"]), ({"v": "nein"}, {"gog:1": {"s": "done"}}))   # 0.11.53: zieht mit
            self.assertEqual(eingaben.raw()["games"]["gog:1"]["r_wheel"], {"v": "nein"})
            self.assertEqual(col["games"]["gg:harbor-heist"]["store"], "Steam")
            # Ohne gelesene Sammlung bleibt alles
            self.assertEqual(collection.sync_gg(col, empty()), (0, 0))
            self.assertIn("gg:orbit-golf", col["games"])
            with self.assertRaises(ValueError):
                imports.import_meta(d, json.dumps({"kind": "gg-sammlung", "items": []}), dry=True)
        finally:
            store.DATA_DIR = old_dir

    def test_parsers(self):
        self.assertEqual(accounts.steam_id_input("https://steamcommunity.com/profiles/76561190000000001/"), ("id", "76561190000000001"))
        self.assertEqual(accounts.steam_id_input("https://steamcommunity.com/id/beispiel/"), ("vanity", "beispiel"))
        self.assertEqual(accounts.steam_id_input("x y"), ("", ""))
        self.assertEqual(accounts.steam_owned(steam_owned_json(("3000001", "Sky Garden"))), [{"appid": "3000001", "name": "Sky Garden", "min": None, "last": ""}])
        with self.assertRaises(ValueError):
            accounts.steam_owned(json.dumps({"response": {}}))     # Spieldetails privat
        self.assertEqual(accounts.steam_wishlist(steam_wish_json("3000009", "3000010")), ["3000009", "3000010"])
        self.assertEqual(accounts.steam_app(steam_app_json(3000009, "Deep Dive", True), "3000009"),
                         {"name": "Deep Dive", "type": "game", "vr": True})
        self.assertFalse(accounts.steam_app(steam_app_json(3000010, "Flat Racer", False), "3000010")["vr"])
        items, pages = accounts.gg_wishlist(gg_wish_html("Sky Garden", "Flat Racer", pages=3))
        self.assertEqual([i["name"] for i in items], ["Sky Garden", "Flat Racer"])
        self.assertEqual(pages, 3)
        games, total, tags = accounts.sharenite_page(sharenite_html(
            [("Sky Garden", "Steam", ["VR", "Puzzle"]), ("Flat Racer", "GOG", [])], total=250, vr_tags=[("t-vr", "VR"), ("t-avr", "Asymmetric VR")]))
        self.assertEqual(total, 250)
        self.assertEqual(tags, ["t-vr", "t-avr"])
        self.assertEqual([(g["name"], g["source"], g["vr"]) for g in games], [("Sky Garden", "Steam", True), ("Flat Racer", "GOG", False)])

    def test_console_games_left_out(self):
        self.assertTrue(collection.console_only(["Sony PlayStation 4"]))
        self.assertFalse(collection.console_only(["Sony PlayStation 4", "PC (Windows)"]))
        self.assertTrue(collection.console_only([], "PlayStation"))
        self.assertFalse(collection.console_only([], "Steam"))
        # Sharenite: PS4-Fassung fällt weg, ein früher daraus eingetragener Besitz ebenso;
        # dasselbe Spiel zusätzlich am PC zählt
        d = empty()
        k, _ = titles.upsert(d, "Comet Chase")
        d["titles"][k]["owned"] = {"pc": {"src": "sharenite", "label": "PlayStation"}}
        games = accounts.sharenite_page(sharenite_html([
            ("Comet Chase", "PlayStation", ["VR"], ["Sony PlayStation 4"]),
            ("Deep Dive", "PlayStation", ["VR"], ["Sony PlayStation 4"]),
            ("Sky Garden", "PlayStation", ["VR"], ["Sony PlayStation 4"]),
            ("Sky Garden", "Steam", ["VR"], ["PC (Windows)"])]))[0]
        self.assertEqual([g["console"] for g in games], [True, True, True, False])
        accounts.apply_sharenite(d, games)
        self.assertNotIn("pc", d["titles"][k]["owned"])
        self.assertIsNone(titles.find(d, name="Deep Dive"))
        self.assertEqual(d["titles"][titles.find(d, name="Sky Garden")]["owned"]["pc"]["label"], "Steam")
        # Playnite-Export mit Plattformen: der VR-Import lässt reine Konsolenspiele weg, die
        # Sammlung führt sie unter ihrem System (seit 0.5.5)
        csv_text = ("Name,Spiel-ID,Schlagwörter,Plattformen\nDeep Dive,CUSA00001_00,VR,Sony PlayStation 4\n"
                    "Sky Garden,3000001,VR,\"PC (Windows), Sony PlayStation 4\"\n")
        self.assertEqual([e["name"] for e in imports.parse_playnite(csv_text)], ["Sky Garden"])
        self.assertEqual(sorted((g["name"], g.get("system", "PC")) for g in collection.parse(csv_text).values()),
                         [("Sky Garden", "PC")])           # 0.10.11: PlayStation nicht mehr aus Playnite
        # Export der PlayStation-Bibliothek ohne Plattformen: an den Kennungen erkannt (CUSA… ist
        # PS4, NPWR… eine Trophäenliste von PS3 oder Vita, sonst nur PS); er ersetzt nur die Konsolenspiele, die PC-Sammlung bleibt stehen
        ps = "Name,Spiel-ID,Schlagwörter\nDeep Dive,CUSA00001_00,VR\nComet Chase,NPWR00002_00,\nStar Hop,XXXX00003_00,\n"
        self.assertEqual(imports.parse_playnite(ps), [])
        stats = {}
        self.assertEqual(collection.parse(ps, stats=stats), {})          # 0.10.11: PlayStation bleibt draußen
        self.assertEqual(stats, {"ps": 3})
        self.assertEqual([collection.system_of([], "", i) for i in ("CUSA00001_00", "NPWR00002_00", "XXXX00003_00")], ["PS4", "PS3 / Vita", "PS"])
        self.assertLess(collection.system_order("PS3 / Vita"), collection.system_order("PS2"))
        store.DATA_DIR = tempfile.mkdtemp()
        data = store.load_data()
        server.import_collection(data, COLLECTION, dry=False)
        self.assertEqual(server.import_collection(data, ps, dry=False),
                         {"n": 0, "new": 0, "console": 0, "systems": {}, "kept": 4, "ps": 3})
        self.assertEqual(len(store.load_json(collection.FILE, {})["games"]), 4)

    def test_wishes_from_sources(self):
        d = empty()
        a, _ = titles.upsert(d, "Sky Garden")
        b, _ = titles.upsert(d, "Laser Tennis")
        c, _ = titles.upsert(d, "Moon Rover")
        d["titles"][c]["wish"] = True                       # aus der Tabelle, ohne Quelle
        self.assertEqual(titles.set_wishes(d, "steam", [a, b]), (["Sky Garden", "Laser Tennis"], []))
        titles.set_wishes(d, "gg", [a])
        # Laser Tennis fällt bei Steam weg: keine Quelle mehr, also von der Wunschliste
        self.assertEqual(titles.set_wishes(d, "steam", [a]), ([], ["Laser Tennis"]))
        self.assertTrue(d["titles"][a]["wish"] and d["titles"][c]["wish"])
        # Von Hand genommen: dieselbe Quelle holt ihn erst zurück, nachdem er dort einmal fehlte
        titles.wish_by_hand(d["titles"][a], False)
        titles.set_wishes(d, "steam", [a])
        self.assertFalse(d["titles"][a]["wish"])
        titles.set_wishes(d, "steam", [])
        titles.set_wishes(d, "steam", [a])
        self.assertTrue(d["titles"][a]["wish"])

    def test_apply_steam(self):
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        apps = {"3000020": {"name": "Star Ride", "vr": True}, "3000021": {"name": "Flat Racer", "vr": False},
                "3000005": {"name": "Sky Garden", "vr": True}}
        res = accounts.apply_steam(d, [{"appid": "3000005", "name": "Sky Garden"}, {"appid": "3000020", "name": "Star Ride"},
                                       {"appid": "3000021", "name": "Flat Racer"}, {"appid": "3000022", "name": "Unbekannt"}],
                                   ["3000023"], apps)
        by = {t["name"]: t for t in d["titles"].values()}
        self.assertEqual((by["Sky Garden"]["steam_appid"], by["Sky Garden"]["steam_sure"]), ("3000005", True))
        self.assertEqual(by["Sky Garden"]["owned"]["pc"]["label"], "Steam")
        self.assertIn("Star Ride", by)
        self.assertNotIn("Flat Racer", by)
        self.assertEqual(res["owned_new"], ["Star Ride"])
        self.assertEqual(res["unchecked"], 2)               # eine gekaufte, eine gewünschte App ohne Prüfung

    def test_apply_steam_flat_name(self):
        # 0.10.23: gleicher Name, aber die App kann laut Steam kein VR (Fassung ohne VR): nicht anhängen
        d = empty()
        k, _ = titles.upsert(d, "Moon Diver", "4444444444444444", "")
        apps = {"3000031": {"name": "Moon Diver", "vr": False}}
        res = accounts.apply_steam(d, [{"appid": "3000031", "name": "Moon Diver"}], None, apps)
        t = d["titles"][k]
        self.assertEqual((t["steam_appid"], t.get("owned") or {}), ("", {}))
        self.assertEqual(res["owned"], 0)
        # noch nicht geprüft: auch nicht anhängen, erst nach der Prüfung
        res = accounts.apply_steam(d, [{"appid": "3000032", "name": "Moon Diver"}], None, {})
        self.assertEqual((t["steam_appid"], res["unchecked"]), ("", 1))
        res = accounts.apply_steam(d, [{"appid": "3000032", "name": "Moon Diver"}], None,
                                   {"3000032": {"name": "Moon Diver", "vr": True}})
        self.assertEqual((t["steam_appid"], t["steam_sure"], t["owned"]["pc"]["src"]), ("3000032", True, "steam"))

    def test_unlink_flat(self):
        # Alte Daten: bis 0.10.22 über den Namen angehängt, samt Steam-Besitz; beim Abgleich gelöst
        d = empty()
        a, _ = titles.upsert(d, "Moon Diver", "4444444444444444", "3000031")
        d["titles"][a].update(steam_sure=True, owned={"pc": {"src": "steam", "label": "Steam"},
                                                      "meta": {"src": "meta"}})
        b, _ = titles.upsert(d, "Cloud Harbor", "", "3000033")       # von Hand gesetzt: bleibt
        d["titles"][b].update(steam_sure=True, steam_hand=True, owned={"pc": {"src": "steam", "label": "Steam"}})
        c, _ = titles.upsert(d, "Glass Tide", "", "3000034")         # aus der Tabelle, Steam-Konto nie berührt
        d["titles"][c]["steam_sure"] = True
        apps = {"3000031": {"name": "Moon Diver", "vr": False}, "3000033": {"name": "Cloud Harbor", "vr": False},
                "3000034": {"name": "Glass Tide", "vr": False}}
        res = accounts.apply_steam(d, [{"appid": "3000031", "name": "Moon Diver"},
                                       {"appid": "3000033", "name": "Cloud Harbor"}], None, apps)
        t = d["titles"][a]
        self.assertEqual(res["unlinked"], ["Moon Diver (bei Steam: Moon Diver)"])
        self.assertEqual((t["steam_appid"], t["steam_sure"], t["steam_wrong"]), ("", False, ["3000031"]))
        self.assertEqual(list(t["owned"]), ["meta"])
        self.assertEqual(d["titles"][b]["steam_appid"], "3000033")
        self.assertEqual(d["titles"][c]["steam_appid"], "3000034")
        # auch mit VR laut Steam kommt eine gelöste App nicht wieder an denselben Titel
        apps["3000031"]["vr"] = True
        accounts.apply_steam(d, [{"appid": "3000031", "name": "Moon Diver"}], None, apps)
        self.assertEqual(t["steam_appid"], "")

    def test_detect_and_meta_wishlist(self):
        self.assertEqual(imports.detect(SHEET), "sheet")
        self.assertEqual(imports.detect(PLAYNITE), "playnite")
        self.assertEqual(imports.detect(META_JSON), "meta")
        self.assertEqual(imports.detect(META_TEXT), "meta")
        self.assertEqual(imports.detect("Nr.,Name,Quelle\n1,Sky Garden,https://gg.deals/wishlist/share/AbC123/\n"), "ggwish")
        with self.assertRaises(ValueError):
            imports.detect(json.dumps({"app": "vr-navigator", "data": {}}))
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        wish = json.dumps({"kind": "meta-wunschliste", "page": "/my/wishlist/", "links": [
            {"href": "https://www.meta.com/experiences/5555555555555555/", "text": ""},
            {"href": "https://www.meta.com/experiences/5555555555555555/", "text": "Star Ride"},
            {"href": "https://www.meta.com/experiences/1111111111111111/", "text": "Sky Garden"}]})
        res = imports.import_auto(d, wish, dry=False)
        self.assertEqual((res["kind"], res["what"], res["n"], res["new"]), ("meta", "Meta-Wunschliste", 2, 1))
        by = {t["name"]: t for t in d["titles"].values()}
        self.assertEqual(by["Star Ride"]["meta_id"], "5555555555555555")
        self.assertIn("meta", by["Sky Garden"]["wish_src"])
        # Kacheln wie im Meta Store: Marke, Name, Wertung mit Rubriken, Preis; Rubrik-Links zählen
        # nicht. Ein früher mit Wertung im Namen angelegter Titel wird berichtigt, ein nur von der
        # Wunschliste angelegter Eintrag, der dort fehlt, fällt weg
        d["titles"]["alt"] = {"name": "Star Ride\n4,5 (1.645) • Spiele", "meta_id": "7777777777777777", "wish": True,
                              "wish_src": {"meta": "2026-10-01"}, "origin": {"metawish": {"at": "2026-10-01"}}}
        d["titles"]["rubrik"] = {"name": "Startseite", "meta_id": "8888888888888888", "wish": True,
                                 "wish_src": {"meta": "2026-10-01"}, "origin": {"metawish": {"at": "2026-10-01"}}}
        wish = json.dumps({"kind": "meta-wunschliste", "page": "/de-de/experiences/section/1234567890123/", "links": [
            {"href": "https://www.meta.com/de-de/experiences/section/1234567890123/#main", "text": "Zum Hauptinhalt"},
            {"href": "https://www.meta.com/de-de/experiences/view/8888888888888888/", "text": "Startseite"},
            {"href": "https://www.meta.com/de-de/experiences/star-ride/7777777777777777/",
             "text": "Beliebter Artikel\nStar Ride\n4,5 (1.645) • Spiele • Shooter • Action\n19,99 €"},
            {"href": "https://www.meta.com/de-de/experiences/sky-garden/1111111111111111/",
             "text": "Top-Bewertung Sky Garden 4,8 (53.492) • Spiele • Sport Kostenlos"}]})
        self.assertEqual([(e["name"], e["price"]) for e in imports.parse_meta_wishlist(wish)],
                         [("Star Ride", 19.99), ("Sky Garden", None)])
        res = imports.import_auto(d, wish, dry=False)
        # „Star Ride“ aus dem ersten Lesen (andere ID) steht nicht mehr dort und fällt mit weg
        self.assertEqual((d["titles"]["alt"]["name"], res["dropped"]), ("Star Ride", 2))
        self.assertNotIn("rubrik", d["titles"])
        self.assertEqual(d["imports"]["metawish"]["page"], "/de-de/experiences/section/1234567890123/")
        # gg.deals-Wunschliste als CSV: nur bekannte Titel zählen
        res = imports.import_auto(d, "Nr.,Name,Quelle\n1,Laser Tennis,https://gg.deals/wishlist/share/AbC123/\n2,Flat Racer,\n", dry=False)
        self.assertEqual(res["unknown"], ["Flat Racer"])
        self.assertIn("gg", by["Laser Tennis"]["wish_src"])


class TestUi(unittest.TestCase):
    """Oberfläche ohne Zusatzpakete: Jede Adresse, die die Skripte rufen, gibt es; die dunklen Farben
    stehen in style.css zweimal gleich (wie das Gerät und Wahl „Dunkel“)."""
    @unittest.skipUnless(__import__("shutil").which("node"), "node fehlt")
    def test_api_reads_again(self):
        """Reißt die Verbindung ab, liest die Oberfläche bis zu zweimal neu; ein POST geht nur einmal hinaus."""
        import subprocess
        with open(os.path.join(os.path.dirname(__file__), "..", "app", "static", "js", "basis.js"), encoding="utf-8") as f:
            src = f.read()
        code = src[src.index("const API_WAIT"):src.index("\n}\n", src.index("async function api(")) + 3]
        js = """let calls=0,bad=0;const setTimeout=f=>f();
        const fetch=async()=>{calls++;if(calls<=bad)throw new TypeError("NetworkError");
          return {ok:true,status:200,text:async()=>'{"a":1}'};};
        """ + code + """
        (async()=>{const out=[];
          for(const [n,body] of [[0],[2],[3],[1,{}]]){calls=0;bad=n;
            let r;try{r=(await api("/x",body)).a;}catch(e){r=e.message;}out.push([r,calls]);}
          console.log(JSON.stringify(out));})();"""
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        gone = "Server nicht erreichbar, die Verbindung brach ab"
        self.assertEqual(out, [[1, 1], [1, 3], [gone, 3], [gone, 1]])


    def read(self, name):
        return (STATIC / name).read_text(encoding="utf-8")

    def test_every_api_path_exists(self):
        import re
        js = ui_js() + self.read("index.html")
        paths = set(re.findall(r'"(/api/[a-z_/]+)"', js))
        self.assertGreater(len(paths), 8)
        with open(os.path.join(os.path.dirname(__file__), "..", "app", "server.py"), encoding="utf-8") as f:
            src = f.read()
        for p in paths:
            self.assertIn(f'"{p}"', src, f"{p} fehlt im Server")

    def test_function_names_unique(self):
        """0.11.31: Die Skripte teilen den globalen Namensraum. Eine zweite Funktion gleichen Namens
        überschreibt still die erste (so zeigten die VR-Reiter von Wunschliste und Jetzt nur „[object Object]“)."""
        import re
        seen = {}
        for f in sorted((STATIC / "js").glob("*.js")):
            for name in re.findall(r"^(?:async\s+)?function\s+(\w+)", f.read_text(encoding="utf-8"), re.M):
                self.assertNotIn(name, seen, f"{name} doppelt: {seen.get(name)} und {f.name}")
                seen[name] = f.name

    def test_ui_097(self):
        """0.9.7: Crossbuy goldgelb in eigenen Tokens, Keyshop ohne Pink, „2+“ für Mehrspieler ohne Zahl,
        Spieler und Koop als eigene Zeilen, sortierbare Köpfe in Jetzt und Wunschliste."""
        js, css = ui_js(), self.read("style.css")
        self.assertIn('class="b cb"', js)
        self.assertIn(".b.cb{background:var(--cb-bg);color:var(--cb)}", css)
        self.assertNotIn("#a3247a", css)
        self.assertNotIn("#e98bc9", css)
        self.assertIn('title="${esc(`Mehrspieler, keine Quelle nennt eine Zahl', js)
        self.assertIn('row("Koop" + launcher, k.coop', js)
        for part in ('function pcTable(rows, t = "pcw")', 'function vrTable(rows, t = "vrw")', 'sortRows("all", items, ALL_KEYS)'):
            self.assertIn(part, js)

    def test_price_patterns(self):
        """Preismuster (0.10.0) aus erfundenen Verläufen: üblicher Rabatt je Alter, Monate mit vielen Angeboten,
        Marke nur bei einem laufenden, flachen Angebot; Rhythmus im Preisverlauf."""
        from app import muster, pcwish, verlauf
        self.assertEqual(muster.steam_date("30. Apr. 2018"), "2018-04-30")
        self.assertEqual(muster.steam_date("3. März 2021"), "2021-03-03")
        self.assertEqual(muster.steam_date("27. Mrz. 2025"), "2025-03-27")
        self.assertEqual(muster.steam_date("Apr 30, 2018"), "2018-04-30")
        self.assertEqual(muster.steam_date("Bald verfügbar"), "")
        self.assertEqual(muster.band_of(muster.months_between("2024-01-15", "2026-01-14")), 3)      # 23 Monate
        # 8 Spiele, erschienen Anfang 2020, je Angebot −50 % im März und Juni 2025, dazu eins im Januar
        items = {}
        for i in range(8):
            pts = [["2025-01-01", 20.0], ["2025-03-10", 10.0], ["2025-03-24", 20.0], ["2025-06-05", 10.0], ["2025-06-19", 20.0]]
            if i == 0:
                pts += [["2025-08-01", 15.0], ["2025-08-08", 20.0]]
            items[f"g{i}"] = {"name": f"Night Tram {i}", "appid": str(3000200 + i), "steam": {"date": "15. Jan. 2020"},
                              "sh": {"Steam": pts}, "itad": {"shops": [{"s": "Steam", "p": 18.0, "r": 20.0, "c": 10}]}}
        st = muster.stats({"titles": {}}, items, {}, "2025-11-02")
        self.assertEqual((st["games"], st["sales"], st["days"]), (8, 17, 14))
        self.assertEqual(st["bands"][5], {"label": "ab 48 Monaten", "n": 17, "pct": 50})
        self.assertIsNone(st["bands"][0]["pct"])
        self.assertEqual(st["peak"], [3, 6])
        self.assertEqual(muster.next_peak(st, "2025-11-02"), 3)
        u = muster.usual(st, "2020-01-15", 10, "2025-11-02")
        self.assertEqual((u["pct"], u["now"], u["mark"], u["peak"]), (50, 10, True, "März"))
        self.assertFalse(muster.usual(st, "2020-01-15", 0, "2025-11-02")["mark"])      # kein Angebot: nur Einzelheiten
        self.assertFalse(muster.usual(st, "2020-01-15", 45, "2025-11-02")["mark"])
        self.assertIsNone(muster.usual(st, "2025-09-01", 10, "2025-11-02"))           # Stufe ohne genug Angebote
        pv = {"rows": [{"key": "g1", "owned": False}, {"key": "g2", "owned": True}]}
        muster.annotate({}, pv, {"titles": {}}, items, st)
        self.assertTrue(pv["rows"][0]["usual"]["mark"])
        self.assertNotIn("usual", pv["rows"][1])
        # Rhythmus: Abstand zwischen den Angebotsbeginnen
        s = verlauf.series("Steam", items["g0"]["sh"]["Steam"], "2025-11-02", 20.0)
        self.assertEqual(s["gap"], 72)
        self.assertIsNone(verlauf.series("Steam", items["g1"]["sh"]["Steam"], "2025-11-02", 20.0)["gap"])
        # Crossplay aus der Steam-Kategorie 27, für die Einzelheiten
        det = prices.steam_details(json.dumps({"7": {"success": True, "data": {"type": "game", "name": "Orbit Golf",
                                                                                "categories": [{"id": 1}, {"id": 27}]}}}), "7")
        self.assertTrue(det["xp"])
        r = {"name": "Orbit Golf", "genres": [], "mp": [], "year": ""}
        collection.check(r, dict(det, ok=True))
        self.assertEqual(r["xp"], {"on": True, "with": [], "src": "Steam"})
        self.assertNotIn("xp", pcwish.info({"name": "x", "steam": {"ok": True, "xp": False}}))
        self.assertIn("xp", pcwish.info({"name": "x", "steam": dict(det, ok=True)}))

    def test_ui_1028(self):
        """0.10.28: Ports laut Flat2VR Index als „VR per Mod“, UEVR-Profile als Hinweis, beide in den Einzelheiten."""
        js = ui_js()
        for name in ("g.f2vr?.length || (g.uevr && g.uevr_r?.v !== \"schlecht\")", "const f2Live = g =>", "function f2Port(p)", "function uevrHtml(u)",
                     "const ports = (g.f2vr || []).map(f2Port)", "g.uevr && uevrHtml(g.uevr)", '<details class="vmore"><summary>+${hidden.length} weitere',
                     "const VM_SHOW = 2", '<details class="vmore"><summary>+${top.length - 2} weitere</summary>', '["flat2vr", "Flat2VR Index, UEVR Hub und VRMods-List', 'const F2_FROM = p =>',
                     "ein Profil heißt nicht, dass das Spiel gut läuft", 'safeUrl(p.src) ? p.src'):
            self.assertIn(name, js)
        # ein aufgegebener Port allein gibt keine gefüllte Marke
        self.assertIn('f2vr || []).filter(p => p.st !== "abandoned")', js)

    def test_ui_1027(self):
        """0.10.27: Sammlung nach Erscheinungsjahr filtern („ab“, „vor“) und Genres ausschließen („ohne“)."""
        js, css = ui_js(), self.read("style.css")
        self.assertRegex(js, r"const D0 = \{[^}]*gnot: \[\][^}]*y0: 0, y1: 0")
        for name in ("const yearOk = (g, d) =>", "!d.gnot.some(x => g.genres.includes(x))", "(!(d.y0 || d.y1) || yearOk(g, d))",
                     'data-act="dgnot"', 'data-act="dgnotoff"', 'data-act="dyoff"', 'data-act="dyclear"', 'menuAttr("yr")',
                     'data-dset="y0"', 'data-dset="y1"', 'a === "dgnot"', "kein Jahr und"):
            self.assertIn(name, js)
        # gewählt und ausgeschlossen zugleich geht nicht, und „Auswahl leeren“ nimmt beides zurück
        self.assertIn('if(f === "g" && t.checked) V.d.gnot = V.d.gnot.filter(y => y !== x);', js)
        self.assertIn('if(!on) V.d.g = V.d.g.filter(x => x !== v);', js)
        self.assertIn('a === "dgclear"){ V.d.g = []; V.d.gnot = [];', js)
        # die Zeile im Genre-Menü heißt nicht wie die Zeile der Spieleliste (gRow)
        self.assertEqual(js.count("function gRow("), 1)
        self.assertNotIn("const gRow", js)
        for name in (".gopt{", ".gnot{", ".gnot.on,.chips.act button.no{"):
            self.assertIn(name, css)
        # „ohne Deutsch“ (.gno) bleibt eine eigene Klasse
        self.assertEqual(css.count(".gno{"), 1)

    def test_ui_100(self):
        """0.10.0: Marke „üblich −x %“, Kasten „Was dein Preisverlauf zeigt“, Rhythmus im Preisverlauf, Crossplay."""
        js, css = ui_js(), self.read("style.css")
        for name in ("usualMark(r.usual)", "function musterHtml", "gapText(s.gap)", "xpMark(g.xp)", 'row(g.xp ? xpLabel(g.xp)', 'fact("Üblich"'):
            self.assertIn(name, js)
        self.assertIn(".b.usq{", css)
        self.assertIn("Keine Vorhersage", js)

    def test_ui_099(self):
        """0.9.9: das Lesezeichen liest auch die gg.deals-Sammlung, mit Launcher je Karte; die Vorschau zählt je Launcher."""
        js = ui_js()
        self.assertIn("const META_HV = 10;", js)
        self.assertIn('kind:coll?"gg-sammlung":"gg-wunschliste"', js)
        self.assertIn('https://gg.deals/collection/', js)
        self.assertIn('ggcoll: "gg.deals-Sammlung"', js)
        self.assertIn("p.ggc", js)

    def test_ui_098(self):
        """0.9.8: Ladenfarben, alle Läden im Preisverlauf an/ab, Marken und Genres kürzen auf allen Reitern,
        Einzelheiten im Raster der Zeile, immer nur ein Eintrag offen."""
        js, css = ui_js(), self.read("style.css")
        for cls in ("wo-steam", "wo-ms", "wo-humble", "wo-fan", "wo-gmg", "wo-key"):
            self.assertIn(f".{cls}{{color:var(--{cls})}}", css)
        self.assertIn('data-act="vlall"', js)
        self.assertIn('a === "vlall"', js)
        self.assertIn("function fitMarks()", js)
        self.assertIn('addEventListener("resize", () => fitAll());', js)
        self.assertIn("V.vwOpen = null; keepRow(el, render);", js)
        self.assertIn("V.pwOpen = null; keepRow(el, render);", js)
        self.assertIn(".gdm{grid-column:var(--gc,2)/-1;", css)
        self.assertNotIn("--dcols:${dcols}", js)

    def test_dark_tokens_match(self):
        import re
        css = self.read("style.css")
        auto = re.search(r"@media \(prefers-color-scheme: dark\)\{:root:not\(\[data-theme=light\]\)\{([^}]*)\}\}", css)
        chosen = re.search(r":root\[data-theme=dark\],\.gt-k,\.gt-r\{color-scheme:dark;([^}]*)\}", css)
        self.assertTrue(auto and chosen)
        tokens = lambda block: dict(re.findall(r"(--[\w-]+):\s*([^;]+);", block))
        self.assertGreater(len(tokens(auto.group(1))), 10)
        self.assertEqual(tokens(auto.group(1)), tokens(chosen.group(1)))
        self.assertIn('localStorage.getItem("vn.theme")', self.read("index.html"))

    def test_task_buttons_look_alike(self):
        # 0.11.60: „Auftrag kopieren“ ist in jeder Liste unter „Zu erledigen“ derselbe umrandete Knopf
        import re
        tags = re.findall(r'<button[^>]*data-act="(?:opcopy|todotask)"', ui_js())
        self.assertEqual(len(tags), 2)
        self.assertFalse([t for t in tags if "class=" in t])

    def test_colors_have_one_meaning(self):
        # Farbregeln aus docs/oberflaeche.md: Rabatt blau (deal), Tiefstpreis Gold mit ★ (best),
        # prüfen violett (warn); grün nicht für Rabatte
        js = ui_js()
        self.assertNotIn('class="b go">−', js)
        self.assertIn('class="b deal">−', js)
        self.assertIn('class="star"', js)
        # Ladenfarben (0.9.4, Entscheidung 28.10.2026) nur für die Marke „Wo“
        css = self.read("style.css")
        self.assertNotIn("--meta", css)
        uses = re.findall(r"([^{}]*)\{[^}]*var\(--wo-(?:meta|steam|key)\)", css)
        self.assertEqual(len(uses), 3)
        self.assertTrue(all(u.strip().startswith(".wo-") for u in uses))

    def test_mobile_selftest(self):
        """Alle Reiter bei 390 px in Chromium: nichts scrollt seitlich, kein Skriptfehler, jedes
        Bedienelement hat einen Namen, Klappen und Suche wirken. Ohne Chromium übersprungen, in
        GitHub Actions ein Fehler."""
        self.selbsttest()

    def test_als_gast(self):
        """0.11.66: Dieselben Ansichten als Gast, ohne Skriptfehler und ohne eine abgelehnte Anfrage."""
        with mock.patch.object(zugang, "_lesen", lambda: {"an": True, "geraete": []}):
            self.selbsttest(gast=True)

    def selbsttest(self, gast=False):
        import glob
        import html
        import re
        import shutil
        import subprocess
        from datetime import datetime, timezone
        browser = os.environ.get("CHROME_BIN") or next((shutil.which(n) for n in (
            "chromium", "chromium-browser", "google-chrome", "google-chrome-stable") if shutil.which(n)), None) \
            or next(iter(sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome"))), None)
        if not browser:
            if os.environ.get("CI"):
                self.fail("kein Chromium gefunden, Oberflächentest in CI nicht übersprungen")
            self.skipTest("kein Chromium gefunden")
        store.DATA_DIR = tempfile.mkdtemp()
        data = store.load_data()
        imports.IMPORTERS["sheet"](data, SHEET, dry=False)
        imports.IMPORTERS["playnite"](data, PLAYNITE, dry=False)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        k = next(k for k, t in data["titles"].items() if t["name"] == "Laser Tennis")
        data["titles"][k]["live"] = {
            "meta": {"price": 9.99, "base": 29.99, "discount": 67, "kind": "discount", "until": "2099-01-01",
                     "low": 9.99, "low_at": "2026-01-01", "at": now, "rating": 4.6, "ratings": 1234567},
            "steam": {"price": 14.99, "base": 24.99, "discount": 40, "at": "2020-01-01T00:00:00+00:00"}}
        data["titles"][k]["rev"] = {"n": 1234567, "pct": 93, "at": now, "app": "3000001"}
        data["titles"][k].update(play={"now": 123456, "peak": 234567, "since": "2026-10-01", "at": now, "days": []},
                                 news={"date": "2026-09-01", "title": "Patch " + "sehr lang " * 20, "at": now},
                                 meta_ver={"v": "12.345.678_9999999", "since": "2026-10-10"},
                                 vrdb={"pos": 88, "stars": 4.4, "n": 4321, "crossbuy": True, "at": now})
        data["titles"][k]["note"] = "Reddit: " + "sehr lange Notiz ohne Leerzeichen " * 3 + "x" * 120
        data["titles"][k]["opinion"] = {"stand": "2026-10-22", "fassung": "pc", "mehrspieler": "lebendig",
                                        "fazit": "Schnelles Tennis mit vielen Gegnern, " * 4, "crossbuy": True,
                                        "quellen": [{"url": "https://example.org/" + "x" * 80, "datum": "2026-10-01"}]}
        # Zu erledigen: eine zweifelhafte Steam-ID und ein Bundle ohne Meta-ID
        s, _ = titles.upsert(data, "Comet Chase", steam_appid="3000030")
        data["titles"][s].update(owned={"pc": {"src": "playnite", "label": "Steam"}},
                                 steam_doubt="Name bei Steam: Comet Chase Deluxe Soundtrack und weitere Inhalte")
        b, _ = titles.upsert(data, "Moon Rover Ultimate Collection Bundle mit sehr langem Namen")
        data["titles"][b].update(owned={"meta": {"src": "meta"}}, meta_miss=now)
        col = json.loads(json.dumps(collection.EMPTY))
        pn(col, collection.parse(COLLECTION + "Ein ausgesprochen langer Spielname ohne jede Pause"
                                                 "UndNochMehrBuchstaben,,Steam,3000199,,Multiplayer,Puzzle,2020,,90,,,,False\n"))
        for i, name, lan in (("3000201", "Signal Garden Unbekannt", 0), ("3000202", "Signal Garden Solo", 0),
                             ("3000203", "Signal Garden Vier", 4), ("3000204", "Signal Garden Acht", 8)):
            game = {"name": name, "store": "Steam", "id": i, "system": "PC"}
            if lan:
                game["pcgw"] = {"page": "Signal Garden", "mp": ["online", "lan"], "pl": {"online": 12, "lan": lan}}
            elif name.endswith("Unbekannt"):
                game["igdb"] = {"id": 175, "modes": ["Multiplayer"], "foreign_modes": True}
            else:
                game["igdb"] = {"id": 176, "modes": ["Single player"]}
            col["games"]["steam:" + i] = game
        col["games"].update(collection.parse("Name,Spiel-ID,Quelle,Features\nSignal Garden Import,340001,GOG,Single Player\n"))
        col["games"].update(collection.parse("Name,Spiel-ID,Quelle,Features\nSignal Garden Fassungen,3000205,Steam,\n"
                                             "Signal Garden Fassungen,340002,GOG,Single Player\n"))
        for i, name, shop, lan in (("3000206", "LAN Probe Wechsel", "Steam", 4), ("340003", "LAN Probe Wechsel", "GOG", 10),
                                  ("3000207", "LAN Probe Gleichstand", "Steam", 8), ("lab-1", "LAN Probe Gleichstand", "Epic", 8),
                                  ("3000208", "LAN Probe Offen", "Steam", 0)):
            game = {"name": name, "store": shop, "id": i, "system": "PC"}
            game["pcgw"] = {"page": name, "mp": ["online", "lan"], "pl": {"online": 12, "lan": lan},
                            "coop": ["online"] if lan == 4 else []}
            col["games"][shop.lower() + ":" + i] = game
        # 0.11.13: Medien. Ein Bild nur für die Steam-Fassung der gemeinsamen Steam-/GOG-Zeile (LAN passt bei GOG),
        # Bild und eigener Clip, nur Bild, nur die Spielseite des Ladens
        shot = lambda i: f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{i}/ss_probe.600x338.jpg"
        col["games"]["steam:3000206"]["steam"] = {"ok": True, "v": prices.DETAILS_V, "screenshot": shot("3000206"),
                                                  "movie": {"name": "Gameplay Trailer", "url": "", "gp": True, "n": 2}}
        for i, name, extra in (("3000211", "Medien Bild und Clip", {"clip": collection.clip("https://www.youtube.com/watch?v=probe&t=95", "0:40")}),
                               ("3000212", "Medien nur Bild", {}), ("3000213", "Medien nur Laden", None)):
            # 0.11.14: „nur Bild“ hat drei Spielszenen zum Blättern
            game = {"name": name, "store": "Steam", "id": i, "system": "PC"}
            if extra is not None:
                game.update(extra, steam={"ok": True, "v": prices.DETAILS_V, "screenshot": shot(i)})
                game["rev"] = {"n": 90, "pct": 97}          # 0.11.59: Wertung und „Geheimtipp“ in Kacheln und Plakat
                if i == "3000212":
                    base = shot(i).rsplit("/", 1)[0] + "/"
                    game["steam"]["shots"] = prices.pack_shots([[base + f"ss_{n}.600x338.jpg", base + f"ss_{n}.1920x1080.jpg"] for n in (1, 2, 3)])
            col["games"]["steam:" + i] = game
        # 0.11.17: ohne Steam Bilder von IGDB, über den Namen zugeordnet (violett), drei zum Blättern
        col["games"]["gog:medien-ersatz"] = {"name": "Medien Ersatzbild", "store": "GOG", "id": "medien-ersatz", "system": "PC",
                                             "igdb": {"id": 31, "name": "Medien Ersatzbild", "at": now, "v": 4,
                                                      "img": {"c": "coprobe1", "s": ["scprobe1", "scprobe2"]}}}
        pn(col, collection.parse("Name,Spiel-ID,Quelle,Plattformen,Features,Genres\n"
                                                 "Harbor Heist,CUSA00101_00,PlayStation,Sony PlayStation 4,\"Local Co-Op\",Shooter\n"
                                                 "Pixel Kart,,,Nintendo Super Nintendo Entertainment System,,Racing\n"))
        rg, _ = retro.parse("ROMs/GB/Moon Rover (Europe) (En,Fr,De).gb\nROMs/GB/Moon Rover (USA).gb\n"
                            "ROMs/GB/_Extras/Homebrew/Tiny Tennis (World) (Unl).gb\nROMs/SNES/Star Hop (Japan).sfc\n"
                            "ROMs/SNES/Ein sehr langer Retro-Titel mit vielen Wörtern und noch mehr Wörtern (USA).sfc\n")
        retro.apply(col, rg, dry=False)
        retro.apply(col, {k: g for k, g in retro.parse("ROMs/SNES/Star Hop (Japan).sfc\n")[0].items()}, dry=False)
        for g in col["games"].values():
            if g["name"].startswith("Ein sehr langer"):
                g["de"] = {"st": "missing", "alt": "Ein sehr langer deutscher Retro-Titel mit noch mehr Wörtern (Germany) (Rev 1)", "guess": True, "via": "retool"}
        store.save_json(collection.FILE, col)
        # PC-Wunschliste (0.8.12): Wertung nur von IGDB gesamt hat score_n, ohne das brach die Liste ab
        store.save_json("pcwish.json", {"at": now, "via": "Datei", "items": {
            "harbor-heist": {"name": "Harbor Heist", "slug": "harbor-heist", "appid": "3000101", "since": now,
                             "steam": {"ok": True, "v": prices.DETAILS_V, "screenshot": shot("3000101")},
                             "gg": {"retail": 14.99, "keyshops": 11.0, "retail_low": 12.0, "keyshops_low": 10.8, "at": now},
                             "rev": {"n": 20, "pct": 80, "at": now},
                             "igdb": {"id": 5, "name": "Harbor Heist", "genres": ["Shooter"], "total": 77, "total_n": 40,
                                      "hours": {"h": 7.0}, "at": now, "v": 1}},
            "rally-moth": {"name": "Rally Moth mit einem sehr langen Namen für die schmale Ansicht", "slug": "rally-moth", "since": now},
            # 0.11.34: ein PC-Wunsch nah am Tief, damit Jetzt etwas zeigt
            "quiet-lagoon": {"name": "Quiet Lagoon", "slug": "quiet-lagoon", "appid": "3000977", "since": now,
                             "gg": {"retail": 9.99, "keyshops": 8.0, "retail_low": 9.0, "keyshops_low": 7.9, "at": now}}}})
        data["imports"]["collection"] = {"at": now, "n": len(col["games"]), "new": 0}
        data["imports"]["retro"] = {"at": now, "n": 4, "new": 0, "files": 5, "gone": 1}
        store.save_data(data)
        with open(os.path.join(os.path.dirname(__file__), "ui_selbsttest.html"), encoding="utf-8") as f:
            probe_page = f.read().encode()

        codes = []

        class Handler(server.Handler):
            def do_GET(self):
                if self.path.split("?")[0] == "/selbsttest":
                    self._send(200, probe_page, "text/html; charset=utf-8")
                    return
                return server.Handler.do_GET(self)

            def send_response(self, code, message=None):
                codes.append((code, self.path))
                server.Handler.send_response(self, code, message)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            out = subprocess.run([browser, "--headless", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=120000",
                                  "--window-size=800,900", "--dump-dom",
                                  f"http://127.0.0.1:{srv.server_address[1]}/selbsttest{'?gast' if gast else ''}"],
                                 capture_output=True, text=True, timeout=180)
        finally:
            srv.shutdown()
            srv.server_close()
        m = re.search(r'<pre id="out">(.*?)</pre>', out.stdout, re.S)
        self.assertTrue(m, "Selbsttest lieferte kein Ergebnis: " + out.stderr[-300:])
        res = json.loads(html.unescape(m.group(1)))
        self.assertEqual(res["errors"], [])
        views = res["views"]
        self.assertTrue(views.pop("probe")["wide"], "Der Prüfer erkennt einen zu breiten Kasten nicht")
        self.assertGreaterEqual(len(views), 8)
        for name, v in views.items():
            self.assertLessEqual(v["width"], v["view"], f"{name} scrollt seitlich: {v['wide']}")
            self.assertEqual(v["wide"], [], name)
            self.assertEqual(v["unnamed"], [], f"{name}: Bedienelement ohne Namen")
            self.assertGreater(v["chars"], 150, f"{name} zeigt fast nichts")
        self.assertEqual(views["wish"]["open"], [True, False])        # im Besitz startet zu
        self.assertEqual(views["wish:suche"]["open"], [True, True])   # Suche öffnet alles
        self.assertEqual(views["wish:zu"]["open"], [False, False])
        self.assertEqual([c for c in codes if c[0] == 403], [])
        if gast:
            return
        self.assertTrue(views["settings"]["open"] and not any(views["settings:zu"]["open"]))
        self.assertEqual(res["karten"], ["status", "todo", "importe", "abgleich", "sicherung", "melden", "gast"])       # 0.11.69, melden ab 0.11.94
        self.assertTrue(views["now"]["nav"], "Reiterleiste am Handy ohne weichen Rand")
        # 0.10.27: „ohne Puzzle“ nimmt genau die Puzzle-Spiele heraus; „ab 2019, vor 2021“ lässt 2019 und 2020, ohne Jahr nichts
        f = res["filter"]
        self.assertGreater(f["puzzle"], 0)
        self.assertEqual((f["left"], f["bad"]), (f["all"] - f["puzzle"], 0))
        self.assertGreater(f["noYear"], 0)
        self.assertEqual(sorted(set(f["years"])), ["2019", "2020"])
        self.assertEqual(f["label"], "ohne Puzzle, erschienen ab 2019, vor 2021")


class TestGast(unittest.TestCase):
    """0.11.66: Gast-Modus (app/zugang.py): Einschalten mit Startcode, Geräte, Kurzcode, und was ein Gast darf."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(store, "DATA_DIR", tmp.name)
        patch.start()
        self.addCleanup(patch.stop)
        self.dir = tmp.name
        zugang._kurz.clear()
        zugang._falsch.clear()
        data = store.load_data()
        imports.IMPORTERS["sheet"](data, SHEET, dry=False)
        imports.IMPORTERS["playnite"](data, PLAYNITE, dry=False)
        self.key = next(k for k, t in data["titles"].items() if t.get("wish"))
        data["titles"][self.key]["origin"] = {"meta": {"detail": "Bestellung 4711", "at": "2026-10-01"}}
        titles.upsert(data, "Comet Chase", steam_appid="3000030")
        data["marks"]["steam:1"] = {"fav": True}
        data["imports"]["metawish"] = {"at": "2026-10-02T10:00:00+00:00", "page": "/erfunden/seite"}
        store.save_data(data)
        col = json.loads(json.dumps(collection.EMPTY))
        col["games"].update(collection.parse(COLLECTION))
        store.save_json(collection.FILE, col)
        store.save_json("settings.json", {"steam_id": "erfundene-id", "gg_key": "erfundener-schluessel-1234", "hours": 7, "sharenite": "https://share.example/erfunden"})
        store.save_json("sync.json", {"started": "2026-12-01T10:00:00+00:00", "finished": "2026-12-01T10:05:00+00:00", "ok": False, "log": ["10:00:00 Protokollzeile"],
                                      "warnings": ["Warnung"], "sources": {"steam": {"ok": False, "msg": "Meldung", "at": "2026-12-01T10:01:00+00:00", "ok_at": "2026-11-30T10:01:00+00:00"},
                                                                           "igdb": {"ok": False, "msg": "Meldung"}}})
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = srv.server_port
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def ruf(self, weg, rumpf=None, cookie="", **mehr):
        """(Status, Kopfzeilen, Antwort als JSON)"""
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        kopf = {**({"Cookie": cookie} if cookie else {}), **mehr}
        if rumpf is None:
            c.request("GET", weg, headers=kopf)
        else:
            c.request("POST", weg, body=json.dumps(rumpf), headers={"Content-Type": "application/json", **kopf})
        r = c.getresponse()
        text = r.read()
        c.close()
        return r.status, r.headers, json.loads(text) if text and "json" in (r.headers.get("Content-Type") or "") else text

    def aktion(self, status=200, cookie="", **rumpf):
        code, kopf, body = self.ruf("/api/zugang", rumpf, cookie)
        self.assertEqual(code, status, body)
        return body, (kopf.get("Set-Cookie") or "").split(";")[0]

    def einschalten(self):
        antwort, cookie = self.aktion(aktion="einschalten", code=zugang.startcode(), name="Erstes Gerät")
        self.assertTrue(antwort["an"] and antwort["admin"] and cookie.startswith("vr_geraet="))
        return cookie

    def dateien(self):
        out = {}
        for n in sorted(os.listdir(self.dir)):
            if os.path.isfile(os.path.join(self.dir, n)):
                with open(os.path.join(self.dir, n), "rb") as f:
                    out[n] = f.read()
        return out

    def test_aus_ist_alles_wie_vorher(self):
        st = self.ruf("/api/state")[2]
        self.assertEqual(st["zugang"], {"an": False, "admin": True})
        self.assertEqual(st["settings"]["steam_id"], "erfundene-id")
        self.assertEqual({k: v for k, v in st.items() if k != "zugang"}, json.loads(json.dumps(server.state())))
        self.assertEqual(self.ruf("/api/mark", {"key": "steam:2", "k": "fav", "v": True})[0], 200)
        self.assertEqual(self.ruf("/api/export")[0], 200)
        self.assertNotIn(zugang.DATEI, os.listdir(self.dir))

    def test_gast_ansicht(self):
        """Der Schalter „als Gast anzeigen“: Der Server schickt und erlaubt genau das, was ein Gast bekommt, und es geht zurück."""
        admin = self.einschalten()
        _, probe = self.aktion(aktion="ansicht", an=True, cookie=admin)
        self.assertEqual(probe, "vr_geraet_ansicht=gast")
        beide = f"{admin}; {probe}"
        gast, st = self.ruf("/api/state")[2], self.ruf("/api/state", cookie=beide)[2]
        self.assertTrue(st["zugang"].pop("probe"))
        self.assertEqual(st, gast)
        vorher = self.dateien()
        for weg in sorted(server.ADMIN_POST):
            self.assertEqual(self.ruf(weg, {}, beide)[0], 403, weg)
        for weg in sorted(server.ADMIN_LESEN):
            self.assertEqual(self.ruf(weg, cookie=beide)[0], 403, weg)
        self.aktion(400, cookie=beide, aktion="ausschalten")
        self.assertEqual(self.dateien(), vorher)
        self.assertEqual(self.aktion(aktion="ansicht", an=False, cookie=beide), ({"ansicht": False}, "vr_geraet_ansicht="))
        self.assertTrue(self.ruf("/api/state", cookie=admin)[2]["zugang"]["admin"])
        self.aktion(400, aktion="ansicht", an=True)             # ein Gast hat nichts umzuschalten

    def test_jeder_weg_hat_genau_eine_klasse(self):
        """Ein neuer Weg muss eingeordnet werden; ohne Eintrag wäre er für Gäste gesperrt, aber niemand hätte es entschieden."""
        with open(server.__file__, encoding="utf-8") as f:
            lesen, schreiben = f.read().split("def do_GET(self)")[1].split("def do_POST(self)")
        wege = lambda text: set(re.findall(r'"(/api/[a-z0-9_/]+)"', text))
        self.assertEqual(wege(lesen), server.GAST_FREI | server.ADMIN_LESEN)
        self.assertEqual(wege(schreiben), server.GAST_FREI_POST | server.ADMIN_POST)
        self.assertFalse(server.GAST_FREI & server.ADMIN_LESEN or server.GAST_FREI_POST & server.ADMIN_POST)

    def test_gast_aendert_nichts(self):
        admin = self.einschalten()
        server.state()                      # der erste Blick zieht die Nutzereingaben einmalig um (eingaben.json)
        vorher = self.dateien()
        for weg in sorted(server.ADMIN_POST):
            code, _, body = self.ruf(weg, {"key": self.key, "wish": False, "text": "x", "dry": False})
            self.assertEqual((code, body["gast"]), (403, "admin"), weg)
        for weg in sorted(server.ADMIN_LESEN):
            code, _, body = self.ruf(weg)
            self.assertEqual((code, set(body)), (403, {"error", "gast"}), weg)
        for weg in sorted(server.GAST_FREI):
            self.assertEqual(self.ruf(weg + ("?vr=" + urllib.parse.quote(self.key) if weg == "/api/verlauf" else ""))[0], 200, weg)
        self.assertEqual(self.ruf("/api/details", {"keys": ["steam:1"]})[0], 200)
        for weg in ("/", "/healthz", "/js/zugang.js"):
            self.assertEqual(self.ruf(weg)[0], 200, weg)
        self.assertEqual(self.dateien(), vorher)
        self.assertEqual(self.ruf("/api/mark", {"key": "steam:2", "k": "fav", "v": True}, admin)[0], 200)
        self.assertEqual(self.ruf("/api/export", cookie=admin)[0], 200)

    def test_gast_bekommt_keine_eigenen_angaben(self):
        admin = self.einschalten()
        st = self.ruf("/api/state")[2]
        alles = self.ruf("/api/state", cookie=admin)[2]
        self.assertEqual(st["zugang"], {"an": True, "admin": False})
        self.assertEqual(st["settings"], {"auto": True, "hours": 7, "steam_wish": True})
        self.assertEqual({k: st[k] for k in server.GAST_LEER}, server.GAST_LEER)
        self.assertEqual(set(st), set(alles))                       # dieselben Felder, die Oberfläche braucht keinen Sonderweg
        self.assertEqual(st["sync"]["sources"], {"steam": {"ok": True, "ok_at": "2026-11-30T10:01:00+00:00"}})
        self.assertEqual(st["sync"], self.ruf("/api/status")[2])
        self.assertEqual([r["key"] for r in st["wishlist"]], [r["key"] for r in alles["wishlist"]])
        self.assertEqual(st["marks"], {"steam:1": {"fav": True}})
        for text in (st, self.ruf("/api/status")[2], self.ruf("/api/collection")[2]):
            for geheim in ("erfunden", "4711", "Protokollzeile", "Meldung", "Warnung", "1234"):
                self.assertNotIn(geheim, json.dumps(text))
        self.assertIn("4711", json.dumps(alles))
        self.assertTrue(alles["todo"] and alles["settings"]["steam_id"])

    def test_etag_je_ansicht(self):
        """Gast und freigeschaltetes Gerät bekommen nie die gemerkte Antwort des anderen; der Cookie kommt auch mit 304."""
        admin = self.einschalten()
        gast_tag, admin_tag = self.ruf("/api/state")[1]["ETag"], self.ruf("/api/state", cookie=admin)[1]["ETag"]
        self.assertNotEqual(gast_tag, admin_tag)
        self.assertEqual(self.ruf("/api/state", **{"If-None-Match": gast_tag})[0], 304)
        self.assertEqual(self.ruf("/api/state", **{"If-None-Match": admin_tag})[0], 200)
        d = store.load_json(zugang.DATEI, {})
        d["geraete"][0]["zuletzt"] = "2026-01-01T00:00:00+00:00"
        store.save_json(zugang.DATEI, d)
        code, kopf, _ = self.ruf("/api/state", cookie=admin, **{"If-None-Match": admin_tag})
        self.assertEqual((code, (kopf["Set-Cookie"] or "").split(";")[0]), (304, admin))

    def test_geraete_und_codes(self):
        admin = self.einschalten()
        kurz = self.aktion(cookie=admin, aktion="code")[0]
        self.aktion(400, aktion="code")                        # ein Gast bekommt keinen Code
        antwort, zweites = self.aktion(aktion="freischalten", code=kurz["code"].lower().replace("-", " "), name="  Zweites   Gerät ")
        self.assertEqual([g["name"] for g in antwort["geraete"]], ["Erstes Gerät", "Zweites Gerät"])
        self.assertEqual(self.ruf("/api/export", cookie=zweites)[0], 200)
        self.aktion(400, aktion="freischalten", code=kurz["code"])                   # gilt einmal
        self.aktion(cookie=admin, aktion="entfernen", id=antwort["geraet"])
        self.assertEqual(self.ruf("/api/export", cookie=zweites)[0], 403)
        for _ in range(zugang.VERSUCHE):
            self.aktion(400, aktion="freischalten", code="FALSCH22")
        self.assertIn("Zu viele", self.aktion(400, aktion="freischalten", code=zugang.startcode())[0]["error"])
        zugang._falsch.clear()
        self.assertTrue(self.aktion(aktion="freischalten", code=zugang.startcode())[0]["admin"])     # alle Geräte verloren
        self.aktion(400, aktion="ausschalten")
        self.aktion(cookie=admin, aktion="ausschalten")
        self.assertEqual(self.ruf("/api/export")[0], 200)
        with open(os.path.join(self.dir, zugang.DATEI), encoding="utf-8") as f:
            self.assertNotIn(admin.split("=")[1], f.read())                          # nur die Prüfsumme
        for weg in ("/api/export", "/api/abgleich"):
            self.assertNotIn("geraete", json.dumps(self.ruf(weg)[2]))                # die Sicherung kennt die Geräte nicht

    def test_beschaedigte_liste_sperrt(self):
        """Baustein Stand 3: Eine kaputte zugang.json darf den Gast-Modus nicht still ausschalten, auch nicht bei voller Platte."""
        admin = self.einschalten()
        datei = os.path.join(self.dir, zugang.DATEI)
        for inhalt, voll in (('{"an": tr', False), ("{}", False), ("[]", False), ('{"an": tr', True)):
            with open(datei, "w", encoding="utf-8") as f:
                f.write(inhalt)
            with mock.patch.object(store, "save_json", side_effect=OSError("voll")) if voll else contextlib.nullcontext(), \
                    contextlib.redirect_stderr(io.StringIO()):
                for _ in range(2):                      # die zweite Anfrage findet die kaputte Datei nicht mehr vor
                    for cookie in ("", admin):
                        w = zugang.wer(cookie)
                        self.assertEqual((w.an, w.admin), (True, False), inhalt)
        with contextlib.redirect_stderr(io.StringIO()):
            admin = self.einschalten()                  # der Startcode öffnet wieder
        self.assertTrue(zugang.wer(admin).admin)

    def test_volle_platte_sperrt_das_geraet_nicht_aus(self):
        admin = self.einschalten()
        d = store.load_json(zugang.DATEI, {})
        d["geraete"][0]["zuletzt"] = "2026-01-01T00:00:00+00:00"
        store.save_json(zugang.DATEI, d)
        with mock.patch.object(store, "save_json", side_effect=OSError("voll")), contextlib.redirect_stderr(io.StringIO()):
            self.assertTrue(zugang.wer(admin).admin)

    def test_grosser_rumpf_bekommt_eine_antwort(self):
        """Der Rumpf eines abgelehnten Speicherns ist gelesen: der Browser bekommt die Antwort, keinen Abbruch."""
        self.einschalten()
        self.assertEqual(self.ruf("/api/import", {"text": "x" * 600_000})[0], 403)


class TestMelden(unittest.TestCase):
    """0.11.94: Störungen über einen eigenen ntfy-Server. Der Server hier ist eine Attrappe auf 127.0.0.1."""
    TAG = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)

    def setUp(self):
        from http.server import BaseHTTPRequestHandler
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (mock.patch.object(store, "DATA_DIR", tmp.name), mock.patch.dict(melden._nur_hier, clear=True),
                  mock.patch.object(betrieb, "view", lambda at=None: None),
                  mock.patch.object(betrieb, "stoerungen", lambda v, bisher=(), at=None: dict(self.offen))):
            p.start()
            self.addCleanup(p.stop)
        self.offen, self.post, self.code = {}, [], 200
        test = self

        class Ntfy(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.post.append((self.headers.get("Authorization"), body))
                self.send_response(test.code)
                self.end_headers()
                self.wfile.write(b'{"event": "message"}')

            def log_message(self, *a):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Ntfy)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.url = f"http://127.0.0.1:{srv.server_port}"

    def an(self, **mehr):
        return melden.einstellen({"an": True, "server": self.url + "/", "kanal": "vr-navigator", "token": "tk_erfunden", "zone": "Europe/Berlin", **mehr})

    def runde(self, at=None):
        """Texte der Nachrichten dieser Runde."""
        n = len(self.post)
        with contextlib.redirect_stderr(io.StringIO()):
            melden.runde(at or self.TAG)
        return [b["message"] for _, b in self.post[n:]]

    def test_einstellen(self):
        with self.assertRaisesRegex(ValueError, "fehlen"):
            melden.einstellen({"an": True})
        for falsch in ({"an": "ja"}, {"server": "ftp://x"}, {"server": "http://name:wort@x"}, {"kanal": "zwei Wörter"}, {"token": "falsch"}):
            with self.assertRaises(ValueError, msg=falsch):
                melden.einstellen(falsch)
        self.assertEqual(store.load_json(melden.DATEI, {}), {})
        v = self.an(adresse="http://vr.example/")
        self.assertEqual((v["an"], v["server"], v["adresse"], v["token"]), (True, self.url, "http://vr.example", True))
        self.assertNotIn("tk_erfunden", json.dumps([v, sicherung.snapshot()]))
        self.assertTrue(melden.einstellen({"token": ""})["token"])               # leer: bleibt
        melden.test()
        kopf, body = self.post[0]
        self.assertEqual((kopf, body["topic"], body["click"]), ("Bearer tk_erfunden", "vr-navigator", "http://vr.example/#status"))
        self.assertFalse(melden.einstellen({"token_weg": True})["token"])
        self.assertEqual(melden.einstellen({"zone": "Nirgends/Ort"})["an"], True)
        self.assertEqual(melden._lesen()["zone"], "")

    def test_jede_stoerung_einmal(self):
        self.offen = {"speicher": "nur noch 480 MB frei"}
        self.assertEqual(self.runde(), [])                                       # aus
        self.an()
        self.assertEqual(self.runde(), ["nur noch 480 MB frei"])
        self.offen = {"speicher": "nur noch 470 MB frei", "abgleich": "steht"}
        self.assertEqual(self.runde(), ["steht"])
        self.offen = {"abgleich": "steht"}
        self.assertEqual(self.runde(), [])                                       # eine behoben, die andere bekannt
        self.offen = {}
        with mock.patch.object(sync, "status_running", lambda: True):
            self.assertEqual(self.runde(), [])                                   # läuft gerade: noch nicht behoben
        self.offen = {"abgleich": "steht"}
        self.assertEqual(self.runde(), [])
        self.offen = {}
        self.runde()
        self.offen = {"abgleich": "steht"}
        self.assertEqual(self.runde(), ["steht"])                                # behoben und wieder da
        melden.einstellen({"an": False})
        self.an()
        self.assertEqual(self.runde(), ["steht"])                                # neu eingeschaltet: Stand von vorn

    def test_arten_waehlbar(self):
        """Je Art ein Haken; wer eine Art wieder einschaltet, erfährt, was dort gerade gestört ist."""
        self.an(speicher=False, quelle=False)
        self.offen = {"speicher:ordner": "Ordner", "quelle:steam": "Steam", "sicherung:test": "Test"}
        self.assertEqual(self.runde(), ["Test"])
        self.assertEqual((melden.zeigen()["speicher"], melden.zeigen()["abgleich"]), (False, True))
        melden.einstellen({"speicher": True})
        self.assertEqual(self.runde(), ["Ordner"])
        with self.assertRaisesRegex(ValueError, "Nichts"):
            melden.einstellen(dict.fromkeys(melden.ARTEN, False))
        with self.assertRaises(ValueError):
            melden.einstellen({"quelle": 1})

    def gemeinsam(self):
        """Hängt den Ordner der gemeinsamen Geräteliste ein."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = mock.patch.dict(zugang._gem, ordner=tmp.name)
        p.start()
        self.addCleanup(p.stop)
        return tmp.name

    def test_neue_adresse_neues_token(self):
        self.an()
        with self.assertRaisesRegex(ValueError, "Token neu"):
            melden.einstellen({"server": "http://fremd.example"})
        melden.einstellen({"an": False, "server": ""})
        with self.assertRaisesRegex(ValueError, "Token neu"):                    # auch nicht über den Umweg einer leeren Adresse
            melden.einstellen({"server": "http://fremd.example"})
        self.assertFalse(melden.einstellen({"server": "http://neu.example", "token_weg": True})["token"])

    def test_gemeinsamer_zugang(self):
        ordner = self.gemeinsam()
        with self.assertRaisesRegex(ValueError, "freigeschaltetes"):
            self.an()
        self.assertIsNone(ntfy.zugang_lesen(ordner))
        v = melden.einstellen({"an": True, "server": self.url, "kanal": "vr-navigator", "token": "tk_erfunden", "eigen": False}, "geraet1")
        self.assertEqual((v["eigen"], v["gemeinsam"], v["darf"], v["token"]), (False, True, True, True))
        self.assertEqual(ntfy.zugang_lesen(ordner), {"server": self.url, "token": "tk_erfunden"})
        self.assertEqual(os.stat(os.path.join(ordner, ntfy.DATEI)).st_mode & 0o77, 0)
        # ohne freigeschaltetes Gerät: Kanal und Auswahl ja, der Zugang nicht
        self.assertFalse(melden.einstellen({"kanal": "anders", "server": self.url, "token": "", "eigen": False, "nacht": False})["darf"])
        for body in ({"server": "http://fremd.example", "token": "tk_fremd"}, {"token": "tk_fremd"}, {"token_weg": True}):
            with self.assertRaisesRegex(ValueError, "freigeschaltetes", msg=body):
                melden.einstellen(body)
        for body in ({"server": ""}, {"server": "", "an": False}):
            with self.assertRaisesRegex(ValueError, "alle Tools"):
                melden.einstellen(body, "geraet1")
        # ein anderes Tool ändert das Token: Es gilt gleich, und die Kopie zieht nach
        ntfy.zugang_schreiben(ordner, self.url, "tk_neu")
        self.offen = {"speicher": "voll"}
        self.assertEqual(self.runde(), ["voll"])
        self.assertEqual(self.post[-1][0], "Bearer tk_neu")
        with mock.patch.dict(zugang._gem, ordner=""):                            # Ordner weg
            melden.test()
            self.assertEqual(self.post[-1][0], "Bearer tk_neu")

    def test_eigener_zugang(self):
        """Ein schon eingetragener, anderer Zugang bleibt; mit dem Haken und zurück."""
        self.an()
        ordner = self.gemeinsam()
        self.assertFalse(melden.einstellen({"kanal": "vr", "eigen": False})["eigen"])      # noch nichts da, kein freigeschaltetes Gerät
        self.assertIsNone(ntfy.zugang_lesen(ordner))
        ntfy.zugang_schreiben(ordner, "http://alle.example", "tk_alle")
        v = melden.zeigen()
        self.assertEqual((v["eigen"], v["server"]), (True, self.url))
        self.assertTrue(melden.einstellen({"nacht": False})["eigen"])
        v = melden.einstellen({"eigen": False, "server": self.url, "token": ""})           # das Formular trägt noch die eigene Adresse
        self.assertEqual((v["eigen"], v["server"]), (False, "http://alle.example"))
        self.assertEqual(ntfy.zugang_lesen(ordner), {"server": "http://alle.example", "token": "tk_alle"})
        with self.assertRaisesRegex(ValueError, "Token neu"):                    # der Haken gibt das gemeinsame Token nicht her
            melden.einstellen({"eigen": True, "server": "http://fremd.example"})
        v = melden.einstellen({"eigen": True, "server": self.url, "token": "tk_nurhier"})
        self.assertEqual((v["eigen"], v["server"]), (True, self.url))
        self.assertEqual(ntfy.zugang_lesen(ordner)["server"], "http://alle.example")

    def test_gemeinsam_ohne_eigenen(self):
        """In einem anderen Tool eingetragen, hier noch nie: Es fehlt nur noch der Kanal."""
        ntfy.zugang_schreiben(self.gemeinsam(), self.url, "tk_alle")
        v = melden.einstellen({"an": True, "server": self.url, "kanal": "vr-navigator", "token": "", "eigen": False})
        self.assertEqual((v["an"], v["eigen"], v["token"]), (True, False, True))
        melden.test()
        self.assertEqual(self.post[-1][0], "Bearer tk_alle")

    def test_nicht_angekommen(self):
        self.an()
        self.offen, self.code = {"sicherung": "alt"}, 403
        self.runde()
        self.assertIn("Token", melden.zeigen()["letzte"]["fehler"])
        with self.assertRaisesRegex(ValueError, "Token"):
            melden.test()
        self.code = 200
        self.assertEqual(self.runde(), ["alt"])
        self.assertEqual(melden.zeigen()["letzte"]["fehler"], "")

    def test_volle_platte(self):
        """Lässt sich der Stand nicht speichern, kommt dieselbe Meldung trotzdem nur einmal."""
        self.an()
        self.offen = {"speicher:ordner": "Datenordner nicht beschreibbar"}
        with mock.patch.object(store, "save_json", side_effect=OSError("voll")):
            self.assertEqual(self.runde(), ["Datenordner nicht beschreibbar"])
            self.assertEqual(self.runde(), [])
            with self.assertRaises(OSError):
                melden.einstellen({"nacht": False})
        self.assertEqual(self.runde(), [])

    def test_nachts_still(self):
        self.an()
        self.offen = {"sicherung": "alt"}
        nacht, morgen = self.TAG.replace(hour=21, minute=30), self.TAG.replace(day=29, hour=7, minute=5)
        self.assertEqual(self.runde(nacht), [])                                  # 22:30 in Berlin
        self.assertEqual(self.runde(morgen), ["alt"])                            # 8:05
        melden.einstellen({"nacht": False})
        self.offen = {"abgleich": "steht"}
        self.assertEqual(self.runde(nacht), ["steht"])

    def test_umleitung_bekommt_kein_token(self):
        self.code = 302
        with self.assertRaisesRegex(ntfy.Fehler, "leitet weiter"):
            ntfy.senden(self.url, "k", "tk_erfunden", "T", "x")
        self.assertEqual(len(self.post), 1)


class TestStoerungen(unittest.TestCase):
    """0.11.95: Was eine Nachricht wert ist (betrieb.stoerungen) und ab wann."""
    TAG = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)

    def vor(self, **zeit):
        return (self.TAG - timedelta(**zeit)).isoformat(timespec="seconds")

    def test_schwellen(self):
        gut = {"data_ok": True, "has_data": True, "disk": {"free_mb": 1500}, "backup": {"last": {"at": self.vor(hours=71)}, "check": {"ok": True}}}
        self.assertEqual(betrieb.stoerungen(gut, (), self.TAG), {})
        self.assertEqual(set(betrieb.stoerungen(gut, ("speicher",), self.TAG)), {"speicher"})        # gemeldet: erst ab 2 GB wieder frei
        self.assertEqual(betrieb.stoerungen({**gut, "backup": {}}, (), self.TAG), {})                # die erste Sicherung kommt von selbst
        alles = betrieb.stoerungen({"data_ok": False, "has_data": True, "disk": {"free_mb": 1000}, "steht": True, "stumm": [["steam", "Steam"]],
                                    "backup": {"last": {"at": self.vor(hours=73)}, "check": {"ok": False}}}, (), self.TAG)
        self.assertEqual(set(alles), {"speicher", "speicher:ordner", "sicherung", "sicherung:test", "abgleich", "quelle:steam"})
        self.assertEqual({k.split(":")[0] for k in alles}, set(melden.ARTEN))                        # jede Art hat ihren Haken

    def test_abgleich_steht(self):
        steht = lambda sy, **se: betrieb.abgleich_steht(sy, {"auto": True, "hours": 6, **se}, self.TAG)  # noqa: E731
        lauf = lambda h, **mehr: {"started": self.vor(hours=h), "finished": self.vor(hours=h), "ok": False, **mehr}  # noqa: E731
        with mock.patch.dict(os.environ):
            os.environ.pop("AUTO_SYNC", None)
            self.assertFalse(steht({}))
            self.assertFalse(steht({"runs": [lauf(40), lauf(3, error="KeyError")]}))                 # ein Abbruch: der nächste Lauf hilft
            self.assertTrue(steht({"runs": [lauf(49), lauf(3, error="KeyError")]}))
            self.assertTrue(steht({"runs": [lauf(49), {"started": self.vor(hours=1), "interrupted": True}]}))
            self.assertTrue(steht({"runs": [lauf(h, error="KeyError") for h in (50, 3)]}))           # noch nie gelungen
            self.assertFalse(steht({"runs": [lauf(49)]}, auto=False))
            self.assertFalse(steht({"runs": [lauf(90)]}, hours=48))                                  # läuft planmäßig alle zwei Tage
            self.assertFalse(steht({"runs": [lauf(200)], "running": True, "started": self.vor(minutes=5)}))      # Server war lange aus
            self.assertTrue(steht({"runs": [], "running": True, "started": self.vor(hours=49)}))     # hängt
            os.environ["AUTO_SYNC"] = "0"
            self.assertFalse(steht({"runs": [lauf(49)]}))

    def laeufe(self, *ergebnisse):
        """Stand nach täglichen Läufen, der letzte gerade eben; je Lauf eine Änderung am Ergebnis oder None (Quelle nicht dabei)."""
        st = {"q": {"ok": True, "requests": 5, "at": self.vor(days=30), "ok_at": self.vor(days=30)}}
        for i, r in enumerate(ergebnisse):
            if r is not None:
                neu = {"q": {"at": self.vor(days=len(ergebnisse) - 1 - i), "ok": False, "requests": 1, "errors": 1, **r}}
                st = sync.merge_sources(sync.merge_sources(st, neu), neu)            # Zwischenstand und Ende: zählt einmal
        return st["q"], [k for k, _ in betrieb.stille_quellen(st, self.TAG)]

    def test_quelle_verstummt(self):
        aus, ruht = {}, {"msg": "ruht", "requests": 0}
        self.assertEqual(self.laeufe(*[aus] * 7)[1], [])                             # sechs Tage
        q, stumm = self.laeufe(*[aus] * 8)
        self.assertEqual((stumm, q["bad_n"], q["bad_at"], q["ok_at"]), (["q"], 8, self.vor(days=7), self.vor(days=30)))
        self.assertEqual(self.laeufe(aus)[1], [])                                    # fragt selten: ein Fehlschlag nach 30 Tagen
        self.assertEqual(self.laeufe(aus, *[ruht] * 6, aus)[1], [])                  # erst zwei Versuche
        self.assertEqual(self.laeufe(*[aus, ruht] * 4)[1], ["q"])
        q, stumm = self.laeufe(*[aus] * 7, {"ok": True, "requests": 3, "errors": 0})
        self.assertEqual((stumm, "bad_at" in q), ([], False))
        halb = {"blocked": True, "requests": 40, "errors": 0, "msg": "gesperrt (HTTP 429)"}
        self.assertEqual(self.laeufe(*[halb] * 9)[1], [])                            # liefert, bis die Sperre kommt
        self.assertEqual(self.laeufe(*[{**halb, "requests": 1}] * 9)[1], ["q"])
        self.assertEqual(self.laeufe(*[aus] * 9, *[None] * 8)[1], [])                # abgeschaltet
        self.assertEqual(self.laeufe(*[aus] * 8, {"manual": True})[1], [])           # per Lesezeichen
        nie = {"q": {"ok": False, "at": self.vor(days=0), "bad_at": self.vor(days=9), "bad_n": 9}}
        self.assertEqual(betrieb.stille_quellen(nie, self.TAG), [])                  # lieferte noch nie etwas


class TestBetrieb(unittest.TestCase):
    """0.11.0 (V-1): Ruhezeit je Server, Zwischenstand und Fehler im Abgleich, Verbindungstest, Schlösser,
    Sicherungen, feldweises Wiederherstellen, Lebenszeichen. Alles mit erfundenen Daten."""

    def setUp(self):
        store.DATA_DIR = tempfile.mkdtemp()
        self._fetch, self._sleep, self._request = sources.fetch, sync.sleep, sources.request
        sync.sleep = lambda s: None

    def tearDown(self):
        sources.fetch, sync.sleep, sources.request = self._fetch, self._sleep, self._request

    def seed(self):
        d = empty()
        imports.import_sheet(d, SHEET, dry=False)
        store.save_data(d)
        return d

    def test_ruhe_je_server(self):
        """Sperrt Steam die Preise, fragen auch Rezensionen, Details und Spielerzahlen den Server nicht mehr, auch im
        nächsten Lauf und nach einem Neustart (die Ruhe steht in ruhe.json)."""
        self.seed()
        sources.fetch = net = FakeNet({"store.steampowered.com": 429, "queststoredb.com": "<html></html>"})
        sync.run()
        steam = [u for u in net.calls if "store.steampowered.com" in u]
        self.assertEqual(len(steam), 1, steam)
        self.assertIn("store.steampowered.com", ruhe.active())
        self.assertIn("ruht", "\n".join(sync.status()["log"]))
        self.assertIn("store.steampowered.com", sync.status()["resting"])
        # „Neustart“: Speicher des Moduls leeren, die Datei zählt
        ruhe._cache["stamp"] = ()
        net.calls.clear()
        sync.run(by_hand=True)
        self.assertFalse(any("store.steampowered.com" in u for u in net.calls))
        self.assertTrue(sync.status()["sources"]["steam"]["until"])
        # längere Ruhe bleibt, kürzere überschreibt sie nicht
        end = ruhe.until("https://store.steampowered.com/x")
        self.assertEqual(ruhe.block("https://store.steampowered.com/y", "test", at=datetime.now(timezone.utc) - timedelta(hours=5)), end)
        self.assertEqual(ruhe.history()[-1]["host"], "store.steampowered.com")

    def test_ruhe_stunden(self):
        old = os.environ.get("RUHE_STUNDEN")
        try:
            for v, want in (("48", 48), ("0", 24), ("x", 24), ("999", 24), ("", 24)):
                os.environ["RUHE_STUNDEN"] = v
                self.assertEqual(ruhe.hours(), want)
        finally:
            os.environ.pop("RUHE_STUNDEN", None) if old is None else os.environ.__setitem__("RUHE_STUNDEN", old)

    def test_fehler_nach_den_quellen_speichert(self):
        """Ein Fehler außerhalb der Stränge (hier beim Eintragen) verhindert das Speichern von Protokoll und Ruhe nicht."""
        self.seed()
        sources.fetch = FakeNet({"queststoredb.com": 429})
        real = sync.apply
        sync.apply = lambda upd: 1 / 0
        try:
            self.assertTrue(sync.run())
        finally:
            sync.apply = real
        st = store.load_json("sync.json", {})
        self.assertFalse(st["ok"])
        self.assertEqual(st["error"], "ZeroDivisionError")
        self.assertNotIn("partial", st)
        self.assertTrue(st["finished"])
        self.assertTrue(st["rest"].get("qsdb"))
        self.assertIn("abgebrochen", st["log"][-1])
        self.assertFalse(sync.status_running())

    def test_zwischenstand_und_unterbrechung(self):
        """Nach jeder Quelle steht der Stand in sync.json (partial). Ein Neustart mitten im Lauf hinterlässt ihn: Der
        Zustand meldet den Lauf als unterbrochen, der Zeitplan holt ihn nach kurzer Pause nach, der Lauf nennt ihn."""
        self.seed()
        seen = []
        real = sync._steam

        def spy(*a):
            seen.append(store.load_json("sync.json", {}))
            return real(*a)
        sync._steam = spy
        sources.fetch = FakeNet({})
        try:
            sync.run()
        finally:
            sync._steam = real
        self.assertTrue(seen and seen[0].get("partial"))
        self.assertNotIn("partial", store.load_json("sync.json", {}))
        # unterbrochen: Datei mit partial und ohne Ende
        at = datetime.now(timezone.utc)
        store.save_json("sync.json", {"started": (at - timedelta(minutes=40)).isoformat(timespec="seconds"), "partial": True,
                                      "log": ["12:00:00 Anfang"], "sources": {}, "rest": {}})
        st = sync.status()
        self.assertTrue(st["interrupted"])
        self.assertTrue(sync.due(at=at))
        store.save_json("sync.json", {"started": (at - timedelta(minutes=10)).isoformat(timespec="seconds"), "partial": True})
        self.assertFalse(sync.due(at=at))
        sync.run()
        self.assertIn("unterbrochen", "\n".join(sync.status()["log"]))

    def test_diag_nicht_neben_abgleich(self):
        """Der Verbindungstest startet nicht neben einem Abgleich und umgekehrt; ruhende Server fragt er nicht."""
        self.assertTrue(sync._running.acquire(blocking=False))
        try:
            self.assertEqual(sync.diagnose(), [sync.BUSY_LINE])
        finally:
            sync._running.release()
        self.assertTrue(sync._diag.acquire(blocking=False))
        try:
            self.assertFalse(sync.run())
            self.assertFalse(sync.start())
        finally:
            sync._diag.release()
        calls = []
        sources.request = lambda url, **kw: calls.append(url) or {"url": url, "status": 404, "text": "", "enc": "", "server": "", "error": ""}
        ruhe.block("https://queststoredb.com/", "test")
        lines = sync.diagnose()
        self.assertFalse(any("queststoredb.com" in u for u in calls))
        self.assertTrue(any("queststoredb.com ruht" in x for x in lines))
        # 429 im Test: der Server ruht danach auch für den Abgleich
        sources.request = lambda url, **kw: {"url": url, "status": 429 if "steampowered" in url else 404, "text": "", "enc": "", "server": "", "error": ""}
        sync.diagnose()
        self.assertTrue(ruhe.until("https://store.steampowered.com/"))

    def test_einstellungen_gleichzeitig(self):
        """Zwei Änderungen zugleich verlieren nichts (save_settings unter dem Schloss)."""
        def one(i):
            sync.save_settings({"hours": 2 + i % 3} if i % 2 else {"auto": bool(i % 4)})
        def other(i):
            sync.save_settings({"sharenite": "https://www.sharenite.link/profiles/beispiel/games"})
        ts = [threading.Thread(target=(one if i % 2 else other), args=(i,)) for i in range(40)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        s = sync.load_settings()
        self.assertTrue(s["sharenite"].endswith("/beispiel/games"))

    def test_geheimnisse_an_einer_stelle(self):
        self.assertEqual(set(sync.SECRETS), {k for keys in sync.SECRET_FLAGS.values() for k in keys})
        sync.save_settings({"gg_key": "geheim-erfunden-1234567890", "nexus_key": "A" * 30})
        v = server.settings_view()
        self.assertFalse(set(sync.SECRETS) & set(v))
        self.assertTrue(v["gg_key_set"] and v["nexus_set"] and not v["igdb_set"])
        self.assertNotIn("geheim-erfunden", json.dumps(v))

    def test_endliche_zahlen(self):
        with self.assertRaises(ValueError):
            sicherung.loads('{"a": NaN}')
        with self.assertRaises(ValueError):
            sicherung.loads('{"a": -Infinity}')
        store.save_json("x.json", {"a": float("nan"), "b": [1.5, float("inf")], "c": 2})
        self.assertEqual(store.load_json("x.json", {}), {"a": None, "b": [1.5, None], "c": 2})

    def test_sicherung_und_test(self):
        d = self.seed()
        d["marks"]["pc:erfunden"] = {"fav": True}
        store.save_data(d)
        store.save_json(collection.FILE, {"games": {"pc:erfunden": {"name": "Erfundenes Spiel", "system": "PC"}}, "at": "", "n": 1})
        info = sicherung.make("hand")
        self.assertEqual((info["titles"], info["marks"], info["games"]), (len(d["titles"]), 1, 1))
        self.assertIsNone(sicherung.daily())                # eben gesichert
        for i in range(sicherung.KEEP + 3):
            name = f"vr-navigator-20260101-0000{i:02d}-taeglich.json.gz"
            with open(os.path.join(sicherung.folder(), name), "wb") as f:
                f.write(gzip.compress(b"{}"))
        sicherung.make("hand")
        self.assertEqual(len(sicherung.files()), sicherung.KEEP)
        before = {n: os.path.getmtime(os.path.join(store.DATA_DIR, n)) for n in ("data.json", collection.FILE)}
        res = sicherung.check()
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["counts"]["games"], 1)
        self.assertEqual(before, {n: os.path.getmtime(os.path.join(store.DATA_DIR, n)) for n in before})
        self.assertEqual(sicherung.state()["check"]["ok"], True)
        self.assertFalse(sicherung.check_due())
        bad = sicherung.check(sicherung.files()[-1]["file"])     # eine leere, alte Datei: Test schlägt fehl
        self.assertFalse(bad["ok"])
        self.assertTrue(bad["error"])

    def test_wiederherstellen_feldweise(self):
        d = self.seed()
        d["marks"]["pc:a"] = {"s": "done"}
        d["not_same"] = [["a", "b"]]
        store.save_data(d)
        store.save_json(collection.FILE, {"games": {"pc:a": {"name": "Alpha", "system": "PC"}}, "at": "x", "n": 1, "extra": 1})
        backup = {"version": "0.9.0", "data": {"titles": {"t1": {"name": "Nur einer"}}, "marks": "kaputt"},
                  "collection": {"games": {"pc:b": {"name": "Beta"}, "pc:c": {"name": ""}}}}
        rep = sicherung.restore(backup, dry=True)
        self.assertEqual((rep["data"]["titles"], rep["data"]["skipped"]), (1, ["marks"]))
        self.assertIn("not_same", rep["data"]["kept"])
        self.assertEqual((rep["collection"]["n"], rep["collection"]["dropped"]), (1, 1))
        self.assertEqual(rep["pcwish"]["take"], False)
        self.assertEqual(len(store.load_data()["titles"]), len(d["titles"]))      # Vorschau ändert nichts
        rep = sicherung.restore(backup, dry=False)
        now = store.load_data()
        self.assertEqual(list(now["titles"]), ["t1"])
        self.assertEqual(now["marks"], {"pc:a": {"s": "done"}})         # falsche Form: bleibt
        self.assertEqual(now["not_same"], [["a", "b"]])                  # nicht in der Sicherung: bleibt
        col = store.load_json(collection.FILE, {})
        self.assertEqual((list(col["games"]), col["n"], col["extra"]), (["pc:b"], 1, 1))
        old = sicherung.read(rep["before"])                             # vorher gesichert
        self.assertEqual(len(old["data"]["titles"]), len(d["titles"]))
        with self.assertRaises(ValueError):
            sicherung.restore({"data": {"titles": {"a": {"name": "x", "p": float("nan")}}}}, dry=True)

    def test_healthz_und_wartung(self):
        self.assertEqual(betrieb.gesund(), (True, ""))
        self.seed()
        server.wartung(once=True)
        self.assertEqual(len(sicherung.files()), 1)
        self.assertTrue(sicherung.state()["check"]["ok"])
        server.wartung(once=True)                       # am selben Tag keine zweite
        self.assertEqual(len(sicherung.files()), 1)


class TestEingaben(unittest.TestCase):
    """0.11.0 (V-2): Nutzereingaben der Sammlung in eingaben.json. Umzug mit Sicherung und Prüfung, nur die kleine
    Datei bei einer Entscheidung, Importe und Abgleiche löschen nichts Eigenes mehr. Alles mit erfundenen Spielen."""

    def setUp(self):
        store.DATA_DIR = tempfile.mkdtemp()

    def old_collection(self, n=300):
        """Sammlung im Stand vor 0.11.0: Nutzerfelder stehen in collection.json."""
        games = {}
        for i in range(n):
            k = f"retro:gba:erfunden {i}" if i % 2 else f"steam:{3100000 + i}"
            g = {"name": f"Erfundenes Spiel {i}", "system": "GBA" if i % 2 else "PC", "genres": ["Puzzle"], "mp": [], "players": 1}
            if i % 2:
                g["src"] = "retro"
            if i % 7 == 0:
                g["de_ign"] = "2026-11-01"
            if i % 11 == 0:
                g["own_ok"] = ["genre:x"]
            if i % 13 == 0:
                g["near_no"] = f"erfunden {i} beta"
            if i % 5 == 0 and not i % 2:
                g["r_vrmod"] = {"st": "ja", "mods": [{"name": "Erfundener Mod", "url": "https://example.com/mod"}], "at": "2026-11-20"}
            games[k] = g
        col = {"games": games, "at": "2026-11-01", "n": n}
        with open(os.path.join(store.DATA_DIR, collection.FILE), "w", encoding="utf-8") as f:
            json.dump(col, f)
        return col

    def test_umzug(self):
        old = self.old_collection()
        path = os.path.join(store.DATA_DIR, collection.FILE)
        with open(path, "rb") as f:
            raw_before = f.read()
        col = store.load_json(collection.FILE, collection.EMPTY)
        want = eingaben.extract(old)
        self.assertGreater(len(want), 50)
        # zusammengeführt wie vorher
        self.assertEqual(eingaben.extract(col), want)
        got = eingaben.raw()
        self.assertEqual(got["games"], want)
        self.assertEqual((got["migrated"]["games"], got["migrated"]["fields"]), (len(want), sum(len(e) for e in want.values())))
        self.assertTrue(got["migrated"]["backup"].endswith("-vor-umbau.json.gz"))
        self.assertEqual(eingaben.extract(sicherung.read(got["migrated"]["backup"])["collection"]), want)   # Sicherung vorher vollständig
        with open(path, "rb") as f:
            self.assertEqual(f.read(), raw_before)                  # collection.json unverändert
        # wiederholbar: kein zweiter Umzug, keine zweite Sicherung
        n = len(sicherung.files())
        store.load_json(collection.FILE, collection.EMPTY)
        self.assertTrue(eingaben.migrate())
        self.assertEqual((len(sicherung.files()), eingaben.raw()["migrated"]), (n, got["migrated"]))

    def test_umzug_misslingt(self):
        """Stimmt die geschriebene Datei nicht, gilt sie nicht: die Sammlung arbeitet weiter mit ihren eigenen Feldern."""
        old = self.old_collection(40)
        real = store._save

        def broken(name, obj):
            if name == eingaben.FILE:
                obj = dict(obj, games={})          # geht beim Schreiben verloren
            return real(name, obj)
        store._save = broken
        try:
            col = store.load_json(collection.FILE, collection.EMPTY)
        finally:
            store._save = real
        self.assertFalse(eingaben.exists())
        self.assertEqual(eingaben.extract(col), eingaben.extract(old))
        col = store.load_json(collection.FILE, collection.EMPTY)       # beim nächsten Lesen klappt es
        self.assertTrue(eingaben.exists())
        self.assertEqual(eingaben.extract(col), eingaben.extract(old))

    def test_entscheidung_schreibt_nur_die_kleine_datei(self):
        self.old_collection(20)
        store.load_json(collection.FILE, collection.EMPTY)              # Umzug
        path = os.path.join(store.DATA_DIR, collection.FILE)
        st = os.stat(path).st_mtime_ns
        col = store.load_json(collection.FILE, collection.EMPTY)
        key = "retro:gba:erfunden 1"
        col["games"][key]["de"] = {"st": "missing", "alt": "x"}
        retro.settle_de(col, [key], True)
        eingaben.save(col, [key])
        self.assertEqual(os.stat(path).st_mtime_ns, st)
        self.assertTrue(store.load_json(collection.FILE, collection.EMPTY)["games"][key]["de_ign"])
        retro.settle_de(col, [key], False)                              # zurückgenommen
        eingaben.save(col, [key])
        self.assertNotIn("de_ign", store.load_json(collection.FILE, collection.EMPTY)["games"][key])
        self.assertNotIn(key, eingaben.raw()["games"])

    def test_import_behaelt_recherchen(self):
        """Befund der Bestandsaufnahme: ein neuer Playnite-Export löschte r_wheel und r_vrmod. Jetzt nicht mehr."""
        col = json.loads(json.dumps(collection.EMPTY))
        pn(col, collection.parse(COLLECTION))
        store.save_json(collection.FILE, col)
        col = store.load_json(collection.FILE, collection.EMPTY)
        k = next(iter(col["games"]))
        col["games"][k]["r_vrmod"] = {"st": "ja", "at": "2026-11-20"}
        eingaben.save(col, [k])
        col = store.load_json(collection.FILE, collection.EMPTY)
        pn(col, collection.parse(COLLECTION))          # neuer Export
        store.save_json(collection.FILE, col)
        self.assertEqual(store.load_json(collection.FILE, collection.EMPTY)["games"][k]["r_vrmod"]["st"], "ja")
        # ein Spiel verschwindet und kommt wieder: die Entscheidung gilt wieder
        col = store.load_json(collection.FILE, collection.EMPTY)
        gone = col["games"].pop(k)
        store.save_json(collection.FILE, col)
        self.assertIn(k, eingaben.raw()["games"])
        col["games"][k] = {key: v for key, v in gone.items() if key not in eingaben.FIELDS}
        store.save_json(collection.FILE, col)
        self.assertEqual(store.load_json(collection.FILE, collection.EMPTY)["games"][k]["r_vrmod"]["st"], "ja")

    def test_alte_kopien_gelten_nicht_und_rueckschritt(self):
        """collection.json trägt die Nutzerfelder weiter (für einen Rückschritt auf 0.10.x), maßgeblich ist eingaben.json."""
        self.old_collection(10)
        store.load_json(collection.FILE, collection.EMPTY)
        key = "steam:3100000"
        eingaben.replace({})                                            # alles zurückgenommen
        self.assertNotIn("de_ign", store.load_json(collection.FILE, collection.EMPTY)["games"][key])
        self.assertIn("de_ign", store.load_raw(collection.FILE, {})["games"][key])      # alte Kopie liegt noch
        col = store.load_json(collection.FILE, collection.EMPTY)
        store.save_json(collection.FILE, col)                           # nächstes Speichern bringt sie auf Stand
        self.assertNotIn("de_ign", store.load_raw(collection.FILE, {})["games"][key])
        eingaben.replace({key: {"de_ign": "2026-11-24"}})
        store.save_json(collection.FILE, store.load_json(collection.FILE, collection.EMPTY))
        self.assertEqual(store.load_raw(collection.FILE, {})["games"][key]["de_ign"], "2026-11-24")

    def test_server_und_sicherung(self):
        """Über den Server: „DE fehlt“ ignorieren schreibt nur eingaben.json; Sicherung und Einspielen mit Nutzereingaben,
        auch aus einer Sicherung von vor 0.11.0."""
        old = self.old_collection(30)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"

        def call(path, body=None):
            req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                         method="POST" if body is not None else "GET", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        try:
            store.load_json(collection.FILE, collection.EMPTY)
            col = store.load_json(collection.FILE, collection.EMPTY)
            key = "retro:gba:erfunden 3"
            col["games"][key]["de"] = {"st": "missing", "alt": "Erfunden (Europe) (De)"}
            store.save_json(collection.FILE, col)
            st = os.stat(os.path.join(store.DATA_DIR, collection.FILE)).st_mtime_ns
            res = call("/api/retro/de", {"key": key})
            self.assertEqual(res["changed"], 1)
            self.assertEqual(os.stat(os.path.join(store.DATA_DIR, collection.FILE)).st_mtime_ns, st)
            self.assertTrue(res["rows"][key]["de"]["ign"])
            row = next(r for r in call("/api/collection")["games"] if r["key"] == key)     # Zwischenspeicher neu
            self.assertTrue(row["de"]["ign"])
            self.assertNotIn(key, [x["key"] for x in call("/api/state")["retro_de"]])
            backup = call("/api/export")
            self.assertIn(key, backup["eingaben"]["games"])
            self.assertTrue(backup["collection"]["games"][key]["de_ign"])          # für ältere Versionen
            # Sicherung von vor 0.11.0: ohne eingaben, Nutzerfelder in der Sammlung
            legacy = {"data": store.load_data(), "collection": old}
            prev = call("/api/restore", dict(legacy, dry=True))
            self.assertEqual((prev["eingaben"]["take"], prev["eingaben"]["n"]), (True, len(eingaben.extract(old))))
            call("/api/restore", legacy)
            self.assertEqual(eingaben.raw()["games"], eingaben.extract(old))
            self.assertNotIn("de_ign", store.load_json(collection.FILE, collection.EMPTY)["games"][key])
            self.assertTrue(sicherung.check()["ok"])
        finally:
            srv.shutdown()
            srv.server_close()


class TestLeistung(unittest.TestCase):
    """0.11.1 (V-3): Zeilen einzeln neu rechnen, Sammlung ohne Einzelheiten, ETag und 304, Stile und Skript mit Version.
    Mit der erfundenen Sammlung aus leistung.synthetic."""

    def setUp(self):
        store.DATA_DIR = tempfile.mkdtemp()
        server._memo.clear()
        col, data = leistung.synthetic(400)
        store.save_data(data)
        store.save_json(collection.FILE, col)

    def test_zeilen_wie_view(self):
        col, data = store.load_json(collection.FILE, collection.EMPTY), store.load_data()
        v = collection.view(col, data)
        keys = [r["key"] for r in v["games"] if r["key"] in col["games"]]
        rows = collection.rows(col, data, keys + ["gibt:es:nicht"])
        self.assertEqual(len(rows), len(keys))
        for r in v["games"]:
            if r["key"] in rows:
                self.assertEqual(rows[r["key"]], r)

    def test_entscheidung_patcht_zwischenspeicher(self):
        server.collection_view()            # der erste Abruf zieht um (eingaben.json entsteht) …
        server.collection_view()            # … deshalb gilt erst der zweite Stand
        with store.lock:
            col = store.load_json(collection.FILE, collection.EMPTY)
            before = store.stamp(*server.COL_FILES)
            de = [k for k, g in col["games"].items() if (g.get("de") or {}).get("st") == "missing"][:3]
            own = [x["key"] for x in retro.own_list(col)][:2]
            retro.settle_de(col, de, True)
            for k in own:
                retro.settle_own(col, k, take=True)
            keys = de + own
            eingaben.save(col, keys)
            rows = server.decided(col, keys, before)
        self.assertEqual(set(rows), set(keys))
        self.assertTrue(all("desc" not in r for r in rows.values()))
        hit = server._memo["colview"]
        self.assertEqual(hit[0], (store.DATA_DIR, store.stamp(*server.COL_FILES), None))     # gilt ohne neu zu rechnen
        server._memo.clear()
        self.assertEqual(hit[1], server.collection_view())              # genau wie ganz neu gerechnet
        # passt der Zwischenspeicher nicht zum Stand beim Lesen, bleibt er
        self.assertFalse(server.colview_patch({}, ("anders",)))

    def test_entscheidung_bei_pc_spiel_rechnet_ganz_neu(self):
        # ab 0.10.29 fasst die Sammlung gleichnamige PC-Spiele mehrerer Launcher zusammen (group_pc): solche Zeilen
        # tauscht decided nicht einzeln, die Oberfläche lädt dann alles neu
        server.collection_view()
        server.collection_view()
        with store.lock:
            col = store.load_json(collection.FILE, collection.EMPTY)
            before = store.stamp(*server.COL_FILES)
            pc = [k for k, g in col["games"].items() if k.startswith("steam:") and g.get("store") == "Steam"][:2]
            self.assertTrue(pc)
            for k in pc:
                col["games"][k]["r_vrmod"] = {"st": "ja", "mods": [], "at": "2026-11-24"}
            eingaben.save(col, pc)
            self.assertIsNone(server.decided(col, pc, before))
        hit = server._memo["colview"]
        self.assertNotEqual(hit[0][1], store.stamp(*server.COL_FILES))     # nicht gepatcht: der nächste Abruf rechnet neu
        v = server.collection_view()
        self.assertTrue(all(r.get("vrmod_r") for r in v["games"] if r["key"] in pc))

    def call(self, path, body=None, headers=None):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}",
                                         data=None if body is None else json.dumps(body).encode(),
                                         headers=dict({"Content-Type": "application/json"}, **(headers or {})))
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, dict(r.headers), r.read()
            except urllib.error.HTTPError as e:
                return e.code, dict(e.headers), e.read()
        finally:
            srv.shutdown()
            srv.server_close()

    def test_sammlung_schlank_mit_etag(self):
        code, h, body = self.call("/api/collection")
        c = json.loads(body)
        self.assertEqual((code, h["Cache-Control"], c["detail"]), (200, "no-cache", ["desc", "shots", "pics"]))
        self.assertFalse([r for r in c["games"] if "desc" in r])
        with_desc = [r["key"] for r in c["games"] if r.get("hd")]
        self.assertGreater(len(with_desc), 100)
        code, h2, body = self.call("/api/collection", headers={"If-None-Match": h["ETag"]})
        self.assertEqual((code, body, h2["ETag"]), (304, b"", h["ETag"]))
        got = json.loads(self.call("/api/details", {"keys": with_desc[:3] + ["gibt:es:nicht"]})[2])["games"]
        full = {r["key"]: r for r in server.collection_view()["games"]}
        self.assertEqual(got, {k: {"desc": full[k]["desc"]} for k in with_desc[:3]})
        self.assertEqual(self.call("/api/details", {"keys": "x"})[0], 400)
        code, h, body = self.call("/api/state")
        self.assertEqual(self.call("/api/state", headers={"If-None-Match": h["ETag"]})[0], 304)

    def test_antworten_ohne_umwege(self):
        """0.11.87: kleine Antworten gepackt und ohne Warten auf die Bestätigung des Browsers; Seite und Geschichte mit 304."""
        self.assertTrue(server.Handler.disable_nagle_algorithm)
        for weg in ("/", "/api/neuigkeiten"):
            code, h, body = self.call(weg)
            self.assertEqual((code, h["Cache-Control"]), (200, "no-cache"), weg)
            self.assertGreater(len(body), server.PACKEN_AB)
            code, h2, gepackt = self.call(weg, headers={"Accept-Encoding": "gzip"})
            self.assertEqual((h2["Content-Encoding"], gzip.decompress(gepackt)), ("gzip", body), weg)
            self.assertEqual(self.call(weg, headers={"If-None-Match": h["ETag"]})[::2], (304, b""), weg)
        self.assertNotIn("Content-Encoding", self.call("/healthz", headers={"Accept-Encoding": "gzip"})[1])     # passt in ein Paket

    def test_oberflaeche_mit_version(self):
        code, h, body = self.call("/")
        # ab 0.11.86 die Prüfsumme des Inhalts statt der Version: ein Update lädt nur geänderte Dateien neu
        adressen = re.findall(r'(?:src|href)="((?:js/[a-z-]+\.js|style\.css)\?v=[0-9a-f]{12})"', body.decode())
        self.assertEqual([a.split("?")[0] for a in adressen][:1], ["style.css"])
        self.assertEqual(len(adressen), 1 + len(os.listdir(os.path.join(server.STATIC, "js"))))
        self.assertEqual(h["Cache-Control"], "no-cache")
        with mock.patch.object(sources, "VERSION", "9.9.9"):
            self.assertEqual(self.call("/")[2], body)
        for a in adressen:
            code, h, raw = self.call("/" + a)
            self.assertIn("immutable", h["Cache-Control"])
            with open(os.path.join(server.STATIC, a.split("?")[0]), "rb") as f:
                self.assertEqual((code, raw), (200, f.read()))
        self.assertEqual(self.call("/js/app.js?v=0.0.1")[1]["Cache-Control"], "no-cache")     # alte Adresse: nachfragen
        self.assertEqual(self.call("/js/app.js")[1]["Cache-Control"], "no-cache")


class TestStatuskarte(unittest.TestCase):
    """0.11.2 (V-5): Statuskarte „Betrieb“ und Leistungstest im eigenen Prozess, ohne Netz, deine Daten unberührt."""

    def setUp(self):
        store.DATA_DIR = tempfile.mkdtemp()
        server._memo.clear()

    def base(self, **kw):
        v = {"data_ok": True, "has_data": True, "disk": {"free_mb": 50000}, "resting": [],
             "backup": {"last": {"at": "2026-11-24T03:00:00+00:00"}, "check": {"at": "2026-11-20T03:00:00+00:00", "ok": True}}}
        v.update(kw)
        return v

    def test_gesamtstatus(self):
        at = datetime(2026, 11, 24, 12, tzinfo=timezone.utc)
        self.assertEqual(betrieb.overall(self.base(), {}, at), ("ok", [], []))
        lvl, bad, hint = betrieb.overall(self.base(resting=[{"host": "example.org"}]),
                                         {"interrupted": True, "sources": {"qsdb": {"ok": False, "msg": "HTTPError"},
                                                                           "gg": {"ok": False, "msg": "ruht"},
                                                                           "ggwish": {"ok": False, "manual": True}}}, at)
        self.assertEqual((lvl, bad), ("hinweis", []))
        self.assertEqual(hint, ["letzter Abgleich unterbrochen, wird nachgeholt", "1 Server ruht", "Problem bei QuestStoreDB"])
        old = self.base(backup={"last": {"at": "2026-11-01T03:00:00+00:00"}, "check": {"at": "2026-11-20T03:00:00+00:00", "ok": False}},
                        disk={"free_mb": 100})
        lvl, bad, hint = betrieb.overall(old, {"error": "KeyError"}, at)
        self.assertEqual(lvl, "problem")
        self.assertEqual(bad, ["nur noch 100 MB frei", "Wiederherstellungstest fehlgeschlagen",
                               "letzte Sicherung älter als drei Tage", "letzter Abgleich abgebrochen (KeyError)"])
        # ohne Daten (neu eingerichtet): nichts zu sichern, nichts zu prüfen
        self.assertEqual(betrieb.overall(self.base(has_data=False, backup={}), {}, at)[0], "ok")
        self.assertEqual((betrieb.test_size(0), betrieb.test_size(7123), betrieb.test_size(99999)), (1000, 8000, 30000))

    def test_laeufe(self):
        st = {"started": "2026-11-24T01:00:00+00:00", "finished": "2026-11-24T01:05:00+00:00", "ok": False}
        r = sync.run_summary(st, {"qsdb": {"ok": True, "errors": 0}, "gg": {"ok": False, "msg": "ruht", "errors": 0},
                                  "steam": {"ok": True, "errors": 2}})
        self.assertEqual(r["bad"], [{"src": "gg.deals", "msg": "ruht", "errors": 0}, {"src": "Steam", "msg": "", "errors": 2}])
        store.save_json("sync.json", {"runs": [r] * 3, "sources": {}})
        v = betrieb.view(0, at=datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc))
        self.assertEqual((len(v["runs"]), v["level"], v["has_data"]), (3, "ok", False))
        with mock.patch.dict(os.environ, {"AUTO_SYNC": "1"}):       # 0.11.95: zwei Tage später steht der Abgleich
            self.assertEqual(betrieb.view(0, at=datetime(2026, 11, 26, 2, 0, tzinfo=timezone.utc))["problems"], [betrieb.STEHT])

    def test_leistungstest(self):
        store.save_json("data.json", {"titles": {"t1": {"name": "Erfunden"}}})
        before = {n: os.stat(os.path.join(store.DATA_DIR, n)).st_mtime_ns for n in os.listdir(store.DATA_DIR)}
        # nie während eines Abgleichs
        sync._running.acquire()
        try:
            with self.assertRaises(ValueError):
                betrieb.start_test(10)
        finally:
            sync._running.release()
        betrieb.start_test(10)
        self.assertTrue(sync.leistung_running.is_set())
        with self.assertRaises(ValueError):
            betrieb.start_test(10)              # läuft schon
        for _ in range(600):
            if not betrieb.test_running():
                break
            time.sleep(0.1)
        res = betrieb.results()
        self.assertEqual(len(res), 1, res)
        self.assertTrue(res[0]["ok"], res[0])
        self.assertEqual((res[0]["n"], res[0]["version"]), (1000, sources.VERSION))
        self.assertGreater(res[0]["decision_write_s"], 0)
        self.assertFalse(sync.leistung_running.is_set())
        # deine Dateien unverändert, neu ist nur das Ergebnis
        after = {n: os.stat(os.path.join(store.DATA_DIR, n)).st_mtime_ns for n in os.listdir(store.DATA_DIR)}
        self.assertEqual({n: t for n, t in after.items() if n != betrieb.FILE}, before)
        with self.assertRaises(RuntimeError):
            leistung._no_net("https://example.org/")

    def test_schnittstelle(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            with urllib.request.urlopen(base + "/api/betrieb") as r:
                v = json.loads(r.read())
            self.assertEqual((v["version"], v["leistung"]["running"]), (sources.VERSION, False))
            sync._running.acquire()
            try:
                req = urllib.request.Request(base + "/api/leistung", data=b"{}", headers={"Content-Type": "application/json"})
                with self.assertRaises(urllib.error.HTTPError) as e:
                    urllib.request.urlopen(req)
                self.assertEqual(e.exception.code, 400)
            finally:
                sync._running.release()
        finally:
            srv.shutdown()
            srv.server_close()


class TestDoku(unittest.TestCase):
    """0.11.3: README knapp, je Version ein Eintrag in docs/neu.md; Fehler beim Vorrechnen nicht mehr still."""

    def test_readme_und_neu(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertLess(readme.count("\n"), 250, "README bleibt knapp, Einzelheiten nach docs/")
        self.assertIn(f"Stand {sources.VERSION}", readme)
        for link in re.findall(r"\]\((docs/[a-z-]+\.md)\)", readme):
            self.assertTrue(os.path.isfile(os.path.join(root, link)), link)
        with open(os.path.join(root, "docs", "neu.md"), encoding="utf-8") as f:
            self.assertIn(f"\n## {sources.VERSION}\n", f.read())

    def test_vorrechnen_meldet_fehler(self):
        store.DATA_DIR = tempfile.mkdtemp()
        old = server.collection_body
        server.collection_body = lambda: 1 / 0
        err = io.StringIO()
        try:
            with unittest.mock.patch("sys.stderr", err):
                server._warm(once=True)
        finally:
            server.collection_body = old
        self.assertIn("Vorrechnen der Ansichten", err.getvalue())
        self.assertIn("ZeroDivisionError", err.getvalue())


class TestRepo(unittest.TestCase):
    """0.11.0: Das Repository ist öffentlich. Vor jedem Push (und in CI) prüfen, dass keine Arbeitsdateien, Daten,
    Protokolle oder Geheimnisse darin stehen. Ersetzt nicht das Lesen des eigenen Diffs (Namen findet kein Muster)."""
    ROOT = {".dockerignore", ".github", ".gitignore", "CLAUDE.md", "Dockerfile", "README.md", "ROADMAP.md", "app",
            "docker-compose.yml", "docs", "tests"}
    BAD_PATH = re.compile(r"(^|/)(data|sicherungen|__pycache__)/|\.(log|tmp|bak|gz|zip|sqlite3?|db|pyc)$|\.kaputt-|"
                          r"(^|/)\.env|sicherung.*\.json$|(^|/)(settings|sync|ruhe|history|pcwish|collection)\.json$")
    # Muster für Privates und Geheimnisse; erfundene Beispiele der Tests stehen in ALLOW
    BAD_TEXT = re.compile(r"profiles/[0-9]{10,}|share/[A-Za-z0-9-]{10,}|spreadsheets/d/|192\.168\.|\b10\.\d+\.\d+\.\d+|"
                          r"\b172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|@[a-z0-9-]+\.(de|com|net|org)\b|ghp_[A-Za-z0-9]{20,}|"
                          r"github_pat_|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|\b[0-9A-Fa-f]{32}\b|"
                          # 0.11.31: Links zu Claude-Sitzungen, -Projekten und -Chats (Entscheidung 16.12.2026)
                          r"claude\.ai/(?:code/session_|project/|chat/)[A-Za-z0-9]")
    ALLOW = ("profiles/765611900000000", "share/AbCdEf", "user:pw@example.com", "10.0.0.5", "0123456789abcdef0123456789abcdef",
             "share/[A-Za-z0-9-]{10,}", "share/Neu1", "@example.org", "@example.com", "spreadsheets/d/|", "github_pat_|")

    def files(self):
        import shutil
        import subprocess
        root = os.path.join(os.path.dirname(__file__), "..")
        if not shutil.which("git") or not os.path.isdir(os.path.join(root, ".git")):
            self.skipTest("kein Git-Arbeitsbaum")
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True, text=True)
        return root, [x for x in out.stdout.splitlines() if x]

    def test_dateien(self):
        root, names = self.files()
        self.assertEqual(sorted({n.split("/")[0] for n in names} - self.ROOT), [], "unerwartete Datei im Wurzelverzeichnis")
        self.assertEqual([n for n in names if self.BAD_PATH.search(n)], [], "Daten, Protokolle oder Arbeitsdateien im Repository")

    def test_inhalt(self):
        root, names = self.files()
        hits = []
        for n in names:
            try:
                with open(os.path.join(root, n), encoding="utf-8") as f:
                    text = f.read()
            except (UnicodeDecodeError, OSError):
                continue
            for i, line in enumerate(text.splitlines(), 1):
                for m in self.BAD_TEXT.finditer(line):
                    if not any(a in line[max(0, m.start() - 20):m.end() + 20] for a in self.ALLOW):
                        hits.append(f"{n}:{i}: {m.group(0)[:40]}")
        self.assertEqual(hits, [])


from tests.gemeinsame_geraete import GemeinsameGeraete  # noqa: E402,F401


if __name__ == "__main__":
    unittest.main()
