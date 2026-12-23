"use strict";

/* Marken neben dem Namen. Crossbuy mit Herkunft: von Hand und VRDB ohne Zeichen, aus deiner
   Tabelle mit „Tabelle“, aus der Recherche violett (0.10.2, ohne „≈“). Widerspricht eine schwächere Quelle, steht
   sie violett daneben. „ohne Crossbuy“ ist eine Eigenschaft, kein Fehler: grau. */
const CB_FROM = {Hand: "von dir eingetragen", VRDB: "laut VRDB (Angabe im Meta Store)",
  Tabelle: "aus deiner Vergleichstabelle, noch nicht von VRDB bestätigt", Recherche: "aus der Recherche, nicht geprüft"};
function badges(r, compact){
  const out = [];
  // Reihenfolge ab 0.9.7: Steam (Launcher), Meta, Bundle, Crossbuy, ohne Crossbuy, SimRacing
  if(r.where === "pc" || r.where === "beide") out.push(`<span class="b" title="In Playnite (PC)">${esc(r.pc_label || "PC")}</span>`);
  if(r.where === "meta" || r.where === "beide") out.push(`<span class="b" title="Im Meta Store gekauft">Meta</span>`);
  if(r.bundle) out.push(`<span class="b" title="Paket aus mehreren Spielen">Bundle</span>`);
  // 0.10.26: die andere Fassung lohnt laut Recherche zusätzlich und ist gerade nah am Tief (nur in „Jetzt“)
  if(r.second) out.push(`<span class="b gxc" title="${esc(`Du hast das Spiel schon; laut Recherche lohnt die Fassung bei ${r.second === "meta" ? "Meta" : "Steam"} zusätzlich${r.opinion?.zweitkauf_grund ? ": " + r.opinion.zweitkauf_grund : ""}`)}">Zweitkauf ${r.second === "meta" ? "Meta" : "Steam"}</span>`);
  if(r.info?.xp?.on) out.push(xpMark(r.info.xp));
  const pk = (r.bundles || []).find(b => b.wish_save > 0);
  if(pk && !r.where) out.push(`<span class="b go" title="${esc(bundleTip(pk))}">im Paket günstiger</span>`);
  if(r.crossbuy != null){
    const s = r.crossbuy_src, mark = s === "Tabelle" ? " · Tabelle" : "", xc = s === "Recherche" ? " gxc" : "", from = CB_FROM[s] ? ` (${CB_FROM[s]})` : "";
    // In der Tabelle (0.8.22) nur „Crossbuy“; „ohne Crossbuy“ steht in den Einzelheiten
    out.push(r.crossbuy ? `<span class="b cb${xc}" title="Spricht für Meta: der Kauf gilt auch für die PC-Fassung (Rift)${from}">Crossbuy${mark}</span>`
      : compact ? "" : `<span class="b${xc}" title="Der Meta-Kauf gilt nur auf der Quest${from}">ohne Crossbuy${mark}</span>`);
    if(r.crossbuy_other) out.push(`<span class="b warn" title="Die Quellen widersprechen sich; es gilt ${esc(s)}">${esc(r.crossbuy_other)}</span>`);
  }
  if(r.steam_appid && !r.steam_sure) out.push(`<span class="b warn" title="${esc(r.steam_doubt ? "Steam-ID passt wohl nicht: " + r.steam_doubt + " (siehe Einstellungen, Zu erledigen)" : "Steam-ID nur nach dem Namen zugeordnet, das Tool prüft sie beim nächsten Abgleich")}">Steam-ID ungeprüft</span>`);
  if(r.steam_locked) out.push(lockMark());
  out.push(wheelBadge(r.wheel));
  if(!r.where) out.push(dropMark(r.drop));     // 0.8.25: Preissturz auch für VR-Wünsche
  if(!r.where) out.push(usualMark(r.usual));
  out.push(compact ? wishListShort(r) : wishListBadge(r));
  return out.filter(Boolean).join(" ");
}
// „ohne Crossbuy“ für die Einzelheiten (0.10.6), wie in badges
function cbOff(r){
  const s = r.crossbuy_src, mark = s === "Tabelle" ? " · Tabelle" : "", xc = s === "Recherche" ? " gxc" : "", from = CB_FROM[s] ? ` (${CB_FROM[s]})` : "";
  return `<span class="b${xc}" title="Der Meta-Kauf gilt nur auf der Quest${from}">ohne Crossbuy${mark}</span>`;
}
// Kurzform für die Tabelle (0.8.22); die Marke mit den Links zum Nachtragen steht in den Einzelheiten
function wishListShort(r){
  if(!r.wish || r.where || Zugang.gast()) return "";
  const miss = r.wish_missing || [];
  if(!r.wish_src?.length) return `<span class="b warn" title="Steht auf keiner Wunschliste eines Ladens; Links zum Nachtragen in den Einzelheiten">keine Liste</span>`;
  return miss.length ? `<span class="b warn" title="Fehlt auf deiner Wunschliste dort; Links zum Nachtragen in den Einzelheiten">fehlt: ${miss.map(m => m === "meta" ? "Meta" : "PC").join(", ")}</span>` : "";
}
/* Wie im eShopKompass: Steht ein Wunschtitel auf keiner Wunschliste eines Ladens, oder fehlt er
   in einem Laden, der ihn führt, sagt es eine Marke, und „+ Meta“ / „+ gg.deals“ öffnen die Seite,
   auf der du ihn mit einem Klick nachträgst. Der nächste Abgleich ordnet ihn dann selbst zu. */
const addLinks = (links, only) => (links || []).filter(l => safeUrl(l.url) && (!only || only(l))).map(l =>
  `<a class="add" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" title="Dort auf die Wunschliste setzen">+ ${esc(l.label)}</a>`).join(" ");
function wishListBadge(r){
  if(!r.wish || r.where || Zugang.gast()) return "";
  const miss = r.wish_missing || [];
  if(!r.wish_src?.length) return `<span class="b warn" title="Steht auf keiner Wunschliste eines Ladens, nur ${r.sheet ? "in deiner alten Tabelle" : "im Tool"}">auf keiner Laden-Wunschliste${r.sheet ? " · Tabelle" : ""}</span> ${addLinks(r.add_links || [])}`;
  if(!miss.length) return "";
  const names = {meta: "Meta", pc: S.settings?.steam_wish === false ? "gg.deals" : "Steam/gg.deals"};
  return `<span class="b warn" title="Den Titel gibt es dort, er steht aber nicht auf deiner Wunschliste">fehlt auf Wunschliste: ${miss.map(m => names[m]).join(", ")}</span> ${addLinks(r.add_links, l => miss.includes(l.label === "Meta" ? "meta" : "pc"))}`;
}
const linksHtml = r => `<span class="links">${r.links.filter(l => safeUrl(l.url)).map(l =>
  `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}</a>`).join("")}</span>`;

function match(r){
  const q = V.q.trim().toLowerCase();
  return !q || r.name.toLowerCase().includes(q) || r.note.toLowerCase().includes(q);
}

/* Fakten in einer Zeile, jede mit kleinem grauem Namen davor:
   Wertung je Laden auf einer Skala (Steam: Anteil positiver Rezensionen ab 50; Meta: Anteil 4 und 5
   Sterne laut VRDB, sonst Sterne × 20, violett), der bessere ab 5 Punkten Abstand grün;
   Steam-Spieler jetzt (Spitze aus eigenen Messungen), letztes Steam-Update, Meta-Version. */
const num = n => FMT.num.format(n ?? 0);
const RATE_GAP = 5;
const fact = (label, body, tip) => `<span class="fact"${tip ? ` title="${esc(tip)}"` : ""}><span class="fl">${label}</span><span class="fv">${body}</span></span>`;
function agoDays(d){
  const n = Math.round((Date.now() - new Date(d + "T12:00:00")) / 864e5);
  return n < 1 ? "heute" : n < 60 ? `vor ${n} Tagen` : n < 730 ? `vor ${Math.round(n / 30.4)} Monaten` : `vor ${Math.round(n / 365)} Jahren`;
}
function factsHtml(r){
  const out = [], m = r.rating?.meta, s = r.rating?.steam, g = r.measured || {};
  if(m || s){
    const mp = m ? m.pos ?? Math.round(m.stars * 20) : null, sp = s?.pct ?? null;
    const win = mp != null && sp != null && Math.abs(mp - sp) >= RATE_GAP ? (mp > sp ? "meta" : "steam") : "";
    // 0.10.7 (Entscheidung 02.11.2026): beide Werte immer in der Farbe der Wertung, auch der schwächere; den Abstand
    // zeigt die grüne Marke „+n“. Aus Sternen umgerechnet: violett unterstrichen
    const cell = (k, label, v, n, tip, calc) => `<span class="rate" title="${esc(tip)}">${label} <span class="gsc${calc ? " gxu" : ""}" style="--sh:${gScoreHue(v)}">${v} %</span>${n ? ` <span class="hint">(${num(n)})</span>` : ""}</span>`;
    const parts = [];
    if(m) parts.push(m.pos != null ? cell("meta", "Meta", mp, m.n, `Meta Store: Anteil 4 und 5 Sterne (laut VRDB), Schnitt ${String(m.stars).replace(".", ",")} von 5`)
      : cell("meta", "Meta", mp, m.n, `Meta Store: ${String(m.stars).replace(".", ",")} von 5 Sternen, umgerechnet × 20 (gelesen bei QuestStoreDB)`, true));
    if(s) parts.push(sp != null ? cell("steam", "Steam", sp, s.n, "Anteil positiver Steam-Rezensionen") + trendMark(s.trend)
      : `<span class="hint" title="Steam-Rezensionen; eine Wertung gibt es ab 50">Steam ${num(s.n)} Rez.</span>`);
    if(win) parts.push(`<span class="b go" title="Mindestens ${RATE_GAP} Punkte Abstand">${win === "meta" ? "Meta" : "Steam"} +${Math.abs(mp - sp)}</span>`);
    out.push(fact("Wertung", parts.join(" ")));
  }
  // Reihenfolge ab 0.9.7 (Entscheidung 01.11.2026): Wertung, Trend, Spieler, Koop, Spielzeit, Aktiv, Meta, Update
  if(s?.trend) out.push(fact("Trend", trendText(s.trend)));
  const vg = vrG(r), vk = plKinds(vg, true);
  if(vk.main) out.push(fact("Spieler", vk.main, "Je Art die höchste Zahl (IGDB, PCGamingWiki); „2+“: Zahl unbekannt; violett: nur eine Quelle"));
  if(vk.coop) out.push(fact("Koop", vk.coop, "Gemeinsam gegen das Spiel, je Art die höchste Zahl"));
  if(vg.xp) out.push(fact(xpLabel(vg.xp), xpText(vg.xp), vg.xp.on ? xpTip(vg.xp) : `Laut ${vg.xp.src} kein Crossplay`));
  if(vg.pa) out.push(fact("Spielfläche", paText(vg.pa), paTip(vg.pa)));      // 0.11.7
  if(vg.hours) out.push(fact("Spielzeit", hrs(vg.hours), "Laut IGDB"));
  if(g.players && g.players.now != null) out.push(fact("Aktiv", `${num(g.players.now)}${g.players.peak > g.players.now ? ` <span class="hint">(Spitze ${num(g.players.peak)})</span>` : ""}`,
    `Steam-Spieler gerade eben (${when(g.players.at)}); Spitze: höchster gemessener Wert seit ${day(g.players.since)}`));
  if(m?.grow) out.push(fact("Meta aktiv", `+${num(m.grow.per30)} Bewertungen je Monat`, growTip(m.grow)));
  if(g.meta_ver) out.push(fact("Meta", `v${esc(g.meta_ver.v.split("_")[0])}${g.meta_ver.since ? ` seit ${agoDays(g.meta_ver.since).replace("vor ", "")}` : ""}`,
    `Version im Meta Store laut VRDB${g.meta_ver.since ? "; das Tool sah sie zuerst am " + day(g.meta_ver.since) : ", zuerst gesehen beim ersten Abruf"}`));
  if(r.usual && !r.where) out.push(fact("Üblich", usualText(r.usual), usualTip(r.usual)));
  // Pakete (0.10.2): ein Meta-Bundle oder Crossbuy-Paket mit mehreren deiner Wünsche gegen deren Einzelpreise
  for(const b of r.bundles || []) out.push(fact("Paket", `${esc(b.name)}: ${eur(b.price)} <span class="${b.wish_save > 0 ? "g-buy" : "hint"}">statt ${eur(b.wish_sum)}</span> <span class="hint">für ${b.wished.length} Wünsche</span>`, bundleTip(b)));
  if(r.rhythm && !r.where) out.push(fact("Steam-Angebote", rhythmText(r.rhythm), rhythmTip(r.rhythm)));
  if(g.update) out.push(fact("Update", agoDays(g.update.date) + (CARE[g.update.care?.state] ? ` <span class="hint">(${CARE[g.update.care.state]})</span>` : ""), `Steam, laut Meldung des Entwicklers: ${g.update.title}`));
  return out.length ? `<div class="facts">${out.join("")}</div>` : "";
}

