"use strict";

/* ---------------------------------------------------------------- Sammlung
   Nach dem Vorbild der Ansicht „Spiele“ im eShopKompass (0.6.0): je Spiel eine Zeile mit Spalten, ein
   Klick auf einen Spaltenkopf sortiert, ein Klick auf den Namen klappt die Einzelheiten mit „Mein Stand“
   auf. Je System ein Reiter; VR (nach PC) sind deine VR-Titel bei Meta und am PC, bis 0.5.8 der Reiter
   „Bibliothek“. Die übrigen Spiele kommen aus dem Playnite-Export und der Retro-Liste (eigene Datei, beim
   ersten Öffnen geladen). Filter, Sortierung und Zufall laufen im Browser; der Zustand steht in der
   Adresse (#sammlung?…), so lässt sich eine Mischung als Lesezeichen merken. */
let C = null, cLoading = false;
const D0 = {sys: "PC", pf: [], sw: "", how: [], hr: 0, usk: "", mp: [], min: 0, g: [], gnot: [], gop: "", y0: 0, y1: 0, st: "", sc: 0, old: 0, lang: "", me: "", pl: "", cb: 0, vm: 0, wh: 0, vr: 0, xp: 0, pa: "", pr: "", q: "", sort: "score", seed: 0, mix: "", n: 100};
V.d = Object.assign({}, D0);
if(LIB_IN) V.d.sys = "VR";
V.gOpen = null;
// Alle aufklappen (0.7.2, wie im eShopKompass): jedes Spiel offen außer den einzeln zugeklappten; nicht gemerkt.
// Ab 0.11.22 immer möglich: aufgeklappt werden die angezeigten Spiele (je 100, „weitere zeigen“ öffnet die nächsten
// mit); bis 0.11.21 nur bei höchstens 150 Spielen der Liste, sonst grau (bei großen Sammlungen fast immer)
V.gAll = false;
V.gShut = new Set();
// Kurzbeschreibung: vier Zeilen, ein Klick zeigt alles (wie im eShopKompass)
V.gDesc = null;
const D_SORTS = [["score", "Wertung"], ["gem", "Geheimtipp"], ["known", "Bekanntheit"], ["added", "Neu in der Sammlung"], ["played", "Zuletzt gespielt"], ["price", "Preis"], ["year", "Erscheinungsjahr"], ["name", "Name"], ["random", "Zufall"]];
// Mischungen: ein Klick setzt Filter und Sortierung (alles andere zurück); pick: zeigt drei Vorschläge.
// vr: auch im Reiter VR sinnvoll
const MIXES = [
  ["one", "Zufallsspiel", "Ein Spiel aus den aktuellen Filtern ziehen", null, true],
  ["surprise", "Überrasch mich", "Drei Spiele per Zufall aus dem, was die Filter gerade zeigen; gut bewertete und Geheimtipps kommen öfter", null, true],
  ["duo", "Koop zu zweit", "Koop-Spiele für zwei, die besten zuerst", {mp: ["coop"], min: 2}],
  ["couch", "Couch-Abend", "Lokal an einem Rechner: Couch-Koop oder Splitscreen", {mp: ["couch"]}],
  ["big", "Große Runde", "Mindestens vier Spieler", {min: 4}],
  // 0.11.83: Mehrspielerspiele mit Preis (Online, Koop, LAN, MMO); für Gäste und dich (Entscheidung 23.12.2026)
  ["mates", "Günstig zum Mitspielen", "Mehrspielerspiele dieser Sammlung, die gerade nah am Tief zu haben sind (bis 10 % darüber), die günstigsten zuerst", {pr: "near", mp: ["multi"], sort: "price"}],
  ["gems", "Geheimtipps", "Gut bewertet und wenig bekannt (wenige Steam-Rezensionen); nur Spiele, deren Rezensionen schon abgerufen sind", {sc: 80, sort: "gem"}],
  ["old", "Gut, lange her", "Wertung ab 80, seit über zwei Jahren in der Sammlung, in zufälliger Folge", {sc: 80, old: 1, sort: "random"}],
  ["idle", "Liegt brach", "Gekauft und laut Steam-Konto nie gespielt, die besten zuerst", {pl: "never"}, true],
  ["backlog", "Aus dem Backlog", "Was du dir zum Spielen vorgenommen hast, die besten zuerst; „Überrasch mich“ wählt dann daraus", {me: "backlog"}, true],
  ["wild", "Wilde Mischung", "Würfelt eine Mehrspieler-Art und ein Genre zusammen und zieht drei Vorschläge", null],
];
// Mein Stand (wie im eShopKompass): von Hand je Spiel, in data.json und damit in der Sicherung
const G_ST = [["backlog", "Backlog", "Willst du spielen, noch nicht angefangen"], ["started", "angefangen", "Angefangen"],
  ["done", "durchgespielt", "Durchgespielt"]];
