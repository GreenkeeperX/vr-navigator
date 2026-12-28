"""Aufträge zu den Listen unter „Zu erledigen“ (ab 0.10.24), ohne Netz.

Je Liste, bei der eine Recherche helfen kann, ein Auftrag als Text zum Einfügen in eine Claude-Routine
oder einen Chat (`task`), wie bei den Meinungen. Die Antwort ist eine JSON-Datei mit derselben Kennung
je Eintrag; sie kommt über Einlesen zurück, erst als Vorschau (`apply` mit dry), dann übernommen. Was
nicht mehr offen ist oder keine erlaubte Antwort trägt, bleibt liegen und steht in der Vorschau.

Listen: meta (Ohne Meta-ID), steam (Steam-ID prüfen), pcid (PC-Wunsch: Steam-ID), sug (Derselbe
Titel?), near (Retro: ähnlicher Name), own (Retro: Genre weicht von deiner Liste ab); ab 0.10.26 wheel (Sim-Racing:
Lenkrad) und vrmod (VR-Mods) für Spiele der Sammlung; ab 0.11.5 uevr (Qualität der UEVR-Profile laut UEVR Hub); ab 0.11.52
steamcol (vermutete Steam-IDs der Sammlung), ab 0.11.91 players (Spielerzahl je Art, dazu Websites als neue Quellen, `tipps`) und f2vr (ähnliche Namen zu VR-Ports und Profilen). Fehlende Genres sind seit
0.11.56 kein Auftrag mehr (Entscheidung 22.12.2026): Sie kommen nur aus Quellen, die das Tool selbst abruft.

Folge-Recherchen (0.11.52): Kommt ein Spiel wieder, steht unter „bisher“, was die letzte Recherche ergab. Der Auftrag prüft
dann dieses Ergebnis, statt von vorn zu beginnen (before, REVIEW).

UEVR (0.11.5): Der UEVR Hub sagt nur, dass es Profile gibt (Zahl, Schlagwörter, Datum), nicht wie gut ein Spiel damit
läuft. uevr-profiles.com ist eine Browser-App ohne dokumentierte Schnittstelle oder Nutzungsbedingungen; das Tool fragt
sie deshalb nicht selbst ab, der Auftrag nennt sie als Quelle für die Recherche. Neu gefragt wird nach dem Alter des
Spiels (ab 0.11.50 titles.recheck_due: ein, zwei oder drei Jahre) oder sobald der Hub ein jüngeres Profil führt als die Recherche."""
import json
import re

from . import quellen, titles

MARK = "vr-navigator-aufgaben"
BATCH = 50          # so viele Einträge je Auftrag
BATCHES = {"players": 30, "vrmod": 100}     # nur ein Wort oder wenige je Spiel, dafür viele Spiele (0.10.26)
UEVR_V = ("gut", "spielbar", "schlecht")
UEVR_CTL = ("6dof", "3dof", "gamepad")
UEVR_LABEL = {"6dof": "6DOF", "3dof": "3DOF", "gamepad": "Gamepad"}
_URL = re.compile(r"^https://\S+$")

TITLES = {"meta": "Ohne Meta-ID", "steam": "Steam-ID prüfen", "pcid": "PC-Wunsch: Steam-ID",
          "sug": "Derselbe Titel?", "near": "Retro: ähnlicher Name", "own": "Retro: Genre weicht von deiner Liste ab",
          "wheel": "Sim-Racing: Lenkrad prüfen", "vrmod": "VR-Mods prüfen", "uevr": "UEVR: Qualität prüfen",
          "steamcol": "Steam-ID der Sammlung", "f2vr": "VR per Mod: ähnlicher Name",
          "pcver": "Steam-Fassung finden", "players": "Spielerzahl prüfen"}

# Absätze je in einer Zeile, wie beim Meinungs-Auftrag (0.10.19)
INTRO = ("Hilf mir, offene Punkte in meinem Spiele-Verzeichnis zu klären. Prüfe jeden Eintrag einzeln anhand von "
         "Store-Seiten und Datenbanken. Nichts erfinden: was sich nicht belegen lässt, lässt du weg oder schreibst "
         "„unklar“ als Antwort.")