/* Filter für Jetzt und Wunschliste (gemeinsam, je Reiter nur die passenden) */
V.lf = {cb: false, sale: false, best: false, good: false};
const LF = [["cb", "Crossbuy", r => r.crossbuy === true],
  ["sale", "Im Angebot", r => r.pc_deal || (r.live.meta?.discount || 0) + (r.live.steam?.discount || 0) > 0],
  ["best", "Am Tief", r => ["meta", "steam", "gg"].some(s => (r.best?.[s]?.all_level ?? r.best?.[s]?.level) === "best")],
  ["good", "Gut bewertet", r => (r.rating?.score || 0) >= 85]];
const lfOk = (r, keys) => LF.every(([k, , f]) => !keys.includes(k) || !V.lf[k] || f(r));
// Sortierschlüssel, kleiner zuerst
const byRating = r => -(r.rating?.score ?? -1), byAdded = r => -(Date.parse(r.added) || 0);

/* Werkzeugzeile: Suche mit eigenem × (Esc leert sie ebenso), Sortieren als Auswahl, Filter als
   aufklappendes Menü mit Häkchen. Gewählte Filter stehen darunter als
   Marken mit ×. Menüs schließen bei einem Klick daneben (V.menu merkt, welches offen ist). */
const menuAttr = k => `data-menu="${k}"${V.menu === k ? " open" : ""}`;
/* Sortieren als Auswahl und Klick auf einen Spaltenkopf (0.10.8, wie in der Sammlung): sortiert eine Spalte, steht in
   der Auswahl „nach Spalte“; eine andere Wahl hebt die Spaltensortierung der Tabelle auf */
const sortTable = k => k === "wish" ? "vrw" : k === "pc" ? "pcw" : ({pc: "pcw", vr: "vrw", mp: "mates"})[V.nowKind] || "all";
/* 0.10.9 (Entscheidung 02.11.2026): statt „nach Spalte“ steht die Spalte selbst in der Auswahl, mit Richtung
   („Preis ▲“); gibt es dieselbe Wahl schon, ist sie gewählt */
const COL_LABEL = {title: "Name", pl: "max. Spieler", price: "Preis", meta: "Meta", steam: "PC", low: "überm Tief", art: "Art", wo: "Wo",
  sc: "Wertung", rev: "Rezensionen", genre: "Genre", hours: "Spielzeit", play: "Aktiv", year: "Jahr", upd: "Update"};
function sortOpts(sorts, cur, col, label){
  if(!col) return sorts.map(([v, l]) => `<option value="${v}"${cur === v ? " selected" : ""}>${l}</option>`).join("");
  const lab = label || col.k, arr = col.dir > 0 ? "▲" : "▼", same = sorts.find(([, l]) => l === lab);
  return (same ? "" : `<option value="" selected>${esc(lab)} ${arr}</option>`) +
    sorts.map(([v, l]) => `<option value="${v}"${same && same[0] === v ? " selected" : ""}>${l}${same && same[0] === v ? " " + arr : ""}</option>`).join("");
}
function sortSel(key, sorts, cur){
  const col = V.sorts[sortTable(key)];
  return `<label class="kind">Sortieren <select data-sort="${key}">${sortOpts(sorts, cur, col, col && COL_LABEL[col.k])}</select></label>`;
}
function listBar(o){
  const sel = sortSel(o.sortKey, o.sorts, o.sort);
  const fs = LF.filter(([k]) => o.filters.includes(k)), on = fs.filter(([k]) => V.lf[k]);
  const menu = fs.length ? `<details class="menu" ${menuAttr("lf")}><summary>Filter${on.length ? ` <span class="cnt">${on.length}</span>` : ""}</summary>
    <div class="pop">${fs.map(([k, l]) => `<label><input type="checkbox" data-lf="${k}"${V.lf[k] ? " checked" : ""}> ${l}</label>`).join("")}</div></details>` : "";
  const chips = on.length ? `<div class="chips act">${on.map(([k, l]) => `<button data-act="lf" data-v="${k}" title="Filter entfernen">${l} ×</button>`).join("")}</div>` : "";
  return `<div class="bar"><span class="sbox"><input type="search" id="q" placeholder="Titel oder Notiz suchen" aria-label="Titel oder Notiz suchen" value="${esc(V.q)}" data-in="q">${V.q ? `<button class="sx" data-act="qclear" title="Suche leeren (Esc)" aria-label="Suche leeren">×</button>` : ""}</span>
    <span class="tools">${sel}${menu}${o.extra || ""}${wViewSeg()}</span></div>${chips}`;
}
// Was der eigene Verlauf aller Spiele zeigt (0.10.0): Rabatt je Alter, Monate mit vielen Angeboten, übliche Dauer;
// in der Legende und im Preisverlauf. Alles aus S.muster, nichts davon steht fest im Code
const MON_SHORT = ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sep.", "Okt.", "Nov.", "Dez."];
function musterHtml(){
  const m = S.muster;
  if(!m || !m.sales) return "";
  const bands = m.bands.filter(b => b.pct != null).map(b => `${esc(b.label)} <b>−${b.pct} %</b>`).join(" · ");
  const peak = m.peak.length ? m.peak.map(i => MON_SHORT[i - 1]).join(", ") : "";
  return `<div class="muster"><b>Was dein Preisverlauf zeigt</b> <span class="hint">(Steam, ${num(m.games)} Spiele, ${num(m.sales)} Angebote)</span><ul>
    ${bands ? `<li>Üblicher Rabatt nach Alter des Spiels: ${bands}</li>` : ""}
    ${peak ? `<li>Viele Angebote gab es bisher im ${peak}</li>` : ""}
    ${m.days ? `<li>Ein Angebot dauert meist ${m.days} Tage</li>` : ""}</ul>
    <span class="hint">Häufungen aus der Vergangenheit, keine Vorhersage. Liegt ein laufendes Angebot deutlich unter dem Üblichen, steht neben dem Namen <span class="b usq">üblich −30 %</span>.</span></div>`;
}
/* Legende: einmal für alle Ansichten, statt Erklärtext über jeder Liste (Regeln: docs/oberflaeche.md). Ab 0.11.87 als Fenster
   über „?“ in der Kopfzeile, wie im eShopKompass: immer am selben Platz, auch wo es vorher fehlte. Zuerst steht, was zur
   offenen Ansicht gehört */
function legendHtml(){
  const preise = `<h3>Preise und Läden</h3>
    <div class="lg"><span class="over">+7 €</span> über dem Tief der letzten 18 Monate</div>
    <div class="lg"><span class="star">★</span> <span class="best-t">am Tief</span>: höchstens 2 % über dem niedrigsten Preis beider Läden; darunter klein der Tiefstpreis des Ladens selbst; „übliches Angebot“: so tief wie in mindestens zwei Angeboten</div>
    <div class="lg"><span class="gxc">am Tief</span> violett: übernommen (QuestStoreDB oder gg.deals), solange der eigene Preisverlauf zu kurz ist</div>
    <div class="lg"><span class="vd buy">kaufen</span> höchstens 2 % oder 0,50 € über dem Tief beider Läden · <span class="vd good">gut</span> höchstens 15 % oder 2 € darüber (wie im eShopKompass); „Jetzt“ zeigt Angebote mit diesem Urteil</div>
    <div class="lg"><span class="wo wo-meta">Meta</span> <span class="wo wo-steam">Steam</span> <span class="wo wo-any">egal</span> <span class="wo wo-key">Keyshop</span> wo kaufen, ein Klick öffnet den Preisverlauf. VR: der Laden, für den mehr spricht (Crossbuy zählt 2, ein großer Preisabstand ab 40 % und 8 € zählt 2, je 1: Mehrspieler mit wenig Spielern auf Steam, 8 Punkte bessere Wertung, ein Jahr jüngere Pflege, spürbar günstiger; Recherche und der Trend der Steam-Wertung halb); Preisurteil und Gründe im Tooltip und in der Zeile „Wo“. PC: wo der günstigste Preis ist</div>
    <div class="lg"><span class="b deal">−20 %</span> Rabatt jetzt</div>
    <div class="lg"><span class="shopmark">grüner Rahmen</span> der günstigere Laden, mit Betrag (ab 1 €; Steam-Seite zählt auch Händler und Keyshops bei gg.deals)</div>
    <div class="lg"><span class="b cb">Crossbuy</span> Meta-Kauf gilt auch am PC; <span class="b">ohne Crossbuy</span> nur auf der Quest</div>
    <div class="lg"><span class="rate win">Meta 88 %</span> besser bewerteter Laden (ab 5 Punkten Abstand)</div>
    <div class="lg"><span class="b usq">üblich −30 %</span> das laufende Steam-Angebot liegt deutlich unter dem Rabatt, der für Spiele dieses Alters bisher üblich war</div>${musterHtml()}`;
  const st = (k, t) => `${mIcon(k)} ${t}`;
  const spiele = `<h3>Spiele und Mein Stand</h3>
    <div class="lg">${[st("backlog", "Backlog"), st("started", "angefangen"), st("done", "durchgespielt"), st("fav", "Favorit"), st("ign", "ignoriert, nie in Mischungen und Vorschlägen")].join(" · ")}</div>
    <div class="lg"><span class="b vrb">VR</span> VR-Spiel · <span class="b vrb">VR per Mod</span> geht mit einer VR-Mod · <span class="b vrq">VR-Mod</span> gestrichelt: nur ein Hinweis, nicht geprüft</div>
    <div class="lg"><span class="b gemb">Geheimtipp</span> sehr gute Wertung, aber wenig bekannt</div>
    <div class="lg">Mit der Maus auf einer Marke steht, woher die Angabe stammt</div>`;
  return `<header><h2>Legende</h2><button class="vlx" data-act="lgclose" autofocus title="Schließen (auch Esc oder Klick daneben)" aria-label="Schließen">✕</button></header>
    ${V.tab === "find" ? spiele + preise : preise + spiele}
    <h3>Herkunft und Bedienung</h3>
    <div class="lg">ohne Farbe: vom Tool gemessen · <span class="gxc">violett</span> abgeleitet, übernommen oder nur aus einer Quelle · <b>Tabelle</b> aus deiner Vergleichstabelle · <span class="ux">violett gestrichelt</span> Recherche · <span class="b warn">violett</span> prüfen</div>
    <div class="lg"><kbd>Strg</kbd>+<kbd>K</kbd> (am Mac <kbd>⌘</kbd><kbd>K</kbd>) oder <kbd>/</kbd> öffnet von überall die Schnellsuche über Sammlung und beide Wunschlisten, auch über die Lupe oben; <kbd>Enter</kbd> führt zu den Einzelheiten</div>`;
}
function openLegend(){
  const d = $("legende");
  d.innerHTML = legendHtml();
  if(!d.open) d.showModal();
  d.scrollTop = 0;
}
$("legende").addEventListener("click", ev => { if(ev.target === ev.currentTarget) ev.currentTarget.close(); });

/* ---------------------------------------------------------------- Wunschliste */
/* Wunschliste mit Unterreitern VR und PC (0.8.2). PC spiegelt die ganze gg.deals-Wunschliste; gepflegt
   wird sie dort (Entscheidung 27.10.2026), das Tool holt Steam-ID und Preise dazu */
