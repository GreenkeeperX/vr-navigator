"""Besitz mit zweiter Quelle (0.10.2), ohne Netz: Was eine Quelle als gekauft meldet, bestätigt eine zweite oder
widerspricht ihr. Widersprüche stehen in „Zu erledigen“ als Meldung, ohne Frage; der Besitz bleibt, wie er ist.

- Steam: das Steam-Konto (data["steam_play"], alle Spiele des Kontos) gegen Sharenite (Laden „Steam“) und die
  gg.deals-Sammlung (Launcher „Steam“). Das Konto gilt; listet eine andere Quelle das Spiel aus Steam, das Konto aber
  nicht, ist das ein Widerspruch (Familienbibliothek, anderes Konto, erstattet oder eine falsche Steam-ID).
- Meta: die eingelesenen Meta-Käufe gegen Sharenite (Laden Oculus oder Meta) und die gg.deals-Sammlung (Launcher
  „Meta“). Nennt eine zweite Quelle das Spiel bei Meta, die Meta-Käufe aber nicht, ist das ein Widerspruch.

Sharenite und die gg.deals-Sammlung führen nicht jedes Spiel (Sharenite nur mit VR-Schlagwort), deshalb ist ihr
Fehlen kein Widerspruch, nur „eine Quelle“. VRDB und QuestStoreDB kennen keinen Besitz.

Ab 0.11.54 nennt jeder Widerspruch die Seiten, auf denen du ihn prüfst (`_links`), und „gehört mir“ (`settle`, bis 0.11.54
„geprüft“) blendet ihn aus, solange der Titel dieselbe Kennung im Laden hat (`own_seen` am Titel). Ab 0.11.55 nimmt
„gehört mir nicht“ den Besitz heraus (`own_no`).
"""
import re
import urllib.parse

from . import titles

META_SRC = re.compile(r"\b(?:oculus|meta)\b", re.I)


def _sn(data):
    """Sharenite zuletzt gelesen: {Grundform des Namens: Laden} oder None."""
    s = data.get("sharenite_seen")
    return (s.get("names") or {}) if isinstance(s, dict) else None


def _gg(data):
    """gg.deals-Sammlung zuletzt gelesen: {Grundform: {"stores": [Launcher], "slug": Spielseite}} oder None."""
    g = data.get("gg_coll")
    if not isinstance(g, dict):
        return None
    out = {}
    for it in g.get("items") or []:
        x = out.setdefault(titles.norm(it.get("name") or ""), {"stores": [], "slug": ""})
        x["stores"].extend(it.get("stores") or [])
        x["slug"] = x["slug"] or str(it.get("slug") or "")
    return out


SIDE = {"steam": "pc", "meta": "meta"}      # Laden des Widerspruchs und Seite des Besitzes am Titel


def denied(t, side):
    """„gehört mir nicht“: Eine zweite Quelle trägt den Besitz auf dieser Seite nicht wieder ein."""
    return bool((t.get("own_no") or {}).get(side))


def confirm(t, side):
    """Das Steam-Konto, ein Meta-Kauf oder du selbst sagt: gehört dir. Damit ist „gehört mir nicht“ überholt."""
    if denied(t, side):
        t["own_no"].pop(side)
        if not t["own_no"]:
            t.pop("own_no")


def _ident(t, kind):
    """Kennung des Titels in dem Laden, um den es geht."""
    return str(t.get("steam_appid" if kind == "steam" else "meta_id") or "")


def _links(t, kind, slug):
    """Wo du den Besitz prüfst: die Seite im Laden (angemeldet steht dort, ob du das Spiel hast) und immer gg.deals. Führt
    deine Sammlung dort das Spiel nicht (slug leer), trägt der Link add: Spielseite oder Suche, um es dort aufzunehmen; gg.deals
    erkennt den Besitz bei Steam nicht immer (0.11.55)."""
    out = []
    if kind == "steam":
        out.append({"label": "Steam", "url": f"https://store.steampowered.com/app/{t['steam_appid']}/"})
    elif t.get("meta_id"):
        out.append({"label": "Meta", "url": titles.meta_url(t)})
    if slug:
        out.append({"label": "gg.deals", "url": f"https://gg.deals/game/{urllib.parse.quote(slug)}/"})
    else:
        gg = str((t.get("links") or {}).get("gg") or "")
        out.append({"label": "gg.deals", "add": True, "url": gg if gg.startswith("https://gg.deals/") else
                    "https://gg.deals/search/?title=" + urllib.parse.quote_plus(t["name"])})
    return out