ASK = {
    "meta": ("Finde für jeden VR-Titel die Fassung im Meta Store (Quest). Die Meta-ID ist die lange Zahl in der Adresse "
             "meta.com/experiences/…/<Meta-ID>; nachsehen kannst du bei meta.com, vrdb.app oder queststoredb.com. "
             "Steht unter „angeboten“ etwas, prüfe das zuerst. Bei einem Bundle nenne unter „enthalten“ die Spiele darin mit ihrer Meta-ID. Gibt es das Spiel nicht "
             "für die Quest, antworte „keine“ und sag im Grund, was es stattdessen ist. Hat es nirgends eine VR-Fassung, auch "
             "nicht am PC, antworte „kein VR“; dann verlässt es meine VR-Liste.",
             "die Meta-ID als Zahl, „keine“, „kein VR“ oder „unklar“"),
    "steam": ("Prüfe für jeden VR-Titel, ob die genannte Steam-App die VR-Fassung genau dieses Spiels ist "
              "(store.steampowered.com/app/<ID>, steamdb.info). Vergleiche mit „meta_seite“, der Seite im Meta Store: Studio, "
              "Beschreibung, Erscheinen und ob es das Original oder eine Neufassung ist. Gehört sie zu einem anderen Spiel oder zur Fassung "
              "ohne VR, nenne die richtige Steam-App-ID der VR-Fassung, wenn es eine gibt.",
              "„passt“, „falsch“ (keine VR-Fassung bei Steam), die richtige Steam-App-ID als Zahl oder „unklar“"),
    "pcid": ("Für diese PC-Spiele fand die Steam-Suche keinen genau gleichen Namen. Prüfe, welche der angebotenen "
             "Steam-Apps das Spiel ist (store.steampowered.com/app/<ID>).",
             "eine der angebotenen Steam-App-IDs, „keins“ (keine davon) oder „unklar“"),
    "sug": ("Diese Paare heißen fast gleich; einer stammt aus dem Meta Store, der andere vom PC. Prüfe, ob es "
            "dasselbe Spiel ist (nur eine andere Schreibweise oder Fassung im anderen Laden) oder zwei "
            "verschiedene Spiele. Bei „dasselbe“ nenne unter „behalten“ den Namen, der das Spiel am besten trifft.",
            "„dasselbe“, „verschieden“ oder „unklar“"),
    "near": ("Diese Retro-Spiele stehen nicht unter ihrem Namen in der No-Intro- oder Redump-Liste, dort aber ein "
             "ähnlicher Titel. Prüfe, ob es dasselbe Spiel auf demselben System ist (etwa nur eine andere "
             "Umschrift des japanischen Namens) oder ein anderes, etwa ein Nachfolger.",
             "„dasselbe“, „anderes“ oder „unklar“"),
    "own": ("Für diese Retro-Spiele nennen libretro und IGDB ein anderes Genre als meine eigene Liste. Prüfe, welches "
            "Genre das Spiel besser beschreibt (MobyGames, Wikipedia, IGDB).",
            "„liste“ (mein Genre passt), „quellen“ (das andere passt besser) oder „unklar“"),
    # 0.10.26: Spiele der Sammlung (PC)
    "wheel": ("Diese PC-Spiele tragen bei Steam Schlagwörter wie Racing oder Driving. Prüfe für genau diese Ausgabe des "
              "Spiels (Name und Jahr wie angegeben), ob man sie mit einem Lenkrad mit Force Feedback spielen kann "
              "(Direktantrieb wie Simagic oder Simucube über DirectInput), etwa laut Store-Seite, Herstellerseite, "
              "PCGamingWiki, Steam-Forum oder Tests. „ja“: Lenkrad mit echtem Force Feedback belegt. „teilweise“: Lenkrad "
              "geht, aber ohne bestätigtes Force Feedback oder nur über Umwege. „nein“: die gezielte Suche findet keine "
              "Lenkrad-Unterstützung; dann als Grund „keine Unterstützung dokumentiert“. Gamepad allein zählt nicht als "
              "Lenkrad. „unklar“ nur, wenn sich Quellen widersprechen.",
              "„ja“, „teilweise“, „nein“ oder „unklar“"),
    "vrmod": ("Diese PC-Spiele haben keine eigene VR-Fassung. Prüfe für jedes, ob es einen VR-Mod gibt, mit dem man es "
              "in VR spielen kann, etwa UEVR, Flat2VR, Luke Ross (R.E.A.L. VR) oder einen eigenen Mod (Flat2VR-Liste, "
              "PCGamingWiki, Nexus Mods, Reddit r/flatscreen2vr). vorpX allein zählt nicht. Bei „ja“ nenne unter „mod“ "
              "den Namen und im Grund, wie gut er ist (Bewegungssteuerung, Stand).",
              "„ja“, „nein“ oder „unklar“"),
    # 0.11.5: Qualität der UEVR-Profile (der UEVR Hub nennt nur, dass es welche gibt)
    "uevr": ("Für diese PC-Spiele gibt es im UEVR Hub Profile für UEVR (Universal Unreal Engine VR Mod). Ein Profil heißt "
             "nur, dass es eines gibt. Prüfe, wie gut man das Spiel mit dem besten verfügbaren Profil in VR spielen kann: "
             "uevr-profiles.com (Bewertungen und Kommentare), der UEVR Hub (uevr-profiles.github.io), Reddit r/UEVR und "
             "r/flatscreen2vr, PCGamingWiki, Videos mit Datum. „gut“: durchgehend spielbar, Bewegungssteuerung oder "
             "sauberes 6DOF, kaum Fehler. „spielbar“: geht mit Abstrichen (nur Gamepad, 3DOF, Grafikfehler, Umwege bei "
             "der Einrichtung); auch als vorsichtige Schätzung, wenn konkrete Angaben zum Profil (Kamera, Steuerung) "
             "dafür sprechen, dann sag im Grund, dass es eine Schätzung ist und wo ihre Grenzen liegen (etwa eine "
             "andere Store-Fassung). Ein Profil allein reicht nicht. „schlecht“: Abstürze, unspielbare Stellen oder nur Teile des Spiels. Nenne unter "
             "„steuerung“ 6dof, 3dof oder gamepad, unter „probleme“ kurz die wichtigsten bekannten Fehler und unter "
             "„profil“ das empfohlene Profil (Name oder Autor). Ältere Berichte als ein Jahr nur, wenn nichts Neueres da ist. „unklar“ nur, wenn sich Quellen "
             "widersprechen.",
             "„gut“, „spielbar“, „schlecht“ oder „unklar“"),
    # 0.11.52
    "steamcol": ("Diese PC-Spiele stehen mit einer Steam-App-ID in meiner Sammlung, Steam nennt unter der ID aber einen "
                 "anderen Namen. Oft wurde das Spiel umbenannt oder Steam zeigt den Namen in einer anderen Sprache. Prüfe, "
                 "ob es dasselbe Spiel ist (store.steampowered.com/app/<ID>, steamdb.info mit früheren Namen).",
                 "„passt“ (dasselbe Spiel), „falsch“ (ein anderes) oder „unklar“"),
    "f2vr": ("Für diese Spiele gibt es einen VR-Port oder ein UEVR-Profil unter einem ähnlichen Namen. Prüfe über den "
             "genannten Link, ob er zu genau diesem Spiel gehört. Achte auf Jahr, Laden und System: Original, Remake, "
             "Remaster und Nachfolger sind verschiedene Spiele; eine andere Ausgabe mit demselben Programm (etwa „Gold "
             "Edition“) ist dasselbe.",
             "„passt“, „falsch“ oder „unklar“"),
}
# 0.11.55: Wünsche aus dem Meta Store, denen wohl nur die Steam-ID fehlt
ASK["pcver"] = ("Für diese VR-Titel kenne ich die Fassung im Meta Store, bei Steam fand die Suche keinen genau gleichen Namen. "
                "Prüfe, ob es dasselbe Spiel bei Steam für PC-VR gibt, oft unter leicht anderem Namen („… VR“, „… XR“, eine "
                "andere Ausgabe; store.steampowered.com/app/<ID>, steamdb.info, Seite des Studios). Steht unter „angeboten“ "
                "etwas, prüfe das zuerst. Nicht gemeint sind Demos, Zusatzinhalte, Fassungen ohne VR, Vorgänger und Nachfolger.",
                "die Steam-App-ID als Zahl, „keine“ (keine PC-VR-Fassung bei Steam) oder „unklar“")