function wishView(){
  const pw = S.pcwish || {n: 0};
  if(!pw.n) return vrWishView();
  const tab = (v, l, c, cls, tip) => `<button role="tab" aria-selected="${V.wsub === v}" data-act="wsub" data-v="${v}" class="${cls}${V.wsub === v ? " on" : ""}" title="${esc(tip)}">${l} <span class="n">${c}</span></button>`;
  // PC vor VR wie in der Sammlung (0.8.7); VR-Spiele der gg.deals-Liste stehen nur unter VR
  const pcN = pw.rows.filter(r => !pcIsVr(r)).length;
  const tabs = `<div class="systabs" role="tablist" aria-label="Wunschliste">${tab("pc", "PC", pcN, "fam-pc", "Deine Wunschliste bei gg.deals ohne die VR-Spiele, mit Preisen von Händlern und Keyshops")}${tab("vr", "VR", S.counts.wish, "fam-vr", "Deine VR-Wünsche bei Meta und am PC, mit Preisen beider Läden")}</div>`;
  return tabs + (V.wsub === "pc" ? pcWishView(pw) : vrWishView());
}
const pcIsVr = r => r.vr && !r.vr_guess;
const PC_KIND = {pack: ["Paket", "Paket aus mehreren Spielen oder Edition mit Zusätzen; Preis auf der Seite bei gg.deals"], dlc: ["DLC", "Erweiterung; Preis auf der Seite bei gg.deals"]};
const PC_SORTS = [["near", "Nah am Tief"], ["best", "Preis"], ["score", "Wertung"], ["reviews", "Rezensionen"], ["active", "Aktiv"], ["hours", "Spielzeit"], ["year", "Jahr"], ["name", "Name"], ["new", "Neu"]];
function pcWishView(pw){
  const q = V.q.trim().toLowerCase();
  const all = pw.rows.filter(r => !pcIsVr(r)), nVr = pw.rows.length - all.length;
  // Mehrspieler-Filter (0.8.23) wie in der Sammlung: mehrere gewählt, alle müssen passen
  const mpIn = Object.keys(MPL()).filter(k => all.some(r => (r.mp || []).includes(k)));
  V.pcMp = V.pcMp.filter(k => mpIn.includes(k));
  let rows = all.filter(r => (!q || r.name.toLowerCase().includes(q) || (r.dev || "").toLowerCase().includes(q)) && V.pcMp.every(k => (r.mp || []).includes(k)));
  const key = {near: r => r.over ?? 1e9, best: r => r.best ?? 1e9, score: r => -(r.score ?? -1), reviews: r => -(r.reviews ?? -1), active: r => -(r.active?.now ?? -1), hours: r => r.hours ?? 1e9, year: r => -(parseInt(r.year, 10) || -1e4), new: r => -Date.parse(r.since || 0) || 0}[V.pcSort];
  if(key) rows = rows.slice().sort((a, b) => key(a) - key(b));
  const mpMenu = mpIn.length ? `<details class="menu" ${menuAttr("pmp")}><summary>Mehrspieler${V.pcMp.length ? ` <span class="cnt">${V.pcMp.length}</span>` : ""}</summary><div class="pop">
    <p class="hint">Mehrere gewählt: alle müssen passen.</p>
    ${mpIn.map(k => `<label><input type="checkbox" data-pmp="${esc(k)}"${V.pcMp.includes(k) ? " checked" : ""}> ${esc(MPL()[k])} <span class="n">${all.filter(r => (r.mp || []).includes(k)).length}</span></label>`).join("")}</div></details>` : "";
  const sel = sortSel("pc", PC_SORTS, V.pcSort);
  const bar = `<div class="bar"><span class="sbox"><input type="search" id="q" placeholder="Titel suchen" aria-label="Titel suchen" value="${esc(V.q)}" data-in="q">${V.q ? `<button class="sx" data-act="qclear" title="Suche leeren (Esc)" aria-label="Suche leeren">×</button>` : ""}</span><span class="tools">${mpMenu}${sel}${wFold()}${wViewSeg()}</span></div>`;
  const src = {Server: "über den Teilen-Link", Lesezeichen: "per Lesezeichen", Datei: "aus einer Datei"}[pw.via] || "";
  const games = all.filter(r => !r.kind).length, info = all.filter(r => r.srcs?.length).length;
  const note = `<details class="gnote" ${foldAttr("pcnote", true)}><summary>${rows.length === all.length ? `${num(all.length)} Einträge ohne VR` : `${num(rows.length)} von ${num(all.length)} Einträgen`}</summary>
    <p class="hint">Gepflegt wird die Liste bei gg.deals; das Tool liest sie ${src}${pw.at ? `, zuletzt ${when(pw.at)}` : ""}, sucht die Steam-ID und holt die Preise über die gg.deals-API. ${num(pw.priced)} mit Preis${pw.noid ? `, ${num(pw.noid)} noch ohne Steam-ID${Zugang.gast() ? "" : " (gesucht wird nach dem Namen; Ähnliches zum Bestätigen unter Einstellungen, Zu erledigen)"}` : ""}${S.settings?.gg_key_set || Zugang.gast() ? "" : ". Ohne gg.deals-Schlüssel gibt es keine Preise (Einstellungen, Konten)"}.
    Spielinfos wie in der Sammlung (Wertung, Spielzeit, Genre, Mehrspieler, Beschreibung) kommen von Steam und IGDB über die Steam-ID: ${info < games ? `${num(info)} von ${num(games)} Spielen haben sie schon, der Abgleich holt je Lauf weitere` : "alle Spiele haben sie"}${S.settings?.igdb_set || Zugang.gast() ? "" : "; ohne IGDB-Schlüssel nur von Steam, ohne Spielzeit"}. Klick auf den Namen zeigt Einzelheiten.
    ${pw.kinds?.pack || pw.kinds?.dlc ? `Dazu ${[pw.kinds.pack && `${num(pw.kinds.pack)} Pakete`, pw.kinds.dlc && `${num(pw.kinds.dlc)} DLC`].filter(Boolean).join(" und ")}; für sie hat die gg.deals-API keinen Preis je Steam-App, der Link führt zur Seite bei gg.deals.` : ""}
    ${nVr ? `${num(nVr)} VR-Spiele der Liste stehen unter <button class="link" data-act="wsub" data-v="vr">VR</button>.` : ""} Violett „VR“: nur der Name nennt VR, der Abgleich prüft das bei Steam.</p></details>`;
  return bar + note + (rows.length ? pcTable(rows) : `<p class="hint">Kein Treffer.</p>`);
}
/* Tabelle der PC-Wünsche (0.8.11 mit Spielinfos), auch unter „Jetzt“. Ab 0.8.17 wie im eShopKompass: vorn der Preis jetzt
   (Link zu gg.deals, Händler, Keyshop und Tief im Tooltip) und der Abstand zum Tief („am Tief“ grün, sonst rot), dahinter die
   Spielinfos wie in der Sammlung (gSc, gGenres, gYear); der Name klappt Einzelheiten auf. Ab 0.11.85 zeigt sie auch die
   Mehrspielerspiele unter „Jetzt, Mitspieler“ (pcwish.mates, MATES; r.mpk statt r.key für den Preisverlauf) */
/* Breiten (0.8.23): Spiel wie in der Sammlung, gleich benannte Spalten überall gleich breit, Genre nimmt den Rest */
/* Spalten (0.9.4, Entscheidung 28.10.2026): max. Spieler als zweite Spalte wie überall, dann Preis, überm Tief und Wo wie
   unter „Jetzt, Alle“, danach die Spielinfos wie in der Sammlung */
// 0.9.8: Spiel breiter als Genre (2,2 : 1), damit die Genres zuerst gekürzt werden; Wo und Rezensionen schmaler
const PC_COLS = "minmax(210px,2.2fr) 88px 96px 90px 96px 70px 88px minmax(0,1fr) 66px 56px 44px";
/* Spaltenköpfe sortieren (0.9.7) wie in der Sammlung: Klick sortiert, zweiter Klick andersherum, dritter zurück zur
   gewählten Sortierung; je Tabelle gemerkt (V.sorts.pcw, .vrw, .all) */
const T_PL = "Höchste Spielerzahl laut IGDB oder PCGamingWiki; „2+“: Mehrspieler ohne bekannte Zahl; Arten im Tooltip";
const T_LOW = "Abstand zum Tief: VR das Tief beider Läden (Meta und Steam, 18 Monate), PC das bisherige Tief bei gg.deals";
const T_WO = "VR: wo kaufen, aus dem Gemessenen; PC: wo der günstigste Preis ist. Klick auf die Marke öffnet den Preisverlauf";
const PC_KEYS = {title: r => r.name, pl: r => plSort(Object.assign({mp: []}, r)), price: r => r.best ?? null, low: r => r.over ?? null,
  wo: r => r.best_from || null, sc: r => r.score ?? null, rev: r => r.reviews ?? null, genre: r => r.genres?.[0] || null,
  hours: r => r.hours || null, play: r => r.active?.now ?? null, year: r => r.year || null};
function pcTable(rows, t = "pcw"){
  rows = sortRows(t, rows, PC_KEYS);
  rows = rows.filter(r => r.kind !== "dlc").concat(rows.filter(r => r.kind === "dlc"));      // 0.11.49: DLC unter den Spielen (wBody)
  const th = (k, l, tip, cls, d0) => gTh(k, l, tip, cls, d0, t);
  const head = `<div class="gr nph" role="row">${th("title", "Spiel", "")}${th("pl", "max. Spieler", T_PL, "r", -1)}${th("price", "Preis", "Günstigster Preis jetzt bei gg.deals, Händler oder Keyshop; Einzelheiten im Tooltip", "r")}${th("low", "überm Tief", T_LOW, "r")}${th("wo", "Wo", T_WO)}${th("sc", "Wertung", "Anteil positiver Steam-Rezensionen ab 50, sonst IGDB (grau und kursiv)", "r", -1)}${th("rev", "Rezensionen", "Zahl der Steam-Rezensionen", "r", -1)}${th("genre", "Genre", "Von Steam und IGDB; violett: nur eine Quelle")}${th("hours", "Spielzeit", "Laut IGDB: normal, sonst eilig", "r", -1)}${th("play", "Aktiv", "Steam-Spieler, wöchentlich gemessen", "r", -1)}${th("year", "Jahr", "Erscheinungsjahr", "r", -1)}</div>`;
  // 0.10.15: wie in der Sammlung erst PC_PAGE Zeilen, weitere beim Herunterscrollen (500 Zeilen zu zeichnen und die
  // Marken einzupassen dauerte spürbar); eine offene Zeile weiter unten zählt mit
  const at = rows.findIndex(r => r.key === V.pwOpen), lim = Math.max(V.pcN || PC_PAGE, at + 1);
  return wBody(rows.slice(0, lim).map(r => ({k: "pw", r, row: pcRow})), PC_COLS, "pcw", head) +
    (rows.length > lim ? `<div class="actions"><button id="dmore" data-act="pcmore">weitere ${Math.min(PC_PAGE, rows.length - lim)} zeigen</button></div>` : "");
}
const PC_PAGE = 100;
function pcPriceTip(r){
  return [`Günstigster Preis: ${r.best_from || "gg.deals"}`, r.retail != null && `Händler ${eur(r.retail)}`, r.keyshops != null && `Keyshop ${eur(r.keyshops)}`,
    (r.retail_low != null || r.keyshops_low != null) && `Tief: ${[r.retail_low != null && `Händler ${eur(r.retail_low)}`, r.keyshops_low != null && `Keyshop ${eur(r.keyshops_low)}`].filter(Boolean).join(", ")}`,
    r.price_at && `Stand ${when(r.price_at)}`, "Klick öffnet die Angebote bei gg.deals"].filter(Boolean).join("\n");
}
// Läden einzeln (0.9.0, IsThereAnyDeal): je Laden Preis als Link, Rabatt, grün nah am Tief; Tief und Ende im Tooltip
const SHOPS_SHOWN = 6;
// 0.10.3 (Entscheidung 02.11.2026): teurere Wege zeigen die Einzelheiten nur, wenn sie nah am günstigsten liegen;
// beim Händler kauft man nicht, wenn der Keyshop deutlich günstiger ist
// 0.10.4 (Entscheidung 02.11.2026): gekauft wird fast immer zum günstigsten Preis; ein teurerer Weg zählt nur bis
// 8 % darüber (etwa mit günstig gekauftem Guthaben) und nur, wenn er selbst nah am Tief liegt (bis 10 % darüber)
const PC_ALT = 0.08, PC_ALT_LOW = 0.1;
const pcAlt = (x, min, low) => x != null && min != null && x <= min * (1 + PC_ALT) + 0.005 &&
  (x <= min + 0.005 || low == null || x <= low * (1 + PC_ALT_LOW) + 0.005);
