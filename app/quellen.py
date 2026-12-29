"""Quellen im Vergleich (0.11.90), ohne Netz: Wie oft weicht eine Quelle bei einer Angabe von den anderen ab?

Gelesen werden die Angaben je Quelle, wie der Abgleich sie am Spiel ablegt, also vor dem Zusammenführen. Eine Abweichung
ist noch kein Fehler. Aussagekräftig ist „allein dagegen“: Mindestens zwei andere Quellen sind sich einig, nur diese nicht.
Der Vergleich misst nur; er ändert keine Angabe und keine Rangfolge."""
from . import collection, igdb, launchbox, titles

ANGABEN = (("mp", "Mehrspieler ja oder nein"), ("off", "Spieler an einem Gerät"), ("on", "Spieler online"), ("max", "Höchstzahl, gleich welcher Art"), ("year", "Erscheinungsjahr"))
JAHR_TOL = 1            # Fassungen je System erscheinen oft ein Jahr versetzt
MIN_BASIS, MIN_ANTEIL = 30, 15      # auffällig erst ab so vielen Spielen mit zwei einigen anderen und ab so viel Prozent allein
TIPPS = "quellen_tipps.json"    # 0.11.91: Einschätzung der Recherche je Website
IM_TOOL = ("store.steampowered.com", "steamcommunity.com", "pcgamingwiki.com", "igdb.com", "dekudeals.com", "gametdb.com", "wikidata.org",
           "de.wikipedia.org", "queststoredb.com", "vrdb.app", "gg.deals", "isthereanydeal.com", "nexusmods.com", "steamgriddb.com", "gamesdb.launchbox-app.com")
SHOW = 20               # Beispiele je Zeile


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else None


def _year(v):
    v = str(v or "")[:4]
    return int(v) if v.isdigit() and len(v) == 4 else None


def angaben(g, data=None, lbox=None):
    """{Angabe: {Quelle: Wert}} eines Spiels, nur was die Quelle wirklich nennt. Mit lbox (0.11.99, launchbox.laden) auch
    LaunchBox. Dessen Höchstzahl hat keine Art; verglichen wird sie mit der höchsten Zahl jeder anderen Quelle."""
    out = {k: {} for k, _ in ANGABEN}

    def add(src, mp=None, off=None, on=None, year=None):
        for k, v in (("mp", mp), ("off", _int(off)), ("on", _int(on)), ("year", _year(year))):
            if v is not None:
                out[k][src] = v

    if not g.get("src"):
        add("Playnite", mp=True if g.get("mp") else False if g.get("playnite_solo") else None, year=g.get("released"))
    fremd = collection.doubtful(g, data)        # die Steam-ID gehört vielleicht zu einem anderen Spiel
    st, ig, pc = ({} if fremd else g.get(k) or {} for k in ("steam", "igdb", "pcgw"))
    if st.get("ok"):
        add("Steam", mp=True if st.get("mp") else False if st.get("solo") else None, year=st.get("year"))
    if ig.get("id"):
        solo = not ig.get("foreign_modes") and any(m.casefold() == "single player" for m in ig.get("modes") or [])
        add("IGDB", mp=True if igdb.mp_kinds(ig) else False if solo else None, off=ig.get("off"), on=ig.get("on"), year=ig.get("year"))
    if pc.get("page"):
        pl = pc.get("pl") or {}
        add("PCGamingWiki", mp=True if pc.get("mp") else None, off=pl.get("couch"), on=pl.get("online"))
    d = g.get("deku") or {}
    if d.get("slug"):
        # „Offline: 1“ gilt für ein Gerät und sagt nichts über online: kein „nein“ zum Mehrspieler
        pl = {k: v[1] for k, v in (d.get("players") or {}).items() if isinstance(v, list) and len(v) == 2 and _int(v[1])}
        add("DekuDeals", mp=True if pl and max(pl.values()) > 1 else None, off=pl.get("offline"), on=pl.get("online"), year=d.get("released"))
    lr, t, w = g.get("lr") or {}, g.get("tdb") or {}, g.get("wiki") or {}
    for src, n, on, year in (("libretro", _int(lr.get("users")), None, lr.get("rel")),
                             ("GameTDB", _int(t.get("players")), t.get("online"), t.get("date")),
                             ("Wikidata", _int(w.get("players")), None, w.get("year"))):
        # Wikidata nennt eine Höchstzahl ohne Art: Sie zählt nur für ja oder nein. libretro und GameTDB zählen je Gerät
        mp = True if (n or 0) > 1 or _int(on) else False if n and src == "Wikidata" else None
        add(src, mp=mp, off=None if src == "Wikidata" else n, on=on, year=year)
    lb = launchbox.find(g, lbox, fremd) if lbox else None
    if lb:
        add(collection.LBOX, mp=True if lb["n"] > 1 else None)
        out["max"] = {src: max(out["off"].get(src, 0), out["on"].get(src, 0)) for src in {**out["off"], **out["on"]}}
        out["max"].update({collection.LBOX: lb["n"]}, **({"Wikidata": _int(w["players"])} if _int(w.get("players")) else {}))
    return out


