"""Playnite-Export als Abgleich (0.11.53, Entscheidung 22.12.2026), ohne Netz.

Playnite soll vor allem prüfen und nur Lücken füllen. Ein neuer Export wird deshalb mit dem vorigen verglichen (compare):
neu, umgezogen (anderer Launcher oder andere Kennung), geändert, nicht mehr enthalten. Übernehmen (merge) löscht nichts:
Was fehlt, bekommt pn_gone und steht unter „Zu erledigen“, bis du es entfernst oder behältst (settle). Fehlt ein Launcher
ganz oder zum größten Teil, war er beim Export vermutlich nicht verbunden; dann gibt es nur einen Hinweis.

Der Stand des letzten Exports liegt klein in collection.json unter „playnite“: {at, keys: {Schlüssel: [Name, Laden, System]}}.
"""
from collections import Counter

from . import collection, eingaben, titles

# Ab so vielen Spielen eines Launchers gilt „mehr als die Hälfte fehlt“ als nicht verbunden
ABSENT_MIN = 5
SHOW = 100              # so viele Namen je Liste gehen an die Oberfläche
CHANGED = (("name", "Name"), ("store", "Launcher"), ("genres", "Genres"), ("mp", "Mehrspieler"), ("players", "Spielerzahl"), ("released", "Erscheinen"))


def own(g):
    """Stammt das Spiel aus Playnite? Alle anderen Quellen setzen src."""
    return not g.get("src")


def _system(g):
    return g.get("system") or "PC"


def shot(games):
    return {k: [g["name"], g.get("store") or "", _system(g)] for k, g in games.items()}


def previous(col):
    """Der vorige Export. Vor 0.11.53 gab es ihn nicht einzeln: dann gelten die Playnite-Spiele der Sammlung, denn bis
    dahin ersetzte jeder Export den vorigen."""
    p = col.get("playnite")
    if isinstance(p, dict) and isinstance(p.get("keys"), dict):
        return p["keys"]
    return shot({k: g for k, g in (col.get("games") or {}).items() if own(g) and not g.get("pn_gone")})


def _changes(o, g):
    """Was Playnite an einem Spiel jetzt anders sagt; ein leeres Feld im Export ändert nichts."""
    return [label for f, label in CHANGED if g.get(f) and (sorted(g[f]) != sorted(o.get(f) or []) if isinstance(g[f], list) else g[f] != o.get(f))]


def compare(col, games, data=None):
    """Neuer Export gegen den vorigen, als Schlüssel: new, moved [(alt, neu)], changed [(Schlüssel, was)], gone, account
    (fehlt im Export, steht aber im Steam-Konto) und absent {Launcher: [fehlen, vorher]}. Verglichen werden nur Systeme,
    die der neue Export enthält."""
    have = col.get("games") or {}
    systems = {_system(g) for g in games.values()}
    old = {k: v for k, v in previous(col).items() if v[2] in systems}
    lost, fresh = [k for k in old if k not in games], [k for k in games if k not in old]
    ident = lambda v: (titles.norm(v[0]), v[2])
    new = shot({k: games[k] for k in fresh})
    count = Counter(map(ident, new.values()))
    lost_n = Counter(ident(old[k]) for k in lost)
    to = {ident(v): k for k, v in new.items() if count[ident(v)] == 1}
    moved = [(k, to[ident(old[k])]) for k in lost if lost_n[ident(old[k])] == 1 and ident(old[k]) in to and k in have and own(have[k])]
    gone_from, moved_to = {a for a, _ in moved}, {b for _, b in moved}
    lost = [k for k in lost if k not in gone_from]
    total, miss = Counter(v[1] for v in old.values()), Counter(old[k][1] for k in lost)
    absent = {s: [n, total[s]] for s, n in miss.items() if total[s] >= ABSENT_MIN and n * 2 > total[s]}
    account = (data or {}).get("steam_play") or {}
    lost = [k for k in lost if old[k][1] not in absent and k in have and own(have[k])]
    in_account = [k for k in lost if have[k].get("store") == "Steam" and str(have[k].get("id") or "") in account]
    changed = [(k, w) for k, g in games.items() if k in old and k in have and own(have[k]) for w in [_changes(have[k], g)] if w]
    return {"new": [k for k in fresh if k not in moved_to], "moved": moved, "changed": changed,
            "gone": [k for k in lost if k not in set(in_account)], "account": in_account, "absent": absent}


def report(col, games, diff):
    """compare für die Oberfläche: Zahlen und Namen."""
    have, prev = col.get("games") or {}, col.get("playnite") or {}
    lab = lambda g: {"name": g["name"], "store": g.get("store") or "", "sys": _system(g)}
    rows = {"new": [lab(games[k]) for k in diff["new"]],
            "moved": [dict(lab(games[b]), was=have[a].get("store") or "", same=(have[a].get("store") or "") == (games[b].get("store") or ""))
                      for a, b in diff["moved"]],
            "changed": [dict(lab(games[k]), what=w, was=have[k]["name"] if "Name" in w else "") for k, w in diff["changed"]],
            "gone": [lab(have[k]) for k in diff["gone"]], "account": [lab(have[k]) for k in diff["account"]]}
    out = {"prev": prev.get("at") or col.get("at") or "", "first": not previous(col)}
    for f, xs in rows.items():
        out[f + "_n"], out[f] = len(xs), sorted(xs, key=lambda x: titles.norm(x["name"]))[:SHOW]
    out["absent"] = [{"store": s, "n": n, "of": of} for s, (n, of) in sorted(diff["absent"].items())]
    return out


