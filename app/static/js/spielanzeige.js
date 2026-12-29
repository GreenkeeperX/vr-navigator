"use strict";

/* Zellen. Leer heißt grauer Strich; violett (.gxc): nur eine Quelle oder geschätzt, der Tooltip sagt woher */
const G_NIL = `<span class="hint">–</span>`;
// Wertung (wie im eShopKompass): fein gestuft von Rot über Gelb nach Grün, Skala 50 bis 95
const gScoreHue = v => Math.round(Math.max(0, Math.min(1, (v - 50) / 45)) * 125);
// Zusammenfassung der Steam-Rezensionen auf Deutsch, wie im Steam-Store
const RDESC = {"Overwhelmingly Positive": "Äußerst positiv", "Very Positive": "Sehr positiv", "Positive": "Positiv",
  "Mostly Positive": "Größtenteils positiv", "Mixed": "Ausgeglichen", "Mostly Negative": "Größtenteils negativ",
  "Negative": "Negativ", "Very Negative": "Sehr negativ", "Overwhelmingly Negative": "Äußerst negativ"};
const gScore = (v, tip, unit = " %") => v == null ? "" : `<span class="gsc" style="--sh:${gScoreHue(v)}" title="${esc(tip)}">${v}${unit}</span>`;
/* Trend und Pflege (0.8.18): ein Pfeil neben der Steam-Wertung, wenn die letzten 30 Tage mindestens 8 Punkte besser
   (grün) oder schlechter (rot) bewertet sind als insgesamt; die Zahlen im Tooltip. „ruht“: über ein Jahr ohne Update */
function trendTip(t){
  const span = t.src === "steam" ? "Letzte 30 Tage" : `Seit ${day(t.since)} (eigene Messung)`;
  return `${span}: ${t.recent} % positiv aus ${num(t.n)} Rezensionen, insgesamt ${t.all} %`;
}
const trendMark = t => !t || t.dir === "flat" ? "" : `<span class="tr ${t.dir}" title="${esc(trendTip(t))}">${t.dir === "up" ? "↗" : "↘"}</span>`;
const trendText = t => !t ? "" : `<span title="${esc(trendTip(t))}">${t.dir === "up" ? "steigend" : t.dir === "down" ? "fallend" : "gleichbleibend"}${trendMark(t) ? " " + trendMark(t) : ""} <span class="hint">(${t.recent} % gegen ${t.all} %)</span></span>`;
const CARE = {fresh: "gepflegt", ok: "", stale: "ruht"};
const careMark = c => c?.state === "stale" ? `<span class="b care" title="${esc(`Letztes Update laut Steam-Neuigkeiten am ${day(c.date)}, über ein Jahr her`)}">ruht</span>` : "";
// Wachstum der Meta-Bewertungen (0.10.1): neue Bewertungen je 30 Tage aus eigenen Messungen, nur ein Hinweis
const growTip = g => `Meta nennt keine Spielerzahlen. Neue Meta-Bewertungen: etwa ${g.per30} je 30 Tage (gemessen seit ${day(g.since)}, ${g.src === "vrdb" ? "VRDB" : "QuestStoreDB"}). Viele neue Bewertungen sprechen dafür, dass das Spiel noch gekauft und gespielt wird; nur ein Hinweis`;
// Üblicher Steam-Rabatt (0.10.0): aus dem eigenen Verlauf je Alter des Spiels; die Marke nur, wenn ein laufendes Angebot
// deutlich darunter liegt. Keine Vorhersage, nur die Zahl, auf der sie beruht (Entscheidung 02.11.2026)
const usualTip = u => `Bei Steam lag der Rabatt für Spiele im Alter von ${u.band} in deinem Preisverlauf meist bei ${u.pct} % (Median aus ${u.n} Angeboten); jetzt ${u.now ? u.now + " %" : "kein Angebot"}.${u.peak ? ` Nächster Monat, in dem es bisher viele Angebote gab: ${u.peak}.` : ""}${u.price != null ? ` Am PC steht das nur da, weil so ein Angebot (${eur(u.price)}) unter dem günstigsten Preis jetzt läge und nah am Tief.` : ""} Keine Vorhersage.`;
const usualMark = u => !u?.mark ? "" : `<span class="b usq" title="${esc(usualTip(u))}">üblich −${u.pct} %</span>`;
// Steam-Angebote des Spiels selbst (0.10.2): wann zuletzt, wie oft bisher; nur aus dem eigenen Verlauf, keine Vorhersage
const weeksAgo = d => { const n = Math.round((Date.now() - new Date(d + "T12:00:00")) / 864e5); return n < 14 ? `vor ${n} ${n === 1 ? "Tag" : "Tagen"}` : `vor ${Math.round(n / 7)} Wochen`; };
const rhythmText = x => !x ? "" : (x.on ? "läuft gerade" : `zuletzt ${weeksAgo(x.last)}`) + (x.gap ? ` <span class="hint">(bisher etwa ${gapText(x.gap)})</span>` : "");
const rhythmTip = x => !x ? "" : `Aus deinem Preisverlauf bei Steam: ${x.n} ${x.n === 1 ? "Angebot" : "Angebote"}, das letzte ab ${day(x.last)}${x.gap ? `; zwischen zwei Angeboten lagen meist ${x.gap} Tage` : ""}. Keine Vorhersage.`;
const bundleTip = b => `Paket bei Meta für ${eur(b.price)} mit ${b.n} Spielen, darin deine Wünsche ${b.wished.join(", ")} (einzeln zusammen ${eur(b.wish_sum)}). `
  + `Alle ${b.open} Spiele darin, die du noch nicht hast, kosten einzeln ${eur(b.sum)}${b.unpriced ? ` (${b.unpriced} ohne Preis)` : ""}`
  + `; das Paket spart ${b.save >= 0 ? eur(b.save) : "nichts"} gegenüber den Einzelpreisen.`;
const usualText = u => !u ? "" : `−${u.pct} %${u.price != null ? ` = ${eur(u.price)}` : ""} <span class="hint">(${esc(u.band)}, jetzt ${u.now ? "−" + u.now + " %" : "kein Angebot"})</span>`;
const dropMark = d => !d ? "" : `<span class="b go" title="${esc(`${d.shop ? `${SHOP[d.shop]}: ` : ""}${d.pct} % unter dem üblichen Preis von ${eur(d.usual)} (Median der letzten ${d.days} Tage, eigener Preisverlauf${d.shop ? "" : " aus gg.deals"})`)}">Preissturz</span>`;
/* Genres als Blasen, Farbton nach Verwandtschaft (wie im eShopKompass): Action und Kampf rot, Tempo
   orange bis gelbgrün, Plattformer gelb, ruhiges Leben grün, Erkunden türkis bis cyan, Denken blau bis
   indigo, Gesellig rosa bis magenta, Sonstiges grau. Violett bleibt frei, es heißt „prüfen“ */
const G_HUE = {"Action": 4, "Kampfspiel": 352, "Prügelspiel": 352, "Shooter": 14, "Arcade": 26, "Rennspiel": 36, "Rennen": 36, "Sport": 66,
  "Plattformer": 48, "Simulation": 128, "Aufbau": 118, "Survival": 150, "Roguelike": 158, "Abenteuer": 172, "Metroidvania": 182, "Rollenspiel": 194,
  "Puzzle": 212, "Lernen": 204, "Strategie": 232, "Brettspiel": 242, "Kartenspiel": 250, "Party": 330, "Musik": 316, "Rhythmus": 316, "Horror": 0,
  "Visual Novel": 300, "Point & Click": 168, "Stealth": 222, "Sandbox": 140, "Karten und Brett": 246, "Quiz": 222, "Casual": 100};
const gTag = n => { const h = G_HUE[n]; return `<span class="chip gg" style="${h === undefined ? "--gh:0;--gg-s:0%;--gg-ts:0%" : `--gh:${h}`}">${esc(n)}</span>`; };
/* Herkunft (0.6.1, wie im eShopKompass): kein Zeichen. Mit Steam-Details abgeglichen (src „steam“) gilt,
   was Playnite und Steam beide sagen; sagt es nur eine Quelle, ist der Wert dezent violett (.gxc) und der
   Tooltip nennt die Quellen. Ohne Steam-Details gilt alles nur laut Playnite */
// 0.8.0: IGDB ist eine weitere Quelle; g.srcs nennt alle, die zu dem Spiel etwas sagen
const chk = g => g.src === "steam" || !!g.ig;
const srcList = g => (g.srcs || ["Playnite"]).join(", ").replace(/, ([^,]+)$/, " und $1");
const one = (g, list, x) => chk(g) && !(list || []).includes(x);
// In der Zeile einzeilig: was nicht passt, zählt „+n“ (siehe fitTags); in den Einzelheiten alle
function gGenres(g, all){
  if(!g.genres.length) return "";
  const two = chk(g) || !!g.genre_r?.g?.length;      // 0.11.52: auch die Recherche zählt als zweite Quelle
  const only = two ? g.genres.filter(x => !(g.gc || []).includes(x)) : [];
  const tip = two ? (only.length ? `Nur eine Quelle (${srcList(g)}): ${only.join(", ")}; die übrigen nennen zwei` : `${srcList(g)} einig`) : g.eshop ? ESH
    : g.retro ? (g.own?.genre ? `Zuerst dein Genre aus der Ordner-Liste (${g.own.genre})${g.lgen?.length ? `; libretro: ${g.lgen.join(", ")}` : ""}` : g.lgen?.length ? "Laut libretro-database" : "") : "Laut Playnite";
  return `<span class="gtags${all ? "" : " fit"}" title="${esc(tip)}">${genreOrder(g.genres).map(gTag).join("")}</span>`;
}
function gYear(g){
  if(!g.year) return "";
  const tip = g.src === "steam" ? (g.year_ok ? "Playnite und Steam einig" : `Playnite ${g.year === g.syear ? "ohne Jahr" : "und Steam verschieden"}${g.syear ? `, Steam ${g.syear}` : ""}`)
    : ["GameTDB", "DekuDeals", "Wikidata"].includes(g.year_src) ? `Laut ${g.year_src}` : g.ig ? (g.year_src === "IGDB" ? "Laut IGDB" : g.year_ok ? `${g.retro ? "libretro" : "Playnite"} und IGDB einig` : `${g.retro ? "libretro" : "Playnite"} ${g.year}, IGDB ${g.iyear || "ohne Jahr"}`)
    : g.retro ? (g.year_src === "libretro" ? "Laut libretro-database" : "") : g.eshop ? ESH : "Laut Playnite";
  // Wie im eShopKompass: Erscheinen, Entwickler und Verlag im Tooltip (0.6.2), die Suche findet sie
  const who = [g.rel?.length > 4 && `Erschienen ${/^\d{4}-\d{2}$/.test(g.rel) ? "im" : "am"} ${relDay(g.rel)}`, g.dev && `Entwickler: ${g.dev}`, g.pub && g.pub !== g.dev && `Verlag: ${g.pub}`].filter(Boolean);
  const tdb = [g.tyear && `GameTDB ${g.tyear}`, g.dyear && `DekuDeals ${g.dyear}`, g.wyear && `Wikidata ${g.wyear}`].filter(Boolean);      // 0.10.13/0.10.14/0.10.16: andere Quelle, anderes Jahr
  return `<span class="${chk(g) && !g.year_ok || g.tyear || g.dyear || g.wyear ? "gxc" : ""}" title="${esc(who.concat(tip ? [tip] : [], tdb).join("\n"))}">${esc(g.year)}</span>`;
}
// 0.11.5: ein UEVR-Profil, das laut Recherche schlecht läuft, ist kein Hinweis mehr
const vrMod = g => !!(g.vrmod?.length || g.nexus?.vr?.length || g.vorpx || g.vrmod_r?.ok || g.f2vr?.length || (g.uevr && g.uevr_r?.v !== "schlecht"));
const UEVR_Q = {gut: "gut spielbar", spielbar: "spielbar mit Abstrichen", schlecht: "schlecht spielbar"}, UEVR_CTL = {"6dof": "6DOF", "3dof": "3DOF", gamepad: "Gamepad"};
const uevrResText = x => `Recherche: UEVR ${UEVR_Q[x.v] || x.v}${UEVR_CTL[x.ctl] ? `, ${UEVR_CTL[x.ctl]}` : ""}${x.profil ? `, Profil ${x.profil}` : ""}${x.probleme ? `; Probleme: ${x.probleme}` : ""}`;
// Flat-to-VR (0.10.28): Ports laut Flat2VR Index (ein aufgegebener allein zählt nur als Hinweis), UEVR-Profile laut UEVR Hub (Hinweis)
const F2_ST = {alpha: "Alpha", beta: "Beta", stable: "stabil", abandoned: "aufgegeben"};
const F2_PLAT = {pcvr: "PCVR", standalone: "Quest ohne PC", both: "PCVR und Quest ohne PC"};
const F2_PLAT_K = {standalone: "Quest", both: "PCVR + Quest"};      // 0.11.22: kurz in den Einzelheiten
const F2_CTL = {"6dof": "Bewegungssteuerung", "3dof": "3DOF", gamepad: "Gamepad", mixed: "Steuerung gemischt"};
const f2Live = g => (g.f2vr || []).filter(p => p.st !== "abandoned");
// 0.11.12: Einträge der VRMods-List (from "vrml") neben dem Flat2VR Index; Komfort 1 bis 3 laut Liste
const F2_FROM = p => p.from === "vrml" ? "VRMods-List (CC BY 4.0)" : "Flat2VR Index";
const F2_COMFORT = {1: "angenehm", 2: "mittel", 3: "fordernd"};
const f2Short = p => [p.name + (p.by?.length && p.from === "vrml" ? ` von ${p.by.join(", ")}` : "") + (p.st ? ` (${F2_ST[p.st] || p.st})` : ""), F2_PLAT[p.plat], p.from === "vrml" && "laut VRMods-List"].filter(Boolean).join(", ");
const uevrText = u => `${u.n === 1 ? "UEVR-Profil" : `${u.n} UEVR-Profile`}${[u.dof === "6dof" ? "6DOF" : u.dof === "3dof" ? "3DOF" : "", u.mc && "Bewegungssteuerung"].filter(Boolean).length ? ` (${[u.dof === "6dof" ? "6DOF" : u.dof === "3dof" ? "3DOF" : "", u.mc && "Bewegungssteuerung"].filter(Boolean).join(", ")})` : ""}`;
// Wertung nach Rangfolge (0.8.0); eine Ersatzquelle grau und kursiv wie OpenCritic im eShopKompass
function gSc(g){
  if(g.score == null) return "";
  if(g.eshop) return gScore(g.score, `${g.score_src}, laut eShopKompass`, "");
  if(g.score_src === "Steam") return gScore(g.score, `Anteil positiver Steam-Rezensionen (${g.reviews != null ? num(g.reviews) : "–"})`);
  const tip = `${g.score_src === "IGDB Kritik" ? `IGDB: Kritiker-Wertung aus ${g.score_n} Tests` : `IGDB: Gesamtwertung aus ${num(g.score_n)} Bewertungen, keine Kritiker-Wertung`}${g.reviews != null && g.reviews < 50 ? `; Steam: erst ${num(g.reviews)} Rezensionen` : ""}`;
  return g.score_alt ? `<span class="galt" title="${esc(tip)}">${g.score}</span>` : gScore(g.score, tip, "");
}
// Rezensionen (0.8.23): Steam-Zahl kurz; bei VR-Titeln die Zahl der Meta-Bewertungen im Tooltip
const kNum = n => n >= 1e6 ? `${String(Math.round(n / 1e5) / 10).replace(".", ",")} Mio.` : num(n);
function gRev(g){
  const m = g.lib?.rating?.meta;
  if(g.reviews == null) return "";
  return `<span title="${esc([`${num(g.reviews)} Steam-Rezensionen${g.rdesc ? ` (${RDESC[g.rdesc] || g.rdesc})` : ""}`, m?.n && `${num(m.n)} Bewertungen im Meta Store`].filter(Boolean).join("\n"))}">${kNum(g.reviews)}</span>`;
}
// Aktiv (0.8.23): Steam-Spieler gerade eben; VR-Titel aus der Messung des Titels (mit Spitze), PC-Spiele wöchentlich
const gAct = g => { const p = g.lib?.measured?.players; return p && p.now != null ? p : g.active || null; };
function gActive(g){
  const p = gAct(g);
  if(!p) return "";
  return `<span title="${esc(p.peak != null ? `Gerade eben (${when(p.at)}); Spitze ${num(p.peak || p.now)} seit ${day(p.since)}` : `Steam-Spieler am ${day(p.at)}`)}">${num(p.now)}</span>`;
}
// max. Spieler: die Zahl, die Arten im Tooltip. „2+“ für Mehrspieler ohne Zahl, „1“ bei belegtem Einzelspieler.
const PL_SRC = s => ({"IGDB": "Laut IGDB", "PCGamingWiki": "Laut PCGamingWiki", "IGDB, PCGamingWiki": "IGDB und PCGamingWiki einig", "libretro": "Laut libretro-database", "Playnite": "Laut Playnite", "LaunchBox": "Laut LaunchBox-Datenbank, ohne Angabe ob online oder an einem Gerät; keine andere Quelle nennt eine Zahl", "Recherche": "Aus der Recherche, keine Datenbank nennt eine Zahl", "Recherche mit zwei Quellen": "Aus der Recherche, von zwei Websites belegt; keine Datenbank nennt eine Zahl"})[s] || (s ? `Laut ${s}` : "");
const plSolo = g => !!g.solo_src && !g.players && !(g.mp || []).length && !Object.keys(g.plm || {}).length;
const plSort = g => g.players || ((g.mp || []).length ? 2 : plSolo(g) ? 1 : null);
// Crossplay (0.10.0): Partien über Plattformen hinweg, laut PCGamingWiki (mit Plattformen) und Steam-Kategorie
// 0.10.2: Bezeichnung mit Quelle, damit sie sich von „Crossplay Quest/PC“ aus der Recherche abhebt; Steam nennt keine
// Plattformen, die Kategorie gilt oft auch für Windows mit Mac oder Linux
const xpLabel = x => `Crossplay (${x.src.replace("PCGamingWiki", "PCGW").replace(", ", "/")})`;
const xpTip = x => `Crossplay: gemeinsame Partien über Plattformen hinweg${x.with?.length ? ` (${x.with.join(", ")})` : ""}; laut ${x.src}${x.src.includes(",") ? ", bestätigt" : ""}${x.doubt ? `. Widerspruch: ${x.doubt}` : ""}${!x.with?.length && x.src === "Steam" ? ". Steam nennt keine Plattformen; das kann auch nur PC-Systeme meinen, nicht Quest mit PC" : ""}`;
// 0.10.3 (Entscheidung 02.11.2026): kein Zeichen an der Spielerzahl mehr, sondern eine Marke am Namen; violett aus nur einer Quelle
const xpMark = x => !x?.on ? "" : `<span class="b${x.doubt || !x.src.includes(",") ? " gxc" : ""}" title="${esc(xpTip(x))}">Crossplay</span>`;
const xpText = x => !x ? "" : x.on ? `ja${x.with?.length ? ` <span class="hint">(${esc(x.with.join(", "))})</span>` : ""}${x.doubt ? ` <span class="b warn">${esc(x.doubt)}</span>` : ""}` : "nein";
const gMaxPl = g => gMaxPl0(g);
const plDoubtTip = g => `Widerspruch: ${PL_SRC(g.pl_doubt.src).replace(/^Laut /, "laut ")} höchstens ${g.pl_doubt.n} Spieler, eine andere Quelle nennt Mehrspieler. Zahl unbekannt`;
// 0.11.90: eine 1 nur für ein Gerät (DekuDeals „Offline: 1“) widerspricht einem Online-Modus nicht
const plLocalTip = g => `An einem Gerät ${g.pl_local.n} Spieler (laut ${g.pl_local.src}); für den Mehrspieler nennt keine Quelle eine Zahl`;
function gMaxPl0(g){
  const kinds = plKinds(g, false);
  // 0.11.89: nennt eine Quelle Mehrspieler und eine andere höchstens 1 Spieler, gilt die 1 nicht; „2+“ violett mit beiden Angaben
  if(!g.players && g.pl_doubt && (g.mp || []).length) return `<span class="gxc" title="${esc(plDoubtTip(g) + (kinds ? `\n${kinds}` : ""))}">2+</span>`;
  if(!g.players && g.pl_local && (g.mp || []).length) return `<span class="hint" title="${esc(plLocalTip(g) + (kinds ? `\n${kinds}` : ""))}">2+</span>`;
  if(!g.players) return (g.mp || []).length ? `<span class="hint" title="${esc(`Mehrspieler, keine Quelle nennt eine Zahl${kinds ? `\n${kinds}` : ""}`)}">2+</span>`
    : plSolo(g) ? `<span class="${["Playnite", "Recherche"].includes(g.solo_src) ? "gxc" : "hint"}" title="Einzelspieler laut ${esc(g.solo_src)}">1</span>` : "";
  // 0.10.13: pl_tdb heißt, GameTDB nennt dieselbe Zahl; pl_lr, dass libretro IGDB vorher schon bestätigt hatte
  const okBy = [g.pl_ok && (!g.pl_tdb || g.pl_lr) ? "libretro" : "", g.pl_tdb ? "GameTDB" : "", g.pl_deku ? "DekuDeals" : "", g.pl_wd ? "Wikidata" : ""].filter(Boolean).join(" und ");
  const from = g.pl_src === "IGDB" ? `Laut IGDB${okBy ? " und " + okBy : ""}` : g.pl_src === "libretro" ? `Laut libretro-database${g.pl_tdb ? " und GameTDB" : g.ig ? ", IGDB nennt keine Zahl" : ""}`
    : g.pl_src === "GameTDB" ? `Laut GameTDB (Spieler an einer Konsole)${g.ig ? ", IGDB nennt keine Zahl" : ""}`
    : g.pl_src === "DekuDeals" || g.pl_src === "Wikidata" ? `Laut ${g.pl_src}${g.ig ? ", IGDB nennt keine Zahl" : ""}` : g.pl_src === "Playnite" || !g.pl_src ? (g.ig ? "Nur laut Playnite, IGDB nennt keine Zahl" : "Laut Playnite") : PL_SRC(g.pl_src);
  // 0.10.1: Zahl nur aus der Recherche: violett
  if(g.pl_src === "Recherche" || g.pl_src === "LaunchBox") return `<span class="gxc" title="${esc(from + (kinds ? `\n${kinds}` : ""))}">${g.players}</span>`;
  if(g.pl_src === "Recherche mit zwei Quellen") return `<span title="${esc(PL_SRC(g.pl_src) + (kinds ? `\n${kinds}` : ""))}">${g.players}</span>`;
  return `<span class="${g.pl_src && !g.pl_src.includes("IGDB") && !g.pl_src.includes("PCGamingWiki") && g.ig && !g.pl_tdb && !g.pl_deku && !g.pl_wd ? "gxc" : ""}" title="${esc(from + (g.pl_deku && g.pl_src !== "IGDB" ? "; DekuDeals nennt dieselbe Zahl" : "") + (g.pl_wd && g.pl_src !== "IGDB" ? "; Wikidata nennt dieselbe Zahl" : "") + (g.solo_alt ? `; ${g.solo_alt} führt nur Einzelspieler` : "") + (kinds ? `\n${kinds}` : ""))}">${g.players}</span>`;
}
function gLan(g, d){
  return lanVersions(g, d).sort((a, b) => lanSize(b) - lanSize(a)).map(v => {
    const n = lanSize(v), label = g.system === "PC" ? lanLauncher(v) || "Launcher unbekannt" : g.system;
    const tip = n ? PL_SRC(v.plm.lan[1]) : "LAN möglich, Höchstzahl unbekannt";
    return `<span title="${esc(tip)}">${esc(label)} <b>${n || "2+"}</b></span>`;
  }).join(" · ");
}
/* Spieler je Art, ab 0.9.7 die Zahl fett vorn: „8 online · 4 lokal · 2+ LAN“, Koop in einer eigenen Zeile darunter
   („4 online · 2 lokal“); ohne Zahl „2+“. html: mit Marken (violett, was nur eine Quelle nennt; Quelle im Tooltip),
   sonst Text für Tooltips */