# 0.11.91: Widersprüche bei der Spielerzahl und Spiele, deren einzige Zahl nur für ein Gerät gilt
ASK["players"] = ("Bei diesen Mehrspieler-Spielen fehlt die Spielerzahl, die Quellen widersprechen sich, oder die einzige Zahl gilt nur für ein Gerät. "
                  "„bekannt“ sagt, was vorliegt. Finde für genau diese Ausgabe und dieses System die höchste Spielerzahl je Art und trenne "
                  "streng: „online“ (eine Partie über das Netz), „geraet“ (an einem Gerät, Splitscreen), „koop_online“ und "
                  "„koop_geraet“ (gemeinsam gegen das Spiel). Eine Zahl für ein Gerät ist keine für online, „2–4 Teams“ ist keine "
                  "Spielerzahl, und Bots zählen nicht. Gut sind Angaben des Studios, Handbuch, Store-Seite, PCGamingWiki, Co-Optimus und "
                  "Berichte aus Partien. Nenne zu jeder Zahl den Link; am besten zwei Websites, die nicht voneinander abschreiben. "
                  "Seiten mit automatisch erzeugten Texten zählen nicht als Beleg. Arten ohne belegte Zahl lässt du weg. Nur Seiten, auf "
                  "denen die Zahl wirklich steht, kommen unter „quellen“.\n\nPrüfe dabei auch, ob eine Website dabei ist, die mein "
                  "Verzeichnis künftig selbst abfragen könnte: Sie nennt solche Zahlen für viele Spiele und trennt nach Art. Trage sie "
                  "unter „quellen_tipps“ ein, mit „schnittstelle“ (dokumentierte API, Datenexport, nur Webseite oder unbekannt), "
                  "„abruf“ (was Nutzungsbedingungen und robots.txt zu automatischen Abrufen sagen) und „grund“ (wie viele der Spiele sie "
                  "abdeckt, wie verlässlich sie war). Ohne passende Website bleibt die Liste leer.",
                  "„mehrspieler“ (mit mindestens einer Zahl), „einzelspieler“ oder „unklar“")
REVIEW = ("Einträge mit „bisher“ wurden schon einmal recherchiert. Nimm dieses Ergebnis als Ausgangspunkt: Öffne zuerst die "
          "alten Quellen, prüfe, ob es noch stimmt, und suche gezielt nach dem, was sich seit „stand“ geändert hat (neue "
          "Profile, Updates, Berichte). Übernimm es nicht ungeprüft. Sag im Grund, ob es bestätigt ist oder was sich geändert "
          "hat. Findest du nichts Neues und gilt es noch, antworte wie bisher.")