/* Zeichen für Mein Stand (0.10.6): als SVG statt Schriftzeichen, damit nichts von der Schrift abhängt: gleich kräftig,
   gleich hoch, optisch mittig zum Text (vertical-align in .mi) und ohne Springen beim Umschalten (☆/★ kamen aus
   verschiedenen Schriften) */
const MI = {backlog: '<circle cx="8" cy="8" r="5.2"/>', started: '<path d="M5 3.1 12.7 8 5 12.9Z"/>',
  done: '<path d="M3.1 8.5 6.6 11.9 12.9 4.3"/>', ign: '<path d="M4.3 4.3 11.7 11.7M11.7 4.3 4.3 11.7"/>',
  fav: '<path d="M8 1.4 9.76 6.17 14.85 6.38 10.85 9.53 12.23 14.42 8 11.6 3.77 14.42 5.15 9.53 1.15 6.38 6.24 6.17Z"/>'};
const MI_CLS = {backlog: "gst backlog", started: "gst started", done: "gst done", fav: "gfav", ign: "gign"};
const mIcon = (k, tip, hollow) => `<svg class="mi ${MI_CLS[k]}${hollow ? " off" : ""}" viewBox="0 0 16 16"${tip ? ` role="img" aria-label="${esc(tip)}"><title>${esc(tip)}</title>` : ` aria-hidden="true">`}${MI[k]}</svg>`;
const G_STF = [["", "egal"], ["open", "nicht durchgespielt"], ["backlog", "Backlog"], ["started", "angefangen"], ["done", "durchgespielt"],
  ["fav", "Favoriten"], ["ign", "ignoriert"], ["none", "ohne Stand"]];
// Ignorieren (0.10.2): Gegenstück zu Favorit, nie mehr in Mischungen und Vorschlägen; in der Liste bleibt das Spiel
// Switch-Spiele aus dem eShopKompass (0.7.3): Mein Stand von dort, hier nur lesend
// Mein Stand je Spiel: ab 0.11.27 hat die VR-Zeile denselben Schlüssel wie ihr Spiel. Ein Stand unter dem alten
// Schlüssel „vr:<Titel>“ gilt, bis die Wartung ihn ans Spiel gezogen hat (collection.merge_marks)
const markKey = g => { const ks = [g.key, ...(g.aliases || []), g.lib && "vr:" + g.lib.key].filter(Boolean); return ks.find(k => S.marks?.[k]) || ks[0]; };
const mine = g => g.eshop ? g.mine || {} : S.marks?.[markKey(g)] || {};
const ESH = "Laut eShopKompass";
// Namen der Mehrspieler-Arten: aus der Sammlung, sonst aus dem Stand (0.9.4, für Wunschliste und Jetzt)
const MPL = () => C?.mp_label || S.mp_label || {};
// Gespielt (0.9.3): Spielzeit und zuletzt gespielt laut Steam-Konto, nur Spiele aus Steam
const G_PL = [["", "egal"], ["never", "nie gespielt"], ["long", "über ein Jahr nicht"], ["played", "schon gespielt"]];
function plOk(g, k){
  if(g.pt == null) return false;
  if(k === "never") return g.pt === 0;
  if(k === "long") return g.pt > 0 && (!g.lp || g.lp < new Date(Date.now() - 365 * 864e5).toISOString().slice(0, 10));
  return g.pt > 0;
}
const playText = g => g.pt === 0 ? "nie" : (g.pt < 60 ? `${g.pt} min` : hrs(g.pt / 60)) + (g.lp ? `, zuletzt am ${day(g.lp)}` : "");
// Link auf das Spiel im eShopKompass, dort aufgeklappt (ab eShopKompass 1.7.18: #spiele?o=<slug>)
const eshUrl = g => `${C.eshop_link.replace(/\/+$/, "")}/#spiele?o=${encodeURIComponent(g.slug)}`;
const hrs = h => `${String(Math.round(h * 2) / 2).replace(".", ",")} h`;
const meOk = (m, f) => f === "open" ? m.s !== "done" : f === "fav" ? !!m.fav : f === "ign" ? !!m.ign : f === "none" ? !m.s && !m.fav && !m.ign : m.s === f;
const mulberry = a => () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const newSeed = () => 1 + Math.floor(Math.random() * 2147483646);