const PL_MAIN = [["online", "online"], ["couch", "lokal"], ["split", "Splitscreen"], ["lan", "LAN"], ["mmo", "MMO"]];
const PL_COOP = [["coop_on", "online"], ["coop_off", "lokal"]];
function plParts(g, list, html){
  const plm = g.plm || {}, mp = g.mp || [];
  return list.filter(([k]) => !!plm[k] || mp.includes(k)).map(([k, l]) => {
    const p = plm[k], n = p ? String(p[0]) : k === "mmo" ? "" : "2+";
    if(!html) return n ? `${n} ${l}` : l;
    const tip = p ? `${PL_SRC(p[1])}${p[2] ? `; IGDB nennt ${p[2]}` : ""}` : "Mehrspieler, Zahl unbekannt";
    const mark = (!p && mp.includes(k) && one(g, g.mpc || [], k)) || p?.[1] === "Recherche" ? "gxc" : "";
    return `<span class="${mark}" title="${esc(tip)}">${n ? `<b>${n}</b> ` : ""}${esc(l)}</span>`;
  });
}
function plKinds(g, html){
  const plm = g.plm || {}, mp = g.mp || [], main = plParts(g, PL_MAIN, html), coop = plParts(g, PL_COOP, html);
  // Koop ohne Art: ob online oder lokal, sagt keine Quelle
  if(mp.includes("coop") && !plm.coop_on && !plm.coop_off)
    coop.push(html ? `<span class="${one(g, g.mpc || [], "coop") ? "gxc" : ""}" title="Online oder lokal, Zahl unbekannt"><b>2+</b></span>` : "2+");
  if(!main.length && !coop.length && mp.length) main.push(html ? `<span class="${g.pl_src === "LaunchBox" ? "gxc" : "hint"}" title="Mehrspieler, Art unbekannt${g.pl_src === "LaunchBox" ? "; Zahl laut LaunchBox" : ""}"><b>${g.players || "2+"}</b></span>` : "Art unbekannt");
  // 0.11.99: Höchstzahl ohne Art, neben den Arten ohne Zahl
  if(html && g.pl_src === "LaunchBox" && main.length && !main[0].includes("Art unbekannt")) main.push(`<span class="gxc" title="${esc(PL_SRC("LaunchBox"))}">höchstens <b>${g.players}</b></span>`);
  if(html) return {main: main.join(" · ") || (coop.length ? `<b>${g.players || "2+"}</b>` : ""), coop: coop.join(" · ")};
  return [main.length && main.join(", "), coop.length && `Koop: ${coop.join(", ")}`].filter(Boolean).join("\n");
}
// Spielfläche (0.11.7): Arten und Mindestfläche laut PCGamingWiki und Steam; aus Steam-Text gelesen violett (abgeleitet)
const PA_L = {sit: "im Sitzen", stand: "im Stehen", room: "Roomscale"};
const paArea = p => p.area ? `mind. ${p.area.map(x => String(x).replace(".", ",")).join(" × ")} m` : "";
function paText(p){
  if(!p) return "";
  const m = (p.m || []).map(x => PA_L[x]).join(", ");
  const modes = m && `<span class="${p.der || p.doubt ? "gxc" : ""}">${p.only ? "nur Roomscale" : esc(m)}</span>`;
  return [modes, p.area && `<span class="gxc">${paArea(p)}</span>`].filter(Boolean).join(" · ");
}
const paTip = p => !p ? "" : [p.m?.length && `Arten laut ${p.src}${p.der ? " (aus dem Text der Anforderungen gelesen)" : ""}`,
  p.area && `Mindestfläche laut ${p.asrc || "Steam"}, aus dem Text gelesen`, p.doubt && `Widerspruch: ${p.doubt}`].filter(Boolean).join("; ");
// Filter „Spielfläche“: geht im Sitzen, geht ohne Roomscale (Sitzen oder Stehen), Roomscale möglich
const PA_FILTER = [["", "egal"], ["sit", "im Sitzen"], ["stand", "ohne Roomscale"], ["room", "Roomscale"]];
const paOk = (g, k) => { const m = g.pa?.m || []; return k === "stand" ? !g.pa?.only && (m.includes("sit") || m.includes("stand")) : m.includes(k); };
// Zeilen „Spieler“ und „Koop“ der Einzelheiten; bei abweichenden Angaben mit Launcher
function plRows(g, row, store = ""){
  const k = plKinds(g, true);
  const launcher = store ? ` · ${esc(store)}` : "";
  const players = k.main || (store ? gMaxPl(g) : "");
  return row("Spieler" + launcher, players, "Je Art die höchste Zahl (IGDB, PCGamingWiki); „2+“: Zahl unbekannt; violett: nur eine Quelle") +
    row("Koop" + launcher, k.coop, "Gemeinsam gegen das Spiel, je Art die höchste Zahl") +
    row(g.xp ? xpLabel(g.xp) : "Crossplay", xpText(g.xp), g.xp ? (g.xp.on ? xpTip(g.xp) : `Laut ${g.xp.src} kein Crossplay`) : "") +
    (store ? "" : row("Spielfläche", paText(g.pa), paTip(g.pa)));
}
function vrScoreCell(g){
  const o = vrOwnScore(g.lib), st = g.lib.rating?.steam;
  if(!o) return st && st.pct == null ? `<span class="hint" title="Eine Wertung gibt es ab 50 Rezensionen">${num(st.n)} R.</span>` : "";
  const name = {meta: "Meta", steam: "Steam"};
  const tip = o.src ? `${name[o.src]}, die Fassung, die du besitzt` : "Keine Wertung für deine Fassung; die des anderen Ladens";
  const main = o.src ? gScore(o.v, tip) : `<span class="galt" title="${esc(tip)}">${o.v} %</span>`;
  return main + (o.src === "steam" ? trendMark(st?.trend) : "") +
    (o.alt ? ` <span class="galt valt" title="${esc(`${name[o.alt.src]} ist deutlich besser bewertet: ${o.alt.v} %`)}">${o.alt.src === "meta" ? "M" : "S"} ${o.alt.v}</span>` : "");
}
// Launcher bei PC-Spielen (laut Playnite; nur vermutet: violett), sonst das System, solange der Reiter es nicht schon sagt
function gSrc(g){
  if(g.system === "VR") return V.d.sys ? "" : esc(g.store || "VR");      // 0.11.22: in „Alle“ der Laden (meist Meta) statt „VR“
  if(g.system !== "PC") return V.d.sys && V.d.sys[0] !== "@" ? "" : esc(g.system);
  const stores = gameStores(g);
  const tip = g.store_doubt ? "Steam nennt unter dieser ID einen anderen Namen, und nichts sonst belegt sie (Zu erledigen, „Steam-ID der Sammlung“)."
    : g.itch_guess ? "itch vermutet: Playnite nennt keine Quelle, Steam kennt die Nummer nicht."
    : g.guess ? "Steam vermutet: Playnite lieferte eine kurze numerische ID, aber keine bekannte Quelle oder Kategorie."
    : (g.srcs || []).join(", ");
  return stores.length ? `<span class="${g.guess ? "gxc" : ""}" title="${esc(tip)}">${esc(stores.join(" · "))}</span>` : "";
}
// Sprache eines Retro-Spiels: Deutsch vor Englisch vor Japanisch, violett wenn nur aus der Region geschätzt
const LANG_SHORT = {De: "DE", En: "EN", Ja: "JP"};
function langBadge(g){
  if(!g.langs?.length) return "";
  // Switch (0.7.3): Sprachen laut Nintendo Europa, englische Namen
  if(g.eshop) return g.langs.includes("german") ? `<span title="Laut Nintendo Europa: Deutsch und ${g.langs.length - 1} weitere">DE</span>` : `<span class="gno" title="Laut Nintendo Europa ohne Deutsch: ${esc(g.langs.join(", "))}">ohne DE</span>`;
  const l = ["De", "En", "Ja"].find(x => g.langs.includes(x)) || g.langs[0];
  return `<span class="${g.lang_guess ? "gxc" : ""}" title="Sprachen ${g.de?.langs ? `laut No-Intro (über den Produktcode: ${esc(g.de.rel)})` : g.lang_dat ? "laut No-Intro (deine Datei steht genau so in der Fassungsliste)" : "laut Dateiname"}: ${esc(g.langs.join(", "))}${g.lang_guess ? " (nur aus der Region geschätzt)" : ""}${g.de?.st === "none" ? "; eine deutsche Fassung ist nicht bekannt" : ""}">${esc(LANG_SHORT[l] || l.toUpperCase())}</span>`;
}
const FASS_SHORT = {quest: "Quest besser", pc: "PC besser", gleich: "gleichwertig"};
const MP_SHORT = {lebendig: "lebendig", ruhig: "ruhig", tot: "tot", freunde: "nur Freunde", keiner: "keiner"};
// 0.11.61: Steam-Fassung in Deutschland gesperrt (library.row, steam_locked)
const lockMark = () => `<span class="b" title="Der deutsche Steam-Store zeigt das Spiel nicht, der US-Store schon: in Deutschland dort nicht zu kaufen">Steam: nicht in DE</span>`;
/* Preis für Mitspieler (0.11.83): wie die Preiszelle der PC-Wunschliste, ohne eigene Spalte „überm Tief“; der Abstand
   steht im Tooltip, nah am Tief (mitspieler.NEAR) mit Stern und grün */