def before(rec, *fields):
    """Was die letzte Recherche ergab, für den Auftrag: Tag, die genannten Felder, Grund und Quellen, ohne Leeres."""
    rec = rec or {}
    e = {"stand": str(rec.get("at") or "")[:10]}
    e.update({name: rec.get(f) for f, name in fields})
    e.update(grund=rec.get("grund"), quellen=rec.get("quellen"))
    return {k: v for k, v in e.items() if v not in (None, "", [])}


def _ausgabe(g):
    """Welche Ausgabe gemeint ist (0.11.50): Jahr und Laden, damit die Recherche nicht eine andere Fassung prüft."""
    e = {}
    if g.get("year"):
        e["jahr"] = str(g["year"])[:4]
    if g.get("store"):
        e["laden"] = g["store"]
    return e


def items(kind, data, near=None, own=None, pc_ids=None, games=None, f2near=None, steamcol=None):
    """Offene Einträge einer Liste in der Form für den Auftrag: [{id, name, …}] ohne Herkunft und Besitz. games: Zeilen
    der Sammlung (collection.view) für Lenkrad und VR-Mods."""
    if kind in ("meta", "steam"):
        out = []
        for x in titles.todo(data):
            if x["kind"] != kind:
                continue
            t = data["titles"][x["key"]]
            e = {"id": x["key"], "name": x["name"]}
            if kind == "meta":
                if t.get("steam_appid"):
                    e["steam_appid"] = t["steam_appid"]
                if titles.is_bundle(t):
                    e["bundle"] = True
                if x["cands"]:                       # 0.11.58
                    e["angeboten"] = [{"meta_id": c["meta_id"], "name": c["name"]} for c in x["cands"]]
            else:
                # 0.11.57: das Gegenstück im Meta Store, sonst ist unklar, womit die Steam-App zu vergleichen ist
                if t.get("meta_id"):
                    e["meta_id"], e["meta_seite"] = t["meta_id"], titles.meta_url(t)
                e["steam_appid"], e["hinweis"] = x["steam_appid"], x["why"]
            out.append(e)
        return out
    if kind == "pcver":
        return [dict({"id": x["key"], "name": x["name"]}, **{k: v for k, v in (
            ("meta_id", x["meta_id"]), ("angeboten", [{"steam_appid": c["appid"], "name": c["name"]} for c in x["cands"]])) if v})
            for x in titles.todo(data) if x["kind"] == "pcver"]
    if kind == "pcid":
        return [{"id": x["key"], "name": x["name"],
                 "angeboten": [{"steam_appid": x["appid"], "name": x["steam"]}] if x["kind"] == "near"
                 else [{"steam_appid": c["appid"], "name": c.get("name") or ""} for c in x["cands"]]}
                for x in pc_ids or []]
    if kind == "sug":
        return [{"id": f"{x['a']}|{x['b']}", "a": x["a_name"], "b": x["b_name"],
                 **({"seiten": [y["url"] for y in x["a_links"] + x["b_links"]]} if x["a_links"] + x["b_links"] else {})} for x in titles.suggestions(data)]
    if kind == "near":
        return [{"id": x["key"], "name": x["name"], "system": x["system"], "aehnlich": x["near"]} for x in near or []]
    if kind == "own":
        return [{"id": x["key"], "name": x["name"], "system": x["system"], "mein_genre": x["diff"][0]["own"],
                 "andere": "; ".join(d["other"] for d in x["diff"])} for x in own or []]
    if kind == "wheel":
        return [dict({"id": g["key"], "name": g["name"]}, **_ausgabe(g), schlagwoerter=", ".join(g["wheel"]["tags"]))
                for g in games or [] if g.get("system") == "PC" and g.get("wheel") and not g["wheel"]["src"]
                and not g.get("wheel_r")]
    if kind == "vrmod":
        rows = [g for g in games or [] if g.get("system") == "PC" and not g.get("retro") and not g.get("vr")
                and not g.get("vrmod") and again(g, "vrmod_r") and not g.get("f2vr") and not g.get("uevr")]   # 0.10.28: Port oder Profil schon bekannt
        # die besser bewerteten zuerst: dort lohnt ein Mod am ehesten
        rows.sort(key=lambda g: (bool(g.get("vrmod_r")), -(g.get("score") or 0), titles.norm(g["name"])))
        return [dict({"id": g["key"], "name": g["name"]}, **({"bisher": before(dict(g["vrmod_r"], v=verdict(g["vrmod_r"])), ("v", "antwort"))}
                                                             if g.get("vrmod_r") else {})) for g in rows]
    if kind == "uevr":
        rows = [g for g in games or [] if g.get("system") == "PC" and not g.get("retro") and g.get("uevr") and uevr_due(g)]
        rows.sort(key=lambda g: (-(g.get("score") or 0), titles.norm(g["name"])))
        out = []
        for g in rows:
            u = g["uevr"]
            e = dict({"id": g["key"], "name": g["name"]}, **_ausgabe(g), profile=u.get("n") or 1)
            tags = [x for x in ("6DOF" if u.get("dof") == "6dof" else "3DOF" if u.get("dof") == "3dof" else "",
                                "Motion Controls" if u.get("mc") else "") if x]
            if tags:
                e["schlagwoerter"] = ", ".join(tags)
            if u.get("date"):
                e["juengstes_profil"] = u["date"][:10]
            if g.get("uevr_r"):
                e["bisher"] = before(g["uevr_r"], ("v", "antwort"), ("ctl", "steuerung"), ("probleme", "probleme"), ("profil", "profil"))
            out.append(e)
        return out
    if kind == "players":
        # ab 0.11.93 alle Mehrspieler-Spiele ohne Zahl: violette zuerst, dann VR, PC und zuletzt Konsolen, je Gruppe die
        # besser bewerteten zuerst. So bringt schon der erste Auftrag am meisten, und der Rest kann liegen bleiben
        rows = [g for g in games or [] if g.get("mp") and not g.get("players") and not g.get("kv") and again(g, "players_r")]
        rows.sort(key=lambda g: (not g.get("pl_doubt"), quellen.GRUPPEN.index(quellen.gruppe(g)), -(g.get("score") or 0), titles.norm(g["name"])))
        out = []
        for g in rows:
            d = g.get("pl_doubt") or g.get("pl_local")
            arten = ", ".join(PL_ART[m] for m in g.get("mp") or [] if m in PL_ART) or "Mehrspieler ohne Art"
            e = dict({"id": g["key"], "name": g["name"], "system": g.get("system") or "PC"}, **_ausgabe(g),
                     bekannt=f"{arten}, ohne Zahl" + (f"; {d['src']}: {d['n']}{'' if g.get('pl_doubt') else ' an einem Gerät'}" if d else ""))
            if g.get("players_r"):
                e["bisher"] = before(dict(g["players_r"], v="unklar"), ("v", "antwort"))
            out.append(e)
        return out
    if kind == "steamcol":
        return [{k: v for k, v in (("id", x["key"]), ("name", x["name"]), ("jahr", x["year"]), ("steam_appid", x["steam_appid"]),
                                   ("name_bei_steam", x["steam"]), ("bei_steam_seit", x["steam_date"])) if v} for x in steamcol or []]
    if kind == "f2vr":
        return [{k: v for k, v in (("id", x["id"] + "|" + x["keys"][0]), ("name", x["name"]), ("system", x["system"]),
                                   ("jahr", x.get("year")), ("laden", x.get("store")),
                                   ("art", "VR-Port" if x["kind"] == "ports" else "UEVR-Profil"), ("eintrag", x["src"]),
                                   ("link", x["url"]), ("hinweis", x["why"])) if v} for x in f2near or []]
    raise ValueError("unbekannte Liste")