def _fill(o, g):
    """Playnites Angaben in ein vorhandenes Playnite-Spiel: Neues gilt, ein leeres Feld löscht nichts. Abgerufenes,
    Recherchen und Entscheidungen stehen in eigenen Feldern und bleiben."""
    out = dict(o)
    sure = o.get("store") and not o.get("store_guess") and o.get("store") == g.get("store")
    for f, v in g.items():
        if v not in (None, "", [], 0):
            out[f] = v
    out["store_guess"] = bool(g.get("store_guess")) and not sure
    if not g.get("playnite_solo"):              # eine Marke des Exports, keine Angabe: sie gilt, wie er sie setzt
        out.pop("playnite_solo", None)
    out.pop("pn_gone", None)
    return out


def merge(col, games, data=None):
    """Export übernehmen. Gibt den Bericht (report) zurück, dazu „moved_keys“ für eingaben.save."""
    diff = compare(col, games, data)
    rep, old = report(col, games, diff), previous(col)
    systems = {_system(g) for g in games.values()}
    have = col.setdefault("games", {})
    for k, g in games.items():
        o = have.get(k)
        if o is None:
            have[k] = g
        elif own(o):
            have[k] = _fill(o, g)
        else:                                   # bisher aus anderer Quelle bekannt, etwa dem Steam-Konto
            have[k] = dict(g, **{f: o[f] for f in (*collection.KEEP, *eingaben.FIELDS) if f in o})
    for a, b in diff["moved"]:
        collection.adopt(col, data, a, b)
    now = titles.now_iso()
    for k in diff["gone"]:
        have[k].setdefault("pn_gone", now[:10])
    # Was nicht verglichen wurde (anderes System, Launcher nicht verbunden), bleibt für das nächste Mal stehen
    keep = {k: v for k, v in old.items() if k not in games and (v[2] not in systems or v[1] in diff["absent"]) and k in have}
    col["playnite"] = {"at": now, "keys": dict(keep, **shot(games))}
    collection.drop_ps(col)
    col.update(at=now, n=len(have), src="playnite")
    return dict(rep, moved_keys=[b for _, b in diff["moved"]])


def gone_list(col, data=None):
    """Spiele, die im letzten Export fehlten, für „Zu erledigen“."""
    gg = {titles.norm(it.get("name") or "") for it in ((data or {}).get("gg_coll") or {}).get("items") or []}
    out = [{"key": k, "name": g["name"], "store": g.get("store") or "", "sys": _system(g), "at": g["pn_gone"],
            "gg": _system(g) == "PC" and titles.norm(g["name"]) in gg}
           for k, g in (col.get("games") or {}).items() if g.get("pn_gone")]
    return sorted(out, key=lambda x: titles.norm(x["name"]))


def settle(col, action, keys=None):
    """„entfernen“ (drop) oder „behalten“ (keep) für fehlende Spiele, ohne keys für alle. Gibt ihre Zahl zurück."""
    games = col.get("games") or {}
    ks = [k for k, g in games.items() if g.get("pn_gone") and (keys is None or k in keys)]
    if not ks:
        raise ValueError("Das Spiel steht nicht auf der Liste")
    for k in ks:
        if action == "drop":
            del games[k]
        else:
            games[k].pop("pn_gone", None)
    col["n"] = len(games)
    return len(ks)


def checks(col, data):
    """Prüfbericht je Launcher: letzter Export gegen das Steam-Konto (App-ID), sonst gegen deine gg.deals-Sammlung (Name).
    Nur, wo es eine zweite Quelle gibt. only: nur in Playnite, missing: nur in der anderen Quelle."""
    snap = {k: v for k, v in ((col.get("playnite") or {}).get("keys") or {}).items() if v[2] == "PC" and v[1]}
    if not snap:
        return []
    out = []

    def add(store, src, a, b):
        only, missing = sorted((a[x] for x in a if x not in b), key=titles.norm), sorted((b[x] for x in b if x not in a), key=titles.norm)
        out.append({"store": store, "src": src, "n": len(a), "other": len(b), "both": len(a) - len(only),
                    "only_n": len(only), "only": only[:SHOW], "missing_n": len(missing), "missing": missing[:SHOW]})
    account = data.get("steam_play") or {}
    gg = {}
    for it in (data.get("gg_coll") or {}).get("items") or []:
        for s in it.get("stores") or []:
            if titles.norm(it.get("name") or "") and not collection.gg_console(it.get("name")):
                gg.setdefault(s, {})[titles.same(it["name"])] = it["name"]
    names = data.get("steam_apps") or {}
    for store in sorted({v[1] for v in snap.values()}):
        mine = {k: v for k, v in snap.items() if v[1] == store}
        if store == "Steam" and account:
            add(store, "Steam-Konto", {k.split(":", 1)[1]: v[0] for k, v in mine.items()},
                {a: (v[2] if len(v) > 2 else "") or (names.get(a) or {}).get("name") or f"App {a}" for a, v in account.items()})
        elif gg.get(store):
            add(store, "gg.deals", {titles.same(v[0]): v[0] for v in mine.values()}, gg[store])
    return out