function mppTip(p){
  return [`Am günstigsten: ${p.from || "gg.deals"} ${eur(p.best)}`, p.retail != null && `Händler ${eur(p.retail)}`, p.keyshops != null && `Keyshop ${eur(p.keyshops)}`,
    p.low != null && `Tief ${eur(p.low)}${p.over != null ? (p.over <= 0.005 ? ", jetzt am Tief" : `, jetzt ${Math.round(p.over * 100)} % darüber`) : ""}`,
    p.at && `Stand ${when(p.at)}`, p.url && "Klick öffnet die Angebote bei gg.deals"].filter(Boolean).join("\n");
}
function mppHtml(g){
  const p = g.mpp;
  if(!p) return "";
  const near = !!p.near;
  const cut = p.cut ? `<span class="b deal" title="${esc(`−${p.cut} % bei ${p.cut_shop}`)}">−${p.cut} %</span> ` : "";
  return `${cut}${near ? `<span class="star">★</span>` : ""}${extLink(p.url, `<span class="${near ? "g-buy" : ""}">${eur(p.best)}</span>`, mppTip(p))}`;
}
// Einzelheiten (0.11.83): Händler und Keyshop, das Tief und der Preisverlauf
function mppLine(g){
  const p = g.mpp;
  if(!p) return "";
  const near = !!p.near;
  const ways = [p.retail != null && `Händler ${eur(p.retail)}`, p.keyshops != null && `Keyshop ${eur(p.keyshops)}`].filter(Boolean).join(" · ") || `${esc(p.from)} ${eur(p.best)}`;
  const low = p.low == null ? "" : ` <span class="${near ? "g-buy" : "hint"}">(${p.over <= 0.005 ? "am Tief" : `Tief ${eur(p.low)}`})</span>`;
  return `${ways}${low} <button class="link" data-act="verlauf" data-mp="${esc(p.key || g.key)}" title="Kurve je Laden, Tief, Angebote der letzten 18 Monate">Preisverlauf</button>`;
}
// 0.11.85 (Entscheidung 23.12.2026): für alle nur, solange der Filter „Preis“ wirkt, auch für Gäste
const mppCols = d => !!d.pr;
function mppWo(g){
  const p = g.mpp;
  if(!p?.from) return "";
  const key = p.from === "Keyshop";
  return woChip(p.from, key ? "wo-key" : shopCls(p.from), `data-mp="${esc(p.key || g.key)}"`, key ? "Am günstigsten im Keyshop, laut gg.deals" : `Am günstigsten bei ${p.from}`);
}
const short = s => s.replace(/^vor /, "").replace(" Tagen", " T.").replace(" Monaten", " Mon.").replace(" Jahren", " J.");
/* Spalten je Reiter: eine Spalte erscheint nur, wenn ein Spiel im Reiter dafür einen Wert hat. d0 -1:
   erster Klick absteigend (mehr ist besser) */
const COLS = [
  {k: "own", l: "Besitz", w: "92px", vr: true, tip: "Wo du den Titel hast", cell: g => esc(g.store), sort: g => g.store},
  {k: "cb", l: "Crossbuy", w: "70px", vr: true, tip: "Gilt der Meta-Kauf auch am PC? Herkunft im Tooltip", d0: -1,
    cell: g => { const r = g.lib; if(r.crossbuy == null) return ""; const s = r.crossbuy_src, m = s === "Tabelle" ? " T" : "";
      return `<span class="${r.crossbuy ? "ok" : ""}${r.crossbuy_other || s === "Recherche" ? " ux" : ""}" title="${esc((r.crossbuy ? "Crossbuy" : "ohne Crossbuy") + (CB_FROM[s] ? ` (${CB_FROM[s]})` : "") + (r.crossbuy_other ? `; widerspricht: ${r.crossbuy_other}` : ""))}">${r.crossbuy ? "ja" : "nein"}${m}</span>`; },
    sort: g => g.lib.crossbuy == null ? null : +g.lib.crossbuy},
  {k: "vsc", l: "Wertung", w: "92px", cls: "r", vr: true, tip: "Wertung der Fassung, die du besitzt (Meta: Anteil 4 und 5 Sterne; Steam: Anteil positiver Rezensionen), bei beiden die bessere. Klein daneben: die andere Fassung, wenn sie deutlich besser bewertet ist", d0: -1,
    cell: vrScoreCell, sort: g => g.score},
  {k: "rev", l: "Rezensionen", w: "98px", cls: "r", both: true, tip: "Zahl der Steam-Rezensionen; bei VR-Titeln die Meta-Bewertungen im Tooltip", d0: -1, cell: gRev, sort: g => g.reviews},
  {k: "play", l: "Aktiv", w: "56px", cls: "r", both: true, tip: "Steam-Spieler gerade eben; wann gemessen im Tooltip", d0: -1, cell: gActive, sort: g => gAct(g)?.now ?? null},
  {k: "upd", l: "Update", w: "62px", cls: "r", vr: true, tip: "Letztes Steam-Update laut Entwickler",
    cell: g => { const u = g.lib.measured?.update; return u ? `<span class="${u.care?.state === "stale" ? "hint" : ""}" title="${esc(`${day(u.date)}: ${u.title}${u.care?.state === "stale" ? "\nÜber ein Jahr ohne Update" : ""}`)}">${short(agoDays(u.date))}</span>` : ""; },
    sort: g => g.lib.measured?.update ? -Date.parse(g.lib.measured.update.date) : null},
  {k: "op", l: "Recherche", w: "130px", vr: true, tip: "Aus Foren und Tests zusammengetragen, nicht geprüft (violett)",
    cell: g => { const o = g.lib.opinion; if(!o) return ""; const t = [o.fassung && FASS_SHORT[o.fassung], o.mehrspieler && "MP " + MP_SHORT[o.mehrspieler]].filter(Boolean).join(" · ");
      return `<span class="ux" title="Recherche aus Foren und Tests, nicht geprüft${o.stand ? ", " + esc(o.stand) : ""}">${esc(t || "Meinungen")}</span>`; },
    sort: g => g.lib.opinion?.fassung || null},
  {k: "pl", l: "max. Spieler", w: "88px", cls: "r", both: true, tip: "Höchste Spielerzahl laut IGDB, sonst libretro oder Playnite (violett); Mehrspieler-Arten im Tooltip und in den Einzelheiten", d0: -1,
    cell: gMaxPl, sort: g => g.players || null},
  // 0.11.83: Preise für Mitspieler; die Spalten nur, solange der Filter „Preis“ wirkt, etwa über „Günstig zum Mitspielen“
  // (Entscheidung 23.12.2026, ab 0.11.85 auch für Gäste; in den Einzelheiten steht der Preis nur für Gäste)
  {k: "mpp", l: "Preis", w: "112px", cls: "r", tip: "Was du gerade zahlst, um mitzuspielen: günstigster Weg laut gg.deals und IsThereAnyDeal; ★ nah am Tief. Nur PC-Spiele mit Steam-ID",
    cell: mppHtml, sort: g => g.mpp?.best ?? null, only: mppCols},
  {k: "mpw", l: "Wo", w: "88px", tip: "Wo es am günstigsten ist; Klick öffnet den Preisverlauf", cell: mppWo, sort: g => g.mpp?.from || null, only: mppCols},
  {k: "sc", l: "Wertung", w: "70px", cls: "r", tip: "PC: Anteil positiver Steam-Rezensionen ab 50, sonst IGDB (grau und kursiv). Konsolen und Retro: IGDB-Kritiken, sonst IGDB gesamt (grau und kursiv). Switch: Metacritic, sonst OpenCritic", d0: -1,
    cell: gSc, sort: g => g.score},
  {k: "hours", l: "Spielzeit", w: "66px", cls: "r", tip: "HowLongToBeat über DekuDeals, sonst IGDB (normal, sonst eilig); Switch: HowLongToBeat über den eShopKompass", sort: g => g.hours || null,
    cell: g => !g.hours ? "" : g.hours_src === "HowLongToBeat" ? `<span title="${esc(`Laut HowLongToBeat (über DekuDeals)${Object.entries(g.hltb || {}).filter(([a]) => a !== "main" && a !== "solo").map(([a, b]) => `; ${K_HLTB[a] || a} ${hrs(Number(b))}`).join("")}${g.ihours ? `; IGDB ${hrs(g.ihours)}` : ""}`)}">${hrs(g.hours)}</span>` : g.hours_src === "IGDB" ? `<span title="${esc(`Laut IGDB${g.hours_all ? `; komplett ${hrs(g.hours_all)}` : ""}${g.hours_n ? ` (${g.hours_n} Angaben)` : ""}`)}">${hrs(g.hours)}</span>` : hrs(g.hours)},
  {k: "lang", l: "Sprache", w: "58px", tip: "Laut Dateiname; violett: nur aus der Region geschätzt", cell: langBadge, sort: g => g.langs?.includes("De") ? 0 : g.langs?.length ? 1 : null},
  {k: "genre", l: "Genre", w: "minmax(0,1fr)", both: true, tip: "Laut Playnite, bei PC-Spielen mit Steam abgeglichen", cell: gGenres, sort: g => g.genres[0] || null},
  {k: "year", l: "Jahr", w: "44px", cls: "r", d0: -1, cell: gYear, sort: g => g.year || null},
  {k: "store", l: "Launcher", w: "92px", tip: "PC: Launcher laut Playnite (violett: nur vermutet); Konsolen: das System", cell: gSrc, sort: g => g.system === "VR" ? g.store || "VR" : g.system !== "PC" ? g.system : g.store || null},
];
/* 0.9.4 (Entscheidung 28.10.2026): max. Spieler als zweite Spalte nach dem Spiel, in allen Tabellen.
   Reihenfolge (0.8.23, Entscheidung 28.10.2026): Wertung, Rezensionen, Genre, Spielzeit, max. Spieler, Aktiv, dann Sprache,
   Launcher oder System und ganz rechts das Jahr. Mehrspieler steht nur noch im Tooltip von „max. Spieler“, in den
   Einzelheiten und im Filter. Reiter VR: Wertung, Rezensionen, Aktiv, Update, Crossbuy, Besitz, Recherche */
const COL_ORDER = ["pl", "mpp", "mpw", "vsc", "sc", "rev", "genre", "hours", "play", "upd", "cb", "own", "op", "lang", "store", "year"];
COLS.sort((a, b) => COL_ORDER.indexOf(a.k) - COL_ORDER.indexOf(b.k));
/* Switch-Spiele (0.7.5, Entscheidung 27.10.2026): Spalten, Marken und Einzelheiten 1:1 wie „Spiele“ im
   eShopKompass, aus der Zeile, die er unter kv mitgibt (ab eShopKompass 1.7.17). Violett heißt wie dort:
   Nintendo nennt etwas anderes als DekuDeals (Tooltip); grau und kursiv: OpenCritic statt Metacritic */
const kOn = g => !!(g.eshop && g.kv && Object.keys(g.kv).length);
// Spielweisen wie im eShopKompass: mehrere gewählt heißt, alle müssen passen
const K_HOW = [["couch", "An einer Konsole (ab 2)", "Mehrere Spieler an einer Konsole: Couch, Splitscreen, geteilte Joy-Con"],
  ["local", "Lokal drahtlos", "Mehrere Konsolen im selben Raum"], ["online", "Online", "Über das Internet, mit Mitgliedschaft"],
  ["coop", "Koop", "Miteinander statt gegeneinander: laut IGDB, sonst kennt HowLongToBeat eine Koop-Spielzeit"],
  ["coopl", "Koop an einer Konsole", "Laut IGDB Koop lokal"], ["coopo", "Koop online", "Laut IGDB Koop online"],
  ["gs", "GameShare", "Laut Nintendos Liste mit GameShare: Freunde spielen mit, ohne das Spiel zu haben"],
  ["handheld", "Handheld", "Unterwegs spielbar"], ["tv", "TV", "Am Fernseher spielbar"]];
const kAge = k => { const a = parseInt(k.usk ?? k.pegi, 10); return isNaN(a) ? null : a; };
// Filter nur für Switch-Spiele mit der Zeile aus dem eShopKompass (Spielweise, Spielzeit, USK); andere fallen dann heraus
function kFilter(g, d){
  if(!d.how.length && !d.hr && d.usk === "") return true;
  if(!kOn(g)) return false;
  const k = g.kv, pl = x => kPl(g, x) || 0;
  for(const h of d.how){
    if(h === "couch" && pl("offline") < Math.max(2, d.min)) return false;
    if((h === "local" || h === "online") && pl(h) < Math.max(2, d.min)) return false;
    if(h === "coop" && !k.coop) return false;
    if(h === "coopl" && !k.coop?.local) return false;
    if(h === "coopo" && !k.coop?.online) return false;
    if(h === "gs" && !k.gs) return false;
    if((h === "handheld" || h === "tv") && !(k.modes || []).some(m => m.n === h)) return false;
  }
  if(d.usk !== "" && !(kAge(k) !== null && kAge(k) <= Number(d.usk))) return false;
  if(d.hr > 0 && !(k.hours && k.hours <= d.hr)) return false;
  if(d.hr < 0 && !(k.hours && k.hours >= -d.hr)) return false;
  return true;
}
const kHours = h => h == null ? "" : h < 1 ? "unter 1 h" : h < 10 ? `${String(Math.round(h * 2) / 2).replace(".", ",")} h` : `${Math.round(h)} h`;
const kRange = v => esc(!v ? "ja" : v[0] === v[1] ? String(v[1]) : `${v[0]}–${v[1]}`);
const kVal = (v, tip, bad) => `<span class="${bad ? "gxc" : ""}" title="${esc(tip)}">${v}</span>`;
const kPl = (g, k) => { const p = (g.kv.players || {})[k]; return p ? (p.v ? p.v[1] : 2) : null; };
const K_PL = {offline: "an einer Konsole", local: "lokal drahtlos", online: "online"};
const K_HLTB = {main: "Story", extra: "mit Nebenaufgaben", complete: "insgesamt", solo: "allein", coop: "Koop", vs: "gegeneinander", all: "alle Spielweisen"};
const K_MODE = {tv: "TV", tabletop: "Tisch", handheld: "Handheld"};
const K_LANG = {german: "Deutsch", english: "Englisch", french: "Französisch", italian: "Italienisch", spanish: "Spanisch", dutch: "Niederländisch",
  portuguese: "Portugiesisch", russian: "Russisch", japanese: "Japanisch", korean: "Koreanisch", chinese: "Chinesisch", polish: "Polnisch"};
const kLangs = l => l.map(x => K_LANG[x] || x).join(", ");
function kPlayers(g, k){
  const p = (g.kv.players || {})[k];
  if(!p) return "";
  const tip = (p.ok ? `${K_PL[k]}: DekuDeals und Nintendo einig` : p.alt ? `${K_PL[k]}: DekuDeals ${kRange(p.v)}, Nintendo ${kRange(p.alt)}`
    : p.src === "Nintendo" ? `${K_PL[k]}: nur laut Nintendo` : `${K_PL[k]}: nur laut DekuDeals`) +
    (k === "online" && g.kv.paid_online ? ". Braucht die Online-Mitgliedschaft (Nintendo)" : "");
  return kVal(kRange(p.v), tip, !!p.alt);
}
function kCoopTip(c){
  if(!c) return "";
  if(c.src !== "IGDB") return "Nur ein Hinweis: HowLongToBeat kennt eine Koop-Spielzeit";
  const n = v => v === true ? "" : ` bis ${v}`;
  return "Koop laut IGDB: " + ([c.local && `an einer Konsole${n(c.local)}`, c.online && `online${n(c.online)}`, c.split && "geteilter Bildschirm"].filter(Boolean).join(", ") || "ja, ohne Einzelheiten");
}
function kCoop(g){
  const c = g.kv.coop;
  if(!c) return "";
  return `<span title="${esc(kCoopTip(c))}">${c.local && c.online ? "beides" : c.local ? "lokal" : c.online ? "online" : "ja"}</span>`;
}
function kScore(g){
  const k = g.kv, more = [k.mcu != null && `Metacritic-Nutzer ${String(k.mcu).replace(".", ",")}`, k.oc != null && `OpenCritic ${k.oc}`].filter(Boolean).join(", ");
  if(k.mc != null) return `<span class="gsc" style="--sh:${gScoreHue(k.mc)}" title="${esc(`Metacritic ${k.mc}${more ? `; ${more}` : ""} (über DekuDeals)`)}">${esc(k.mc)}</span>`;
  if(k.oc != null) return `<span class="galt" title="${esc(`Keine Metacritic-Wertung. OpenCritic ${k.oc} (über DekuDeals)`)}">${esc(k.oc)}</span>`;
  return "";
}
function kYear(g){
  const k = g.kv;
  if(!k.year) return "";
  const tip = [k.year_ok ? "DekuDeals und Nintendo einig" : k.year_alt ? `DekuDeals ${k.year}, Nintendo ${k.year_alt} (Erscheinen je Region verschieden)` : "Nur eine Quelle",
    k.developer && `Entwickler: ${k.developer}`, k.publisher && `Verlag: ${k.publisher}`].filter(Boolean).join("\n");
  return kVal(esc(k.year), tip, !!k.year_alt);
}
const kHltbTip = g => "HowLongToBeat (über DekuDeals): " + Object.entries(g.kv.hltb || {}).map(([a, b]) => `${K_HLTB[a] || a} ${kHours(b)}`).join(", ");
/* „aus: …“ kurz wie dort: was das Paket vom Spielnamen unterscheidet („Golf - Ultimate Edition“ wird
   „Ultimate Edition“); Pakete mit „+“ oder „&“ bleiben ganz, der volle Name steht im Tooltip */