def settle(data, keys, mine=True):
    """Widersprüche entscheiden. mine („gehört mir“): Sie kommen nicht wieder, solange der Titel dieselbe Kennung hat; am
    Besitz ändert das nichts. Sonst („gehört mir nicht“, 0.11.55): Der Besitz dort fällt weg, und own_no hält Sharenite und
    Playnite davon ab, ihn wieder einzutragen (`denied`). Liefert die Zahl der Titel."""
    open_ = {}
    for x in check(data)["doubt"]:
        open_.setdefault(x["key"], []).append(x["kind"])
    n = 0
    for k in keys:
        kinds = open_.get(k)
        if kinds:
            t = data["titles"][k]
            if mine:
                t["own_seen"] = dict(t.get("own_seen") or {}, **{kind: _ident(t, kind) for kind in kinds})
            else:
                for side in {SIDE[kind] for kind in kinds}:
                    (t.get("owned") or {}).pop(side, None)
                    t["own_no"] = dict(t.get("own_no") or {}, **{side: titles.now_iso()})
            n += 1
    return n


def check(data):
    """Je VR-Titel, was die Quellen zum Besitz sagen. Liefert {"steam": {"both", "one"}, "meta": {...},
    "doubt": [{key, name, kind, why, links}]}."""
    sp = data.get("steam_play") or {}
    sn, gg = _sn(data), _gg(data)
    meta_read = bool((data.get("imports") or {}).get("meta"))
    out = {"steam": {"both": 0, "one": 0}, "meta": {"both": 0, "one": 0}, "doubt": [],
           "read": {"steam": bool(sp), "sharenite": sn is not None, "gg": gg is not None, "meta": meta_read}}
    for k, t in data["titles"].items():
        n = titles.norm(t["name"])
        s_src = (sn or {}).get(n)
        g = (gg or {}).get(n) or {}
        g_src, slug = g.get("stores") or [], g.get("slug") or ""
        seen = {kind for kind, ident in (t.get("own_seen") or {}).items() if ident == _ident(t, kind)}
        seen |= {kind for kind, side in SIDE.items() if denied(t, side)}
        app = str(t.get("steam_appid") or "")
        # Steam
        others = [x for x, ok in (("Sharenite", s_src == "Steam"), ("gg.deals-Sammlung", "Steam" in g_src)) if ok]
        acct = bool(sp) and app in sp
        if acct:
            out["steam"]["both" if others else "one"] += 1
        elif others and sp and app and t.get("steam_sure") and "steam" not in seen:
            out["doubt"].append({"key": k, "name": t["name"], "kind": "steam", "links": _links(t, "steam", slug),
                                 "why": f"laut {' und '.join(others)} aus Steam, im Steam-Konto nicht "
                                        "(Familienbibliothek, anderes Konto, erstattet oder falsche Steam-ID?)"})
        # Meta
        others = [x for x, ok in (("Sharenite", bool(s_src and META_SRC.search(s_src))), ("gg.deals-Sammlung", "Meta" in g_src)) if ok]
        bought = bool((t.get("owned") or {}).get("meta"))
        if bought:
            out["meta"]["both" if others else "one"] += 1
        elif others and meta_read and "meta" not in seen:
            out["doubt"].append({"key": k, "name": t["name"], "kind": "meta", "links": _links(t, "meta", slug),
                                 "why": f"laut {' und '.join(others)} bei Meta, in den Meta-Käufen nicht "
                                        "(Meta-Käufe neu lesen, Geschenk oder anderes Konto?)"})
    out["doubt"].sort(key=lambda x: (x["kind"], titles.norm(x["name"])))
    return out