PL_ART = {"online": "Online", "coop": "Koop", "couch": "lokal", "split": "Splitscreen", "lan": "LAN", "mmo": "MMO"}
PL_FELD = (("online", "on", "online"), ("geraet", "off", "an einem Gerät"), ("koop_online", "coop_on", "Koop online"),
           ("koop_geraet", "coop_off", "Koop an einem Gerät"))


def tipps(text):
    """Websites, die sich laut Recherche als neue Quelle eignen (0.11.91): {Website: {schnittstelle, abruf, grund}}."""
    try:
        obj = json.loads(str(text or "").lstrip("\ufeff"))
    except ValueError:
        return {}
    out = {}
    for t in (obj.get("quellen_tipps") if isinstance(obj, dict) and isinstance(obj.get("quellen_tipps"), list) else [])[:20]:
        if isinstance(t, dict):
            u = str(t.get("seite") or "").strip()
            for h in titles.hosts([u if u.lower().startswith("https://") else "https://" + re.sub(r"^http://", "", u, flags=re.I)]):
                out[h] = {f: " ".join(str(t.get(f) or "").split())[:300] for f in ("schnittstelle", "abruf", "grund")}
    return out


def verdict(rec):
    """Antwort einer VR-Mod-Recherche in Worten."""
    return "ja" if rec.get("ok") else "unklar" if rec.get("unklar") else "nein"


def again(g, field, today=None):
    """Ist ein Spiel für VR-Mods offen? Ja ohne Recherche; war sie ohne Fund (nein, unklar), ab 0.11.52 wieder
    nach dem Alter des Spiels (titles.recheck_due), denn Mods kommen auch später dazu. Ein „ja“ bleibt."""
    r = g.get(field)
    if not r:
        return True
    lost = r.get("unklar") or (field == "vrmod_r" and r.get("ok") is False)
    return bool(lost) and titles.recheck_due(r.get("at"), g.get("rel") or g.get("year"), today)