function kPackShort(title, pack){
  if(/\s[+&]\s/.test(pack)) return pack;
  const w = t => String(t).split(/\s+/), k = x => x.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "");
  const a = w(title), b = w(pack);
  let i = 0; while(i < a.length && i < b.length && k(a[i]) === k(b[i])) i++;
  let j = 0; while(j < a.length - i && j < b.length - i && k(a[a.length - 1 - j]) === k(b[b.length - 1 - j])) j++;
  const out = b.slice(j >= 2 ? 0 : i, b.length - (j >= 2 ? j : 0)).join(" ").replace(/^[\s:&+–—-]+|[\s:&+–—-]+$/g, "");
  return out && out.length < pack.length ? out : pack;
}
// Marken hinter dem Namen wie dort: Switch 2, fehlende Spielmodi, GameShare, ohne Deutsch, „aus: Paket“
function kBadges(g, list){
  const k = g.kv, b = [];
  if(k.s2 && k.s2 !== "edition") b.push(`<span class="lgt de" title="${k.s2 === "upgrade" ? "Mit Upgrade-Paket für die Switch 2, das du hast" : "Spiel für die Switch 2"}">${k.s2 === "upgrade" ? "S2-Upgrade" : "Switch 2"}</span>`);
  const ms = (k.modes || []).map(m => m.n), miss = ["tv", "tabletop", "handheld"].filter(m => !ms.includes(m));
  if(ms.length && miss.length) b.push(`<span class="lgt de" title="${esc(`Spielbar: ${ms.map(m => K_MODE[m]).join(", ")}. Nicht: ${miss.map(m => K_MODE[m]).join(", ")}`)}">${miss.length === 1 ? `ohne ${K_MODE[miss[0]]}` : `nur ${ms.map(m => K_MODE[m]).join(", ")}`}</span>`);
  if(k.gs) b.push(`<span class="lgt gsh" title="${esc(`GameShare laut Nintendo: ${[k.gs.local && "lokal", k.gs.online && "online über GameChat"].filter(Boolean).join(" und ")}. Freunde spielen mit, ohne das Spiel zu haben`)}">GameShare</span>`);
  if(g.langs?.length && !g.langs.includes("german")) b.push(`<span class="lgt no" title="${esc("Laut Nintendo Europa ohne Deutsch. Sprachen: " + kLangs(g.langs))}">ohne Deutsch</span>`);
  if(k.via && !list) b.push(`<small class="hint gvia" title="${esc("Hast du im Paket " + k.via)}">aus: ${esc(kPackShort(g.name, String(k.via)))}</small>`);
  return list ? b : b.join("");
}
/* Switch (0.8.23, Entscheidung 28.10.2026): eine Spalte „max. Spieler“ hinter Genre statt Konsole, Lokal, Online und Koop;
   die vier stehen im Tooltip und in den Einzelheiten, der Filter „Wie spielen“ bleibt */
function kMax(g){
  const v = ["offline", "local", "online"].map(x => kPl(g, x)).filter(x => x != null);
  return v.length ? Math.max(...v) : null;
}
function kMaxCell(g){
  const m = kMax(g);
  if(m == null) return g.kv.coop ? `<span class="hint" title="${esc(kCoopTip(g.kv.coop))}">Koop</span>` : "";
  const p = g.kv.players || {};
  const tip = ["offline", "local", "online"].filter(x => p[x]).map(x => `${K_PL[x]}: ${kRange(p[x].v).replace("ja", "ja, ohne Zahl")}`)
    .concat(g.kv.coop ? [kCoopTip(g.kv.coop)] : []).join("\n");
  return kVal(String(m), tip, ["offline", "local", "online"].some(x => p[x]?.alt));
}
const K_COLS = [
  {k: "kmc", l: "Wertung", w: "70px", cls: "r", tip: "Metacritic; grau und kursiv: keine Metacritic-Wertung, dafür OpenCritic", d0: -1, cell: kScore, sort: g => g.kv.mc ?? g.kv.oc ?? null},
  {k: "genre", l: "Genre", w: "minmax(0,1fr)", tip: "Von Nintendo, sonst DekuDeals", cell: gGenres, sort: g => g.genres[0] || null},
  {k: "khours", l: "Spielzeit", w: "66px", cls: "r", tip: "HowLongToBeat: Story, sonst allein", cell: g => g.kv.hours ? `<span title="${esc(kHltbTip(g))}">${kHours(g.kv.hours)}</span>` : "", sort: g => g.kv.hours ?? null},
  {k: "kmax", l: "max. Spieler", w: "96px", cls: "r", tip: "Höchste Spielerzahl an einer Konsole, lokal drahtlos oder online; alle drei und Koop im Tooltip und in den Einzelheiten", d0: -1, cell: kMaxCell, sort: kMax},
  {k: "kyear", l: "Jahr", w: "44px", cls: "r", d0: -1, cell: kYear, sort: g => g.kv.year || null}];
// Einzelheiten wie dort: Wertung, Spielzeit, Erschienen, USK, Spieler-Widersprüche, Koop, GameShare, Online;
// rechts Mein Stand (setzt du im eShopKompass), darunter klein Sprachen, Größe, Kaufdatum, Paket und Links
function kDetail(g, side, gc = 2){
  const k = g.kv;
  const row = (l, v, tip) => v ? `<span class="fl">${l}</span><span class="fv"${tip ? ` title="${esc(tip)}"` : ""}>${v}</span>` : "";
  const n1 = v => String(v).replace(".", ",");
  const sc = (v, x = v) => `<span class="gsc" style="--sh:${gScoreHue(x)}">${esc(v)}</span>`;
  const score = [k.mc != null && `Metacritic ${sc(k.mc)}`, k.mcu != null && `Nutzer ${sc(n1(k.mcu), k.mcu * 10)}`, k.oc != null && `OpenCritic ${sc(k.oc)}`].filter(Boolean).join(" · ");
  const hltb = Object.entries(k.hltb || {}).map(([a, b]) => `${esc(K_HLTB[a] || a)} ${kHours(Number(b))}`).join(" · ");
  const who = [k.developer && `Entwickler: ${k.developer}`, k.publisher && `Verlag: ${k.publisher}${k.pub_alt ? ` (Nintendo: ${k.pub_alt})` : ""}`].filter(Boolean).join("\n");
  const rel = k.released ? `${esc(k.released.length > 4 ? day(k.released) : k.released)}${k.year_alt ? ` <span class="gxc">(Nintendo: ${esc(k.year_alt)})</span>` : ""}` : "";
  const age = k.usk ? `<span class="${["16", "18"].includes(k.usk) ? "usk" + k.usk : ""}">${esc(k.usk)}</span>` : k.pegi ? `<span title="Keine USK-Angabe">PEGI ${esc(k.pegi)}</span>` : "";
  // Spieler je Art (0.8.23 aus den Spalten hierher), ab 0.9.7 die Zahl fett vorn: „1–4 an einer Konsole · 2–12 online“;
  // widersprechen sich DekuDeals und Nintendo, beide violett
  const pls = ["offline", "local", "online"].filter(x => (k.players || {})[x]).map(x => {
    const p = k.players[x];
    return p.alt ? `<span class="gxc" title="DekuDeals und Nintendo nennen verschiedene Zahlen"><b>${kRange(p.v)}</b> (Nintendo <b>${kRange(p.alt)}</b>)</span> ${K_PL[x]}` : `<b>${p.v ? kRange(p.v) : "2+"}</b> ${K_PL[x]}`;
  }).join(" · ");
  const c = k.coop, cn = v => `<b>${v === true ? "2+" : esc(String(v))}</b>`;
  const coop = c?.src === "IGDB" ? [c.local && `${cn(c.local)} an einer Konsole`, c.online && `${cn(c.online)} online`, c.split && "geteilter Bildschirm"].filter(Boolean).join(" · ") || "<b>2+</b>" : "";
  // Reihenfolge ab 0.9.7 (Entscheidung 01.11.2026): Wertung, Spieler, Koop, Spielzeit, Online, GameShare, USK, Erschienen
  const facts = row("Wertung", score) + row("Spieler", pls, "DekuDeals und Nintendo") + row("Koop", coop, "IGDB") +
    row("Spielzeit", hltb, "HowLongToBeat, über DekuDeals") +
    (k.paid_online ? row("Online", "mit Mitgliedschaft", "Laut Nintendo braucht das Online-Spiel die Nintendo Switch Online-Mitgliedschaft") : "") +
    (k.gs ? row("GameShare", [k.gs.local && "lokal", k.gs.online && "online über GameChat"].filter(Boolean).join(", "), "Laut Nintendos Liste der hervorgehobenen GameShare-Spiele") : "") +
    row("USK", age, [k.usk && `USK ${k.usk}`, k.pegi && `PEGI ${k.pegi}`].filter(Boolean).join(", ")) + row("Erschienen", rel, who);
  // Sprachen nur, wenn Deutsch fehlt (0.9.5, Entscheidung 28.10.2026)
  const langs = g.langs?.length && !g.langs.includes("german") ? `<span class="gno" title="${esc("Sprachen laut Nintendo Europa: " + kLangs(g.langs))}">ohne Deutsch</span>` : "";
  const pk = k.pack ? `aus ${esc(k.pack.title)}${k.pack.filled?.length ? " (Angaben teils vom Paket)" : ""}` : "";
  const ed = k.ed ? `<span title="${esc("Du hast das Upgrade-Paket: Spieler, Spielzeit und Größe von der Seite der Switch-2-Edition" + (Object.keys(k.ed.diff || {}).length ? ". Die Switch-1-Seite nennt anderes bei: " + Object.keys(k.ed.diff).join(", ") : ""))}">Angaben der Switch-2-Edition</span>` : "";
  const deku = `<a href="https://www.dekudeals.com/items/${encodeURIComponent(g.slug)}" target="_blank" rel="noopener noreferrer">DekuDeals</a>${k.nin ? ", von Nintendo geprüft" : k.read ? ", noch nicht von Nintendo geprüft" : ", Seite noch nicht gelesen"}`;
  const small = [langs, k.size_gb && `${esc(n1(k.size_gb))} GB`, g.added && `gekauft am ${day(g.added)}`, pk, ed, deku,
    `laut eShopKompass${C.eshop_at ? `, gelesen ${day(C.eshop_at)}` : ""}`].filter(Boolean).join(" · ");
  // 0.11.45: Bild, Szenen und „Trailer suchen“ auch hier (0.11.42 hatte sie nur in der älteren Zeile ohne kv)
  const gm = gMedia(g), vid = gm ? "" : gVideoRows(g, row);
  return `<div class="gd${gm ? " hasm" : ""}" style="--gc:${gc}">${gm ? `<div class="gdl">${gm}` : ""}<div class="gdf">${facts}${vid}</div>${gm ? "</div>" : ""}${side}<p class="hint gds">${small}</p></div>`;
}
function colsFor(d, rows){
  const lan = d.mp.includes("lan");
  // Nur Switch-Spiele mit der Zeile aus dem eShopKompass: dessen Spalten (0.7.5)
  const cols = rows.length && rows.every(kOn) ? K_COLS : COLS.filter(c => (c.both || (d.sys === "VR") === !!c.vr)
    && (!c.only || c.only(d)) && (lan && c.k === "pl" || rows.some(g => c.cell(g))));
  return cols.map(c => {
    if(lan && (c.k === "pl" || c.k === "kmax")) return {...c, l: "LAN-Spieler", w: "124px", cls: "r lan-cell",
      tip: "LAN-Spielerzahl der passenden Fassungen. 2+: LAN möglich, Höchstzahl unbekannt.",
      cell: g => gLan(g, d), sort: g => Math.max(0, ...lanVersions(g, d).map(lanSize)) || null};
    return c.k === "store" && d.sys !== "PC" && rows.every(g => g.system !== "PC") ? {...c, l: "System"} : c;
  });
}
/* Marken hinter dem Namen, knapp: Mein Stand, VR, Geheimtipp, Retro (DE fehlt, Homebrew, Hack, nicht mehr
   in der Liste), bei VR-Titeln Wunsch, Bundle und was zu prüfen ist */
const GEM_MIN = 0.4;
function gmeHtml(g){
  const m = mine(g), st = G_ST.find(x => x[0] === m.s);
  return st || m.fav || m.ign ? `<span class="gme">${st ? mIcon(m.s, `Mein Stand: ${st[1]}`) : ""}${m.fav ? mIcon("fav", "Favorit") : ""}${m.ign ? mIcon("ign", "Ignoriert: wird nie vorgeschlagen") : ""}</span>` : "";
}
function gBadges(g, wrap, tile){
  const b = [], m = mine(g), st = G_ST.find(x => x[0] === m.s);
  // 0.11.52 wie im eShopKompass: oben rechts im Bild, je Marke auf eigener Fläche (wrap); ab 0.11.59 auch in den Kacheln,
  // dort ohne Prüfhinweise (tile)
  const out = () => wrap ? b.filter(Boolean).map(x => `<span class="gt-kb">${x}</span>`).join("") : b.join("");
  b.push(gmeHtml(g));
  if(g.lib){
    const r = g.lib;
    if(r.wish) b.push(`<span class="b" title="Steht auch auf der Wunschliste">Wunsch</span>`);
    if(r.bundle) b.push(`<span class="b" title="Paket aus mehreren Spielen">Bundle</span>`);
    b.push(wheelBadge(r.wheel));
    b.push(xpMark(g.xp));
    if(r.steam_appid && !r.steam_sure && !tile) b.push(`<span class="b warn" title="${esc(r.steam_doubt ? "Steam-ID passt wohl nicht: " + r.steam_doubt : "Steam-ID nur nach dem Namen zugeordnet")}">Steam-ID prüfen</span>`);
    if(r.steam_locked && !tile) b.push(lockMark());
    return out();
  }
  if(kOn(g)) return wrap ? (b.push(...kBadges(g, true)), out()) : b.join("") + kBadges(g);
  // VR am PC (0.8.7): Steam, VR-Titel im Tool oder VR-Prüfung im Store; nennt nur der Name VR, ist es ein Hinweis (ab 0.8.20 türkis gestrichelt)
  if(g.vr) b.push(g.vr_guess ? `<span class="b vrq" title="Nur ein Hinweis: der Name nennt VR, Steam und das Tool sagen nichts dazu">VR</span>`
    : `<span class="b vrb" title="${esc(g.from_vr ? `Dein VR-Titel (${g.store}); Playnite kennt ihn nicht` : `VR laut ${g.vr_src || "Steam"}`)}">VR</span>`);
  // VR per Mod (0.8.1): PCGamingWiki „hackable“ gilt; nur Nexus-Mods mit VR im Namen oder vorpX ist ein Hinweis (gestrichelt)
  else if(g.vrmod?.length) b.push(`<span class="b vrb" title="${esc(`Laut PCGamingWiki per Mod: ${g.vrmod.join(", ")}${g.vorpx ? "; auch mit vorpX" : ""}`)}">VR per Mod</span>`);
  else if(f2Live(g).length) b.push(`<span class="b vrb" title="${esc(`VR-Port: ${f2Live(g).map(f2Short).join("; ")}`)}">VR per Mod</span>`);
  else if(g.vrmod_r?.ok) b.push(`<span class="b vrq gxc" title="${esc(`Laut Recherche per Mod${g.vrmod_r.mod ? ": " + g.vrmod_r.mod : ""}${g.vrmod_r.grund ? "\n" + g.vrmod_r.grund : ""}`)}">VR per Mod</span>`);
  // 0.11.5: UEVR-Profil, laut Recherche gut oder mit Abstrichen spielbar
  else if(g.uevr && (g.uevr_r?.v === "gut" || g.uevr_r?.v === "spielbar")) b.push(`<span class="b vrq gxc" title="${esc(`Laut ${uevrResText(g.uevr_r)}${g.uevr_r.grund ? "\n" + g.uevr_r.grund : ""}`)}">VR per Mod</span>`);
  else if(vrMod(g)) b.push(`<span class="b vrq" title="${esc(["Nur ein Hinweis, nicht geprüft", g.nexus?.vr?.length && `Nexus Mods: ${g.nexus.vr.map(m => m.name).join(", ")}`, g.vorpx && "PCGamingWiki: geht mit vorpX",
    g.uevr && `UEVR Hub: ${uevrText(g.uevr)}; ein Profil heißt nicht, dass das Spiel gut läuft`, g.f2vr?.length && `VR-Port: ${g.f2vr.map(f2Short).join("; ")}`].filter(Boolean).join("\n"))}">VR-Mod</span>`);
  // Sim-Racing (0.8.3): in der Liste der Rennsimulationen bestätigt; nur Steam-Schlagwörter sind ein Hinweis (gestrichelt)
  b.push(wheelBadge(g.wheel));
  b.push(xpMark(g.xp));
  // Ab 0.8.12 erst ab 0,4 (vorher 0,2: das traf zu viele Spiele, um noch ein Tipp zu sein); heißt etwa 90 % positiv
  // bei bis zu 100 Rezensionen oder 95 % bei bis zu 400
  if(g.gem >= GEM_MIN) b.push(`<span class="b gemb" title="Geheimtipp-Wert ${String(g.gem).replace(".", ",")} von 1: sehr gute Wertung, wenig bekannt (Steam-Rezensionen)">Geheimtipp</span>`);
  if(g.retro){
    if(deMiss(g)) b.push(`<span class="b warn" title="Es gab eine Fassung mit Deutsch: ${esc(g.de.alt)}${g.de.guess ? " (Deutsch nur aus der Region geschätzt)" : ""}; gefunden über ${{code: "den Produktcode", retool: "die Retool-Liste", name: "den gleichen Namen", alias: "den von dir bestätigten ähnlichen Namen"}[g.de.via] || "die Fassungsliste"}">DE fehlt</span>`);
    if(g.flags.includes("homebrew")) b.push(`<span class="b">Homebrew</span>`);
    if(g.flags.includes("hack")) b.push(`<span class="b">Hack</span>`);
    if(g.gone && !tile) b.push(`<span class="b warn" title="Stand in der letzten Retro-Liste nicht mehr">nicht mehr in der Liste</span>`);
  }
  return out();
}
/* Liste herunterladen und Titel kopieren (0.8.7): genau die gefilterte und sortierte Liste mit den gezeigten
   Spalten; aufgeklappte Spiele bekommen ihre Einzelheiten als letzte Spalte */
