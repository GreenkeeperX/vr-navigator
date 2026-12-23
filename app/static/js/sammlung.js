"use strict";

// Sammlung lädt beim Scrollen weiter: kommt „weitere zeigen“ in Sicht, klickt es sich selbst
let moreObs = null;
function moreOnScroll(){
  moreObs?.disconnect();
  const m = $("dmore");
  if(!m || !("IntersectionObserver" in window)) return;
  moreObs = new IntersectionObserver(es => { if(es.some(e => e.isIntersecting)){ moreObs.disconnect(); m.click(); } }, {rootMargin: "400px"});
  moreObs.observe(m);
}
// Farbe eines System-Reiters: Nintendo rot, PlayStation blau, PC grün, VR im Türkis des Tools
const NINTENDO = new Set(["Switch 2", "Switch", "Wii U", "Wii", "GameCube", "N64", "SNES", "NES", "3DS", "DS", "GBA", "GBC", "GB", "VB", "Pokémon Mini"]);
const sysFam = n => n === "PC" ? "fam-pc" : n === "VR" ? "fam-vr" : n === "@ps" || /^PS/.test(n) ? "fam-ps" : n === "@nin" || NINTENDO.has(n) ? "fam-nin" : "";
function platformMenu(d, games){
  if(d.sys) return "";
  const platforms = [...new Set(games.map(platformOf))];
  const preset = (v, label) => `<button type="button" class="link" data-act="dplatform" data-v="${v}">${label}</button>`;
  return `<details class="menu" ${menuAttr("pf")}><summary>Plattformen${d.pf.length ? ` <span class="cnt">${platforms.filter(p => d.pf.includes(p)).length}</span>` : ""}</summary><div class="pop">
    <div class="chips">${preset("all", "Alle")}${preset("pc", "PC + VR")}${preset("switch", "PC + VR + Switch / Switch 2")}${preset("nonin", "Ohne Nintendo")}</div>
    ${platforms.map(p => `<label><input type="checkbox" data-dpf="${esc(p)}"${!d.pf.length || d.pf.includes(p) ? " checked" : ""}> ${esc(p)}</label>`).join("")}</div></details>`;
}
function findView(){
  if(!C){ loadCollection(); return `<p class="hint">Lädt die Sammlung …</p>`; }
  if(C.error) return `<p class="err">Sammlung nicht lesbar: ${esc(C.error)}</p>`;
  if(!allGames().length) return `<div class="card"><h2>Sammlung</h2><p class="hint">Hier filterst du deine ganze Spielesammlung, je System, nach Mehrspieler, Spielerzahl, Genre und Wertung und lässt dir Spiele vorschlagen.
    Dafür braucht das Tool einmal den Playnite-Export mit allen Spielen (unter Einstellungen bei „Datei oder Text einlesen“), deine Retro-Liste (unter „Retro-Sammlung“) oder deine Meta-Käufe.</p>
    <button class="link" data-act="tab" data-v="settings">Zu den Einstellungen</button></div>`;
  const d = V.d;
  // Reiter je System, „Alle“ vorn, VR nach PC. Gibt es das gewählte System nicht (etwa PC, der Standard,
  // ohne PC-Spiele), gilt „Alle“, ohne Playnite und Retro-Liste VR
  // 0.11.27: Spiele nur auf der Quest zählt der Server als System VR; der Reiter VR zählt alle VR-Zeilen
  const sys = (C.systems || []).filter(([n]) => n !== "VR"), nVr = allGames().filter(g => g.system === "VR").length;
  if(nVr) sys.splice(sys.findIndex(([n]) => n === "PC") + 1, 0, ["VR", nVr]);
  // Familien mit mehr als einem System bekommen einen eigenen Reiter (Reihenfolge wie FAMS, darin wie die Systeme)
  const fams = {};
  for(const [n, c] of sys) if(n !== "PC" && n !== "VR"){ const f = famOf(n); (fams[f] = fams[f] || []).push([n, c]); }
  const famKeys = Object.keys(fams).filter(f => fams[f].length > 1);
  if(d.sys === "Switch"){ d.sys = "Switch 2"; d.sw = "s1"; }      // Lesezeichen von vor 0.7.5
  if(d.sys && !sys.some(([n]) => n === d.sys) && !famKeys.includes(d.sys)) d.sys = sys.length === 1 ? sys[0][0] : "";
  const nAll = allGames().filter(g => inSys(g, "")).length, multi = sys.length > 1;    // 0.11.22: ohne doppelte VR-Titel
  if(!d.sys && !multi && sys.length) d.sys = sys[0][0];
  const curFam = d.sys && (d.sys[0] === "@" ? d.sys : famKeys.includes(famOf(d.sys)) ? famOf(d.sys) : "");
  // Herausgleiten nur beim Öffnen der Familie, nicht bei jedem neuen Zeichnen
  // Neu gezeichnet wird oft gleich danach (Sammlung geladen, Abgleich): die Animation läuft dann an derselben
  // Stelle weiter (negative Verzögerung), statt abzubrechen; so gleiten alle Familien gleich (0.7.5)
  if(curFam && V.lastFam !== curFam) V.famAt = Date.now();
  V.lastFam = curFam;
  const since = Date.now() - (V.famAt || 0), anim = curFam && since < 700;
  const tab = (v, l, c, cls, tip) => `<button role="tab" aria-selected="${d.sys === v}" data-act="dsys" data-v="${esc(v)}" class="${sysFam(v)}${d.sys === v ? " on" : ""}${cls || ""}"${tip ? ` title="${esc(tip)}"` : ""}>${esc(l)} <span class="n">${c}</span></button>`;
  const top = sys.filter(([n]) => n === "PC" || n === "VR").map(([n, c]) => tab(n, n, c, "", n === "VR" ? "Deine VR-Titel bei Meta und am PC" : ""));
  for(const [f] of FAMS){
    if(!fams[f]) continue;
    if(!famKeys.includes(f)){ const [n, c] = fams[f][0]; top.push(tab(n, n, c)); continue; }
    const open = curFam === f;
    top.push(tab(f, famName(f), fams[f].reduce((a, [, x]) => a + x, 0), open && d.sys !== f ? " part" : "", `Alle Spiele von ${famName(f)}; ein Klick zeigt die Konsolen einzeln`) +
      (open ? `<span class="subtabs${anim ? " anim" : ""}"${anim && since > 30 ? ` style="animation-delay:-${since}ms"` : ""}>${fams[f].map(([m, x]) => tab(m, m, x, " sub")).join("")}</span>` : ""));
  }
  const tabs = multi ? `<div class="systabs" role="tablist" aria-label="System">${tab("", "Alle", nAll, "", "Alle Systeme einschließlich VR; Plattformen lassen sich kombinieren")}${top.join("")}</div>` : "";
  const inTab = allGames().filter(g => inSys(g, d.sys)), vr = d.sys === "VR";
  const filtered = dFilter(d), cols = colsFor(d, inTab), rows = dSort(filtered, d, cols);
  G_SHOWN = {rows, cols, sys: d.sys};
  const single = d.mix === "one", picking = single || d.mix === "surprise" || d.mix === "wild";
  const pick = single && filtered.length ? [filtered[Math.floor(mulberry(d.seed || 1)() * filtered.length)]]
    : picking ? dPick(filtered, d.seed) : [];
  const opt = (list, cur) => list.map(([v, l]) => `<option value="${esc(v)}"${String(v) === String(cur) ? " selected" : ""}>${esc(l)}</option>`).join("");
  const stores = [...new Set(inTab.flatMap(gameStores))].sort();
  const genresIn = [...new Set(inTab.flatMap(g => g.genres))].sort((a, b) => a.localeCompare(b, "de"));
  const lan = d.mp.includes("lan"), hasLanInTab = inTab.some(g => hasLan(g) || g.launcher_players?.some(hasLan));
  const mpIn = Object.keys(C.mp_label || {}).filter(k => k === "lan" ? hasLanInTab : inTab.some(g => g.mp.includes(k)
    || lan && g.launcher_players?.some(v => hasLan(v) && v.mp?.includes(k))));
  // ein Klick auf die gewählte Mischung nimmt sie wieder zurück; nur Mischungen, die im Reiter etwas finden können
  const mixOk = ([k, , , m, vrOk]) => (k !== "idle" || inTab.some(g => g.pt === 0)) && (k !== "mates" || inTab.some(g => g.mpp?.mate)) && (vr ? vrOk : k !== "wild" || (mpIn.length && genresIn.length));
  const mixes = `<div class="chips mix">${MIXES.filter(mixOk).map(([k, l, tip]) => `<button data-act="${d.mix === k ? "dmixoff" : "dmix"}" data-v="${k}" title="${esc(d.mix === k ? "Zurücknehmen" : tip)}" class="${d.mix === k ? "on" : ""}">${esc(l)}</button>`).join("")}</div>`;
  // Filter als Menüs mit Häkchen. Die Zahl hinter einem Genre: Spiele mit diesem Genre unter den übrigen
  // Filtern; bei „alle“ zusätzlich mit allen schon gewählten Genres
  const gBase = {g: d.gop === "and" ? d.g : []}, base = dFilter(Object.assign({}, d, gBase)), gn = {};
  for(const g of base) for(const x of g.genres) gn[x] = (gn[x] || 0) + 1;
  // hinter einem ausgeschlossenen Genre: so viele Spiele blendet „ohne“ gerade aus
  for(const x of d.gnot) gn[x] = dFilter(Object.assign({}, d, gBase, {gnot: d.gnot.filter(y => y !== x)})).filter(g => g.genres.includes(x)).length;
  const gq = (V.gq || "").trim().toLowerCase();
  const gOpt = g => { const ex = d.gnot.includes(g); return `<div class="gopt${ex ? " ex" : ""}"><label><input type="checkbox" data-dg="${esc(g)}"${d.g.includes(g) ? " checked" : ""}> ${gTag(g)} <span class="n"${ex ? ` title="So viele Spiele blendet „ohne“ hier aus"` : ""}>${ex ? "−" : ""}${gn[g] || 0}</span></label><button class="gnot${ex ? " on" : ""}" data-act="dgnot" data-v="${esc(g)}" aria-pressed="${ex}" title="${ex ? "Wieder zeigen" : "Spiele mit diesem Genre ausblenden"}">ohne</button></div>`; };
  const genres = genresIn.length ? `<details class="menu" ${menuAttr("g")}><summary>Genre${d.g.length ? ` <span class="cnt">${d.g.length}</span>` : ""}${d.gnot.length ? ` <span class="cnt no" title="Ausgeschlossene Genres">−${d.gnot.length}</span>` : ""}</summary><div class="pop wide">
    <div class="seg" role="group" aria-label="Mehrere Genres verknüpfen"><button data-act="dgop" data-v="" class="${d.gop !== "and" ? "on" : ""}" title="Spiele mit mindestens einem der Genres">eines davon</button><button data-act="dgop" data-v="and" class="${d.gop === "and" ? "on" : ""}" title="Nur Spiele mit allen gewählten Genres">alle</button></div>
    <input type="search" data-in="gq" placeholder="Genre suchen" aria-label="Genre suchen" value="${esc(V.gq || "")}">
    <p class="hint">Häkchen: nur diese Genres. „ohne“: Spiele mit diesem Genre ausblenden.</p>
    <div class="opts">${genresIn.filter(g => !gq || g.toLowerCase().includes(gq) || d.g.includes(g) || d.gnot.includes(g)).map(gOpt).join("")}</div>
    ${d.g.length || d.gnot.length ? `<button class="link" data-act="dgclear">Auswahl leeren</button>` : ""}</div></details>` : "";
  // Erschienen (0.10.27): „ab“ und „vor“ als Jahr, zur Wahl stehen die Jahre des Reiters
  const yrs = [...new Set(inTab.map(yearOf).filter(Boolean))].sort((a, b) => b - a), noYear = inTab.filter(g => !yearOf(g)).length;
  const yOpt = cur => opt([[0, "egal"]].concat([...new Set(yrs.concat(cur || []))].sort((a, b) => b - a).map(y => [y, String(y)])), cur);
  const yl = yLabel(d);
  const years = yrs.length ? `<details class="menu" ${menuAttr("yr")}><summary>Erschienen${yl ? ` <span class="cnt">${yl}</span>` : ""}</summary><div class="pop wide">
    <label>ab <select data-dset="y0" aria-label="Erschienen ab Jahr">${yOpt(d.y0)}</select></label>
    <label>vor <select data-dset="y1" aria-label="Erschienen vor Jahr">${yOpt(d.y1)}</select></label>
    <p class="hint">„ab 2020“ zeigt 2020 und neuer, „vor 2015“ alles bis 2014.${noYear ? ` ${noYear === 1 ? "1 Spiel hier hat" : `${num(noYear)} Spiele hier haben`} kein Jahr und ${noYear === 1 ? "fällt" : "fallen"} dann heraus.` : ""}</p>
    ${d.y0 && d.y1 && d.y0 >= d.y1 ? `<p class="hint err">So passt kein Jahr: „ab“ muss vor „vor“ liegen.</p>` : ""}
    ${yl ? `<button class="link" data-act="dyclear">egal</button>` : ""}</div></details>` : "";
  const mn = {};
  for(const k of mpIn) mn[k] = dFilter(Object.assign({}, d, {mp: d.mp.includes(k) ? d.mp : d.mp.concat(k)})).length;
  const kinds = mpIn.length ? `<details class="menu" ${menuAttr("mp")}><summary>Mehrspieler${d.mp.length ? ` <span class="cnt">${d.mp.length}</span>` : ""}</summary><div class="pop">
    <p class="hint">Mehrere gewählt: alle müssen passen.</p>
    ${mpIn.map(k => `<label><input type="checkbox" data-dmp="${esc(k)}"${d.mp.includes(k) ? " checked" : ""}> ${esc(C.mp_label[k])} <span class="n">${mn[k]}</span></label>`).join("")}</div></details>` : "";
  const label = dLabel(d);
  // Switch und Switch 2 stehen in einem Reiter (0.7.5); wie im eShopKompass lässt sich das System wählen
  const sw = d.sys === "Switch 2" && inTab.some(g => g.sw1) && inTab.some(g => !g.sw1);
  // Nur Switch-Spiele aus dem eShopKompass im Reiter: dessen Filter (0.7.6)
  const kv = inTab.length > 0 && inTab.every(kOn);
  const hn = {};
  if(kv) for(const [k] of K_HOW) hn[k] = dFilter(Object.assign({}, d, {how: d.how.includes(k) ? d.how : d.how.concat(k)})).length;
  const how = kv ? `<details class="menu" ${menuAttr("how")}><summary>Spielweise${d.how.length ? ` <span class="cnt">${d.how.length}</span>` : ""}</summary><div class="pop">
    <p class="hint">Mehrere gewählt: alle müssen passen.</p>
    ${K_HOW.map(([k, l, tip]) => `<label title="${esc(tip)}"><input type="checkbox" data-dhow="${k}"${d.how.includes(k) ? " checked" : ""}> ${esc(l)} <span class="n">${hn[k]}</span></label>`).join("")}</div></details>` : "";
  // 0.8.20: als Menü am Ende der Zeile, damit die übrigen Filter beim Wechsel der Reiter an ihrem Platz bleiben
  const SW = [["", "alle"], ["s2", "Switch 2"], ["s1", "nur Switch"]];
  const swMenu = sw ? `<details class="menu" ${menuAttr("sw")}><summary>${d.sw ? esc(SW.find(x => x[0] === d.sw)[1]) : "System"}</summary><div class="pop">
    ${SW.map(([k, l]) => `<label><input type="radio" name="dsw" data-dset="sw" value="${k}"${(d.sw || "") === k ? " checked" : ""}> ${l}</label>`).join("")}</div></details>` : "";
  const filters = `<div class="dfilter">${genres}${kv ? how : kinds}${years}
      ${platformMenu(d, inTab)}${(lan ? hasLanInTab : inTab.some(g => g.players || g.mp.includes("multi"))) ? `<label title="${lan ? "Höchste LAN-Spielerzahl der passenden Fassung" : "Höchste Spielerzahl"}">${lan ? "LAN-Spieler" : "max. Spieler"} <select data-dset="min">${opt([[0, "egal"], ...Array.from({length: 9}, (_, i) => [i + 2, "ab " + (i + 2)])], d.min)}</select></label>` : ""}
      ${stores.length > 1 ? `<label>${vr ? "Besitz" : "Launcher"} <select data-dset="st">${opt([["", "alle"]].concat(stores.map(x => [x, x])), d.st)}</select></label>` : ""}
      ${inTab.some(g => g.score != null) ? `<label>Wertung <select data-dset="sc">${opt(kv ? [[0, "egal"], [70, "ab 70"], [80, "ab 80"], [90, "ab 90"]] : [[0, "egal"], [60, "ab 60 %"], [70, "ab 70 %"], [80, "ab 80 %"], [90, "ab 90 %"]], d.sc)}</select></label>` : ""}
      ${kv ? `<label>Spielzeit <select data-dset="hr">${opt([[0, "egal"], [5, "bis 5 h"], [10, "bis 10 h"], [20, "bis 20 h"], [-40, "ab 40 h"]], d.hr)}</select></label>
      <label title="Höchstens diese Altersfreigabe: USK, ohne USK PEGI; Spiele ohne Angabe fallen heraus">USK <select data-dset="usk">${opt([["", "egal"], ["0", "bis 0"], ["6", "bis 6"], ["12", "bis 12"], ["16", "bis 16"]], d.usk)}</select></label>` : ""}
      ${inTab.some(g => g.retro) ? `<label title="Sprache laut Dateiname; „DE fehlt“: es gab eine Fassung mit Deutsch, deine hat keins">Sprache <select data-dset="lang">${opt(LANG_FILTER, d.lang)}</select></label>` : ""}
      <label title="Dein Stand je Spiel, setzt du in den Einzelheiten">Mein Stand <select data-dset="me">${opt(G_STF, d.me)}</select></label>
      ${inTab.some(g => g.pt != null) ? `<label title="Laut Steam-Konto, nur Spiele aus Steam">Gespielt <select data-dset="pl">${opt(G_PL, d.pl)}</select></label>` : ""}
      ${vr ? `<label><input type="checkbox" data-dset="cb"${d.cb ? " checked" : ""}> Crossbuy</label>` : ""}
      ${inTab.some(g => g.wheel) ? `<label title="In der ${WHEEL_LIST} (bestätigt) oder laut Steam-Schlagwörtern (gestrichelt, nur ein Hinweis)"><input type="checkbox" data-dset="wh"${d.wh ? " checked" : ""}> SimRacing</label>` : ""}
      ${inTab.some(g => g.vr && !g.vr_guess) && d.sys === "PC" ? `<label title="Spiele mit VR laut Steam, Store-Prüfung oder als dein VR-Titel"><input type="checkbox" data-dset="vr"${d.vr ? " checked" : ""}> VR</label>` : ""}
      ${inTab.some(g => g.xp?.on) ? `<label title="Gemeinsame Partien über Plattformen hinweg laut PCGamingWiki oder Steam (violett: nur eine Quelle)"><input type="checkbox" data-dset="xp"${d.xp ? " checked" : ""}> Crossplay</label>` : ""}
      ${inTab.some(g => g.mpp) ? `<label title="Was die Spiele gerade kosten, etwa für Mitspieler; zeigt dazu die Spalten Preis und Wo. Nur PC-Spiele mit Steam-ID, Preise laut gg.deals und IsThereAnyDeal">Preis <select data-dset="pr">${opt(PR_FILTER.map(x => x.slice(0, 2)), d.pr)}</select></label>` : ""}
      ${inTab.some(g => g.pa?.m?.length) ? `<label title="Spielfläche laut PCGamingWiki oder Steam; Spiele ohne Angabe fallen heraus">Spielfläche <select data-dset="pa">${opt(PA_FILTER, d.pa)}</select></label>` : ""}
      ${inTab.some(vrMod) ? `<label title="VR per Mod laut PCGamingWiki oder Mods mit VR im Namen bei Nexus Mods (gestrichelt, nur ein Hinweis)"><input type="checkbox" data-dset="vm"${d.vm ? " checked" : ""}> VR per Mod</label>` : ""}
      ${inTab.some(g => g.added) && !vr ? `<label><input type="checkbox" data-dset="old"${d.old ? " checked" : ""}> über zwei Jahre in der Sammlung</label>` : ""}${swMenu}</div>`;
  const actChips = `${label ? `<div class="chips act">${d.how.map(h => `<button data-act="dhowoff" data-v="${esc(h)}" title="Filter entfernen">${esc((K_HOW.find(x => x[0] === h) || [h, h])[1])} ×</button>`).join("")}${d.mp.map(m => `<button data-act="dmpoff" data-v="${esc(m)}" title="Filter entfernen">${esc(C.mp_label[m] || m)} ×</button>`).join("")}${d.g.map(g => `<button data-act="dgoff" data-v="${esc(g)}" title="Filter entfernen">${esc(g)} ×</button>`).join("")}${d.gnot.map(g => `<button class="no" data-act="dgnotoff" data-v="${esc(g)}" title="Genre wieder zeigen">ohne ${esc(g)} ×</button>`).join("")}${["y0", "y1"].filter(k => d[k]).map(k => `<button data-act="dyoff" data-v="${k}" title="Filter entfernen">${k === "y0" ? "ab" : "vor"} ${d[k]} ×</button>`).join("")}<button class="link" data-act="dreset">alle Filter zurücksetzen</button></div>` : ""}`;
  const colSort = !!V.sorts.find;
  const shown = Math.min(rows.length, d.n);
  const foldall = foldIcons("gall", {tipOpen: shown === 1 ? "Das eine Spiel der Liste aufklappen" : `Alle ${num(shown)} angezeigten Spiele aufklappen${rows.length > shown ? "; „weitere zeigen“ klappt die nächsten mit auf" : ""}`,
    // 0.11.80: grau, was nichts mehr ändert: aufklappen, wenn alle gezeigten Spiele offen sind; zuklappen, wenn keins offen ist
    noOpen: !rows.length || (V.gAll ? !rows.slice(0, shown).some(g => V.gShut.has(g.key)) : shown === 1 && V.gOpen === rows[0].key),
    noShut: V.gAll ? rows.slice(0, shown).every(g => V.gShut.has(g.key)) : !V.gOpen});
  const bar = `<div class="bar"><span class="sbox"><input type="search" id="dq" placeholder="${vr ? "Name oder Notiz suchen" : "Name, Entwickler oder Genre suchen"}" aria-label="In der Sammlung suchen" value="${esc(d.q)}" data-in="dq">${d.q ? `<button class="sx" data-act="dqclear" title="Suche leeren (Esc)" aria-label="Suche leeren">×</button>` : ""}</span>
    <span class="tools"><label class="kind">Sortieren <select data-dset="sort">${sortOpts(D_SORTS.filter(([k]) => (!vr || !["gem", "known", "year"].includes(k)) && (k !== "price" || inTab.some(g => g.mpp))), d.sort, V.sorts.find, V.sorts.find && (V.sorts.find.k === "title" ? "Name" : [...cols, ...COLS, ...K_COLS].find(c => c.k === V.sorts.find.k)?.l))}</select></label>
    ${dfBtn(d)}${d.sort === "random" && !colSort ? `<button data-act="dshuffle">Neu mischen</button>` : ""}${foldall}
    <span class="seg gdlb"><button data-act="gdl" aria-label="Herunterladen" title="Herunterladen: die Liste mit den gezeigten Spalten als Datei (CSV); aufgeklappte Spiele mit ihren Einzelheiten">${DL_ICON}</button></span>
    <span class="seg gview" role="group" aria-label="Ansicht">${G_VIEWS.map(([k, l, tip]) => `<button data-act="gview" data-v="${k}" class="${gView() === k ? "on" : ""}" aria-pressed="${gView() === k}" aria-label="${l}" title="${esc(`${l}: ${tip}`)}">${gViewIcon(k)}</button>`).join("")}</span></span></div>`;
  const gcols = `minmax(180px,1.5fr) ${cols.map(c => c.w).join(" ")}`;
  // Einzelheiten ab 0.9.8 im Raster der Zeile: Mein Stand unter der Spalte Genre (gCol), vorher eigenes Raster 3 zu 5
  const glist = (list, head) => `<div class="glist${head ? " box" : ""}" style="--gcols:${gcols}">${head || ""}${list}</div>`;
  V.hcCols = cols;          // 0.11.18: Angaben der Hoverkarte wie die Spalten der Liste
  // 0.11.18: Karten mit Bild statt Tabellenzeilen; aufgeklappt folgt die Zeile mit ihren Einzelheiten
  const pOpen = picking ? pick.find(g => g.key === V.gOpen) : null;
  V.pickOpen = pOpen ? pOpen.key : "";
  const pickCard = picking ? `<div class="card gpick"><h2>${single ? "Zufallsspiel" : d.mix === "wild" ? "Wilde Mischung" : "Vorschlag"}${label ? ` <span class="n">${esc(label)}</span>` : ""}</h2>
    ${pick.length ? `<div class="gheros${single ? " one" : ""}">${pick.map(g => gHero(g, cols, single)).join("")}</div>${pOpen ? glist(gRow(pOpen, cols, false, false, true)) : ""}` : `<p class="hint">Nichts passt zu den Filtern.</p>`}
    <div class="actions"><button data-act="dpickoff">Schließen</button><button class="primary" data-act="dmix" data-v="${d.mix}">Noch mal</button></div></div>` : "";
  const at = S.imports.collection?.at, rat = S.imports.retro?.at;
  const nRetro = inTab.filter(g => g.retro).length, nEsh = inTab.filter(g => g.eshop).length, nPn = inTab.length - nRetro - nEsh, pcTab = !d.sys || d.sys === "PC";
  const gone = C.games.filter(g => g.gone);
  // Spiele, die in der letzten Retro-Liste fehlen: einmal ansehen, dann Stand übernehmen oder behalten
  const goneCard = gone.length && !Zugang.gast() ? `<div class="card"><h2>Nicht mehr in der Retro-Liste <span class="n">${gone.length}</span></h2>
    <p class="hint">${gone.slice(0, 40).map(g => `${esc(g.name)} (${esc(g.system)})`).join(", ")}${gone.length > 40 ? " …" : ""}</p>
    <div class="actions"><button data-act="retrogone" data-v="keep" title="Die Spiele bleiben in der Sammlung, der Hinweis verschwindet">Behalten</button>
      <button class="primary" data-act="retrogone" data-v="drop" title="Die Spiele werden aus der Sammlung entfernt">Stand übernehmen</button></div></div>` : "";
  const src = vr ? `Deine VR-Titel: Meta-Käufe und VR-Spiele aus Playnite. Wertungen von Meta (VRDB, sonst aus dem Sternschnitt) und Steam, Spieler und Updates von Steam, Recherche aus Foren und Tests violett.`
    : [nPn && `${at ? `Playnite-Export vom ${day(at)}. ` : ""}Genres und Mehrspieler aus Playnite${pcTab ? `, bei PC-Spielen mit Steam abgeglichen: ${inTab.filter(g => g.src === "steam").length} bisher (violett: nur eine Quelle). Wertung aus Steam-Rezensionen ab 50 (${inTab.filter(g => g.reviews != null).length} abgerufen)` : "; Steam-Abgleich und Wertung gibt es nur für PC-Spiele"}.`,
      nEsh && `Switch-Sammlung aus dem eShopKompass${C.eshop_at ? `, gelesen ${day(C.eshop_at)}` : ""}: Genre, Spieler, Wertung und Spielzeit von DekuDeals und Nintendo, Mein Stand setzt du dort.`,
      nRetro && `Retro-Liste${rat ? ` vom ${day(rat)}` : ""}: Sprache laut Dateiname, violett: nur aus der Region geschätzt${inTab.some(g => g.de) ? `; deutsche Fassung fehlt bei ${inTab.filter(deMiss).length}, laut No-Intro, Redump und Retool${inTab.some(g => g.de?.ign) ? ` (${inTab.filter(g => g.de?.ign).length} ignoriert)` : ""}` : ""}. Genre, Spieler und Jahr von der libretro-database und IGDB.`].filter(Boolean).join(" ");
  // Kurz, die Herkunft zum Aufklappen (0.7.5, Entscheidung 27.10.2026: der lange Text war zu viel)
  const note = `<details class="gnote"><summary class="hint">${rows.length === inTab.length ? (inTab.length === 1 ? "1 Spiel" : `Alle ${num(inTab.length)} Spiele`) : `${num(rows.length)} von ${num(inTab.length)} Spielen`}${d.sys ? ` (${esc(d.sys[0] === "@" ? famName(d.sys) : d.sys)})` : ""}.</summary><p class="hint">${src}</p></details>`;
  const es = false;     // 0.8.23: ohne die Gruppe „Spieler“ über vier Spalten
  const head = `<div class="gr nph${es ? " es" : ""}" role="row">${es ? `<span class="gh-sp" aria-hidden="true">Spieler</span>` : ""}${gTh("title", `Spiel <button class="link gcopy" data-act="gcopy" title="Alle ${num(rows.length)} Titel der Liste kopieren, einer je Zeile" aria-label="Titel kopieren">⧉</button>`, "", "gh-t")}${cols.map(c => gTh(c.k, c.l, c.tip || "", c.cls || "", c.d0 || 1)).join("")}</div>`;
  // 0.11.78: Mischungen und Filter klappen unter dem Knopf „Filter“ (dfOpen); gesetzte Filter bleiben als Marken sichtbar
  const fOpen = dfOpen();
  return goneCard + tabs + bar + `<div class="dfold" id="dfold"${fOpen ? "" : " hidden"}>${mixes}${filters}</div>` + actChips + pickCard + note +
    (gView() === "tiles" || gView() === "poster" ? (rows.length ? `<div class="glist box gtl" style="--gcols:${gcols}">${gTiles(rows.slice(0, d.n), cols, gView() === "poster", gtlHead(head))}</div>` : `<p class="hint">Kein Treffer.</p>`)
      : glist(rows.slice(0, d.n).map(g => gRow(g, cols, false, gView() === "thumb")).join("") || `<p class="hint">Kein Treffer.</p>`, head)) +
    (rows.length > d.n ? `<div class="actions"><button id="dmore" data-act="dmore">weitere ${Math.min(D0.n, rows.length - d.n)} zeigen</button></div>` : "");
}