def uevr_due(g, today=None):
    """Braucht das Spiel (Zeile der Sammlung mit uevr) eine UEVR-Recherche? Ja ohne Recherche, wenn der Hub ein jüngeres
    Profil führt als der Tag der Recherche, und nach dem Alter des Spiels (ab 0.11.50 titles.recheck_due)."""
    r = g.get("uevr_r") or {}
    at = str(r.get("at") or "")[:10]
    if not at:
        return True
    if str((g.get("uevr") or {}).get("date") or "")[:10] > at:
        return True
    return titles.recheck_due(at, g.get("rel") or g.get("released") or g.get("year"), today)


def task(kind, rows, today=None):
    """Auftrag als Text, höchstens BATCH Einträge; leer, wenn nichts offen ist."""
    rows = rows[:BATCHES.get(kind, BATCH)]
    if not rows:
        return ""
    ask, answer = ASK[kind]
    if any(r.get("bisher") for r in rows):
        ask += "\n\n" + REVIEW
    today = today or titles.now_iso()[:10]
    extra = {"meta": ', "enthalten": [{"name": "…", "meta_id": "…"}]', "sug": ', "behalten": "…"', "vrmod": ', "mod": "…"',
             "uevr": ', "steuerung": "6dof", "probleme": "…", "profil": "…"',
             "players": ', "online": 0, "geraet": 0, "koop_online": 0, "koop_geraet": 0'}.get(kind, "")
    top = ', "quellen_tipps": [{"seite": "https://…", "schnittstelle": "…", "abruf": "…", "grund": "…"}]' if kind == "players" else ""
    return f"""{INTRO}

{ask}

Einträge ({len(rows)}, Liste „{TITLES[kind]}“):
[
{",\n".join(json.dumps(r, ensure_ascii=False) for r in rows)}
]

Antworte nur mit einer JSON-Datei in diesem Aufbau; „id“ genau wie oben übernehmen:
{{"app": "{MARK}", "liste": "{kind}", "stand": "{today}", "antworten": [{{"id": "…", "name": "…", "antwort": "…", "grund": "…", "quellen": ["https://…"]{extra}}}]{top}}}

antwort: {answer}. grund: ein Satz, woran du es festmachst. quellen: nur https-Links, die du gelesen hast.{" Jeder Eintrag bekommt eine Antwort, auch „nein“ (dann reichen id und antwort): so weiß das Tool, was geprüft ist." if kind == "vrmod" else ""}{" Auch „unklar“ ist eine Antwort; dann bleibt das Spiel offen." if kind == "uevr" else ""}{" Zahlen als ganze Zahl; 0 oder weglassen heißt: nicht belegt." if kind == "players" else ""}
"""


def tasks(data, near=None, own=None, pc_ids=None, today=None, games=None, f2near=None, steamcol=None):
    """Aufträge aller Listen mit offenen Einträgen: {liste: Text}."""
    out = {}
    for kind in ASK:
        text = task(kind, items(kind, data, near, own, pc_ids, games, f2near, steamcol), today)
        if text:
            out[kind] = text
    return out


def parse(text):
    """Antwort lesen: (liste, [{id, name, antwort, grund, quellen, enthalten, behalten}])."""
    try:
        obj = json.loads(str(text or "").lstrip("﻿"))
    except ValueError:
        raise ValueError("Die Antwort ist kein gültiges JSON")
    if not isinstance(obj, dict) or obj.get("app") != MARK:
        raise ValueError("Das ist keine Antwort auf einen Auftrag aus „Zu erledigen“")
    kind = str(obj.get("liste") or "")
    if kind not in ASK:
        raise ValueError("Unbekannte Liste in der Antwort")
    out = []
    for a in obj.get("antworten") or []:
        if not isinstance(a, dict) or not str(a.get("id") or "").strip():
            continue
        inc = []
        for x in a.get("enthalten") or []:
            mid = str((x or {}).get("meta_id") or "").strip() if isinstance(x, dict) else ""
            if mid.isdigit() and 6 <= len(mid) <= 20:
                inc.append({"name": str(x.get("name") or "")[:200], "meta_id": mid})
        out.append({"id": str(a["id"]).strip()[:300], "name": str(a.get("name") or "")[:200],
                    "antwort": ", ".join(map(str, a["antwort"])) if isinstance(a.get("antwort"), list) else
                    str(a.get("antwort") if a.get("antwort") is not None else "").strip()[:80],
                    "grund": str(a.get("grund") or "").strip()[:400],
                    "quellen": [u for u in (str(q).strip() for q in a.get("quellen") or [] if isinstance(q, str)) if _URL.match(u)][:5],
                    "enthalten": inc[:40], "behalten": str(a.get("behalten") or "").strip()[:200],
                    "mod": str(a.get("mod") or "").strip()[:120],
                    # 0.11.91: Spielerzahl je Art
                    "zahlen": {f: int(a[k]) for k, f, _ in PL_FELD if str(a.get(k) or "").strip().isdecimal() and 0 < int(a[k]) <= 9999},
                    # 0.11.5: UEVR
                    "steuerung": str(a.get("steuerung") or "").strip().casefold()[:10],
                    "probleme": str(a.get("probleme") or "").strip()[:300], "profil": str(a.get("profil") or "").strip()[:120]})
    return kind, out