let G_SHOWN = null;
const plain = h => { const e = document.createElement("div"); e.innerHTML = h || ""; return (e.textContent || "").replace(/\s+/g, " ").trim(); };
// Einzelheiten als Text: „Angabe: Wert“ je Zeile der linken Seite, dann Beschreibung und Herkunft; Mein Stand hat eine eigene Spalte
function detailText(g){
  const e = document.createElement("div");
  e.innerHTML = gDetail(g);
  e.querySelectorAll(".gdm .fl, .gmark, .gmk").forEach(x => x.remove());
  const out = [...e.querySelectorAll(".gdf .fl, .gdv .fl")].map(l => `${l.textContent.trim()}: ${plain(l.nextElementSibling?.innerHTML)}`);
  for(const x of e.querySelectorAll(".gdesc, .gds")) out.push(plain(x.innerHTML));
  return out.filter(Boolean).join(" | ");
}
async function gExport(){
  const {rows, cols, sys} = G_SHOWN || {rows: [], cols: []};
  const cell = v => /[";\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v;
  const open = rows.some(g => V.gAll ? !V.gShut.has(g.key) : V.gOpen === g.key);
  // aufgeklappte Spiele: Beschreibungen erst holen (0.11.1)
  if(open) await loadDetails(rows.filter(g => g.hd && g.desc === undefined && (V.gAll ? !V.gShut.has(g.key) : V.gOpen === g.key)).map(g => g.key));
  const stand = g => { const m = mine(g), st = G_ST.find(x => x[0] === m.s); return [st && st[1], m.fav && "Favorit", m.ign && "ignoriert"].filter(Boolean).join(", "); };
  const lines = [["Spiel", ...cols.map(c => c.l), "Mein Stand", ...(open ? ["Einzelheiten"] : [])].map(cell).join(";")];
  for(const g of rows){
    const det = open && (V.gAll ? !V.gShut.has(g.key) : V.gOpen === g.key) ? detailText(g) : "";
    lines.push([g.name, ...cols.map(c => plain(c.k === "genre" ? (g.genres || []).join(", ") : c.cell(g))), stand(g), ...(open ? [det] : [])].map(x => cell(String(x ?? ""))).join(";"));
  }
  const name = `sammlung-${(sys ? (sys[0] === "@" ? famName(sys) : sys) : "alle").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.csv`;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["\ufeff" + lines.join("\r\n")], {type: "text/csv;charset=utf-8"}));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
  toast(`${num(rows.length)} Spiele als ${name}`);
}
// Ansichten der Sammlung (0.11.16, Entscheidung 16.12.2026): Liste, Liste mit Vorschaubild, Kacheln, Plakat
// 0.11.18: als kleine Zeichen statt Wörter (Entscheidung 16.12.2026: kompakter)
const G_VIEWS = [["list", "Liste", "Liste wie bisher, ohne Bilder", '<path d="M2 3.5h12M2 8h12M2 12.5h12"/>'],
  ["thumb", "Vorschau", "Liste mit kleinem Bild vorn", '<rect x="1.5" y="2" width="4" height="3" rx=".6"/><rect x="1.5" y="6.5" width="4" height="3" rx=".6"/><rect x="1.5" y="11" width="4" height="3" rx=".6"/><path d="M7.5 3.5H15M7.5 8H15M7.5 12.5H15"/>'],
  ["tiles", "Kacheln", "Kacheln mit Bild, Name und den wichtigsten Angaben", '<rect x="1.5" y="1.5" width="5.5" height="5.5" rx=".8"/><rect x="9" y="1.5" width="5.5" height="5.5" rx=".8"/><rect x="1.5" y="9" width="5.5" height="5.5" rx=".8"/><rect x="9" y="9" width="5.5" height="5.5" rx=".8"/>'],
  ["poster", "Plakat", "Große Bilder, Name und Spieler im Bild", '<rect x="1.5" y="2.5" width="13" height="11" rx="1"/><path d="M1.5 10.5h13"/>']];
// 0.11.78: Herunterladen als Symbol vor den Ansichten (Pfeil in eine Ablage), statt als Textlink hinter ihnen
const DL_ICON = `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2.5v7.5M4.8 7 8 10.2 11.2 7M2.5 11v2.5h11V11"/></svg>`;
const gViewIcon = k => `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true">${(G_VIEWS.find(x => x[0] === k) || G_VIEWS[0])[3]}</svg>`;
const gView = () => G_VIEWS.some(x => x[0] === V.gview) ? V.gview : "list";
// Das erste Bild eines Spiels für Vorschau und Kacheln, nur bei belegter Fassung (wie gMedia)
const firstShot = g => picsOf(g)[0] || null;
// Bild mit Ausweichadresse (data-fb, 0.11.17); fehlt es auch dort, blendet app.js es aus. Hüllen ganz zeigen (cv)
// 0.11.19: über den eigenen Server (/bild): gespeicherte Bilder kommen von dort, die übrigen leitet er an die Quelle weiter
const bildUrl = u => "/bild?u=" + encodeURIComponent(u);
// 0.11.32: data-u ist die Adresse der Quelle; lädt das Bild auch über die Ausweichadresse nicht, merkt imgBad sie
const picImg = (p, cls, alt) => `<img${cls || p.k === "huelle" ? ` class="${[cls, p.k === "huelle" && "cv"].filter(Boolean).join(" ")}"` : ""} src="${esc(bildUrl(p.t))}" data-u="${esc(p.t)}"${p.fb && safeUrl(p.fb) ? ` data-fb="${esc(bildUrl(p.fb))}"` : ""} alt="${esc(alt || "")}" loading="lazy" referrerpolicy="no-referrer">`;
/* Plattform-Zeichen statt eines Bilds (0.11.32): selbst gezeichnet, keine Markenlogos; Farbe wie die Reiter je System.
   Es liegt in Vorschau, Kacheln und Plakat immer hinter dem Bild und erscheint, wenn es keins gibt oder es nicht lädt */
const PF_GLYPH = {pc: '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M9 20h6M12 16v4"/>',
  vr: '<path d="M3 9.5A2.5 2.5 0 0 1 5.5 7h13A2.5 2.5 0 0 1 21 9.5v5a2.5 2.5 0 0 1-2.5 2.5h-3l-2-2.5h-3L8.5 17h-3A2.5 2.5 0 0 1 3 14.5z"/>',
  // 0.11.43: Switch und Switch 2 mit dem Zeichen des eShopKompass (quer liegende Konsole)
  sw: '<rect x="2" y="6" width="20" height="12" rx="2.5"/><rect x="6.5" y="8" width="11" height="8" rx=".6"/><circle cx="4.3" cy="10" r=".8"/><circle cx="19.7" cy="14" r=".8"/>',
  hand: '<rect x="6" y="2.5" width="12" height="19" rx="2"/><rect x="8.5" y="5" width="7" height="6" rx=".5"/><path d="M10 14.5v3M8.5 16h3"/><circle cx="15" cy="15.5" r=".9"/>',
  home: '<path d="M7 8h10a4 4 0 0 1 4 4.5l-.6 3.6a2 2 0 0 1-3.5.9L15 15H9l-1.9 2a2 2 0 0 1-3.5-.9L3 12.5A4 4 0 0 1 7 8z"/><path d="M8 10.5v3M6.5 12h3"/><circle cx="16" cy="12" r=".9"/>'};
const PF_HAND = new Set(["GB", "GBC", "GBA", "DS", "3DS", "VB", "Pokémon Mini", "Switch", "Switch 2", "PSP", "PS Vita"]);
function pfMark(g, small){
  const s = g.system || (g.lib ? "VR" : "PC");
  const k = s === "VR" ? "vr" : s === "PC" ? "pc" : /^Switch/.test(s) ? "sw" : PF_HAND.has(s) ? "hand" : "home";
  const fam = s === "VR" ? "vr" : s === "PC" ? "pc" : /^PS/.test(s) ? "ps" : NINTENDO.has(s) ? "nin" : "";
  const sub = !small && s === "PC" && g.store ? g.store : "";
  // 0.11.34: Switch-Spiele stehen im Reiter Switch 2 (sw1), das Zeichen nennt ihr eigenes System
  const label = g.sw1 ? "Switch" : s;
  return `<span class="pf${fam ? " pf-" + fam : ""}" aria-hidden="true"><svg viewBox="0 0 24 24">${PF_GLYPH[k]}</svg><b>${esc(label)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</span>`;
}
const gThumb = g => { const p = firstShot(g); return `<span class="gthumb">${p ? picImg(p, "", "") : ""}${pfMark(g, true)}</span>`; };
/* Hoverkarte (0.11.18, wie die Karten der Pokémon-Liste im Pokédex): großes Bild, Name, die Angaben der Spalten,
   Genres, Mein Stand und der Anfang der Beschreibung. Nur mit Maus, in den Ansichten mit Bild (data-hc am Ziel) */
function gHoverCard(g){
  const p = firstShot(g), cols = V.hcCols || [];
  // Beschreibung ohne neues Zeichnen der Liste nachladen, dann nur die Karte auffrischen
  if(g.hd && g.desc === undefined && !HC_LOAD.has(g.key)){ HC_LOAD.add(g.key); loadDetails([g.key]).then(hcRefresh); }
  const m = mine(g), st = G_ST.find(x => x[0] === m.s);
  const facts = cols.filter(c => c.k !== "genre" && c.k !== "op").map(c => { const v = c.cell(g); return v ? `<span class="fl">${esc(c.l)}</span><span>${v}</span>` : ""; }).join("");
  // 0.11.51: in der Hoverkarte alle Genres (umbrechend), nicht nur so viele, wie in eine Zeile passen
  const gen = (cols.find(c => c.k === "genre" || c.k === "op")?.cell(g) || "").replace('class="gtags fit"', 'class="gtags"');
  const stand = [st && `${mIcon(st[0])} ${st[1]}`, m.fav && `${mIcon("fav")} Favorit`, m.ign && `${mIcon("ign")} ignoriert`].filter(Boolean).join(" · ");
  const desc = g.desc ? g.desc.slice(0, 900) : "";      // 0.11.22: gekürzt wird nach Zeilen (CSS), nicht nach Zeichen
  return `${p ? `<div class="hc-i">${picImg(Object.assign({}, p, {t: p.t}), "", "")}<span class="gm-cap${p.name ? " gxc" : ""}">${picCap(p)}</span></div>` : ""}
    <div class="hc-n"><b>${esc(g.name)}</b><span class="gbadges">${gBadges(g)}</span></div>
    ${facts ? `<div class="hc-f">${facts}</div>` : ""}${gen ? `<div class="hc-g">${gen}</div>` : ""}
    ${stand ? `<div class="hc-s">${stand}</div>` : ""}${desc ? `<p class="hc-d">${esc(desc)}</p>` : g.hd && g.desc === undefined ? `<p class="hc-d hint">Beschreibung lädt …</p>` : ""}`;
}
let hcTimer = 0;
const HC_LOAD = new Set();
function hcPlace(card, el){
  const r = el.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight, m = 8;
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  let x, y;
  if(r.right + m + w <= vw){ x = r.right + m; y = r.top; }
  else if(r.left - m - w >= 0){ x = r.left - m - w; y = r.top; }
  else { x = Math.max(m, Math.min(vw - w - m, r.left)); y = r.bottom + m + h <= vh ? r.bottom + m : r.top - m - h; }
  y = Math.max(m, Math.min(vh - h - m, y));
  card.style.left = x + window.scrollX + "px"; card.style.top = y + window.scrollY + "px";
}
/* Inhalt der Hoverkarte zu data-hc (0.11.34): „vw:“ VR-Wunsch, „pw:“ PC-Wunsch (wHoverCard), sonst ein Spiel der Sammlung.
   Das zuerst aus den gezeigten Zeilen: im Reiter VR hat die VR-Zeile denselben Schlüssel wie das PC-Spiel, allGames
   fände sonst das PC-Spiel, dessen Zeile die Spalten des Reiters VR nicht kennt (bis 0.11.33 blieb die Karte dort leer) */
function hcHtml(k){
  const w = wishOf(k);
  if(w) return wHoverCard(w.k, w.r);
  if(/^(vw|pw):/.test(k)) return "";
  const g = gameOf(k);
  return g ? gHoverCard(g) : "";
}
function hcShow(el){
  if(!el.isConnected || !el.matches(":hover")) return;
  const html = hcHtml(el.dataset.hc);
  if(!html) return;
  let card = $("hc");
  if(!card){ card = document.createElement("div"); card.id = "hc"; card.className = "ghc"; document.body.appendChild(card); }
  card.innerHTML = html;
  imgPrep(card);
  card.dataset.key = el.dataset.hc;
  card.hidden = false;
  hcPlace(card, el);
}
const hcHide = () => { clearTimeout(hcTimer); const c = $("hc"); if(c) c.hidden = true; };
if(window.matchMedia?.("(hover: hover)").matches){
  document.addEventListener("mouseover", ev => {
    const el = ev.target.closest?.("[data-hc]");
    if(!el) return;
    clearTimeout(hcTimer);
    hcTimer = setTimeout(() => hcShow(el), 300);
  });
  document.addEventListener("mouseout", ev => { const el = ev.target.closest?.("[data-hc]"); if(el && !el.contains(ev.relatedTarget)) hcHide(); });
  document.addEventListener("pointerdown", hcHide, true);
  document.addEventListener("scroll", hcHide, {passive: true});
}
// Beschreibung nachgeladen: offene Hoverkarte auffrischen
function hcRefresh(){ const c = $("hc"); if(c && !c.hidden){ const el = document.querySelector(`[data-hc="${CSS.escape(c.dataset.key || "")}"]:hover`); if(el) hcShow(el); } }
function gRow(g, cols, pick, thumb, inPick){
  // 0.11.18: ein im Vorschlag aufgeklapptes Spiel klappt nur dort auf, nicht auch in der Liste darunter
  const open = (V.gAll ? !V.gShut.has(g.key) : V.gOpen === g.key) && !pick && (inPick || V.pickOpen !== g.key);
  return `<div class="gr${open ? " open" : ""}${thumb ? " th" : ""}"><span class="t">${thumb ? `<span class="gth-w" data-hc="${esc(g.key)}">${gThumb(g)}</span>` : ""}<button class="link g-n" data-act="gopen" data-s="${esc(g.key)}" aria-expanded="${open}"${open || pick ? ` title="${esc(g.name)} · Einzelheiten"` : ` data-hc="${esc(g.key)}"`}>${esc(g.name)}</button>${gBadges(g)}</span>` +
    cols.map(c => { const v = c.cell(g); return `<span class="${c.cls || ""}${c.k === "genre" || c.k === "op" ? " c-gen" : ""}${v ? "" : " nil"}" data-l="${c.l}">${v || G_NIL}</span>`; }).join("") + `</div>` + (open ? gDetail(g, gCol(cols), new Set(cols.map(c => c.k))) : "");
}
/* Kacheln und Plakat (0.11.16): je Spiel ein Knopf mit Bild; aufgeklappt folgt über die ganze Breite die Zeile mit
   ihren Einzelheiten wie in der Liste. Angaben: die ersten zwei Spalten außer Genre und Launcher, dann Launcher, Genre */
const gtRate = v => v ? `<span class="gt-r">${v}</span>` : "";
function gTiles(list, cols, poster, head){
  const cell = c => g => { const v = c.cell(g); return v ? `<span class="tl"><span class="hint">${esc(c.l)}</span> ${v}</span>` : ""; };
  // 0.11.59: im Plakat steht die Wertung unten rechts, nicht noch einmal bei den Angaben; in den Kacheln (ab 0.11.62 wieder) nur bei den Angaben
  const rate = poster && cols.find(c => ["sc", "kmc", "vsc"].includes(c.k));
  const main = cols.filter(c => c !== rate && !["genre", "store", "op"].includes(c.k)).slice(0, poster ? 1 : 2).map(cell);
  const st = cols.find(c => c.k === "store"), gen = cols.find(c => c.k === "genre");
  return `<div class="gtiles${poster ? " poster" : ""}">` + list.map(g => {
    const open = (V.gAll ? !V.gShut.has(g.key) : V.gOpen === g.key) && V.pickOpen !== g.key, u = firstShot(g);
    const facts = [...main.map(f => f(g)), st && st.cell(g) ? `<span class="tl">${st.cell(g)}</span>` : ""].filter(Boolean).join(""), sc = rate ? gtRate(rate.cell(g)) : "";
    return `<div class="gtile${open ? " open" : ""}"><button class="gt-b" data-act="gopen" data-s="${esc(g.key)}" data-hc="${esc(g.key)}" aria-expanded="${open}" aria-label="${esc(g.name)} · Einzelheiten">
      <span class="gt-i">${u ? picImg(u, "", "") : ""}${pfMark(g)}<span class="gt-k">${gBadges(g, true, !poster)}</span></span>
      <span class="gt-t"><span class="gt-n">${esc(g.name)}</span><span class="gt-f">${facts}</span>${sc}${!poster && gen ? `<span class="gt-g">${gen.cell(g)}</span>` : ""}</span></button></div>` +
      (open ? `<div class="gt-d">${head || ""}${gRow(g, cols)}</div>` : "");     // 0.11.22: Kopfzeile nur beim aufgeklappten Spiel
  }).join("") + `</div>`;
}
/* Zufallsspiel und Vorschläge (0.11.18): Karten mit Bild, Name, Angaben, Genres und Anfang der Beschreibung; beim
   Zufallsspiel groß mit Medienbereich (Blättern, Video). Klick auf Bild oder Name klappt die Einzelheiten darunter auf */