function pcPair(ret, key, low){
  const min = Math.min(...[ret, key].filter(x => x != null));
  if(!isFinite(min)) return "";
  return [[ret, "Händler"], [key, "Keyshop"]].filter(([x]) => pcAlt(x, min, low)).map(([x, l]) => `${l} ${eur(x)}`).join(" · ");
}
function pcPairTip(ret, key, low){
  if(ret == null || key == null) return "";
  const min = Math.min(ret, key), hi = Math.max(ret, key);
  if(pcAlt(hi, min, low)) return "";
  const what = `${ret > key ? "Händler" : "Keyshop"} ${eur(hi)}`;
  return hi > min * (1 + PC_ALT) + 0.005 ? `; ${what} ist über ${Math.round(PC_ALT * 100)} % teurer`
    : `; ${what} ist mehr als ${Math.round(PC_ALT_LOW * 100)} % über dem Tief`;
}
function pcShopsHtml(r, upto){
  const sh = (r.shops || []).filter(s => upto == null || pcAlt(s.p, upto, r.low));
  if(!sh.length) return "";
  const one = s => extLink(s.u, `<span class="${s.near ? "g-buy" : ""}">${esc(s.s)} ${eur(s.p)}</span>`,
    [s.r != null && s.r !== s.p && `normal ${eur(s.r)}`, s.lo != null && `Tief dort ${eur(s.lo)}`, s.x && `Angebot bis ${day(s.x)}`].filter(Boolean).join("\n")) +
    (s.c ? ` <span class="b deal">−${s.c} %</span>` : "");
  const more = sh.length - SHOPS_SHOWN;
  return sh.slice(0, SHOPS_SHOWN).map(one).join(" · ") + (more > 0 ? ` <span class="hint" title="${esc(sh.slice(SHOPS_SHOWN).map(s => `${s.s} ${eur(s.p)}`).join("\n"))}">+${more} weitere</span>` : "");
}
// Jetzt, Reiter PC nach Laden (0.9.0): Wünsche, die bei diesem Laden nah am Tief sind, mit dem Preis dort
function shopCounts(rows){
  const n = {};
  for(const r of rows) for(const s of r.shops || []) if(s.near) n[s.s] = (n[s.s] || 0) + 1;
  return Object.entries(n).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
function atShop(r, name){
  const s = (r.shops || []).find(x => x.s === name && x.near);
  if(!s) return null;
  const lo = r.shops_low;
  return Object.assign({}, r, {best: s.p, best_from: name, url: s.u || r.url, low: lo, low_from: "den offiziellen Läden (IsThereAnyDeal)", over: lo ? Math.round((s.p - lo) / lo * 1000) / 1000 : 0});
}
// Preis und Abstand zum Tief einer PC-Zeile, auch für „Jetzt, Alle“ (0.8.27)
const pcLowFrom = r => r.low_from || (r.low == null ? "" : r.low === r.keyshops_low ? "Keyshops (gg.deals)" : "Händlern (gg.deals)");
const pcLowTip = r => lowTip(r.low, r.best, pcLowFrom(r));
function pcPriceHtml(r){
  const atLow = r.over != null && r.over <= 0.02;
  const cut = r.cut ? `<span class="b deal" title="${esc(`−${r.cut} % bei ${r.cut_shop || "dem günstigsten Laden"} (IsThereAnyDeal)`)}">−${r.cut} %</span> ` : "";
  return r.best != null ? `${cut}${atLow ? `<span class="star" title="${esc(pcLowTip(r))}">★</span>` : ""}${extLink(r.url, eur(r.best), pcPriceTip(r))}`
    : `<span class="hint" title="${r.kind ? "Preis auf der Seite bei gg.deals" : r.appid ? "gg.deals nennt keinen Preis" : "Noch keine Steam-ID"}">${extLink(r.kind ? r.url : "", "–")}</span>`;
}
function pcLowHtml(r){
  if(r.over == null) return "";
  return r.over <= 0.02 ? `<span class="g-buy" title="${esc(pcLowTip(r))}">am Tief</span>`
    : `<span class="over" title="${esc(pcLowTip(r))}">+${eur(Math.round((r.best - r.low) * 100) / 100)}</span>`;
}
function pcRow(r){
  const open = wIsOpen("pw", r.key), atLow = r.over != null && r.over <= 0.02;
  const cell = (l, v, cls) => `<span class="${cls || ""}${v ? "" : " nil"}" data-l="${l}">${v || G_NIL}</span>`;
  const hours = !r.hours ? "" : `<span title="${esc(`Laut IGDB${r.hours_all ? `; komplett ${hrs(r.hours_all)}` : ""}`)}">${hrs(r.hours)}</span>`;
  const price = pcPriceHtml(r), low = pcLowHtml(r);
  const g = Object.assign({mp: [], genres: []}, r);
  return `<div class="gr${open ? " open" : ""}${W_TH ? " th" : ""}"><span class="t">${wName("pw", r, open)}${r.kind && r.kind !== "dlc" ? `<span class="b" title="${esc(PC_KIND[r.kind]?.[1] || "")}">${esc(PC_KIND[r.kind]?.[0] || r.kind)}</span>` : ""}${dlcOf(r)}${r.vr ? `<span class="b vrq" title="Nur ein Hinweis: der Name nennt VR">VR</span>` : ""}${r.owned ? `<span class="b warn" title="Steht in deiner Sammlung; bei gg.deals von der Wunschliste nehmen?">schon in der Sammlung</span>` : ""}${r.id_near ? `<span class="b warn" title="${esc(`Steam-ID nur nach der Grundform des Namens${typeof r.id_near === "string" ? `: ${r.id_near}` : ""}; bestätigen unter Einstellungen, Zu erledigen`)}">Steam-ID ungeprüft</span>` : ""}${dropMark(r.drop)}${usualMark(r.usual)}${careMark(r.care)}${xpMark(r.xp)}</span>` +
    cell("max. Spieler", gMaxPl(g), "r") + `<span class="r" data-l="Preis">${price}</span>` + cell("überm Tief", low, "r") + cell("Wo", pcWo(r)) +
    cell("Wertung", gSc(r) + (r.score_src === "Steam" ? trendMark(r.trend) : ""), "r") + cell("Rezensionen", gRev(g), "r") +
    `<span class="c-gen${r.genres?.length ? "" : " nil"}" data-l="Genre">${r.genres?.length ? gGenres(r, false) : G_NIL}</span>` +
    cell("Spielzeit", hours, "r") + cell("Aktiv", gActive(g), "r") + cell("Jahr", gYear(g), "r") + `</div>` + (open ? pcDetail(r) : "");
}
// Einzelheiten eines PC-Wunschs: was die Zeile nicht zeigt, rechts die Beschreibung, darunter Herkunft und Links
// 0.10.3 (Entscheidung 02.11.2026): die Beschreibung beginnt unter der Spalte „Wo“ (gc: deren Nummer)
// 0.10.8: die Genres stehen unter der Spalte Genre (gg: deren Nummer), wie in den VR-Einzelheiten
function pcDetail(r, gc = 5, gg = 8){
  const row = (l, v, tip) => v ? `<span class="fl">${l}</span><span class="fv"${tip ? ` title="${esc(tip)}"` : ""}>${v}</span>` : "";
  const g = Object.assign({mp: [], genres: []}, r);
  const steamTip = [r.rdesc && (RDESC[r.rdesc] || r.rdesc), r.reviews != null && `${num(r.reviews)} Rezensionen`].filter(Boolean).join(", ");
  // Reihenfolge ab 0.9.7 (Entscheidung 01.11.2026): Wertung, Trend, Spieler, Koop, Update, Erschienen (Firmen im Tooltip), dann die Preise
  // 0.9.8: Steam immer in Prozent und farbig wie in der Tabelle; unter 50 Rezensionen nur die Zahl
  const score = [r.reviews != null && (r.spct != null ? `Steam ${gScore(r.spct, `Anteil positiver Steam-Rezensionen: ${steamTip}`)} <span class="hint">(${num(r.reviews)})</span>` : `<span class="hint" title="Eine Wertung gibt es ab 50 Rezensionen">Steam ${num(r.reviews)} Rez.</span>`), r.icrit != null && `IGDB Kritik ${gScore(r.icrit, "Kritiker-Wertung laut IGDB", "")}`].filter(Boolean).join(" · ");
  const facts = row("Wertung", score) +
    row("Trend", trendText(r.trend)) + plRows(g, row) +
    row("Update", r.care ? `${agoDays(r.care.date)}${CARE[r.care.state] ? ` <span class="hint">(${CARE[r.care.state]})</span>` : ""}` : "", r.care ? `Letztes Update laut Steam-Neuigkeiten am ${day(r.care.date)}` : "") +
    row("Erschienen", esc(r.sdate || r.year || ""), [r.dev && `Entwickler: ${r.dev}`, r.pub && r.pub !== r.dev && `Verlag: ${r.pub}`, r.sdate ? "Laut Steam" : r.year_src === "IGDB" ? "Laut IGDB" : ""].filter(Boolean).join("\n")) +
    row("Preissturz", r.drop ? `${eur(r.best)} statt üblich ${eur(r.drop.usual)} (−${r.drop.pct} %)` : "", "Median der Preise der letzten Tage aus dem eigenen Verlauf") +
    row("Üblich", usualText(r.usual), r.usual ? usualTip(r.usual) : "") +
    row("Steam-Angebote", rhythmText(r.rhythm), rhythmTip(r.rhythm)) +
    row("Jetzt", pcPair(r.retail, r.keyshops, r.low), "Preise jetzt laut gg.deals" + pcPairTip(r.retail, r.keyshops, r.low)) +
    row("Tief", pcPair(r.retail_low, r.keyshops_low), "Bisheriges Tief laut gg.deals" + pcPairTip(r.retail_low, r.keyshops_low)) +
    row("Läden", pcShopsHtml(r, r.best), r.shops_at ? `Offizielle Läden laut IsThereAnyDeal, Stand ${when(r.shops_at)}, nur die bis ${Math.round(PC_ALT * 100)} % über dem günstigsten Preis jetzt und bis ${Math.round(PC_ALT_LOW * 100)} % über dem Tief; grün: höchstens 5 % über dem Tief der Händler` : "") +
    // 0.9.4: Preisverlauf unter den Preisen, nicht in der Fußzeile
    row("", r.kind ? "" : `<button class="link" data-act="verlauf" ${vlAttr(r)} title="Kurve je Laden, Tief, Angebote der letzten 18 Monate">Preisverlauf</button>`);
  const dtip = r.desc_src === "IGDB" ? "Beschreibung laut IGDB, nur auf Englisch" : "Kurzbeschreibung laut Steam";
  const side = `<div class="gdm vdd" style="--gc2:${gc};--gg:${gg - gc + 1}"><span class="gmarks"></span><span class="gtags ggen"></span>${r.desc ? `<p class="gdesc${V.gDesc === r.key ? " full" : ""}" data-act="gdesc" data-s="${esc(r.key)}" title="${dtip}${V.gDesc === r.key ? "" : ". Klick zeigt alles"}">${esc(r.desc)}</p>` : `<span class="hint">${r.kind ? "Pakete und DLC bekommen keine Spielinfos." : r.appid ? "Noch keine Spielinfos; der Abgleich holt sie." : "Ohne Steam-ID gibt es keine Spielinfos."}</span>`}</div>`;
  const links = [r.url && `<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">bei gg.deals</a>`, r.appid && `<a href="https://store.steampowered.com/app/${esc(r.appid)}/" target="_blank" rel="noopener noreferrer">bei Steam</a>`,
    r.mpk && `<a href="#sammlung?q=${encodeURIComponent(r.name)}">in der Sammlung zeigen</a>`].filter(Boolean);
  // 0.11.40 (Entscheidung 16.12.2026): woher die Spielinfos stammen, steht im Tooltip der Zeile statt in ihr
  const small = [r.since && `auf der Liste seit ${day(r.since)}`, r.price_at && `Preis von ${when(r.price_at)}`, ...links].filter(Boolean).join(" · ");
  const smallTip = r.srcs?.length ? `Spielinfos von ${srcList(r)}` : "";
  return `<div class="gd" style="--gc:${gc}">${(m => m ? `<div class="gdl">${m}<div class="gdf">${facts}</div></div>` : `<div class="gdf">${facts}</div>`)(wMedia("pw", r))}${side}<p class="hint gds"${smallTip ? ` title="${esc(smallTip)}"` : ""}>${small}</p></div>`;
}
function vrWishView(){
  const sorts = [["name", "Name"], ["best", "Nah am Tief"], ["sale", "Rabatt"], ["rating", "Wertung"], ["added", "Neu"]];
  let rows = S.wishlist.filter(r => match(r) && lfOk(r, ["cb", "sale", "best", "good"]));
  const k = {best: nearBest, sale: r => -Math.max(r.live.meta?.discount || 0, r.live.steam?.discount || 0), rating: byRating, added: byAdded}[V.sort];
  if(k) rows = rows.slice().sort((a, b) => k(a) - k(b));
  // Was du schon besitzt (Meta oder PC), steht in einer eigenen, zugeklappten Gruppe
  const open = rows.filter(r => !r.where), owned = rows.filter(r => r.where);
  if(!S.wishlist.length) return `<p class="hint">Noch keine Wunschtitel. Sie kommen mit dem Abgleich deiner Wunschlisten bei Meta und gg.deals.</p>`;
  const ow = S.counts.owned_wish;
  const head = listBar({sorts, sort: V.sort, sortKey: "wish", filters: ["cb", "sale", "best", "good"],
    extra: wFold()});
  // Hinweis auf „Wunschliste abgleichen“, solange es dort etwas zu tun gibt
  const L = S.lists || [], lc = k => L.filter(x => x.kind === k).length;
  const hint = L.length ? `<div class="banner">Abgleich mit deinen Wunschlisten: ${[lc("owned") && `${lc("owned")} schon gekauft`,
    lc("off") && `${lc("off")} im Laden noch gewünscht`, lc("missing") && `${lc("missing")} fehlen auf einer Laden-Wunschliste`, lc("table") && `${lc("table")} nur aus der Tabelle`].filter(Boolean).join(", ")}.
    <button class="link" data-act="golists">ansehen</button></div>` : "";
  return hint + head +
    (!rows.length ? `<p class="hint">Kein Treffer.</p>` : !ow ? vrTable(open)
      : grp("w-open", "Noch nicht im Besitz", open.length, open.length ? vrTable(open) : `<p class="hint">Kein Treffer.</p>`) +
        grp("w-owned", `Schon im Besitz <span class="hint" title="Titel auf der Wunschliste, die du schon bei Meta oder am PC besitzt">(bei Meta oder am PC)</span>`, owned.length, owned.length ? vrTable(owned) : "", true));
}
// Sortierschlüssel: wie nah der günstigere Shop am Tief beider Läden liegt (1 = am Tief)
function nearBest(r){
  const low = r.best_all?.best;
  const now = vrBestOffer(r);
  return now && low != null ? low === 0 ? (now[0] === 0 ? 1 : 1e9) : now[0] / low : 1e9;
}

/* Preise: zwei feste Felder, Meta links, Steam rechts (fehlt ein Laden, bleibt sein Feld grau).
   Je Feld Preis, Rabatt und darunter der Abstand zum Tief beider Läden (Entscheidung
   22.10.2026): rot „+7 € überm Tief“ (jeder Aufpreis) oder gold „★ Bestpreis“;
   klein darunter der Tiefstpreis des Ladens selbst zum Vergleich. Violett, wenn ein Bestpreis aus einer
   fremden Quelle stammt, solange der eigene Verlauf zu kurz ist. Der günstigere Laden bekommt einen
   grünen Rahmen und den Betrag (ab 1 €). */
const SHOP = {meta: "Meta", steam: "Steam", gg: "gg.deals"};
function vrPcPrice(r){
  return r.pc_best?.price ?? r.live.steam?.price ?? null;
}
function vrBestOffer(r){
  const meta = r.live.meta?.price, pc = vrPcPrice(r);
  if(meta != null && (pc == null || meta <= pc)) return [meta, "meta"];
  return pc != null ? [pc, "steam"] : null;
}
function vrPcOffer(r){
  if(!r.pc_best || r.pc_best.src === "Steam") return null;
  const g = r.live.gg;
  return {price: r.pc_best.price, at: g.at, stale: g.stale,
    url: g.url || linkOf(r, "gg.deals"), label: r.pc_best.src.includes("Keyshop") ? "Keyshop" : "Händler"};
}
/* Tooltip zum Tief (0.10.7, wie im eShopKompass): der Tiefstpreis selbst mit Laden und Tag, der Preis jetzt und der
   Abstand; „am Tief“ gilt bis 2 % darüber */
function lowTip(low, now, where, at, src){
  const d = Math.round((now - low) * 100) / 100, near = now <= low * 1.02 + 0.005;
  return `Tief ${eur(low)}${where ? ` bei ${where}` : ""}${at ? ` am ${day(at)}` : ""}${src ? ` (${src})` : ""}; jetzt ${eur(now)}` +
    (d < 0.005 ? ", genau am Tief" : near ? `, ${eur(d)} darüber, das zählt noch als Tief (bis 2 %)` : `, ${eur(d)} darüber (+${low > 0 ? Math.round(d / low * 100) : 0} %)`);
}
function bestFrom(b){
  return b.src ? `${b.src}${b.best_at ? ", " + day(b.best_at) : ""}` : `${day(b.best_at)}${b.full ? ", 18 Monate" : ", Verlauf seit " + day(b.since)}`;
}
function bestLine(v, b, A, shop){
  const own = b && !b.thin && b.best != null;
  if(!own && !A) return `<div class="bl hint" title="Der eigene Verlauf hat noch keine Preisänderung">Tief noch offen</div>`;
  A = A || {best: b.best, shop, src: b.src, at: b.best_at};
  const ap = A.src ? " gxc" : "", other = A.shop !== shop;
  const tip = lowTip(A.best, v.price, SHOP[A.shop], A.at, A.src).replace(/^Tief/, "Tief beider Läden") +
    (own ? `; ${SHOP[shop]} selbst: ${eur(b.best)} (${bestFrom(b)})${b.usual != null ? `, übliches Angebot ${eur(b.usual)}` : ""}` : `; ${SHOP[shop]} selbst: noch offen`) +
    `, Normalpreis ${eur(v.base || v.price)}`;
  // Vergleich: der Tiefstpreis des Ladens selbst, wenn der Bestpreis aus dem anderen Laden kommt
  const cmp = !other ? "" : own ? `<div class="bl hint${b.src ? " gxc" : ""}">${eur(Math.min(b.best, v.price))} ${SHOP[shop]}-Tief${v.price <= b.best * 1.02 + 0.005 ? " (jetzt)" : ""}</div>`
    : `<div class="bl hint">${SHOP[shop]}-Tief noch offen</div>`;
  if(v.price <= A.best * 1.02 + 0.005) return `<div class="bl at${ap}" title="${esc(tip)}"><span class="star">★</span> am Tief</div>${cmp}`;
  // Jeder Aufpreis über dem Tief ist rot (Entscheidung 26.10.2026); die Stufen „kaufen“ und
  // „gut“ entscheiden nur, was unter „Jetzt“ oben steht
  const over = v.price - A.best, rel = A.best > 0 ? Math.round(over / A.best * 100) : 0;
  return `<div class="bl" title="${esc(tip)}"><span class="over">+${eur(over)}</span> überm Tief</div>
    <div class="bl${ap}" title="${esc(tip)}">${eur(A.best)}${other ? " bei " + SHOP[A.shop] : ""} <span class="hint">(+${rel} %)</span>${own && !other && b.level === "usual" ? " · übliches Angebot" : ""}</div>${cmp}`;
}
// Preise sind Links (0.8.12, wie im eShopKompass): in den Laden, der Bestpreis zum Preisverlauf
const extLink = (url, inner, tip, cls) => url && safeUrl(url) ? `<a class="pl${cls ? " " + cls : ""}" href="${esc(url)}" target="_blank" rel="noopener noreferrer"${tip ? ` title="${esc(tip)}"` : ""}>${inner}</a>` : inner;
const linkOf = (r, label) => (r.links || []).find(l => l.label === label)?.url || "";
function shopCell(key, v, b, A, win, extra, url, soon){
  const shop = SHOP[key];
  if(!v) return `<div class="shop none"><div class="sl">${shop}</div><div class="bl">${soon ? `noch nicht erschienen: ${esc(soon)}` : "kein Preis"}</div>${extra || ""}</div>`;
  const sale = v.discount ? ` <span class="b deal" title="${esc(`Normalpreis ${eur(v.base || v.price)}, jetzt ${eur(v.price)}${v.until ? `, Angebot ${until(v.until)}` : ""}`)}">−${v.discount} %${v.kind === "coupon" ? " Gutschein" : ""}</span>${v.until ? ` <span class="hint">${until(v.until)}</span>` : ""}` : "";
  const old = v.stale ? ` <span class="b warn" title="Älter als zwei Tage: Abruf prüfen">Stand ${ago(v.at)}</span>` : "";
  // Urteil wie im eShopKompass (0.6.0): grün „kaufen“ (bis 2 % oder 0,50 € über dem Tief beider Läden),
  // grün umrandet „gut“ (bis 15 % oder 2 €); „warten“ ohne Marke
  const lt = A?.best != null ? lowTip(A.best, v.price, SHOP[A.shop], A.at, A.src).replace(/^Tief/, "Tief beider Läden") + ". " : "";
  const vd = b?.grade === "buy" ? ` <span class="vd buy" title="${esc(lt + "„kaufen“: höchstens 2 % oder 0,50 € über dem Tief beider Läden")}">kaufen</span>`
    : b?.grade === "good" ? ` <span class="vd good" title="${esc(lt + "„gut“: höchstens 15 % oder 2 € über dem Tief beider Läden")}">gut</span>` : "";
  return `<div class="shop${win ? " win" : ""}"><div class="sl">${shop}${vd}${sale}${old}</div>
    <div>${extLink(url, `<span class="price big">${eur(v.price)}</span>`, `${shop}: zum Spiel im Laden`)}${v.discount && v.base ? ` <s>${eur(v.base)}</s>` : ""}</div>
    ${bestLine(v, b, A, key)}${extra || ""}${win ? `<div class="cheap">${win}</div>` : ""}</div>`;
}
function shopsHtml(r){
  const L = r.live, B = r.best || {}, pc = vrPcOffer(r);
  if(!L.meta && vrPcPrice(r) == null) return "";
  const gap = r.gap_now, big = gap != null && Math.abs(gap) >= 1;
  const metaWin = big && gap < 0 ? `${eur(-gap)} günstiger` : "";
  const pcWin = big && gap > 0 ? `${eur(gap)} günstiger` : "";
  const steamUrl = linkOf(r, "Steam");
  const extra = pc ? `<div class="bl">${pc.label}${L.steam ? ` · Steam ${extLink(steamUrl, eur(L.steam.price))}` : ""}</div>` : "";
  const pcCell = pc ? shopCell("gg", pc, B.gg, r.best_all, pcWin, extra, pc.url)
    : shopCell("steam", L.steam, B.steam, r.best_all, pcWin, "", steamUrl, r.steam_soon);
  return `<div class="shops">${shopCell("meta", L.meta, B.meta, r.best_all, metaWin, "", linkOf(r, "Meta"))}${pcCell}</div>`;
}
V.more = new Set();
// Was selten entscheidet, steht in der Klappe; ihre Zeile nennt, was drin ist: „Tiefstpreise · gg.deals · Tabelle · Links“
function moreHtml(r, extra){
  const g = r.live.gg, s = r.sheet, B = r.best || {}, out = [], has = [];
  for(const [k, shop] of [["meta", "Meta"], ["steam", "Steam"]]){
    const b = B[k];
    if(b && !b.thin && b.best != null) has.push("Tiefstpreise"), out.push(`<div class="small">${shop}: Tief ${eur(b.best)}${b.src ? ` <span class="gxc">(übernommen von ${esc(b.src)}${b.best_at ? ", " + day(b.best_at) : ""})</span>` : ` am ${day(b.best_at)}${b.full ? " (18 Monate)" : ` (Verlauf seit ${day(b.since)})`}`}${b.usual != null ? `, übliches Angebot ${eur(b.usual)}` : ""}</div>`);
  }
  if(g && (g.retail != null || g.keyshops != null)) has.push("gg.deals"), out.push(`<div class="small">gg.deals: ${[
    g.retail != null && "Händler " + eur(g.retail), g.keyshops != null && "Keyshop " + eur(g.keyshops),
    g.retail_low != null && "Allzeit-Tief Händler " + eur(g.retail_low), g.keyshops_low != null && "Keyshop " + eur(g.keyshops_low)].filter(Boolean).join(", ")}${g.stale ? ` <span class="b warn">Stand ${ago(g.at)}</span>` : ""}</div>`);
  const WS = {meta: "Meta", steam: "Steam", gg: "gg.deals", hand: "von Hand"};
  if(r.wish) out.push(`<div class="small">Wunsch aus: ${r.wish_src?.length ? r.wish_src.map(s => WS[s] || s).join(", ") : "nur der alten Tabelle"}</div>`);
  if(s && Object.keys(r.live).length) has.push("Tabelle"), out.push(`<div class="small">Tabelle, ${day(s.at)}: Meta ${eur(s.meta)}, Tief ${eur(s.meta_low)}, gg.deals ${eur(s.gg)}</div>`);
  out.push(`<div class="row2">${linksHtml(r)}</div>`);
  const own = !Zugang.gast();
  if(own) out.push(`<div class="row2"><button class="link" data-act="edit" data-k="${esc(r.key)}">bearbeiten</button>${extra || ""}</div>`);
  const sum = [...new Set(has), "Links", ...(own ? ["bearbeiten"] : [])].join(" · ");
  return `<details class="more" data-more="${esc(r.key)}" ${V.more.has(r.key) ? "open" : ""}><summary>${sum}</summary>${out.join("")}</details>`;
}
// Ohne Abruf: die Werte aus deiner Tabelle, gekennzeichnet
function sheetHtml(r){
  const s = r.sheet;
  if(!s) return `<div class="shops"><div class="shop none"><div class="sl">Meta</div><div class="bl">kein Preis</div></div><div class="shop none"><div class="sl">Steam</div><div class="bl">kein Preis</div></div></div>`;
  return `<div class="facts" title="Aus deiner Tabelle übernommen, bis ein Abruf eigene Preise liefert">${fact("Tabelle", day(s.at))}
    ${fact("Meta", `<span class="price">${eur(s.meta)}</span>, Tief ${eur(s.meta_low)}`)}${fact("gg.deals", `<span class="price">${eur(s.gg)}</span>`)}
    ${r.gap != null ? fact("Differenz", `<span class="${r.gap >= 1 ? "over" : r.gap <= -1 ? "ok" : ""}">${r.gap > 0 ? "+" : ""}${eur(r.gap)}</span>`) : ""}</div>`;
}
/* Wo kaufen (0.8.15): Laden und Preisurteil im Kopf der Karte, die Gründe als Zeile darunter. Gründe für
   den gewählten Laden normal, die für den anderen grau; was abgeleitet ist oder nur aus der Recherche kommt, violett */
const WB_SHOP = {meta: "Meta", steam: "Steam", egal: "Laden egal"};
const WB_GRADE = {buy: "kaufen", good: "gut", wait: "warten"};
/* Wo kaufen (0.9.4): dezente Marke ohne Fläche in der Farbe des Ladens (Meta, Steam, Keyshop, sonst ein anderer Laden);
   ein Klick öffnet den Preisverlauf wie „normal“ im eShopKompass. Das Preisurteil steht im Tooltip und in „überm Tief“ */
const WO_CLS = {meta: "wo-meta", steam: "wo-steam", egal: "wo-any"};
// Ladenfarben (0.9.8, Entscheidung 02.11.2026, vom dunklen Modus aus): Steam im Steam-Blau, Microsoft/Xbox grün,
// Humble grau, Fanatical orange, Green Man Gaming grünlich, Keyshop gelb; Epic, GOG und alle übrigen in der Schriftfarbe
const SHOP_CLS = [[/^steam/i, "wo-steam"], [/microsoft|xbox/i, "wo-ms"], [/humble/i, "wo-humble"], [/fanatical/i, "wo-fan"], [/green ?man/i, "wo-gmg"], [/^meta/i, "wo-meta"]];
const shopCls = name => (SHOP_CLS.find(([re]) => re.test(name || "")) || [])[1] || "";
const woChip = (label, cls, attr, tip) => attr ? `<button class="wo ${cls}" data-act="verlauf" ${attr} title="${esc(tip + "\nKlick öffnet den Preisverlauf")}">${esc(label)}</button>`
  : `<span class="wo ${cls}" title="${esc(tip)}">${esc(label)}</span>`;
function buyBadge(r){
  const b = r.buy;
  if(!b) return "";
  const tip = `Wo kaufen, aus dem Gemessenen: ${b.why.map(x => (x.shop === "meta" ? "Meta" : "Steam") + ": " + x.text).join("; ") || "nichts unterscheidet die Läden"}`
    + (b.grade ? `. Preis dort: ${WB_GRADE[b.grade]}` : "");
  const pc = b.shop === "steam" && vrPcOffer(r);
  return woChip(pc ? pc.label : b.shop === "egal" ? "egal" : WB_SHOP[b.shop], pc ? pc.label === "Keyshop" ? "wo-key" : "" : WO_CLS[b.shop],
    `data-vr="${esc(r.key)}"`, tip);
}
// Preisverlauf einer PC-Zeile: Wunsch oder Spiel der Sammlung (Reiter Mitspieler)
const vlAttr = r => r.mpk ? `data-mp="${esc(r.mpk)}"` : `data-pc="${esc(r.key)}"`;
// PC (0.9.4): wo der günstigste Preis ist; bei Händlern der Laden laut IsThereAnyDeal, wenn er den Preis hat
function pcWo(r){
  if(!r.best_from) return "";
  const s0 = (r.shops || [])[0], key = r.best_from === "Keyshop";
  const name = key ? "Keyshop" : r.best_from !== "Händler" ? r.best_from : s0 && Math.abs(s0.p - r.best) < 0.01 ? s0.s : "Händler";
  const tip = key ? "Am günstigsten im Keyshop, laut gg.deals" : name === "Händler" ? "Am günstigsten bei einem Händler, laut gg.deals" : `Am günstigsten bei ${name}`;
  return woChip(name, key ? "wo-key" : shopCls(name), r.kind ? "" : vlAttr(r), tip);
}
function buyHtml(r){
  const b = r.buy;
  if(!b || !b.why.length) return "";
  const one = x => x.guess ? `<span class="gxc" title="Abgeleitet oder aus der Recherche, zählt halb">${esc(x.text)}</span>` : esc(x.text);
  const part = k => {
    const xs = b.why.filter(x => x.shop === k);
    return xs.length ? `<span class="${b.shop !== "egal" && b.shop !== k ? "mut" : ""}">${k === "meta" ? "Meta" : "PC"}: ${xs.map(one).join(", ")}</span>` : "";
  };
  const order = b.shop === "steam" ? ["steam", "meta"] : ["meta", "steam"];
  return `<div class="facts wbl">${fact("Wo", order.map(part).filter(Boolean).join(" · "), "Gründe je Laden; der mit mehr Gewicht gewinnt, bei Gleichstand ist es egal")}</div>`;
}
function wishRow(r, inTable){
  // 0.9.8: in der Tabelle steht die Marke der Wunschliste schon in der Zeile; hier nur die Links zum Nachtragen
  const add = !r.wish || r.where ? "" : !r.wish_src?.length ? addLinks(r.add_links || []) : addLinks(r.add_links, l => (r.wish_missing || []).includes(l.label === "Meta" ? "meta" : "pc"));
  const marks = inTable ? [r.crossbuy === false && cbOff(r), (r.wish_missing || []).length || !r.wish_src?.length ? add : ""].filter(Boolean).join(" ") : "";
  const vl = `<button class="link vlb" data-act="verlauf" data-vr="${esc(r.key)}" title="Kurve je Laden, Tief, Angebote der letzten 18 Monate">Preisverlauf</button>`;
  // 0.9.4: Preisverlauf unter den Preisen, nicht ganz rechts
  const prices = shopsHtml(r) || sheetHtml(r);
  return `<div class="item wi${inTable ? " vw" : ""}">${inTable ? (marks ? `<div class="hd">${marks}</div>` : "") : `<div class="hd"><span class="nm">${esc(r.name)}</span>${buyBadge(r)}${badges(r)}</div>`}
    <div class="pr">${prices}<div class="vlr">${vl}</div></div><div class="side">${buyHtml(r)}${factsHtml(r)}${opinionHtml(r)}
    ${r.note ? `<div class="note">${esc(r.note)}</div>` : ""}</div>
    ${moreHtml(r, `<button class="link" data-act="unwish" data-k="${esc(r.key)}" title="Von der Wunschliste nehmen; der Titel bleibt im Tool">nicht mehr wünschen</button>`)}</div>`;
}

/* Einzelheiten eines VR-Wunschs in der Tabelle (0.10.3, Entscheidung 02.11.2026): links die Angaben, ab der Spalte
   from (Meta bzw. Preis) bis vor to die Karten der Läden mit dem Preisverlauf, rechts die Kurzbeschreibung */
// 0.10.6 (Entscheidung 02.11.2026): die Genres stehen unter der Spalte Genre (gg: deren Nummer), die Beschreibung ab to
function vrDetail(r, from, to, gg = 9){
  const add = !r.wish || r.where ? "" : !r.wish_src?.length ? addLinks(r.add_links || []) : addLinks(r.add_links, l => (r.wish_missing || []).includes(l.label === "Meta" ? "meta" : "pc"));
  // 0.10.6: hier nur, was die Zeile nie zeigt („ohne Crossbuy“, Links zum Nachtragen); ausgeblendete Marken der Zeile
  // stehen in .gmarks (fitAll), nichts doppelt
  const marks = [r.crossbuy === false && cbOff(r), (r.wish_missing || []).length || !r.wish_src?.length ? add : ""].filter(Boolean).join(" ");
  const vl = `<button class="link vlb" data-act="verlauf" data-vr="${esc(r.key)}" title="Kurve je Laden, Tief, Angebote der letzten 18 Monate">Preisverlauf</button>`;
  const g = vrG(r), dtip = g.desc_src === "IGDB" ? "Beschreibung laut IGDB, nur auf Englisch" : "Kurzbeschreibung laut Steam";
  const desc = g.desc ? `<p class="gdesc${V.gDesc === r.key ? " full" : ""}" data-act="gdesc" data-s="${esc(r.key)}" title="${dtip}${V.gDesc === r.key ? "" : ". Klick zeigt alles"}">${esc(g.desc)}</p>` : "";
  // 0.11.38 (Entscheidung 16.12.2026): die Karten der Läden stehen rechts unter der Beschreibung, links Bild und Angaben wie beim PC-Wunsch und in der Sammlung; in allen Ansichten gleich. from ist seitdem ungenutzt
  const shops = `<div class="vdp item">${shopsHtml(r) || sheetHtml(r)}<div class="vlr">${vl}</div></div>`;
  return `<div class="gd vwd vsp" style="--gc:${to};--gc2:${to};--gg:${gg - to + 1}"><div class="vdf">${(m => { const inner = `<div class="gmarks"></div>${marks ? `<div class="hd">${marks}</div>` : ""}${buyHtml(r)}${factsHtml(r)}${opinionHtml(r)}${r.note ? `<div class="note">${esc(r.note)}</div>` : ""}`;
    return m ? `<div class="wrow">${m}<div class="wcol">${inner}</div></div>` : inner; })(wMedia("vw", r))}</div>
    <div class="gdm vdd"><span class="gtags ggen"></span>${desc}${shops}</div>
    <div class="vdm item">${moreHtml(r, `<button class="link" data-act="unwish" data-k="${esc(r.key)}" title="Von der Wunschliste nehmen; der Titel bleibt im Tool">nicht mehr wünschen</button>`)}</div></div>`;
}

/* Tabelle der VR-Wünsche (0.8.22, Entscheidung 28.10.2026): eine Zeile je Titel wie bei den PC-Wünschen, die Karte
   von bisher steht als Einzelheiten unter dem Namen. Spalten: Wo (Urteil „wo kaufen“), Preis bei Meta und Steam (Links,
   Rabatt und Bestpreis des Ladens im Tooltip), zum Tief beider Läden („am Tief“ grün, sonst rot der Betrag),
   Wertung (die bessere, mit Trend), Steam-Spieler jetzt, letztes Update */
// 0.9.4: max. Spieler als zweite Spalte, dann die Preise beider Läden, überm Tief und Wo wie unter „Jetzt, Alle“, Genre aus den Spielinfos
// 0.11.76: Wo so breit wie unter „Jetzt, Alle“ und bei den PC-Wünschen (gleich benannte Spalten gleich breit)
const VR_COLS = "minmax(210px,2.2fr) 88px 96px 96px 90px 96px 70px 88px minmax(0,1fr) 56px 62px";
const vrGap = r => { const n = vrBestOffer(r), b = r.best_all?.best;
  return n && b != null ? n[0] - b : null; };
const VR_KEYS = {title: r => r.name, pl: r => plSort(vrG(r)), meta: r => r.live?.meta?.price ?? null, steam: vrPcPrice,
  low: vrGap, wo: r => r.buy?.shop || null, sc: r => r.rating?.score ?? null, rev: r => r.rating?.steam?.n ?? null,
  genre: r => vrG(r).genres[0] || null, play: r => r.measured?.players?.now ?? null,
  upd: r => r.measured?.update ? -Date.parse(r.measured.update.date) : null};
function vrTable(rows, t = "vrw"){
  rows = sortRows(t, rows, VR_KEYS);
  const th = (k, l, tip, cls, d0) => gTh(k, l, tip, cls, d0, t);
  const head = `<div class="gr nph" role="row">${th("title", "Spiel", "")}${th("pl", "max. Spieler", T_PL, "r", -1)}${th("meta", "Meta", "Preis jetzt im Meta Store", "r")}${th("steam", "PC", "Günstigster Preis bei Steam, Händlern oder Keyshops", "r")}${th("low", "überm Tief", T_LOW, "r")}${th("wo", "Wo", T_WO)}${th("sc", "Wertung", "Die bessere Wertung von Meta und Steam; Pfeil: Trend der letzten 30 Tage bei Steam", "r", -1)}${th("rev", "Rezensionen", "Zahl der Steam-Rezensionen; Meta-Bewertungen im Tooltip", "r", -1)}${th("genre", "Genre", "Von Steam und IGDB; violett: nur eine Quelle")}${th("play", "Aktiv", "Steam-Spieler gerade eben", "r", -1)}${th("upd", "Update", "Letztes Steam-Update laut Entwickler", "r")}</div>`;
  return wBody(rows.map(r => ({k: "vw", r, row: vrRow})), VR_COLS, "vwl", head);
}
// Spielinfos eines VR-Titels (0.9.4) als Zeile der Sammlung, für max. Spieler und Genre
const vrG = r => Object.assign({mp: [], mpc: [], genres: [], gc: [], players: 0, srcs: []}, r.info, {key: r.key, name: r.name});
const vrGenre = (r, open) => { const g = vrG(r); return `<span class="c-gen${g.genres.length ? "" : " nil"}" data-l="Genre">${g.genres.length ? gGenres(g, false) : G_NIL}</span>`; };
// 0.11.85 (Entscheidung 23.12.2026): ohne „Keyshop“ oder „Händler“ hinter dem Preis; den Laden nennen „Wo“ und der Tooltip
function vrPrice(r, k){
  const pc = k === "steam" && vrPcOffer(r);
  if(pc){
    const tip = `${pc.label} laut gg.deals${r.live.steam?.price != null ? ` · Steam ${eur(r.live.steam.price)}` : ""}${pc.stale ? ` · Stand ${ago(pc.at)}` : ""}`;
    return extLink(pc.url, eur(pc.price), tip, pc.stale ? "gxc" : "");
  }
  const v = r.live[k], b = r.best?.[k];
  if(!v) return k === "steam" && r.steam_soon ? `<span class="hint" title="${esc(`Bei Steam noch nicht erschienen: ${r.steam_soon}`)}">kommt noch</span>` : "";
  const tip = [`${SHOP[k]} jetzt ${eur(v.price)}`, v.discount && `−${v.discount} %${v.kind === "coupon" ? " mit Gutschein" : ""}, Normalpreis ${eur(v.base || v.price)}`,
    v.until && `Angebot ${until(v.until)}`, b && !b.thin && b.best != null && `${SHOP[k]}-Tief ${eur(b.best)}${b.src ? " (übernommen)" : ""}`, v.stale && `Stand ${ago(v.at)}, Abruf prüfen`].filter(Boolean).join("\n");
  return `${v.discount ? `<span class="b deal">−${v.discount} %</span> ` : ""}${extLink(linkOf(r, SHOP[k]), v.stale ? `<span class="gxc">${eur(v.price)}</span>` : eur(v.price), tip)}`;
}
// Zellen einer VR-Zeile, auch für „Jetzt, Alle“ (0.8.27)
function vrCells(r){
  const A = r.best_all, now = vrBestOffer(r);
  let gap = "";
  if(now && A?.best != null){
    const source = now[1] === "steam" ? r.pc_best?.src || "Steam" : "Meta";
    const tip = lowTip(A.best, now[0], SHOP[A.shop], A.at, A.src) + ` (am günstigsten jetzt: ${source})`;
    gap = now[0] <= A.best * 1.02 + 0.005 ? `<span class="g-buy${A.src ? " gxc" : ""}" title="${esc(tip)}">am Tief</span>`
      : `<span class="over" title="${esc(tip)}">+${eur(Math.round((now[0] - A.best) * 100) / 100)}</span>`;
  }
  const rt = r.rating || {}, m = rt.meta, st = rt.steam;
  const rtip = [m && `Meta: ${m.pos != null ? m.pos + " % (4 und 5 Sterne, VRDB)" : `etwa ${Math.round(m.stars * 20)} % (${String(m.stars).replace(".", ",")} Sterne)`}`,
    st && (st.pct != null ? `Steam: ${st.pct} % positiv (${num(st.n)})` : `Steam: erst ${num(st.n)} Rezensionen`), st?.trend && trendTip(st.trend)].filter(Boolean).join("\n");
  const score = rt.score != null ? gScore(rt.score, rtip) + trendMark(st?.trend) : "";
  const p = r.measured?.players, u = r.measured?.update;
  // 0.10.1: ohne Steam-Zahl das Wachstum der Meta-Bewertungen als Hinweis (Meta nennt keine Spieler)
  const mg = rt.meta?.grow;
  const pl = p && p.now != null ? `<span title="${esc(`Gerade eben (${when(p.at)}); Spitze ${num(p.peak || p.now)} seit ${day(p.since)}`)}">${num(p.now)}</span>`
    : mg ? `<span class="hint" title="${esc(growTip(mg))}">+${num(mg.per30)}/Mon.</span>` : "";
  const up = u ? `<span class="${u.care?.state === "stale" ? "hint" : ""}" title="${esc(`${day(u.date)}: ${u.title}${u.care?.state === "stale" ? "\nÜber ein Jahr ohne Update" : ""}`)}">${short(agoDays(u.date))}</span>` : "";
  return {now, gap, score, pl, up, rev: gRev({reviews: st?.n ?? null, lib: r})};
}
const cellOf = (l, v, cls) => `<span class="${cls || ""}${v ? "" : " nil"}" data-l="${l}">${v || G_NIL}</span>`;
function vrRow(r){
  const open = wIsOpen("vw", r.key), cell = cellOf, {gap, score, pl, up, rev} = vrCells(r);
  return `<div class="gr${open ? " open" : ""}${W_TH ? " th" : ""}"><span class="t">${wName("vw", r, open)}${badges(r, true)}</span>` +
    cell("max. Spieler", gMaxPl(vrG(r)), "r") + cell("Meta", vrPrice(r, "meta"), "r") + cell("PC", vrPrice(r, "steam"), "r") + cell("überm Tief", gap, "r") + cell("Wo", buyBadge(r)) +
    cell("Wertung", score, "r") + cell("Rezensionen", rev, "r") + vrGenre(r, open) + cell("Aktiv", pl, "r") + cell("Update", up, "r") + `</div>` +
    (open ? vrDetail(r, 3, 7) : "");
}
/* „Jetzt“, Reiter Alle (0.8.27): VR- und PC-Wünsche in einer Tabelle, sortiert wie gewählt. Gemeinsame Spalten: Art, Wo
   (VR: wo kaufen; PC: Händler oder Keyshop), Preis (der günstigste jetzt), zum Tief (VR: Tief beider Läden; PC: Tief
   bei gg.deals), Wertung, Rezensionen, Aktiv. Ein Klick auf den Namen zeigt die Einzelheiten wie in den Reitern */
// 0.9.4 (Entscheidung 28.10.2026): Spiel, max. Spieler, Art, Preis, überm Tief, Wo, Wertung, Rezensionen, Genre, Aktiv;
// ab 0.9.7 (Entscheidung 01.11.2026) Art hinter „überm Tief“
// 0.11.76: Preis 96 px wie bei den Wünschen
const ALL_COLS = "minmax(210px,2.2fr) 88px 96px 90px 44px 96px 70px 88px minmax(0,1fr) 56px";
const ALL_KEYS = {title: x => x.r.name, pl: x => x.vr ? plSort(vrG(x.r)) : plSort(Object.assign({mp: []}, x.r)),
  price: x => x.vr ? (vrCells(x.r).now?.[0] ?? null) : x.r.best ?? null, low: x => x.vr ? vrGap(x.r) : x.r.over ?? null,
  art: x => x.vr ? "VR" : "PC", wo: x => x.vr ? x.r.buy?.shop || null : x.r.best_from || null, sc: x => x.score,
  rev: x => x.vr ? x.r.rating?.steam?.n ?? null : x.r.reviews ?? null, genre: x => (x.vr ? vrG(x.r).genres : x.r.genres || [])[0] || null,
  play: x => x.vr ? x.r.measured?.players?.now ?? null : x.r.active?.now ?? null};
function allTable(vr, pc, sort){
  const items = vr.map(r => ({vr: true, r, near: nearBest(r), sale: _saleOf(r), score: r.rating?.score ?? null}))
    .concat(pc.map(r => ({vr: false, r, near: 1 + (r.over ?? 1e9), sale: 0, score: r.score ?? null})));
  const key = {best: x => x.near, sale: x => -x.sale, rating: x => -(x.score ?? -1)}[sort] || (x => x.near);
  items.sort((a, b) => key(a) - key(b) || a.r.name.localeCompare(b.r.name));
  const th = (k, l, tip, cls, d0) => gTh(k, l, tip, cls, d0, "all");
  const head = `<div class="gr nph" role="row">${th("title", "Spiel", "")}${th("pl", "max. Spieler", T_PL, "r", -1)}${th("price", "Preis", "Günstigster Preis jetzt", "r")}${th("low", "überm Tief", T_LOW, "r")}${th("art", "Art", "VR- oder PC-Wunsch")}${th("wo", "Wo", T_WO)}${th("sc", "Wertung", "", "r", -1)}${th("rev", "Rezensionen", "", "r", -1)}${th("genre", "Genre", "Von Steam und IGDB; violett: nur eine Quelle")}${th("play", "Aktiv", "Steam-Spieler gerade eben", "r", -1)}</div>`;
  return wBody(sortRows("all", items, ALL_KEYS).map(x => x.vr ? {k: "vw", r: x.r, row: allVrRow} : {k: "pw", r: x.r, row: allPcRow}), ALL_COLS, "vwl", head);
}
const _saleOf = r => Math.max(r.live?.meta?.discount || 0, r.live?.steam?.discount || 0);
function allVrRow(r){
  const open = wIsOpen("vw", r.key), {now, gap, score, pl, rev} = vrCells(r);
  return `<div class="gr${open ? " open" : ""}${W_TH ? " th" : ""}"><span class="t">${wName("vw", r, open)}${badges(r, true)}</span>` +
    cellOf("max. Spieler", gMaxPl(vrG(r)), "r") + cellOf("Preis", now ? vrPrice(r, now[1]) : "", "r") +
    cellOf("überm Tief", gap, "r") + cellOf("Art", `<span class="b vrb" title="VR-Wunsch, Meta oder Steam">VR</span>`) + cellOf("Wo", buyBadge(r)) + cellOf("Wertung", score, "r") + cellOf("Rezensionen", rev, "r") + vrGenre(r, open) + cellOf("Aktiv", pl, "r") + `</div>` +
    (open ? vrDetail(r, 3, 7) : "");
}
function allPcRow(r){
  const open = wIsOpen("pw", r.key), g = Object.assign({mp: [], genres: []}, r);
  return `<div class="gr${open ? " open" : ""}${W_TH ? " th" : ""}"><span class="t">${wName("pw", r, open)}${dlcOf(r)}${dropMark(r.drop)}${usualMark(r.usual)}${careMark(r.care)}${xpMark(r.xp)}</span>` +
    cellOf("max. Spieler", gMaxPl(g), "r") + `<span class="r" data-l="Preis">${pcPriceHtml(r)}</span>` + cellOf("überm Tief", pcLowHtml(r), "r") +
    cellOf("Art", `<span class="b pcb" title="PC-Wunsch von gg.deals">PC</span>`) + cellOf("Wo", pcWo(r)) +
    cellOf("Wertung", gSc(r) + (r.score_src === "Steam" ? trendMark(r.trend) : ""), "r") + cellOf("Rezensionen", gRev(g), "r") +
    `<span class="c-gen${r.genres?.length ? "" : " nil"}" data-l="Genre">${r.genres?.length ? gGenres(g, false) : G_NIL}</span>` + cellOf("Aktiv", gActive(g), "r") + `</div>` +
    (open ? pcDetail(r, 6, 9) : "");
}

/* ---------------------------------------------------------------- Ansichten für Jetzt und Wunschliste (0.11.34)
   Konzept vom 16.12.2026: dieselben vier Ansichten wie in der Sammlung (G_VIEWS), je Seite eigens gemerkt (V.nview,
   V.wview). Aufgeklappt bleibt ein Spiel in jeder Ansicht seine Tabellenzeile mit den Einzelheiten darunter, die Genres
   stehen also unter der Spalte Genre wie in der Liste. Hoverkarten in allen Ansichten über data-hc mit „vw:“ (VR-Wunsch)
   oder „pw:“ (PC-Wunsch) vor dem Schlüssel; die Sammlung nimmt ihre Schlüssel ohne Vorsatz */
const W_VIEWKEY = {now: "nview", wish: "wview"};
const wPage = () => V.tab === "now" ? "now" : "wish";
const wView = () => { const v = V[W_VIEWKEY[wPage()]]; return G_VIEWS.some(x => x[0] === v) ? v : "list"; };
const wViewSeg = () => `<span class="seg gview" role="group" aria-label="Ansicht">${G_VIEWS.map(([k, l, tip]) => `<button data-act="wview" data-v="${k}" class="${wView() === k ? "on" : ""}" aria-pressed="${wView() === k}" aria-label="${l}" title="${esc(`${l}: ${tip.replace("Spieler", "Preis")}`)}">${gViewIcon(k)}</button>`).join("")}</span>`;
let W_TH = false;           // Vorschau: kleines Bild vor dem Namen, gesetzt von der Tabelle während sie zeichnet
// Bilder eines Wunschs: die Steam-Spielszene, beim VR-Wunsch nur bei belegter Steam-Fassung, beim PC-Wunsch nur mit
// sicherer Steam-ID; sonst keins (dann das Plattform-Zeichen)
function wishPics(k, r){
  const sh = k === "vw" ? (r.steam_sure && !r.steam_doubt ? (r.info?.shots?.length ? r.info.shots : r.info?.screenshot ? [[r.info.screenshot, ""]] : []) : [])
    : r.screenshot && r.appid && !r.id_near ? r.shots?.length ? r.shots : [[r.screenshot, ""]] : r.of_pic ? [[r.of_pic, "", "dlc"]] : [];
  const out = withHead(sh).filter(x => safeUrl(x[0]) && !BAD_IMG.has(x[0])).slice(0, PICS_MAX).map(x => ({t: x[0], f: x[1] || "", q: "Steam", k: x[2] || "szene"}));
  // 0.11.49: ohne Steam-Bild (etwa nur im Meta Store) die Bilder von IGDB, die der Server mitgibt (library.info)
  // (0.11.85: ebenso die Spiele der Sammlung unter „Jetzt, Mitspieler“)
  return out.length || k !== "vw" && !r.mpk ? out : ((r.mpk ? r.pics : r.info?.pics) || []).filter(p => safeUrl(p.t) && !BAD_IMG.has(p.t)).slice(0, PICS_MAX);
}
/* Bild in den Einzelheiten (0.11.36, Entscheidung 16.12.2026): bis 0.11.38 nur in den Bildansichten, ab 0.11.39 auch in
   der Liste (Entscheidung 16.12.2026, keine Ausnahme). Ab 0.11.37 (Entscheidung 16.12.2026, zu viel leerer Platz untereinander)
   beim PC-Wunsch links neben den Angaben wie in der Sammlung (.gdl), beim VR-Wunsch rechts unter der Beschreibung; ab 0.11.38
   auch beim VR-Wunsch links neben den Angaben (.wrow), die Karten der Läden rechts unter der Beschreibung. Darunter das Video der
   Steam-Seite. Blättern und Großansicht über den Schlüssel mit Vorsatz („vw:“, „pw:“), siehe wishOf */
function wMedia(k, r){
  const sh = wishPics(k, r), n = sh.length;
  if(!n) return "";
  const key = `${k}:${r.key}`, ix = ((V.shotIx?.[key] || 0) % n + n) % n, p = sh[ix];
  const tip = k === "vw" ? "Bild von der Steam-Seite, gilt für die Steam-Fassung. Steam sagt nicht, ob die Szene in VR aufgenommen ist" : "Bild von der Steam-Seite";
  const nav = (d, l) => `<button class="gm-nav ${d < 0 ? "prev" : "next"}" data-act="shotnav" data-s="${esc(key)}" data-v="${d}" aria-label="${l}" title="${l}">${d < 0 ? "‹" : "›"}</button>`;
  const steam = k === "vw" ? linkOf(r, "Steam") : r.appid ? `https://store.steampowered.com/app/${encodeURIComponent(r.appid)}/` : "";
  const mv = k === "vw" ? r.info?.movie : r.movie, murl = mv && (safeUrl(mv.url) ? mv.url : steam);
  const video = murl ? `<span class="gm-v">${extLink(murl, `▷ ${mv.gp ? "Gameplay" : "Trailer"} ansehen`, mvTip(mv))}</span>` : "";
  return `<div class="gmedia wmedia"><div class="gm-shot"><button class="gm-big" data-act="shotbig" data-s="${esc(key)}" aria-label="Großansicht" title="${esc(tip)}. Klick: Großansicht">${picImg(p, "", `${r.name}, Bild ${ix + 1}`)}</button>
    <span class="gm-cap">${picCap(p)}${n > 1 ? ` ${ix + 1}/${n}` : ""}</span>${n > 1 ? nav(-1, "Vorheriges Bild") + nav(1, "Nächstes Bild") : ""}</div>${video ? `<div class="gm-info">${video}</div>` : ""}</div>`;
}
// Wunsch zu einem Schlüssel mit Vorsatz (Hoverkarte, Großansicht): VR aus Wunschliste oder Jetzt, PC aus der PC-Wunschliste
function wishOf(key){
  const m = /^(vw|pw):(.*)$/s.exec(key || "");
  if(!m) return null;
  const r = m[1] === "vw" ? (S.wishlist || []).find(x => x.key === m[2]) || (S.now || []).find(x => x.key === m[2])
    : (V.tab === "now" && V.nowKind === "mp" && (MATES.rows || []).find(x => x.key === m[2])) || (S.pcwish?.rows || []).find(x => x.key === m[2]);
  return r ? {k: m[1], r} : null;
}
const wishG = k => ({system: k === "vw" ? "VR" : "PC"});
const wHc = (k, r) => `data-hc="${k}:${esc(r.key)}"`;
const wTh = (k, r) => { if(!W_TH) return ""; const p = wishPics(k, r)[0];
  return `<span class="gth-w" ${wHc(k, r)}><span class="gthumb">${p ? picImg(p, "", "") : ""}${pfMark(wishG(k), true)}</span></span>`; };
// Name in der Zeile: klappt auf; zugeklappt mit Hoverkarte statt Tooltip (wie in der Sammlung)
const wName = (k, r, open) => `${wTh(k, r)}<button class="link g-n" data-act="${k}open" data-s="${esc(r.key)}" aria-expanded="${open}"${open ? ` title="${esc(r.name)} · Einzelheiten"` : " " + wHc(k, r)}>${esc(r.name)}</button>`;
/* 0.11.82: „alle aufklappen“ auch in Jetzt und den Wunschlisten (wie in der Sammlung): je Ansicht (Jetzt, PC, VR) ein Schalter
   V.wAll, einzeln wieder Zugeklapptes in V.wShut; nicht gemerkt. Sonst bleibt höchstens ein Titel offen */
V.wAll = {}; V.wShut = new Set();
const wCtx = () => V.tab === "now" ? "now" : V.wsub;
const wIsOpen = (k, key) => V.wAll[wCtx()] ? !V.wShut.has(key) : (k === "vw" ? V.vwOpen : V.pwOpen) === key;
const wOpen = (k, r) => wIsOpen(k, r.key);
const wFold = () => foldIcons("wall", {tipOpen: "Alle angezeigten Titel aufklappen"});
// Marken mit Preisverlauf sind Knöpfe; in einer Kachel (selbst ein Knopf) stehen sie als schlichte Marke
const wNoBtn = h => (h || "").replace(/<button class="wo([^"]*)"[^>]*?title="([^"]*)"[^>]*>(.*?)<\/button>/g, '<span class="wo$1" title="$2">$3</span>');
const wTl = (l, v) => v ? `<span class="tl">${l ? `<span class="hint">${l}</span> ` : ""}${v}</span>` : "";
// Art (VR, PC) in „Jetzt, Alle“: in den Kacheln bei den Angaben, im Plakat ab 0.11.64 oben rechts im Bild wie die Marken der
// Sammlung, davor beim VR-Wunsch der günstigste Laden; so passen Preis und Abstand zum Tief immer in eine Zeile
const wArt = k => k === "vw" ? `<span class="b vrb">VR</span>` : `<span class="b pcb">PC</span>`;
const vwShop = (r, now) => now ? now[1] === "meta" ? "Meta" : vrPcOffer(r)?.label || "Steam" : "";
function wMarks(k, r, art){
  const shop = k === "vw" ? vwShop(r, vrBestOffer(r)) : "", m = [shop && `<span class="b shop">${esc(shop)}</span>`, art && wArt(k)].filter(Boolean);
  return m.length ? `<span class="gt-k">${m.map(x => `<span class="gt-kb">${x}</span>`).join("")}</span>` : "";
}
function wTileFacts(k, r, poster, art){
  const mark = art && !poster ? wArt(k) : "";
  if(k === "pw"){
    const price = r.best != null ? `${r.cut ? `<span class="b deal">−${r.cut} %</span> ` : ""}<b>${eur(r.best)}</b>` : "";
    return wTl(poster ? "" : "Preis", price) + wTl("", pcLowHtml(r)) + (poster ? "" : wTl("", wNoBtn(pcWo(r)))) + (mark ? wTl("", mark) : "");
  }
  const {gap} = vrCells(r), now = vrBestOffer(r);
  const deal = v => v?.discount ? `<span class="b deal">−${v.discount} %</span> ` : "";
  if(poster || art){
    return wTl(poster ? "" : "Preis", now ? `${deal(r.live[now[1]])}<b>${eur(now[0])}</b>${poster ? "" : ` <small>${esc(vwShop(r, now))}</small>`}` : "") + wTl("", gap) + (poster ? "" : wTl("", wNoBtn(buyBadge(r)))) + (mark ? wTl("", mark) : "");
  }
  const m = r.live?.meta, pc = vrPcOffer(r), st = r.live?.steam;
  return wTl("Meta", m ? `${deal(m)}${eur(m.price)}` : "") + wTl("PC", pc ? `${eur(pc.price)} <small>${pc.label}</small>` : st ? `${deal(st)}${eur(st.price)}` : "") + wTl("", gap);
}
// Kacheln und Plakat: je Wunsch ein Knopf mit Bild, Name, Preisen und Genres; aufgeklappt über die ganze Breite die
// Kopfzeile der Tabelle und die Zeile mit ihren Einzelheiten (wie gTiles in der Sammlung)
function wTiles(items, cols, cls, head, poster, art){
  const h = gtlHead(head);
  return `<div class="glist box ${cls} gtl" style="--gcols:${cols}"><div class="gtiles${poster ? " poster" : ""}">` + items.map(({k, r, row}) => {
    const open = wOpen(k, r), p = wishPics(k, r)[0], g = k === "vw" ? vrG(r) : Object.assign({mp: [], genres: []}, r);
    const sc = k === "vw" ? vrCells(r).score : gSc(r);         // 0.11.59: Wertung wie in der Sammlung, im Plakat unten rechts, in den Kacheln (0.11.62) unter dem Bild
    return `<div class="gtile${open ? " open" : ""}"><button class="gt-b" data-act="${k}open" data-s="${esc(r.key)}" ${wHc(k, r)} aria-expanded="${open}" aria-label="${esc(r.name)} · Einzelheiten">
      <span class="gt-i">${p ? picImg(p, "", "") : ""}${pfMark(wishG(k))}${poster ? wMarks(k, r, art) : ""}</span>
      <span class="gt-t"><span class="gt-n">${esc(r.name)}</span><span class="gt-f">${wTileFacts(k, r, poster, art)}${poster ? "" : wTl("Wertung", sc)}</span>${poster ? gtRate(sc) : ""}${!poster && g.genres?.length ? `<span class="gt-g">${gGenres(g, true)}</span>` : ""}</span></button></div>` +
      (open ? `<div class="gt-d">${h}${row(r)}</div>` : "");
  }).join("") + `</div></div>`;
}
// Tabelle in der gewählten Ansicht: Liste und Vorschau als Zeilen, Kacheln und Plakat als Kacheln
// 0.11.49 wie im eShopKompass: DLC der PC-Wunschliste nicht zwischen den Spielen, sondern darunter unter „DLC n“, in
// Kacheln und Plakat ohne eigene Kachel als gewohnte Liste
const wIsDlc = x => x.k === "pw" && x.r.kind === "dlc";
function wBody(items, cols, cls, head){
  const v = wView(), games = items.filter(x => !wIsDlc(x)), dlc = items.filter(wIsDlc);
  const big = v === "tiles" || v === "poster";
  W_TH = v === "thumb";
  try{
    const list = xs => `<div class="glist box ${cls}" style="--gcols:${cols}">${head}${xs.map(x => x.row(x.r)).join("")}</div>`;
    return (games.length ? big ? wTiles(games, cols, cls, head, v === "poster", games.some(x => x.k === "vw") && games.some(x => x.k === "pw")) : list(games) : "") +
      (dlc.length ? `<h3 class="wt-dlc" title="Erweiterungen auf deiner gg.deals-Wunschliste; das Hauptspiel über den Namen">DLC <span class="mut">${dlc.length}</span></h3>${list(dlc)}` : "");
  }
  finally{ W_TH = false; }
}
// Hauptspiel eines DLC (pcwish.dlc_parents): in der Sammlung, auch gewünscht oder unbekannt
const dlcOf = r => r.kind !== "dlc" ? "" : r.of ? `<small class="dlcof" title="${esc(`Hauptspiel: ${r.of.name}, ${r.of.in === "sammlung" ? "steht in deiner Sammlung" : "steht auch auf deiner Wunschliste"} (über den Namen erkannt)`)}">${r.of.in === "sammlung" ? "Hauptspiel ✓" : "Hauptspiel gewünscht"}</small>`
  : `<small class="dlcof" title="Kein Hauptspiel in Sammlung oder Wunschliste über den Namen gefunden">ohne Hauptspiel?</small>`;
/* Hoverkarte eines Wunschs: Bild, Name mit Marken, die Angaben der Spalten seiner Tabelle, Genres, Anfang der
   Beschreibung (steckt schon im Zustand) */
function wHoverCard(k, r){
  const p = wishPics(k, r)[0], f = (l, v) => v ? `<span class="fl">${l}</span><span>${v}</span>` : "";
  let facts, g, desc, marks;
  if(k === "vw"){
    g = vrG(r);
    const {gap, score, pl, up, rev} = vrCells(r);
    facts = f("max. Spieler", gMaxPl(g)) + f("Meta", vrPrice(r, "meta")) + f("PC", vrPrice(r, "steam")) + f("überm Tief", gap) + f("Wo", buyBadge(r)) +
      f("Wertung", score) + f("Rezensionen", rev) + f("Aktiv", pl) + f("Update", up);
    desc = r.info?.desc || "";
    marks = badges(r, true);
  } else {
    g = Object.assign({mp: [], genres: []}, r);
    const hours = r.hours ? hrs(r.hours) : "";
    facts = f("max. Spieler", gMaxPl(g)) + f("Preis", pcPriceHtml(r)) + f("überm Tief", pcLowHtml(r)) + f("Wo", pcWo(r)) +
      f("Wertung", gSc(r)) + f("Rezensionen", gRev(g)) + f("Spielzeit", hours) + f("Aktiv", gActive(g)) + f("Jahr", gYear(g));
    desc = r.desc || "";
    marks = [r.kind && `<span class="b">${esc(PC_KIND[r.kind]?.[0] || r.kind)}</span>`, dropMark(r.drop), usualMark(r.usual), careMark(r.care), xpMark(r.xp)].filter(Boolean).join("");
  }
  return `${p ? `<div class="hc-i">${picImg(p, "", "")}<span class="gm-cap">${picCap(p)}</span></div>` : ""}
    <div class="hc-n"><b>${esc(r.name)}</b><span class="gbadges">${marks}</span></div>
    ${facts ? `<div class="hc-f">${facts}</div>` : ""}${g.genres?.length ? `<div class="hc-g">${gGenres(g, true)}</div>` : ""}
    ${desc ? `<p class="hc-d">${esc(desc.slice(0, 900))}</p>` : ""}`;
}