def _decide(kind, a, row):
    """(was, Text für die Vorschau) oder (None, warum liegen geblieben)."""
    v = a["antwort"].casefold()
    if kind == "meta" and a["enthalten"] and row.get("bundle"):
        return ("bundle", a["enthalten"]), "Bundle mit " + ", ".join(x["name"] or x["meta_id"] for x in a["enthalten"])
    if kind == "players":
        z = a["zahlen"]
        if v == "einzelspieler" and a["quellen"]:
            return ("players", "einzel"), "doch nur Einzelspieler"
        if v == "mehrspieler" and a["quellen"] and any(n > 1 for n in z.values()):
            n = len(titles.hosts(a["quellen"]))
            return ("players", "mehr"), ", ".join(f"{z[f]} {t}" for _, f, t in PL_FELD if f in z) + (
                f" (belegt durch {n} Websites)" if n > 1 else " (nur eine Website, bleibt violett)")
        if v == "unklar":
            return ("players", "unklar"), "unklar, kommt später wieder"
        if v in ("mehrspieler", "einzelspieler"):
            return None, "ohne Quelle" if not a["quellen"] else "ohne Zahl"
    if v == "unklar" and kind == "vrmod":      # 0.11.52: merken, sonst stünden sie im nächsten Auftrag wieder vorn
        return (kind, None), "unklar, kommt später wieder"
    if v in ("", "unklar"):
        return None, "unklar"
    if kind == "meta":
        if v.isdigit() and 6 <= len(v) <= 20:
            return ("meta_id", v), f"Meta-ID {v}"
        if v == "keine":
            return ("none", a["grund"]), "keine Quest-Fassung"
        if v == "kein vr":
            return ("flat", a["grund"]), "kein VR-Spiel, verlässt die VR-Liste"
    elif kind == "steam":
        if v == "passt":
            return ("ok", None), f"Steam {row['steam_appid']} passt"
        if v == "falsch":
            return ("wrong", None), f"Steam {row['steam_appid']} entfernen"
        if v.isdigit() and v != row["steam_appid"]:
            return ("other", v), f"Steam {v} statt {row['steam_appid']}"
        if v == row["steam_appid"]:
            return ("ok", None), f"Steam {v} passt"
    elif kind == "pcver":
        if v.isdigit():
            return ("id", v), f"Steam {v}"
        if v in ("keine", "keins"):
            return ("none", a["grund"]), "keine Fassung bei Steam"
    elif kind == "pcid":
        offered = [c["steam_appid"] for c in row["angeboten"]]
        if v in offered:
            return ("id", v), f"Steam {v}"
        if v in ("keins", "keine", "falsch"):
            return ("id", ""), "keine der angebotenen"
        if v.isdigit():
            return None, f"Steam {v} stand nicht zur Wahl"
    elif kind == "sug":
        if v == "dasselbe":
            keep_b = titles.norm(a["behalten"]) == titles.norm(row["b"]) and titles.norm(a["behalten"]) != titles.norm(row["a"])
            return ("same", keep_b), f"dasselbe, als „{row['b'] if keep_b else row['a']}“"
        if v == "verschieden":
            return ("diff", None), "verschieden"
    elif kind == "near":
        if v == "dasselbe":
            return ("near", True), f"dasselbe wie „{row['aehnlich']}“"
        if v == "anderes":
            return ("near", False), "anderes Spiel"
    elif kind == "wheel":
        if v in ("ja", "teilweise", "nein"):
            return ("wheel", v), {"ja": "Lenkrad mit Force Feedback", "teilweise": "Lenkrad nur teilweise", "nein": "kein Lenkrad"}[v]
    elif kind == "vrmod":
        if v == "ja":
            return ("vrmod", True), "VR per Mod" + (f": {a['mod']}" if a["mod"] else "")
        if v == "nein":
            return ("vrmod", False), "kein VR-Mod"
    elif kind == "uevr":
        if v in UEVR_V:
            ctl = a["steuerung"] if a["steuerung"] in UEVR_CTL else ""
            return ("uevr", v), "UEVR " + {"gut": "gut spielbar", "spielbar": "spielbar mit Abstrichen", "schlecht": "schlecht spielbar"}[v] + (
                f", {UEVR_LABEL[ctl]}" if ctl else "")
    elif kind in ("steamcol", "f2vr"):
        what = f"Steam {row['steam_appid']}" if kind == "steamcol" else f"„{row['eintrag']}“"
        if v in ("passt", "falsch"):
            return (kind, v == "passt"), f"{what} {'passt' if v == 'passt' else 'gehört nicht dazu'}"
    elif kind == "own":
        if v == "liste":
            return ("own", False), f"dein Genre gilt ({row['mein_genre']})"
        if v == "quellen":
            return ("own", True), "Genre der Quellen gilt"
    return None, f"Antwort „{a['antwort'][:40]}“ passt nicht zur Liste"