function gHero(g, cols, big){
  if(g.hd && g.desc === undefined) needDetail(g.key);
  const p = firstShot(g);
  const facts = cols.filter(c => !["genre", "op"].includes(c.k)).map(c => { const v = c.cell(g); return v ? `<span class="tl"><span class="hint">${esc(c.l)}</span> ${v}</span>` : ""; }).join("");
  // 0.11.51: in der Hoverkarte alle Genres (umbrechend), nicht nur so viele, wie in eine Zeile passen
  const gen = (cols.find(c => c.k === "genre" || c.k === "op")?.cell(g) || "").replace('class="gtags fit"', 'class="gtags"');
  const d = g.desc || "", desc = d ? (d.length > (big ? 420 : 200) ? d.slice(0, big ? 400 : 190).replace(/\s+\S*$/, "") + " …" : d) : "";
  const open = V.gOpen === g.key;
  const img = big ? gMedia(g, true) : `<button class="gx-i" data-act="gopen" data-s="${esc(g.key)}" aria-label="${esc(g.name)} · Einzelheiten">${p ? picImg(p, "", "") : ""}${pfMark(g)}</button>`;
  return `<div class="ghero${big ? " big" : ""}${open ? " open" : ""}">${img}<div class="gx-t">
    <div class="gx-h"><button class="link g-n gx-n" data-act="gopen" data-s="${esc(g.key)}" aria-expanded="${open}">${esc(g.name)}</button><span class="gbadges">${gBadges(g)}</span></div>
    <div class="gx-f">${facts}</div>${gen ? `<div class="gx-g">${gen}</div>` : ""}${desc ? `<p class="gx-d">${esc(desc)}</p>` : ""}${big ? `<span class="gmk">${gMarkHtml(g)}</span>` : ""}</div></div>`;
}
/* Einzelheiten unter der Zeile (0.9.8, Entscheidung 02.11.2026): links die Angaben bis vor die Spalte Genre, rechts ab
   der Spalte Genre die Genres, die in der Zeile keinen Platz hatten (füllt fitTags), dann Mein Stand, Beschreibung und
   Gespielt. Die Genres der Zeile bleiben einzeilig, damit die Angaben links oben beginnen */
const gCol = cols => { const i = cols.findIndex(c => c.k === "genre"); return i < 0 ? 2 : i + 2; };
// Knöpfe von Mein Stand (ab 0.10.7 eigene Funktion: ein Klick tauscht nur sie und die Zeichen am Namen aus)
function gMarkHtml(g){
  if(Zugang.gast()) return "";      // der Stand selbst steht als Zeichen am Namen
  const m = mine(g);
  return `<span class="seg gmark">${G_ST.map(([k, l, tip]) => `<button data-act="gmark" data-s="${esc(g.key)}" data-k="s" data-v="${m.s === k ? "" : k}" class="${m.s === k ? "on" : ""}" title="${esc(m.s === k ? "Zurücknehmen" : tip)}">${mIcon(k)} ${l}</button>`).join("")}</span><span class="seg gmark"><button data-act="gmark" data-s="${esc(g.key)}" data-k="fav" data-v="${m.fav ? "" : "1"}" class="${m.fav ? "on" : ""}" title="${m.fav ? "Kein Favorit mehr" : "Als Favorit merken"}">${mIcon("fav", "", !m.fav)} Favorit</button><button data-act="gmark" data-s="${esc(g.key)}" data-k="ign" data-v="${m.ign ? "" : "1"}" class="${m.ign ? "on" : ""}" title="${m.ign ? "Nicht mehr ignorieren" : "Nie wieder vorschlagen"}">${mIcon("ign")} ignorieren</button></span>`;
}
/* Medien (0.11.13): Spielszene von der Steam-Seite, nur wenn die Steam-Fassung belegt ist; dein Clip vor dem Video der
   Steam-Seite; ohne Video die Spielseite des Ladens. Nur aufgeklappt und im Zufallsspiel, Bilder erst dann geladen */
const M_STORES = new Set(["Steam", "Meta", "GOG", "Epic", "itch", "Xbox", "Humble"]);
const mLen = s => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
// Spielszenen (0.11.14): weitere kommen erst beim Aufklappen (/api/details); bis dahin die erste
const shotsOf = g => (Array.isArray(g.shots) && g.shots.length ? g.shots : safeUrl(g.screenshot) ? [[g.screenshot, ""]] : []).filter(x => safeUrl(x[0]));
/* Alle Bilder eines Spiels (0.11.17): Steam bei belegter Steam-Fassung, sonst die Ersatzbilder aus IGDB, libretro und
   GameTDB (collection.py, bilder.py). Je Bild t (klein), f (groß), q (Quelle), k (szene, huelle), name (nur über den
   Namen zugeordnet), fb (Ausweichadresse) */
const PICS_MAX = 6;     // 0.11.47 (Entscheidung 17.12.2026): Titelbild und 5 Szenen je Spiel, wie bildspeicher.JE_SPIEL
function picsOf(g){
  const steamOk = g.lib ? g.lib.steam_sure : !g.guess && !g.store_doubt;
  const st = steamOk ? withHead(shotsOf(g)).filter(x => !BAD_IMG.has(x[0])).map(x => ({t: x[0], f: x[1], q: "Steam", k: x[2] || "szene"})) : [];
  if(st.length || g.lib) return st.slice(0, PICS_MAX);
  // 0.11.42: ohne geladene Einzelheiten das erste Bild und die Ersatzbilder (palt), falls es nicht lädt
  return (Array.isArray(g.pics) && g.pics.length ? g.pics : g.pic ? [g.pic, ...(Array.isArray(g.palt) ? g.palt : [])] : []).filter(p => p && safeUrl(p.t) && !BAD_IMG.has(p.t)).slice(0, PICS_MAX);
}
/* Bilder, die nicht laden (0.11.32): auch nicht über die Ausweichadresse. Gemerkt für BAD_TAGE auf diesem Gerät, damit sie
   beim nächsten Zeichnen gar nicht erst erscheinen (der Server lässt Bilder weg, die beim Speichern fehlten) */
const BAD_KEY = "vn.badimg", BAD_TAGE = 2, BAD_MAX = 4000, today = () => Math.floor(Date.now() / 864e5);
const BAD_IMG = (() => { try{ return new Map(Object.entries(JSON.parse(localStorage.getItem(BAD_KEY) || "{}")).filter(([, d]) => today() - d < BAD_TAGE)); }catch(e){ return new Map(); } })();
let badSave = 0, badDraw = 0;
function imgBad(im){
  const u = im.dataset.u;
  if(u && !BAD_IMG.has(u)){
    BAD_IMG.set(u, today());
    clearTimeout(badSave);
    badSave = setTimeout(() => { try{ localStorage.setItem(BAD_KEY, JSON.stringify(Object.fromEntries([...BAD_IMG].slice(-BAD_MAX)))); }catch(e){} }, 500);
  }
  if(im.closest("#shotbox")) return;
  const hc = im.closest(".hc-i");
  if(hc){ hc.remove(); return; }                 // Hoverkarte ohne Bildkasten
  // Einzelheiten und Zufallsspiel: neu zeichnen, mit dem nächsten Bild oder ohne Bildbereich
  if(im.closest(".gm-shot")){ clearTimeout(badDraw); badDraw = setTimeout(() => render(), 60); return; }
  im.remove();                                   // Vorschau, Kacheln, Plakat, Karten: das Plattform-Zeichen dahinter erscheint
  // 0.11.42: neu zeichnen, damit das nächste Bild des Spiels (palt) an die Stelle tritt; ohne weiteres bleibt das Zeichen.
  // 0.11.49: gesammelt (400 ms), sonst zeichnete jedes fehlende Bild die ganze Ansicht einzeln neu
  clearTimeout(badDraw); badDraw = setTimeout(() => render(), 400);
}
// Video der Steam-Seite: Name und Zahl im Tooltip statt als Zeile (0.11.36)
const mvTip = mv => [`Video von der Steam-Seite${mv.name ? `: „${mv.name}“` : ""}`, mv.n > 1 && `${mv.n} Videos dort`].filter(Boolean).join(", ");
const picCap = p => p.q === "Steam" ? (p.k === "titel" ? "Titelbild von Steam" : p.k === "dlc" ? "Titelbild des Hauptspiels" : "Steam-Spielszene") : `${p.k === "huelle" ? "Hülle" : p.k === "titel" ? "Titelbild" : "Spielszene"} laut ${p.q}`;
const picTip = (p, g) => p.q === "Steam" ? "" : `Bild von ${p.q}${p.name ? ", das Spiel ist dort nur über den Namen zugeordnet" : ""}; Steam hat für dieses Spiel kein belegtes Bild`;
const clipOk = g => !g.lib && !g.from_vr && !g.eshop && !g.retro && !!C?.games?.some(x => x.key === g.key);
function clipForm(g){
  const c = g.clip;
  return `<div class="gclip"><input type="url" placeholder="https://… mit Startzeit, etwa &t=95" value="${esc(c?.url || "")}" aria-label="Link zum Clip" data-clip="url">
    <input placeholder="Länge 0:45" value="${c?.len ? mLen(c.len) : ""}" aria-label="Länge des Clips" data-clip="len" size="7">
    <button data-act="clipsave" data-s="${esc(g.key)}">Speichern</button> <button class="link" data-act="clipedit" data-s="">abbrechen</button>${c ? ` <button class="link" data-act="clipsave" data-s="${esc(g.key)}" data-v="del">Clip entfernen</button>` : ""}</div>`;
}
// Teile des Medienbereichs (0.11.32 getrennt): Bild, Überschrift, Video, Spielseite, Clip-Formular
function gMediaBits(g, big){
  const links = (g.lib ? g.lib.links || [] : g.launcher_links || []).filter(l => safeUrl(l.url) && M_STORES.has(l.label) && (l.label !== "Steam" || !g.lib || g.lib.steam_sure));
  const steam = links.find(l => l.label === "Steam"), store = steam || links.find(l => l.label === "Meta") || links[0];
  const sure = g.lib ? g.lib.steam_sure : !g.guess && !g.store_doubt;
  const others = (g.stores || []).filter(x => x !== "Steam");
  const shotTip = `Bild von der Steam-Seite, gilt für die Steam-Fassung${others.length ? ` (nicht für ${others.join(", ")})` : ""}. Steam sagt nicht, ob die Szene in VR aufgenommen ist`;
  if(big && g.hd && g.desc === undefined) needDetail(g.key);       // Zufallsspiel: weitere Bilder holen
  const shots = picsOf(g), n = shots.length, ix = n ? ((V.shotIx?.[g.key] || 0) % n + n) % n : 0, p = shots[ix];
  const isSteam = p?.q === "Steam", tip = isSteam ? shotTip : p ? picTip(p, g) : "";
  const nav = (d, l) => `<button class="gm-nav ${d < 0 ? "prev" : "next"}" data-act="shotnav" data-s="${esc(g.key)}" data-v="${d}" aria-label="${l}" title="${l}">${d < 0 ? "‹" : "›"}</button>`;
  const shot = n ? `<div class="gm-shot"><button class="gm-big" data-act="shotbig" data-s="${esc(g.key)}" aria-label="Großansicht" title="${esc(tip)}. Klick: Großansicht">${picImg(p, "", `${g.name}, Bild ${ix + 1}`)}</button>
    <span class="gm-cap${p.name ? " gxc" : ""}">${picCap(p)}${n > 1 ? ` ${ix + 1}/${n}` : ""}</span>${n > 1 ? nav(-1, "Vorheriges Bild") + nav(1, "Nächstes Bild") : ""}</div>` : "";
  const c = g.clip && safeUrl(g.clip.url) ? g.clip : null, mv = sure && steam && g.movie ? g.movie : null;
  let video = "", vmeta = "";
  if(c){
    video = extLink(c.url, `▷ Gameplay ansehen${c.len ? ` · ${mLen(c.len)}` : ""}`);
    vmeta = [esc(c.src), c.start && `ab ${mLen(c.start)}`, `dein Clip${c.store && others.length ? `, ${esc(c.store)}-Fassung` : ""}`].filter(Boolean).join(" · ");
  } else if(mv){
    // 0.11.36 (Entscheidung 16.12.2026): Name des Videos und Zahl nur noch im Tooltip
    video = extLink(safeUrl(mv.url) ? mv.url : steam.url, `▷ ${mv.gp ? "Gameplay" : "Trailer"} ansehen`, mvTip(mv));
  } else if(g.eshop){
    // 0.11.42 wie im eShopKompass 1.7.44: keine Quelle nennt Trailer von Switch-Spielen, daher nur eine Suche
    video = extLink(`https://www.youtube.com/results?search_query=${encodeURIComponent(g.name + " Nintendo Switch Trailer")}`, "▷ Trailer suchen", "Sucht den Trailer auf YouTube. Keine der Quellen nennt Videos");
  }
  const page = store && (!video || shot) ? extLink(store.url, `Spielbilder und Trailer ${store.label === "Meta" ? "im Meta Store" : store.label === "Steam" ? "auf Steam" : "bei " + esc(store.label)}`) : "";
  const edit = V.clipEdit === g.key && clipOk(g) ? clipForm(g) : "";
  return {shot, video, vmeta, page, edit};
}
/* Medienbereich: in den Einzelheiten nur mit Bild (0.11.32, Entscheidung 16.12.2026: ohne Bild kein Bildbereich, Video und
   Clip stehen dann in den Angaben, gVideoRows); im Zufallsspiel ohne Bild das Plattform-Zeichen */
function gMedia(g, big){
  const m = gMediaBits(g, big);
  if(!m.shot && !big) return "";
  const shot = m.shot || `<div class="gm-shot gm-pf">${pfMark(g)}</div>`;
  return `<div class="gmedia${big ? " big" : ""}">${shot}<div class="gm-info">${m.video ? `<span class="gm-v">${m.video}</span>` : ""}${m.vmeta ? `<span class="hint">${m.vmeta}</span>` : ""}${m.page ? `<span class="hint">${m.page}</span>` : ""}${m.edit}</div></div>`;
}
// Ohne Bild (0.11.32): Video und eigener Clip als Angaben statt im Medienbereich
function gVideoRows(g, row){
  const m = gMediaBits(g);
  if(m.shot) return "";
  return row("Video", m.video ? `<span class="gm-v">${m.video}</span>${m.vmeta ? ` <span class="hint">${m.vmeta}</span>` : ""}` : "") + row("Eigener Clip", m.edit);
}
// Großansicht (0.11.14): eigener Dialog, Pfeiltasten und Knöpfe blättern, Esc oder Klick daneben schließt
function shotBox(key){
  // 0.11.36: auch Wünsche (Schlüssel mit Vorsatz „vw:“ oder „pw:“)
  const w = wishOf(key), g = w ? {name: w.r.name} : gameOf(key);
  const shots = w ? wishPics(w.k, w.r) : g ? picsOf(g) : [];
  if(!shots.length) return;
  let box = $("shotbox");
  if(!box){
    box = document.createElement("dialog");
    box.id = "shotbox"; box.className = "shotbox"; box.setAttribute("aria-label", "Spielszene groß");
    box.addEventListener("click", ev => { if(ev.target === box) box.close(); });
    box.addEventListener("keydown", ev => { if(ev.key === "ArrowLeft" || ev.key === "ArrowRight"){ ev.preventDefault(); shotStep(box.dataset.key, ev.key === "ArrowLeft" ? -1 : 1); } });
    document.body.appendChild(box);
  }
  box.dataset.key = key;
  const n = shots.length, ix = ((V.shotIx?.[key] || 0) % n + n) % n, p = shots[ix];
  box.innerHTML = `<figure>${picImg(Object.assign({}, p, {t: safeUrl(p.f) ? p.f : p.t, fb: safeUrl(p.f) ? p.t : p.fb}), "", `${g.name}, Bild ${ix + 1}`).replace(' loading="lazy"', "")}
    <figcaption>${esc(g.name)} · ${picCap(p)}${n > 1 ? ` ${ix + 1}/${n}` : ""}</figcaption></figure>
    ${n > 1 ? `<button class="gm-nav prev" data-act="shotnav" data-s="${esc(key)}" data-v="-1" aria-label="Vorheriges Bild">‹</button><button class="gm-nav next" data-act="shotnav" data-s="${esc(key)}" data-v="1" aria-label="Nächstes Bild">›</button>` : ""}
    <form method="dialog"><button class="sb-x" aria-label="Schließen" title="Schließen (Esc)">×</button></form>`;
  if(!box.open) box.showModal();
}
function shotStep(key, d){
  V.shotIx = V.shotIx || {};
  V.shotIx[key] = (V.shotIx[key] || 0) + d;
  if($("shotbox")?.open) shotBox(key);
  render();
}
/* Einzelheiten (wie im eShopKompass): links die Angaben untereinander, rechts Mein Stand, darunter klein
   Herkunft und Links. Bei VR-Titeln dieselben Fakten, Recherche und Klappe wie in der Wunschliste */