function findHash(){
  if(V.tab !== "find"){ if(/^#(sammlung|entdecken)/.test(location.hash)) history.replaceState(null, "", location.pathname + location.search); return; }
  const d = V.d, p = new URLSearchParams();
  for(const [k, v] of Object.entries(d)) if(k !== "n" && String(v) !== String(D0[k])) p.set(k, Array.isArray(v) ? v.join(",") : v);
  const h = "#sammlung" + (String(p) ? "?" + p : "");
  if(location.hash !== h) history.replaceState(null, "", location.pathname + location.search + h);
}
// Bis 0.5.8 hieß die Adresse #entdecken, alte Lesezeichen gelten weiter
function readFindHash(){
  if(!/^#(sammlung|entdecken)/.test(location.hash)) return;
  V.tab = "find";
  const p = new URLSearchParams(location.hash.split("?")[1] || ""), d = Object.assign({}, D0);
  for(const [k, v] of p){
    if(!(k in D0) || k === "n") continue;
    d[k] = Array.isArray(D0[k]) ? v.split(",").filter(Boolean) : typeof D0[k] === "number" ? (Number(v) || 0) : v;
  }
  V.d = d;
}
/* Einzelheiten nachladen (0.11.1): /api/collection kommt ohne Beschreibung (hd sagt, dass es eine gibt); beim
   Aufklappen holt needDetail sie gesammelt nach. Was nicht kommt, bleibt leer, damit niemand zweimal fragt */
let DQ = new Set(), DT = null;
async function loadDetails(keys){
  keys = keys.filter(k => k && !k.startsWith("vr:"));
  if(!keys.length || !C?.games) return;
  let got = {};
  try{ got = (await api("/api/details", {keys})).games || {}; }catch(e){ toast(`Beschreibung nicht geladen: ${e.message}`); }
  const want = new Set(keys);
  for(const g of C?.games || []) if(want.has(g.key) && g.desc === undefined){
    g.desc = (got[g.key] || {}).desc || "";
    if(Array.isArray(got[g.key]?.shots)) g.shots = got[g.key].shots;     // 0.11.14: weitere Spielszenen
    if(Array.isArray(got[g.key]?.pics)) g.pics = got[g.key].pics;        // 0.11.17: Bilder ohne Steam
  }
}
function needDetail(key){
  DQ.add(key);
  if(DT) return;
  DT = setTimeout(async () => {
    const keys = [...DQ];
    DQ = new Set();
    await loadDetails(keys);
    DT = null;
    if(V.tab === "find" && !document.querySelector("dialog[open]")) render();
  }, 0);
}
/* Nach einer Entscheidung (0.11.1): nur die Zeilen der betroffenen Spiele austauschen statt die ganze Sammlung neu zu
   laden; eine schon geladene Beschreibung bleibt */
function patchC(res){
  const rows = res?.rows;
  if(res?.reload || !rows){ C = null; return; }          // Server konnte nicht nur Zeilen tauschen: ganz neu laden
  if(!C?.games) return;
  const games = C.games.map(g => { const n = rows[g.key]; if(!n) return g; if(g.vr_of && !n.vr_of) n.vr_of = g.vr_of; if(n.desc === undefined && g.desc !== undefined){ n.desc = g.desc; if(g.shots) n.shots = g.shots; if(g.pics) n.pics = g.pics; } return n; });
  C = Object.assign({}, C, {games, genres: [...new Set(games.flatMap(g => g.genres))].sort()});
}
async function loadCollection(){
  if(cLoading) return;
  cLoading = true;
  try{ C = await api("/api/collection"); }catch(e){ C = {error: e.message, games: []}; }
  cLoading = false;
  if(V.tab === "find" && !document.querySelector("dialog[open]")) render();
}
/* Deine VR-Titel als Zeilen der Sammlung, System „VR“. Laden heißt hier: wo du ihn hast */
function vrStore(r){
  const pc = r.pc_label || "PC";
  return r.where === "beide" ? `Meta + ${pc}` : r.where === "meta" ? "Meta" : pc;
}
/* Wertung im Reiter VR (0.8.23, Entscheidung 28.10.2026): die der Fassung, die du besitzt, bei beiden die bessere.
   Ist die andere Fassung mindestens 8 Punkte (wie beim Trend) besser bewertet, steht sie klein daneben (alt) */
function vrOwnScore(r){
  const m = r.rating?.meta, st = r.rating?.steam;
  const sc = {meta: m ? m.pos ?? Math.round(m.stars * 20) : null, steam: st?.pct ?? null};
  const own = (r.where === "meta" ? ["meta"] : r.where === "beide" ? ["meta", "steam"] : r.where ? ["steam"] : ["meta", "steam"]).filter(k => sc[k] != null);
  if(!own.length) return r.rating?.score != null ? {v: r.rating.score, src: "", other: true} : null;
  const k = own.sort((a, b) => sc[b] - sc[a])[0], o = k === "meta" ? "steam" : "meta";
  const alt = r.where && r.where !== "beide" && sc[o] != null && sc[o] - sc[k] >= 8 ? {v: sc[o], src: o} : null;
  return {v: sc[k], src: k, alt};
}
let GM = null;
/* Ab 0.11.27 (Konzept „ein Spiel, mehrere Fassungen“) steht jedes Spiel einmal in der Sammlung, auch die nur auf der
   Quest (System VR). Ein Spiel mit VR-Titel (vr_of) bekommt seine Zeile im Reiter VR mit den Angaben des VR-Titels und
   demselben Schlüssel; ein PC-Spiel steht dazu wie bisher unter PC und in „Alle“. Vorher baute die Oberfläche eigene
   Einträge „vr:<Titel>“ aus den VR-Titeln und verband sie über pcKeyOf mit dem PC-Spiel */
/* Ab 0.11.29 ein Rechenweg: Genre, Spieler, Jahr, Firmen und Spielfläche kommen aus der Zeile der Sammlung (der Server
   füllt ihre Lücken aus den Spielinfos des VR-Titels), damit Reiter VR und PC dasselbe zeigen */
const VR_DESC = ["genres", "gc", "gx", "mp", "mpc", "players", "pl_src", "pl_doubt", "pl_local", "plm", "solo_src", "hours", "hours_all", "hours_src",
  "year", "year_src", "dev", "pub", "pa", "srcs", "ig", "hd"];
function vrGameRow(g, r){
  const own = {};
  for(const f of VR_DESC) if(g[f] !== undefined) own[f] = g[f];
  return {mp: [], mpc: [], players: 0, genres: [], gc: [], srcs: [], year: "", dev: "", pub: "",
    ...(r.info || {}), ...own, key: g.key, lib: r, game: g, vrv: g.system !== "VR", name: r.name, system: "VR",   // 0.9.5: Genre, Spieler aus den VR-Spielinfos
    store: vrStore(r), guess: false, score: vrOwnScore(r)?.v ?? null, reviews: r.rating?.steam?.n ?? null,
    added: r.added || "", rel: "", desc: "", gem: 0, url: "", launcher_links: r.steam_sure ? r.links : [], wheel: r.wheel || null, pt: r.pt ?? null, lp: r.lp || ""};
}
function allGames(){
  if(!GM || GM.s !== S || GM.c !== C){
    const lib = new Map((S.library || []).map(r => [r.key, r])), list = [];
    for(const g of (C && C.games) || []){
      const r = g.vr_of && lib.get(g.vr_of);
      if(!r) list.push(g);
      else if(g.system === "VR") list.push(vrGameRow(g, r));      // nur auf der Quest: das Spiel ist die VR-Zeile
      else list.push(g, vrGameRow(g, r));
    }
    GM = {s: S, c: C, list};
  }
  return GM.list;
}
/* Ein Spiel über seinen Schlüssel (0.11.35): in der Sammlung zuerst die gezeigte Zeile. Im Reiter VR hat die Zeile eines
   Spiels mit VR-Titel denselben Schlüssel wie das PC-Spiel, zeigt aber die Angaben des VR-Titels (vrGameRow); über alle
   Spiele gesucht käme das PC-Spiel. Hoverkarte, Großansicht und Mein Stand nehmen deshalb immer gameOf */
const gameOf = k => (V.tab === "find" && G_SHOWN?.rows.find(x => x.key === k)) || allGames().find(x => x.key === k);
/* Genres in fester Reihenfolge, in jeder Zeile gleich (wie im eShopKompass): zuerst das in der Sammlung
   seltenere, weil es das Spiel genauer beschreibt; bei gleicher Häufigkeit das Alphabet; „Sonstiges“ ans Ende */
let GN = null;
function genreOrder(list){
  if(!GN || GN.c !== C){
    const n = {};
    for(const g of (C && C.games) || []) for(const x of g.genres) n[x] = (n[x] || 0) + 1;
    GN = {c: C, n};
  }
  const rank = x => x === "Sonstiges" ? 1e9 : GN.n[x] || 0;
  return list.slice().sort((a, b) => rank(a) - rank(b) || a.localeCompare(b, "de"));
}
// Sprache der Retro-Spiele: mit Deutsch, deutsche Fassung fehlt, ohne Deutsch (keine bekannt)
/* Preis für Mitspieler (0.11.83): PC-Spiele der Sammlung mit Preis (Mehrspielerspiele zuerst abgerufen); „nah am Tief“ bis 10 % darüber
   (mitspieler.NEAR, der Server sagt es mit near). Etwas
   weiter als bei den Wünschen (5 %): hier geht es um „lohnt sich gerade“, nicht um den besten Moment für dich */
const PR_FILTER = [["", "egal", ""], ["any", "mit Preis", "mit Preis"], ["near", "nah am Tief", "Preis nah am Tief"]];
const prOk = (g, f) => !!g.mpp && (f !== "near" || !!g.mpp.near);
const LANG_FILTER = [["", "alle"], ["de", "mit Deutsch"], ["miss", "DE fehlt"], ["nde", "ohne Deutsch"]];
// „DE fehlt“, außer du hast es unter Zu erledigen ignoriert (0.10.12); dann zählt es als „ohne Deutsch“
const deMiss = g => g.de?.st === "missing" && !g.de.ign;
function langOk(g, f){
  const de = (g.langs || []).includes(g.eshop ? "german" : "De"), miss = deMiss(g);
  return f === "de" ? de : f === "miss" ? miss : f === "nde" ? !!(g.retro || g.eshop && g.langs?.length) && !de && !miss : true;
}
const platformOf = g => g.sw1 ? "Switch" : g.system;
const gameStores = g => g.stores?.length ? g.stores : g.store ? [g.store] : [];
// Familien (0.7.4): oben nur Alle, PC, VR und je Familie ein Reiter; die einzelnen Konsolen klappen rechts
// daneben heraus, sobald die Familie gewählt ist. Alles außer PlayStation und Nintendo steht unter „Weitere“
// (Entscheidung 27.10.2026). Eine Familie mit nur einem System steht als dieses System da
const FAMS = [["@ps", "PlayStation", n => /^PS/.test(n)], ["@nin", "Nintendo", n => NINTENDO.has(n)],
  ["@more", "Weitere", n => n !== "PC" && n !== "VR"]];
// 0.11.49: je System nur einmal bestimmt (beim Filtern fragte jedes Spiel bei jedem Zeichnen erneut, gemessen ~9 ms)
const FAM_OF = new Map();
const famOf = n => { let f = FAM_OF.get(n); if(f === undefined){ f = (FAMS.find(x => x[2](n)) || [""])[0]; FAM_OF.set(n, f); } return f; };
const famName = k => (FAMS.find(f => f[0] === k) || [k, k])[1];
// „Alle“ zeigt jedes Spiel einmal: die VR-Zeile eines PC-Spiels (vrv) steht nur im Reiter VR (0.11.22, ab 0.11.27 so)
const inSys = (g, sys) => !sys ? !g.vrv : sys[0] === "@" ? famOf(g.system) === sys : g.system === sys;
// Erscheinungsjahr als Zahl (0: unbekannt). „ab“ schließt das Jahr ein, „vor“ nicht; ohne Jahr fällt ein Spiel
// heraus, sobald einer der beiden Filter gesetzt ist (0.10.27)
const yearOf = g => Number(g.year) || 0;
const yearOk = (g, d) => { const y = yearOf(g); return y > 0 && y >= d.y0 && (!d.y1 || y < d.y1); };
const yLabel = d => [d.y0 && `ab ${d.y0}`, d.y1 && `vor ${d.y1}`].filter(Boolean).join(", ");
const hasLan = g => !!g.plm?.lan || !!g.mp?.includes("lan");
const lanLauncher = g => !g.guess && (g.aliases?.length || gameStores(g).length <= 1) ? g.store || "" : "";
const lanSize = g => g.plm?.lan?.[0] || 0;
function lanVersions(g, d){
  return [g, ...(g.launcher_players || [])].filter(v => hasLan(v)
    && (!d.st || (g.system === "PC" ? lanLauncher(v) === d.st : gameStores(v).includes(d.st)))
    && d.mp.every(m => m === "lan" || v.mp?.includes(m))
    && (lanSize(v) || 2) >= d.min);
}
function dFilter(d){
  const q = d.q.trim().toLowerCase(), cut = new Date(Date.now() - 730 * 864e5).toISOString().slice(0, 10);
  const lan = d.mp.includes("lan");
  return allGames().filter(g => inSys(g, d.sys) && (d.sys || !d.pf.length || d.pf.includes(platformOf(g)))
    && (!d.sw || (d.sw === "s1") === !!g.sw1) && kFilter(g, d)
    && (lan ? lanVersions(g, d).length > 0 : d.mp.every(m => g.mp.includes(m))
      && (!d.min || (g.players || (g.mp.length ? 2 : 0)) >= d.min)
      && (!d.st || gameStores(g).includes(d.st)))
    // mehrere Genres: eines davon genügt, mit gop „and“ alle
    && (!d.g.length || (d.gop === "and" ? d.g.every(x => g.genres.includes(x)) : d.g.some(x => g.genres.includes(x))))
    // ausgeschlossene Genres (0.10.27): eines davon genügt, und das Spiel fällt heraus
    && !d.gnot.some(x => g.genres.includes(x)) && (!(d.y0 || d.y1) || yearOk(g, d)) && (!d.sc || (g.score ?? -1) >= d.sc)
    && (!d.old || (g.added && g.added < cut)) && (!d.lang || langOk(g, d.lang)) && (!d.me || meOk(mine(g), d.me)) && (!d.mix || d.me === "ign" || !mine(g).ign) && (!d.pl || plOk(g, d.pl)) && (!d.cb || g.lib?.crossbuy === true) && (!d.vm || vrMod(g)) && (!d.wh || !!g.wheel) && (!d.xp || !!g.xp?.on) && (!d.pa || paOk(g, d.pa)) && (!d.pr || prOk(g, d.pr)) && (d.mix !== "mates" || g.mpp?.mate) && (!d.vr || (g.vr && !g.vr_guess))
    && (!q || g.name.toLowerCase().includes(q) || g.dev.toLowerCase().includes(q) || (g.pub || "").toLowerCase().includes(q) || g.genres.some(x => x.toLowerCase().includes(q))
      || !!g.lib?.note?.toLowerCase().includes(q) || (g.own && [g.own.series, g.own.coll, g.own.genre, g.own.sub, g.fname].some(x => (x || "").toLowerCase().includes(q)))));
}
function dSort(rows, d, cols){
  if(d.sort === "random" && !V.sorts.find){
    const r = mulberry(d.seed || 1), a = rows.slice();
    for(let i = a.length - 1; i > 0; i--){ const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }
  const by = {score: g => -(g.score ?? -1), gem: g => -g.gem, known: g => -(g.reviews ?? -1), added: g => g.added ? -Date.parse(g.added) : 0,
              played: g => g.lp ? -Date.parse(g.lp) : 0, price: g => g.mpp ? g.mpp.best : 1e9,
              year: g => -(Number(g.year) || 0)}[d.sort];
  const out = by ? rows.slice().sort((a, b) => by(a) - by(b) || a.name.localeCompare(b.name, "de")) : rows;
  return sortRows("find", out, Object.fromEntries([["title", g => g.name]].concat(cols.map(c => [c.k, c.sort]))));
}
/* Sortieren per Klick auf Spaltenköpfe (wie im eShopKompass): V.sorts[Tabelle] = {k, dir}. Erster Klick
   in Leserichtung (bei Wertungen und Zahlen, wo mehr besser ist, absteigend), zweiter andersherum,
   dritter zurück zur gewählten Sortierung. Leere Werte stehen immer am Ende. */
function sortRows(t, arr, keys){
  const s = V.sorts[t], f = s && keys[s.k];
  if(!f) return arr;
  const empty = v => v === null || v === undefined || v === "" || (typeof v === "number" && !isFinite(v));
  return arr.map((x, i) => [x, f(x), i]).sort((a, b) => {
    const ea = empty(a[1]), eb = empty(b[1]);
    if(ea || eb) return (ea - eb) || (a[2] - b[2]);
    const c = typeof a[1] === "string" ? a[1].localeCompare(b[1], "de") : a[1] - b[1];
    return c * s.dir || (a[2] - b[2]);
  }).map(x => x[0]);
}
function gTh(k, label, tip, cls = "", d0 = 1, t = "find"){
  const s = V.sorts[t], on = !!(s && s.k === k);
  return `<span class="sth ${on ? "on" : ""} ${cls}" role="columnheader" tabindex="0" data-act="tsort" data-t="${t}" data-k="${k}"${d0 < 0 ? ` data-d0="-1"` : ""} title="${esc(tip ? tip + " · " : "")}Klick sortiert"${on ? ` aria-sort="${s.dir > 0 ? "ascending" : "descending"}"` : ""}>${label}<span class="sa">${on ? (s.dir > 0 ? "▲" : "▼") : ""}</span></span>`;
}
// Drei Vorschläge, gewichtet: Wertung über 60 und Geheimtipp-Wert machen ein Spiel wahrscheinlicher
function dPick(rows, seed, k = 3){
  const r = mulberry(seed || 1), pool = rows.slice(), out = [];
  const w = g => 1 + Math.max(0, (g.score ?? 60) - 60) / 10 + g.gem * 4;
  while(out.length < k && pool.length){
    let x = r() * pool.reduce((s, g) => s + w(g), 0), i = 0;
    while(i < pool.length - 1 && (x -= w(pool[i])) > 0) i++;
    out.push(pool.splice(i, 1)[0]);
  }
  return out;
}
function setMix(k){
  const m = MIXES.find(x => x[0] === k);
  if(!m) return;
  if(k === "wild"){
    // würfeln, bis mindestens drei Spiele übrig bleiben
    const kinds = ["coop", "couch", "online", "lan", "", ""], r = mulberry(newSeed());
    for(let i = 0; i < 30; i++){
      const d = Object.assign({}, D0, {sys: V.d.sys, pf: V.d.pf, mp: [kinds[Math.floor(r() * kinds.length)]].filter(Boolean),
        g: [C.genres[Math.floor(r() * C.genres.length)]].filter(Boolean), sc: r() < .5 ? 70 : 0});
      if(dFilter(d).length >= 3 || i === 29){ V.d = d; break; }
    }
  } else if(m[3]) V.d = Object.assign({}, D0, m[3], {sys: V.d.sys, pf: V.d.pf});
  V.d.mix = k;
  V.d.seed = newSeed();
  V.d.n = D0.n;
  if(k !== "one") delete V.sorts.find;
}
/* Filter zum Zuklappen (0.11.78): Mischungen und Filter stehen unter dem Knopf „Filter“ in der Suchleiste. Am Handy startet
   das zu, am PC offen; was du wählst, merkt sich das Gerät (V.folds["d-filter"] wie die übrigen Klappen, true heißt zu).
   Die Zahl am Knopf: wie viele Filter gerade wirken (ohne Suche, Sortierung und Reiter). Ab 0.11.79 hat der Knopf ein Regler-Symbol
   und keinen Pfeil, ist nie gefüllt; offen werden Rahmen und Symbol leicht türkis (Entscheidung 23.12.2026: ein „dauerhaft aktivierter“ Knopf irritierte) */
// Regler-Symbol vor „Filter“ (0.11.79): zeigt, dass der Knopf Einstellungen aufklappt, ohne Pfeil wie bei den Menüs
const DF_ICON = `<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M2.5 4.5h11M2.5 11.5h11"/><circle cx="10.5" cy="4.5" r="1.8" fill="var(--card)"/><circle cx="5.5" cy="11.5" r="1.8" fill="var(--card)"/></svg>`;
const DF_NARROW = "(max-width:760px)";
const dfOpen = () => "d-filter" in V.folds ? !V.folds["d-filter"] : !matchMedia(DF_NARROW).matches;
function dfCount(d){
  const one = ["sw", "hr", "usk", "min", "st", "sc", "old", "lang", "me", "pl", "cb", "vm", "wh", "vr", "xp", "pa", "pr"].filter(k => d[k]).length;
  return one + ["pf", "how", "mp", "g", "gnot"].reduce((n, k) => n + (d[k]?.length || 0), 0) + (d.y0 || d.y1 ? 1 : 0);
}
const dfBtn = d => { const open = dfOpen(), n = dfCount(d);
  return `<button class="dfbtn" data-act="dfold" aria-expanded="${open}" aria-controls="dfold" title="${open ? "Mischungen und Filter zuklappen" : "Mischungen und Filter zeigen"}">${DF_ICON}Filter${n ? ` <span class="cnt">${n}</span>` : ""}</button>`; };
const dLabel = d => [d.how.map(h => (K_HOW.find(x => x[0] === h) || [h, h])[1]).join(" + "), d.mp.map(m => C.mp_label[m] || m).join(" + "),
  d.hr && (d.hr > 0 ? `bis ${d.hr} h` : `ab ${-d.hr} h`), d.usk && `USK bis ${d.usk}`, d.min && `ab ${d.min} Spieler`, d.g.join(d.gop === "and" ? " und " : " oder "), d.gnot.map(x => `ohne ${x}`).join(", "), yLabel(d) && `erschienen ${yLabel(d)}`, d.st,
  d.sc && `Wertung ab ${d.sc}`, d.old && "über zwei Jahre in der Sammlung", d.me && (G_STF.find(x => x[0] === d.me) || ["", ""])[1], d.pl && (G_PL.find(x => x[0] === d.pl) || ["", ""])[1],
  d.cb && "Crossbuy", d.vm && "VR per Mod", d.vr && "VR", d.wh && "SimRacing", d.xp && "Crossplay", d.pa && `Spielfläche ${(PA_FILTER.find(x => x[0] === d.pa) || ["", d.pa])[1]}`, d.pr && (PR_FILTER.find(x => x[0] === d.pr) || ["", ""])[2], d.lang && (LANG_FILTER.find(x => x[0] === d.lang) || ["", ""])[1], d.q && `„${d.q}“`].filter(Boolean).join(", ");