def _missing(kind, t, a):
    """0.11.58: Eine Antwort darf auch eine Fassung nachtragen, nach der das Tool gerade nicht fragt, weil seine Suche nichts
    fand: nur eine Kennung (Zahl) und nur, wenn der Titel dort noch keine hat."""
    field = {"meta": "meta_id", "pcver": "steam_appid"}.get(kind)
    if not field or not t or t.get(field) or t.get("contains") or not a["antwort"].isdigit():
        return None
    return {"id": a["id"], "name": t["name"]}


def apply(text, data, near=None, own=None, pc_ids=None, dry=True, act=None, games=None, f2near=None, steamcol=None):
    """Antwort auf einen Auftrag prüfen und, ohne dry, übernehmen. Was in data.json gehört (meta, steam, sug),
    trägt diese Funktion ein; die übrigen Listen (pcid, near, own, ab 0.10.26 wheel und vrmod, ab 0.11.5 uevr) gehen an
    act(kind, key, value), das der Server mit der Sammlung und der PC-Wunschliste ausführt. Liefert die Übersicht für die Vorschau."""
    kind, answers = parse(text)
    open_rows = {r["id"]: r for r in items(kind, data, near, own, pc_ids, games, f2near, steamcol)}
    entries, skipped, done = [], [], set()
    for a in answers:
        row = open_rows.get(a["id"]) or _missing(kind, data["titles"].get(a["id"]), a)
        label = a["name"] or a["id"]
        if row is None or a["id"] in done:
            skipped.append(f"{label} (nicht offen)")
            continue
        do, what = _decide(kind, a, row)
        name = row.get("name") or f"{row.get('a')} ↔ {row.get('b')}"
        if do is None:
            skipped.append(f"{name} ({what})")
            continue
        done.add(a["id"])
        entries.append({"name": name, "known": True, "what": what, "grund": a["grund"], "quellen": a["quellen"]})
        if dry:
            continue
        op, val = do
        if kind == "meta":
            t = data["titles"].get(a["id"])
            if t is None:
                continue
            if op == "meta_id":
                titles.set_ids(data, a["id"], meta_id=val)
            elif op == "bundle":
                titles.set_bundle(data, a["id"], [f"https://www.meta.com/experiences/{x['meta_id']}/" for x in val])
            elif op == "flat":
                titles.drop(data, a["id"], val or "laut Recherche kein VR-Spiel")
            else:
                titles.no_meta(t, True, val or "laut Recherche keine Quest-Fassung")
        elif kind == "steam":
            t = data["titles"].get(a["id"])
            if t is None:
                continue
            if op == "ok":
                t["steam_sure"] = t["steam_hand"] = True      # wie „passt“ von Hand
                t.pop("steam_doubt", None)
            else:
                titles.set_ids(data, a["id"], steam_appid="" if op == "wrong" else val)
                if op == "other":
                    t = data["titles"].get(a["id"]) or t
                    # Die neue ID prüft der nächste Abgleich im Steam-Store, ab 0.11.57 nur noch auf VR: Heißt die App dort
                    # anders, hat die Recherche das schon geklärt (steam_res)
                    t["steam_sure"], t["steam_res"] = False, val
        elif kind == "pcver":
            t = data["titles"].get(a["id"])
            if t is None:
                continue
            if op == "id":
                titles.set_ids(data, a["id"], steam_appid=val)
                # 0.11.58: wie bei „Steam-ID prüfen“ gilt der Name als geklärt; ob die App VR kann, prüft der nächste Abgleich
                t["steam_sure"], t["steam_res"] = False, val
            else:
                titles.no_steam(t, True, val or "laut Recherche nicht bei Steam")
        elif kind == "sug":
            ka, kb = a["id"].split("|", 1)
            if ka not in data["titles"] or kb not in data["titles"]:
                continue
            if op == "same":
                keep, gone = (kb, ka) if val else (ka, kb)
                titles.merge(data, keep, gone)
            else:
                pair = sorted([ka, kb])
                data.setdefault("not_same", [])
                if pair not in data["not_same"]:
                    data["not_same"].append(pair)
        elif kind == "players" and act:
            act(kind, a["id"], dict(a["zahlen"] if val == "mehr" else {}, v=val, grund=a["grund"], quellen=a["quellen"], at=titles.now_iso(),
                                    **({"unklar": True} if val == "unklar" else {})))
        elif kind in ("wheel", "vrmod", "uevr") and act:
            rec = {"grund": a["grund"], "quellen": a["quellen"], "at": titles.now_iso()}
            if kind == "uevr":
                rec.update(v=val, ctl=a["steuerung"] if a["steuerung"] in UEVR_CTL else "", probleme=a["probleme"], profil=a["profil"])
            else:
                rec.update({"v": val} if kind == "wheel" else {"ok": bool(val), "mod": a["mod"] if val else ""},
                           **({"unklar": True} if kind == "vrmod" and val is None else {}))
            act(kind, a["id"], rec)
        elif act:
            act(kind, a["id"], val)
    tp = tipps(text) if kind == "players" else {}
    return {"tipps": tp, "dry": dry, "n": len(entries), "new": 0, "entries": entries, "todo": kind, "what": f"Antworten zu „{TITLES[kind]}“",
            "attach": False, "skipped": skipped}