function gDetail(g, gc = 2, shownCols = new Set()){
  const row = (l, v, tip) => v ? `<span class="fl">${l}</span><span class="fv"${tip ? ` title="${esc(tip)}"` : ""}>${v}</span>` : "";
  const m = mine(g);
  const marks = gMarkHtml(g);
  // Switch (0.7.3): Mein Stand setzt du im eShopKompass, hier steht er nur
  const st = G_ST.find(x => x[0] === m.s);
  const shown = g.eshop ? `<span class="gmk hint">${st || m.fav || m.ign ? [st && `${mIcon(m.s)} ${st[1]}`, m.fav && `${mIcon("fav")} Favorit`, m.ign && `${mIcon("ign")} ignoriert`].filter(Boolean).join(" · ") : "noch keiner"}; ändern im ${C.eshop_link ? `<a class="eshl" href="${esc(eshUrl(g))}" target="_blank" rel="noopener noreferrer" title="Öffnet das Spiel im eShopKompass"><span class="brand">eShop</span>Kompass</a>` : "eShopKompass"}</span>` : `<span class="gmk">${marks}</span>`;
  // Kurzbeschreibung (0.7.1, Steam auf Deutsch; Switch von Nintendo Europa) unter Mein Stand
  const dtip = g.eshop ? (g.desc_lang === "en" ? "Beschreibung von Nintendo Europa, nur auf Englisch" : "Beschreibung von Nintendo Europa") : g.desc_src === "IGDB" ? "Beschreibung laut IGDB, nur auf Englisch" : g.desc_src === "GameTDB" ? `Beschreibung laut GameTDB${g.desc_lang === "en" ? ", nur auf Englisch" : ""}` : g.desc_src === "Wikipedia" ? `Einleitung des Artikels „${g.wp || ""}“ der deutschen Wikipedia` : g.desc_src === "libretro" ? "Beschreibung laut libretro-database, nur auf Englisch" : "Kurzbeschreibung laut Steam";
  // Gespielt ab 0.9.8 ganz unten (0.9.7 über Mein Stand); reine Meta-Titel: Meta nennt keine Spielzeit
  const played = g.pt != null ? `<span class="fl">Gespielt</span><span class="gpt" title="Laut Steam-Konto">${playText(g)}</span>`
    : g.lib && g.lib.where === "meta" ? `<span class="fl">Gespielt</span><span class="gpt hint">unbekannt, der Meta Store nennt keine Spielzeit</span>` : "";
  if(g.hd && g.desc === undefined) needDetail(g.key);
  const side = `<div class="gdm"><span class="gtags ggen"></span>${Zugang.gast() ? "" : `<span class="fl">Mein Stand</span>${shown}`}${g.desc ? `<p class="gdesc${V.gDesc === g.key ? " full" : ""}" data-act="gdesc" data-s="${esc(g.key)}" title="${dtip}${V.gDesc === g.key ? "" : ". Klick zeigt alles"}">${esc(g.desc)}</p>` : g.hd && g.desc === undefined ? `<p class="gdesc hint">Beschreibung lädt …</p>` : ""}${played}</div>`;
  if(g.lib){
    const r = g.lib;
    const gm = gMedia(g), vid = gm ? "" : gVideoRows(g, row);
    return `<div class="gd vrd${gm ? " hasm" : ""}" style="--gc:${gc}">${gm ? `<div class="gdl">${gm}` : ""}<div class="gdv"><div class="gbadges">${badges(Object.assign({}, r, shownCols.has("own") ? {where: ""} : {}, shownCols.has("cb") ? {crossbuy: null} : {}))}</div>${factsHtml(r)}${vid ? `<div class="facts">${vid}</div>` : ""}${opinionHtml(r)}${r.note ? `<div class="note">${esc(r.note)}</div>` : ""}${moreHtml(r)}</div>${gm ? "</div>" : ""}${side}</div>`;
  }
  if(kOn(g)) return kDetail(g, side, gc);
  if(g.eshop){
    // Wie „Spiele“ im eShopKompass (vor eShopKompass 1.7.17, ohne kv): Wertung, Spielzeit, Erschienen (Firmen im Tooltip), USK, Sprachen
    const de = g.langs.includes("german");
    const facts = row("Wertung", g.score != null ? `${esc(g.score_src)} ${gScore(g.score, g.score_src, "")}` : "") +
      row("Spielzeit", g.hours ? hrs(g.hours) : "", "HowLongToBeat: Story, sonst allein") +
      row("USK", esc(g.usk)) +
      row("Erschienen", g.rel?.length > 4 ? day(g.rel) : "", [g.dev && `Entwickler: ${g.dev}`, g.pub && g.pub !== g.dev && `Verlag: ${g.pub}`].filter(Boolean).join("\n"));
    const link = C.eshop_link ? `<a href="${esc(eshUrl(g))}" target="_blank" rel="noopener noreferrer">im eShopKompass</a>` : "";
    const small = [g.langs.length && !de && `<span class="gno" title="${esc("Sprachen laut Nintendo Europa: " + kLangs(g.langs))}">ohne Deutsch</span>`, g.added && `gekauft am ${day(g.added)}`, `laut eShopKompass${C.eshop_at ? `, gelesen ${day(C.eshop_at)}` : ""}`, link].filter(Boolean).join(" · ");
    // 0.11.42: Bild und Szenen wie im eShopKompass links neben den Angaben, ohne Bild „Trailer suchen“ in den Angaben
    const gm = gMedia(g), vid = gm ? "" : gVideoRows(g, row);
    return `<div class="gd${gm ? " hasm" : ""}" style="--gc:${gc}">${gm ? `<div class="gdl">${gm}` : ""}<div class="gdf">${facts}${vid}</div>${gm ? "</div>" : ""}${side}<p class="hint gds">${small}</p></div>`;
  }
  const files = g.retro ? [g.files > 1 ? `${g.files} Dateien` : "", g.regions?.length ? g.regions.join(", ") : "", g.size ? mb(g.size) : g.own?.mb ? `${num(g.own.mb)} MB laut deiner Liste` : ""].filter(Boolean).join(", ") : "";
  // Deine Ordner-Liste (0.8.8): Ordner, Reihe; ein anderer Titel im Dateinamen; was andere Quellen zum Genre sagen
  const o = g.own || {};
  const ownRows = !g.retro ? "" : row("Dein Ordner", esc([o.genre, o.sub].filter(Boolean).join(" › ") + (o.folder && o.folder !== [o.genre, o.sub].filter(Boolean).join("\\") ? ` (Ordner ${o.folder})` : "")), "Aus deiner Ordner-Liste") +
    row("Reihe", esc([o.series, o.coll].filter(Boolean).join(", ")), "Reihe und Sammelreihe aus deiner Ordner-Liste") +
    row("Status", esc(o.status || ""), "Aus deiner Ordner-Liste") +
    row("Dateiname", g.fname ? esc(g.fname) : "", "Titel laut Dateiname (No-Intro); es gilt deiner aus der Ordner-Liste") +
    row("Genre", g.own_taken ? `laut libretro und IGDB statt deinem (${esc(g.own_taken)}) <button class="link" data-act="ownok" data-k="${esc(g.key)}" title="Dein Genre aus der Ordner-Liste gilt wieder">deins gilt</button>` : "", "Unter Einstellungen, Zu erledigen gewählt: die anderen Quellen sind sich einig") +
    row("Genre anders", g.own_diff ? `<span class="gxc">${g.own_diff.map(d => `${esc(d.src)}: ${esc(d.other)}`).join(" · ")}</span>` : "", "Widerspricht deinem Genre; unter Einstellungen, Zu erledigen bestätigst du deins");
  // Nur, was die Zeile nicht schon zeigt (0.6.2): Spieler, Genre, Jahr und Launcher stehen in den Spalten; Mehrspieler ab 0.8.23 hier.
  // Dazu wie im eShopKompass (0.7.1): Wertung aus weiteren Quellen, genaues Erscheinen, Sprachen
  // Wertung wie im eShopKompass (0.7.2): Zahlen statt Steams Worten, Steam in Prozent, Metacritic auf 100
  const steamTip = [g.rdesc && (RDESC[g.rdesc] || g.rdesc), g.reviews != null && `${num(g.reviews)} Rezensionen`].filter(Boolean).join(", ");
  // Die Zeile zeigt die Wertung schon; hier nur, wenn eine weitere Quelle etwas sagt (Metacritic, IGDB neben Steam)
  // 0.10.14: Metacritic auch von DekuDeals (dort, wo Steam keine nennt; beide gleich: „Steam und DekuDeals“), OpenCritic neu
  const score = !(g.mc != null || g.icrit != null || g.oc != null) ? "" : [g.score != null && g.score_src === "Steam" && `Steam ${gScore(g.score, `Anteil positiver Steam-Rezensionen${steamTip ? ": " + steamTip : ""}`)}${g.reviews != null ? ` <span class="hint">(${num(g.reviews)})</span>` : ""}`,
    g.mc != null && `Metacritic ${gScore(g.mc, `Metacritic laut ${g.mc_src === "DekuDeals" ? "DekuDeals" : g.mc_ok ? "Steam und DekuDeals" : "Steam"}`, "")}`,
    g.oc != null && `OpenCritic ${gScore(g.oc, "OpenCritic laut DekuDeals", "")}`,
    g.icrit != null && `IGDB Kritik ${gScore(g.icrit, "Kritiker-Wertung laut IGDB", "")}`].filter(Boolean).join(" · ");
  // Spielzeit je Art laut HowLongToBeat (0.10.14, über DekuDeals), wie bei Switch
  const hltb = Object.entries(g.hltb || {}).map(([a, b]) => `${esc(K_HLTB[a] || a)} ${hrs(Number(b))}`).join(" · ");
  const date = g.sdate && !/^\d{4}$/.test(g.sdate) ? g.sdate : relDay(g.rel);
  const who = [g.dev && `Entwickler: ${g.dev}`, g.pub && g.pub !== g.dev && `Verlag: ${g.pub}`].filter(Boolean).join("\n");
  // Sprachen nur, wenn Deutsch fehlt (0.9.5, Entscheidung 28.10.2026), klein unten wie in den Nintendo-Reitern
  const rde = g.langs?.length > 1 && !g.langs.includes("De");
  const langs = g.sde === false ? `<span class="gno" title="Laut ${g.sde_src || "Steam"}${g.slangs ? `: ${g.slangs} Sprache${g.slangs > 1 ? "n" : ""}, kein Deutsch` : ""}">ohne Deutsch</span>`
    : rde ? `<span class="gno${g.lang_guess ? " gxc" : ""}" title="${esc(`Sprachen ${g.lang_guess ? "nur aus der Region geschätzt" : g.de?.langs ? `laut No-Intro über den Produktcode: ${g.de.rel}` : "laut Dateiname"}: ${g.langs.join(", ")}`)}">ohne Deutsch</span>` : "";
  // Spieler je Art (0.9.5, vorher „Mehrspieler“ mit der höchsten Zahl)
  // Reihenfolge ab 0.9.7 (Entscheidung 01.11.2026): Wertung, Spieler, Koop, Erschienen (Firmen im Tooltip), VR per Mod, Sim-Racing, Mods
  // GameTDB (0.10.13): deutscher Titel, USK oder PEGI, online
  const tdbRows = row("Deutscher Titel", g.dtitle ? esc(g.dtitle) : "", g.dtitle_src === "Wikidata" ? "Laut Wikidata" : "Laut GameTDB") +
    row(g.age?.[0] || "USK", g.age ? `<span class="${g.age[0] === "USK" && ["16", "18"].includes(g.age[1]) ? "usk" + g.age[1] : ""}">${esc(g.age[1])}</span>` : "", g.age_src === "DekuDeals" || g.age_src === "Wikidata" ? `Laut ${g.age_src}` : "Laut GameTDB, für die gefundene Fassung") +
    row("Online", g.tdb_online ? `bis ${g.tdb_online} Spieler` : "", "Nintendo Wi-Fi Connection laut GameTDB; die Dienste sind abgeschaltet");
  const alternatives = (g.launcher_players || []).filter(other => other.different);
  const players = plRows(g, row, alternatives.length ? g.store : "") + alternatives.map(other => plRows(other, row, other.store)).join("");
  // 0.11.83: Preis für Mitspieler in den Einzelheiten nur für Gäste (Entscheidung 23.12.2026)
  const facts = row("Wertung", score) + players + (Zugang.gast() ? row("Preis", mppLine(g), "Was du gerade zahlst, wenn du das Spiel noch nicht hast (gg.deals, IsThereAnyDeal)") : "") + row("Spielzeit", hltb, `HowLongToBeat, über DekuDeals${g.ihours ? `; IGDB: ${hrs(g.ihours)}` : ""}`) + row("Erschienen", esc(date), who) + tdbRows +
    row("Genre", g.genre_r ? resHtml(g.genre_r.g?.length ? g.genre_r.g.join(", ") : g.genre_r.unklar ? "unklar" : "kein Spiel", g.genre_r) : "", "Laut Recherche") +
    row("VR per Mod", vrModHtml(g)) + row("Sim-Racing", wheelHtml(g)) + row("Mods", nexusHtml(g), "Nexus Mods") +
    row("Gesucht", g.de?.st !== "missing" ? "" : g.de.ign ? `<span class="hint">${esc(g.de.alt)}, ignoriert</span> <button class="link" data-act="deign" data-k="${esc(g.key)}" data-v="" title="„DE fehlt“ wieder an diesem Spiel und unter Zu erledigen zeigen">wieder melden</button>` : esc(g.de.alt), "Die Fassung mit Deutsch laut No-Intro, Redump oder Retool") + row("Dateien", esc(files), "Regionen, Fassungen oder Discs desselben Spiels") + ownRows;
  // 0.10.3 (Entscheidung 02.11.2026): in der Zeile nur „n Quellen“, welche und wie im Tooltip
  const srcs = [g.from_vr ? `dein VR-Titel im Tool (${g.store}), Playnite kennt ihn nicht${g.src === "steam" ? "; Steam-Details" : ""}` : g.retro ? `System laut Retro-Liste${S.imports.retro?.at ? ` vom ${day(S.imports.retro.at)}` : ""}` : g.src === "steam" ? "Playnite, mit Steam abgeglichen (Steam-Details)" : g.system === "PC" ? "Playnite, noch nicht mit Steam abgeglichen" : "laut Playnite",
    g.own && "deine Ordner-Liste", g.lname && `libretro-database (dort „${g.lname}“)`,
    g.ig ? `IGDB${g.iname ? ` (dort „${g.iname}“)` : ""}` : "", g.srcs?.includes("PCGamingWiki") && "PCGamingWiki",
    g.tdb_id && `GameTDB (${g.tdb_id})`, g.wd && `Wikidata (${g.wd})${g.wp ? ` und deutsche Wikipedia („${g.wp}“)` : ""}`, g.deku_slug && "DekuDeals"].filter(Boolean);
  const nSrc = srcs.length + (g.src === "steam" ? 1 : 0);      // Playnite und Steam zählen einzeln
  const src = srcs.length ? `<span title="${esc("Angaben aus:\n" + srcs.join("\n"))}">${nSrc === 1 ? "1 Quelle" : `${nSrc} Quellen`}</span>` : "";
  const tdbUrl = g.tdb_id ? `https://www.gametdb.com/${{GameCube: "Wii", Wii: "Wii", DS: "DS", "3DS": "3DS"}[g.system] || "Wii"}/${encodeURIComponent(g.tdb_id)}` : "";
  const links = (g.launcher_links || []).filter(l => safeUrl(l.url)).map(l => extLink(l.url, esc(l.label)));
  if(g.system === "PC" && !links.length) links.push(g.store ? "Keine Spielseite für diesen Launcher hinterlegt" : "Im Import fehlt eine bekannte Launcher-Angabe");
  // 0.11.14: eigener Clip über die Linkzeile, das Formular erscheint im Medienbereich (ohne Bild ab 0.11.32 in den Angaben)
  const clipLink = clipOk(g) && !Zugang.gast() ? `<button class="link" data-act="clipedit" data-s="${esc(V.clipEdit === g.key ? "" : g.key)}" title="Ein Video mit Startzeit, das vor dem Steam-Video steht">${g.clip ? "eigenen Clip ändern" : "eigenen Clip eintragen"}</button>` : "";
  // 0.11.25: dasselbe Spiel wie ein VR-Titel im Tool (gemeinsamer Stand); falsch verbunden lässt sich trennen
  const vrT = g.vr_of && (S.library || []).find(r => r.key === g.vr_of);
  const vrLink = vrT ? `<span title="${esc(`Dasselbe Spiel wie der VR-Titel „${vrT.name}“ im Tool: gemeinsamer Stand, im Reiter „Alle“ nur einmal`)}">auch VR-Titel</span>${g.from_vr || Zugang.gast() ? "" : ` <button class="link" data-act="vrlink" data-k="${esc(g.key)}" data-t="${esc(g.vr_of)}" data-v="" title="Ist nicht dasselbe Spiel: beide stehen wieder getrennt, jedes mit eigenem Stand">trennen</button>`}`
    : g.vr_no?.length && !Zugang.gast() ? `<button class="link" data-act="vrlink" data-k="${esc(g.key)}" data-t="${esc(g.vr_no[0])}" data-v="1" title="Von dir als anderes Spiel getrennt; wieder mit dem VR-Titel verbinden">mit VR-Titel verbinden</button>` : "";
  const small = [langs, g.added && `hinzugefügt am ${day(g.added)}`, src, vrLink, ...links, clipLink,
    tdbUrl && `<a href="${esc(tdbUrl)}" target="_blank" rel="noopener noreferrer">GameTDB</a>`,
    g.wp && `<a href="https://de.wikipedia.org/wiki/${encodeURIComponent(g.wp.replace(/ /g, "_"))}" target="_blank" rel="noopener noreferrer">Wikipedia</a>`,
    g.wd && `<a href="https://www.wikidata.org/wiki/${encodeURIComponent(g.wd)}" target="_blank" rel="noopener noreferrer">Wikidata</a>`,
    g.deku_slug && `<a href="https://www.dekudeals.com/items/${encodeURIComponent(g.deku_slug)}" target="_blank" rel="noopener noreferrer">DekuDeals</a>`].filter(Boolean).join(" · ");
  // 0.11.15 (Entscheidung 15.12.2026): Bild links neben den Angaben; ab 0.11.18 beide in den Spalten vor Genre, Mein Stand
  // wieder ab der Spalte Genre wie ohne Bild
  const gm = gMedia(g), all = gm ? facts : facts + gVideoRows(g, row);
  return `<div class="gd${gm ? " hasm" : ""}" style="--gc:${gc}">${gm ? `<div class="gdl">${gm}<div class="gdf">${all}</div></div>` : `<div class="gdf">${all}</div>`}${side}<p class="hint gds">${small}</p></div>`;
}
// Sim-Racing (0.8.3, Listen ab 0.8.5): bestätigt in einer Liste der Rennspiele; nur Steam-Schlagwörter: gestrichelt; ab 0.8.20 beide umrandet, ohne „?“
const WHEEL_SRC = {"SimHub": ["https://www.simhubdash.com/supported-games/", "SimHub unterstützt das Spiel (Liste der Rennspiele)"],
  "Simucube-Forum": ["https://community.granitedevices.com/t/5645", "Rennsimulationen für Direktantriebe mit Force Feedback; was dort läuft, läuft auch mit Simagic"]};