def funde(rows, tipps=None):
    """Websites, auf denen die Recherche fehlende Spielerzahlen fand (0.11.91): n Spiele, im Tool schon abgefragt, Einschätzung.
    So zeigt sich, welche Website als neue Quelle lohnt."""
    n = {}
    for r in rows:
        p = r.get("players_r") or {}
        if p.get("v") in ("mehr", "einzel"):
            for h in titles.hosts(p.get("quellen")):
                n[h] = n.get(h, 0) + 1
    out = [{"host": h, "n": n.get(h, 0), "tool": h in IM_TOOL, **{k: v for k, v in ((tipps or {}).get(h) or {}).items() if k != "at"}}
           for h in {*n, *(tipps or {})}]
    return sorted(out, key=lambda x: (x["tool"], -x["n"], x["host"]))[:30]


GRUPPEN = ("VR", "PC ohne VR", "Konsolen und Retro")
LUECKEN = (("Genre", ("genres",)), ("Erscheinungsjahr", ("year",)), ("Spielzeit", ("hours",)), ("Wertung", ("score", "mc", "oc")),
           ("Beschreibung", ("desc",)))


def gruppe(r):
    return GRUPPEN[0] if r.get("vr") or r.get("system") == "VR" else GRUPPEN[1] if r.get("system") == "PC" else GRUPPEN[2]


def luecken(rows):
    """Wie oft fehlt eine Angabe ganz (0.11.92)? groups: {Gruppe: Spiele}, rows: je Angabe die Zahl je Gruppe. Ohne die
    Switch-Spiele, die der eShopKompass führt."""
    n, fehlt = {}, {label: {} for label, _ in LUECKEN}
    for r in rows:
        if r.get("kv"):
            continue
        k = gruppe(r)
        n[k] = n.get(k, 0) + 1
        for label, fields in LUECKEN:
            if all(r.get(f) in (None, "", []) for f in fields):
                fehlt[label][k] = fehlt[label].get(k, 0) + 1
    groups = [[k, n[k]] for k in GRUPPEN if k in n]
    return {"groups": groups, "rows": [[label, [fehlt[label].get(k, 0) for k, _ in groups]] for label, _ in LUECKEN]}


def ohne_zahl(rows):
    """Wie viele Mehrspieler-Spiele der Sammlung haben keine Spielerzahl (0.11.92)? Je Gruppe: mp Mehrspieler, ohne gar keine
    Zahl, unklar davon schon ohne Ergebnis recherchiert (ab 0.11.93), online mit Online-Modus, dessen
    Zahl fehlt (auch wenn es eine für ein Gerät gibt). Ohne die Switch-Spiele, die der eShopKompass führt."""
    z = {k: {"k": k, "mp": 0, "ohne": 0, "unklar": 0, "online": 0} for k in GRUPPEN}
    for r in rows:
        if r.get("kv") or not r.get("mp"):
            continue
        e = z[gruppe(r)]
        e["mp"] += 1
        e["online"] += "online" in r["mp"] and "online" not in (r.get("plm") or {})
        if not r.get("players"):
            e["ohne"] += 1
            e["unklar"] += (r.get("players_r") or {}).get("v") == "unklar"
    return [e for e in z.values() if e["mp"]]


def _gleich(k, a, b):
    return abs(a - b) <= JAHR_TOL if k == "year" else a == b


def vergleich(games, data=None, lbox=None):
    """Je Angabe und Quelle: n verglichen (mindestens eine andere Quelle nennt sie), ab weicht von mindestens einer ab,
    basis mindestens zwei andere sind sich einig, allein steht dabei gegen sie, pct Anteil daran, auf (auffällig), names."""
    z = {}
    for g in games.values():
        if g.get("src") == collection.ESHOP:
            continue                    # der eShopKompass vergleicht DekuDeals und Nintendo selbst
        for k, vals in angaben(g, data, lbox).items():
            for src, v in vals.items():
                rest = [x for s, x in vals.items() if s != src]
                if not rest:
                    continue
                e = z.setdefault((k, src), {"n": 0, "ab": 0, "basis": 0, "allein": 0, "names": []})
                e["n"] += 1
                e["ab"] += not all(_gleich(k, v, x) for x in rest)
                if len(rest) > 1 and all(_gleich(k, a, b) for a in rest for b in rest):
                    e["basis"] += 1
                    if not any(_gleich(k, v, x) for x in rest):
                        e["allein"] += 1
                        e["names"].append(g.get("name") or "")
    out = []
    for k, label in ANGABEN:
        rows = []
        for (f, src), e in z.items():
            if f == k:
                pct = round(100 * e["allein"] / e["basis"]) if e["basis"] else None
                rows.append(dict(e, src=src, pct=pct, names=sorted(e["names"], key=str.casefold)[:SHOW],
                                 auf=e["basis"] >= MIN_BASIS and 100 * e["allein"] >= MIN_ANTEIL * e["basis"]))
        if rows:
            out.append({"k": k, "label": label, "rows": sorted(rows, key=lambda r: (-(r["pct"] or 0), -r["n"], r["src"]))})
    return out