const WHEEL_LIST = "Liste der Rennspiele (SimHub, Simucube-Forum)";
function wheelBadge(w){
  if(!w) return "";
  const tags = w.tags.length ? `Steam-Schlagwörter: ${w.tags.join(", ")}` : "";
  // 0.10.26: Recherche bestätigt das Lenkrad (violett: zusammengetragen, nicht vom Tool geprüft)
  if(!w.src.length && w.r) return `<span class="b simb gxc" title="${esc(`Laut Recherche: Lenkrad ${w.r === "ja" ? "mit Force Feedback" : "nur teilweise"}\n${tags}`)}">SimRacing</span>`;
  return w.src.length ? `<span class="b simb" title="${esc([`Laut ${w.src.join(" und ")}`, tags].filter(Boolean).join("\n"))}">SimRacing</span>`
    : `<span class="b simq" title="${esc(`Nur ein Hinweis, nicht geprüft\n${tags}`)}">SimRacing</span>`;
}
// Recherche (0.10.26) als Text mit Quellen, violett
const resHtml = (text, x) => `<span class="gxc" title="Aus der Recherche, nicht vom Tool geprüft">${esc(text)}${x.grund ? ` (${esc(x.grund)})` : ""}</span>${(x.quellen || []).filter(safeUrl).map((u, i) => ` <a href="${esc(u)}" target="_blank" rel="noopener noreferrer">Quelle${x.quellen.length > 1 ? " " + (i + 1) : ""}</a>`).join("")}`;
function wheelHtml(g){
  const w = g.wheel;
  if(!w) return "";
  return [...w.src.map(s => `<a href="${WHEEL_SRC[s]?.[0] || ""}" target="_blank" rel="noopener noreferrer" title="${esc(WHEEL_SRC[s]?.[1] || "")}">${esc(s)}</a>`),
    w.tags.length && `<span class="${w.src.length ? "" : "gxc"}" title="Steam-Schlagwörter${w.src.length ? "" : ", nur ein Hinweis"}">${esc(w.tags.join(", "))}</span>`,
    g.wheel_r && resHtml(`Recherche: Lenkrad ${g.wheel_r.v === "ja" ? "mit Force Feedback" : g.wheel_r.v === "teilweise" ? "nur teilweise" : "nein"}`, g.wheel_r)].filter(Boolean).join(" · ");
}
// VR per Mod und Nexus Mods in den Einzelheiten (0.8.1), mit Links
const nxLink = (g, m) => `<a href="https://www.nexusmods.com/${encodeURIComponent(g.nexus.dom)}/mods/${Number(m.id)}" target="_blank" rel="noopener noreferrer" title="${num(m.end)} Empfehlungen">${esc(m.name)}</a>`;
// 0.10.28: je Port Name mit Link zum Ersteller, Stand, Plattform, Steuerung, Version; Quelle und Prüfdatum im Tooltip
function f2Port(p){
  const url = safeUrl(p.src) ? p.src : safeUrl(p.dl) ? p.dl : safeUrl(p.home) ? p.home : "";
  const tip = [`Laut ${F2_FROM(p)}${p.chk ? `, zuletzt geprüft am ${day(p.chk)}` : ""}`, p.by?.length && `von ${p.by.join(", ")}`,
    p.persp?.length && `Perspektive: ${p.persp.map(x => x === "1st" ? "Ich-Perspektive" : "Third Person").join(", ")}`, p.price && `Preis: ${p.price}`,
    p.sys?.length && `Verlangt die Spieldateien von: ${p.sys.join(", ")}`, p.bugs?.length && `Bekannte Fehler: ${p.bugs.join("; ")}${p.bugs_n > p.bugs.length ? ` und ${p.bugs_n - p.bugs.length} weitere` : ""}`].filter(Boolean).join("\n");
  // 0.11.22: kurz, nur Stand, Plattform und Fehler; Steuerung, Version, Komfort und Quelle im Tooltip
  const more = [F2_CTL[p.ctl] && `Steuerung: ${F2_CTL[p.ctl]}`, p.ver && `Version: ${p.ver === "unversioned" ? "ohne Versionsnummer" : p.ver}${p.vdate ? ` vom ${day(p.vdate)}` : ""}`,
    F2_COMFORT[p.comfort] && `Komfort: ${F2_COMFORT[p.comfort]}`].filter(Boolean);
  const facts = [p.st && `<span class="${p.st === "abandoned" ? "err" : ""}">${esc(F2_ST[p.st] || p.st)}</span>`, F2_PLAT[p.plat] && esc(F2_PLAT_K[p.plat] || F2_PLAT[p.plat]),
    p.bugs_n && `${p.bugs_n} Fehler`].filter(Boolean);
  const name = url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(p.name)}</a>` : esc(p.name);
  return `<span class="vml" title="${esc([tip, ...more].join("\n"))}">${name}${facts.length ? ` <span class="hint">${facts.join(" · ")}</span>` : ""}</span>`;
}
function uevrHtml(u){
  const tip = `Laut UEVR Hub${u.date ? `, jüngstes Profil vom ${day(u.date)}` : ""}${u.by?.length ? `, von ${u.by.join(", ")}` : ""}. Ein Profil heißt nur, dass es eines gibt, nicht dass das Spiel gut läuft`;
  return `<span class="gxc" title="${esc(tip)}">${esc(uevrText(u))}</span>${safeUrl(u.dir) ? ` <a href="${esc(u.dir)}" target="_blank" rel="noopener noreferrer">Profil</a>` : ""} <a href="https://uevr-profiles.github.io/" target="_blank" rel="noopener noreferrer">UEVR Hub</a>`;
}
// 0.11.22: je Weg eine Zeile; ab drei Ports stehen die ersten zwei da, der Rest unter „+n weitere“
const VM_SHOW = 2;
function vrModHtml(g){
  const ports = (g.f2vr || []).map(f2Port);
  const rest = [g.uevr && uevrHtml(g.uevr), g.vrmod?.length && `<span title="Laut PCGamingWiki: „hackable“">${esc(g.vrmod.join(", "))}</span>`, g.vorpx && "vorpX",
    g.nexus?.vr?.length && `<span class="gxc" title="Mods mit VR im Namen, nicht geprüft">${g.nexus.vr.map(m => nxLink(g, m)).join(", ")}</span>`,
    g.vrmod_r && resHtml(g.vrmod_r.ok ? `Recherche: ${g.vrmod_r.mod || "VR-Mod"}` : `Recherche: ${g.vrmod_r.unklar ? "VR-Mod unklar" : "kein VR-Mod"}`, g.vrmod_r),
    g.uevr && g.uevr_r && resHtml(uevrResText(g.uevr_r), g.uevr_r)].filter(Boolean);
  if(!ports.length && !rest.length) return "";
  const cut = ports.length > VM_SHOW + 1 ? VM_SHOW : ports.length;
  const hidden = ports.slice(cut);
  return `<span class="vmods">${ports.slice(0, cut).join("")}${hidden.length ? `<details class="vmore"><summary>+${hidden.length} weitere</summary>${hidden.join("")}</details>` : ""}${rest.length ? `<span class="vml">${rest.join(" · ")}</span>` : ""}</span>`;
}
function nexusHtml(g){
  const n = g.nexus;
  if(!n?.dom) return "";
  const top = n.top || [];      // 0.11.22: zwei beliebte; ab 0.11.24 die übrigen zum Aufklappen wie bei den Ports
  return `<a href="https://www.nexusmods.com/games/${encodeURIComponent(n.dom)}" target="_blank" rel="noopener noreferrer">${num(n.n)} Mods</a>${top.length ? `, beliebt: ${top.slice(0, 2).map(m => nxLink(g, m)).join(", ")}${top.length > 2 ? `<details class="vmore"><summary>+${top.length - 2} weitere</summary>${top.slice(2).map(m => nxLink(g, m)).join(", ")}</details>` : ""}` : ""}`;
}
/* Genres in der Zeile einzeilig (0.6.1): so viele Blasen, wie mit „+n“ dahinter in die Spalte passen;
   alle stehen in den Einzelheiten */
function fitTags(){
  // Erst alles lesen, dann alles schreiben (0.8.14): sonst rechnet der Browser je Blase das Layout neu
  // 0.11.51: auch die Genres der Kacheln („+n weitere“ statt stumm abgeschnitten)
  const ts = [...document.querySelectorAll(".gr .gtags.fit, .gt-g .gtags.fit")];
  if(!ts.length) return;
  for(const t of ts){ t.querySelector(".gmore")?.remove(); for(const c of t.children) c.hidden = false; }
  const probe = document.createElement("span");
  probe.className = "chip gmore";
  probe.textContent = "+9 weitere";
  ts[0].appendChild(probe);
  const moreW = probe.getBoundingClientRect().width, gap = 4;
  const plan = ts.map(t => {
    const cs = [...t.children].filter(c => c !== probe);
    if(cs.length < 2) return null;
    const box = t.getBoundingClientRect(), rs = cs.map(c => c.getBoundingClientRect());
    if(rs[rs.length - 1].top === rs[0].top) return null;
    let n = cs.length - 1;
    while(n > 1 && (rs[n - 1].top !== rs[0].top || rs[n - 1].right - box.left + gap + moreW > box.width)) n--;
    return [t, cs, n];
  });
  probe.remove();
  for(const p of plan){
    if(!p) continue;
    const [t, cs, n] = p, more = document.createElement("span");
    cs.slice(n).forEach(c => { c.hidden = true; });
    more.className = "chip gmore";
    more.textContent = `+${cs.length - n} weitere`;
    more.title = cs.slice(n).map(c => c.textContent).join(", ");
    t.appendChild(more);
  }
}
addEventListener("resize", () => fitAll());
/* Nach jedem Zeichnen (0.9.8, auch Jetzt und Wunschliste): erst die Genres kürzen, dann die Marken neben dem Namen;
   in aufgeklappten Zeilen stehen die versteckten Genres rechts in den Einzelheiten, Marken der Einzelheiten, die schon
   in der Zeile stehen, fallen weg */
function fitAll(){
  if(V.tab === "settings") return;
  fitTags();
  fitMarks();
  for(const row of document.querySelectorAll(".gr.open")){
    const d = row.nextElementSibling;
    if(!d || !d.classList.contains("gd")) continue;
    const slot = d.querySelector(".ggen");
    if(slot){
      slot.textContent = "";
      const hid = [...row.querySelectorAll(".gtags.fit > :not(.gmore)")].filter(c => c.hidden);
      for(const c of hid){ const x = c.cloneNode(true); x.hidden = false; slot.appendChild(x); }
      if(hid.length) row.querySelector(".gtags.fit > .gmore")?.remove();
    }
    // 0.10.3: Marken, die in der Zeile unter „+n weitere“ verschwanden, stehen in den Einzelheiten
    const ms = d.querySelector(".gmarks");
    if(ms){
      ms.textContent = "";
      const hid = [...row.querySelectorAll(".t > .b")].filter(b => b.hidden);
      for(const b of hid){ const x = b.cloneNode(true); x.hidden = false; ms.appendChild(x); }
      if(hid.length) row.querySelector(".t > .tmore")?.remove();
    }
    const seen = new Set([...row.querySelectorAll(".t .b")].map(b => b.textContent.trim()));
    d.querySelectorAll(".gbadges > .b").forEach(b => { if(seen.has(b.textContent.trim())) b.remove(); });
  }
}
/* Aufklappen (0.10.8): die angeklickte Zeile bleibt an ihrer Stelle im Fenster, auch wenn darüber eine andere Zeile
   zuklappt; sonst sprang die Tabelle um die Höhe der alten Einzelheiten nach oben */
function keepRow(el, draw){
  const act = el.dataset.act, key = el.dataset.s, top = el.getBoundingClientRect().top;
  draw();
  const n = [...document.querySelectorAll(`[data-act="${act}"]`)].find(x => x.dataset.s === key);
  if(n) scrollBy(0, n.getBoundingClientRect().top - top);
}
// Danach rückt das Fenster nach, bis die Einzelheiten ganz zu sehen sind (wie im eShopKompass)
function showOpen(open){
  const gd = open && document.querySelector(".gr.open + .gd");
  if(gd){ const r = gd.getBoundingClientRect(); if(r.bottom > innerHeight) scrollBy(0, Math.min(r.bottom - innerHeight + 12, r.top - 120)); }
}
function patchMarks(g){
  const btn = [...document.querySelectorAll(".gmark button[data-s]")].filter(b => b.dataset.s === g.key);
  const box = btn[0]?.closest(".gmk"), name = [...document.querySelectorAll(".g-n[data-s]")].find(b => b.dataset.s === g.key);
  if(!box || !name) return false;
  const at = [...box.querySelectorAll("button")].indexOf(document.activeElement);
  box.innerHTML = gMarkHtml(g);
  name.parentElement.querySelector(":scope > .gme")?.remove();
  name.insertAdjacentHTML("afterend", gmeHtml(g));
  fitMarks();
  if(at >= 0) box.querySelectorAll("button")[at]?.focus();
  return true;
}
/* Marken neben dem Namen (0.9.8): nur so viele, wie in die Spalte passen, dann „+n weitere“ (die übrigen im Tooltip).
   Erst alles lesen, dann alles schreiben */
function fitMarks(){
  const ts = [...document.querySelectorAll(".gr > .t")].filter(t => t.querySelector(":scope > .b"));
  for(const t of ts){ t.querySelector(":scope > .tmore")?.remove(); for(const c of t.children){ c.hidden = false; c.style.maxWidth = ""; } }
  const plan = ts.map(t => {
    if(t.scrollWidth <= t.clientWidth + 1) return null;
    const box = t.getBoundingClientRect(), bs = [...t.querySelectorAll(":scope > .b")], rs = bs.map(b => b.getBoundingClientRect());
    const room = box.right - 66;          // Platz für „+9 weitere“
    let n = 0;
    while(n < bs.length && rs[n].right <= room) n++;
    return n < bs.length ? [t, bs, n] : null;
  });
  for(const p of plan){
    if(!p) continue;
    const [t, bs, n] = p, more = document.createElement("span");
    bs.slice(n).forEach(b => { b.hidden = true; });
    if(!n) t.querySelector(":scope > .g-n")?.style.setProperty("max-width", "calc(100% - 72px)");   // „+n weitere“ ganz sichtbar
    more.className = "b tmore";
    more.textContent = `+${bs.length - n} weitere`;
    more.title = bs.slice(n).map(b => b.textContent.trim()).join(", ");
    t.appendChild(more);
  }
}
