"use strict";

/* ---------------------------------------------------------------- Jetzt */
/* Zeilen des Reiters Mitspieler. Ab 0.11.86 holt sie erst das Öffnen des Reiters (/api/mates); im Zustand steht nur die Zahl
   (S.mates_n). Nach jedem neuen Zustand fragt der Reiter einmal nach, bis dahin bleibt die Liste stehen */
const MATES = {rows: null, of: null, err: ""};
async function loadMates(){
  const of = MATES.of = S;
  try{ const r = await api("/api/mates"); if(MATES.of !== of) return; MATES.rows = r.rows || []; MATES.err = ""; }
  catch(e){ if(MATES.of !== of) return; MATES.err = e.message; }
  if(V.tab === "now" && V.nowKind === "mp" && !document.querySelector("dialog[open]")) render();
}
/* Wunschtitel im Angebot, die nah am Tief beider Läden liegen („kaufen“: bis 2 % oder 0,50 €
   darüber, „gut“: bis 15 % oder 2 €); die übrigen Angebote auf Wunsch darunter */
function nowView(){
  const last = S.sync?.done;
  // 0.8.11: auch die PC-Wünsche nah am bisherigen Tief bei gg.deals; ab 0.8.20 steht PC über VR wie in den Reitern
  const q = V.q.trim().toLowerCase();
  const pcAll = (S.pcwish?.rows || []).filter(r => r.near && !pcIsVr(r) && !r.owned);
  // 0.11.85: „Sortieren“ gilt auch in den Reitern PC und Mitspieler (bis dahin stand dort immer das nächste am Tief oben)
  const pcBy = {sale: r => -(r.cut || 0), rating: r => -(r.score ?? -1), price: r => r.best ?? 1e9}[V.nowSort] || (r => r.over ?? 1e9);
  const pcPick = list => list.filter(r => !q || r.name.toLowerCase().includes(q)).sort((a, b) => pcBy(a) - pcBy(b) || (a.over ?? 1e9) - (b.over ?? 1e9));
  const pc = pcPick(pcAll);
  if(!last && !S.now.length && !pcAll.length && !S.mates_n) return `<p class="hint">Noch kein Abruf gelaufen. Oben über „Aktualisieren“ startest du den ersten; danach läuft er nach Zeitplan.</p>`;
  const sort = V.nowSort || "best", kind = V.nowKind || "";
  let rows = S.now.filter(r => match(r) && lfOk(r, ["cb", "best", "good"]));
  const k = {best: nearBest, rating: byRating}[sort];
  if(k) rows = rows.slice().sort((a, b) => k(a) - k(b));
  // Reiter wie in Wunschliste und Sammlung (0.8.17, statt des Schalters): Alle, PC, VR an derselben Stelle
  const kb = (v, l, n, cls, tip) => `<button role="tab" aria-selected="${kind === v}" data-act="nowk" data-v="${v}" class="${cls}${kind === v ? " on" : ""}" title="${tip}">${l} <span class="n">${n}</span></button>`;
  const tabs = `<div class="systabs" role="tablist" aria-label="Welche Wünsche">${kb("", "Alle", S.now.length + pcAll.length, "", "VR- und PC-Wünsche")}${kb("pc", "PC", pcAll.length, "fam-pc", "PC-Wünsche von gg.deals nah am bisherigen Tief")}${kb("vr", "VR", S.now.length, "fam-vr", "VR-Wünsche bei Meta und Steam")}${S.mates_n ? kb("mp", "Mitspieler", S.mates_n, "", "Mehrspielerspiele deiner Sammlung, die Mitspieler gerade nah am Tief bekommen") : ""}</div>`;
  // 0.11.76: die Erklärung als Klappe wie bei den PC-Wünschen und in der Sammlung (.gnote), oben nur die Zahl; so steht die Tabelle in
  // jedem Reiter gleich hoch, auch am Handy, wo der Satz drei Zeilen brauchte
  const nowNote = (n, what, text) => `<details class="gnote" ${foldAttr("nownote", true)}><summary>${n === 1 ? `1 ${what[0]}` : `${num(n)} ${what[1]}`}</summary><p class="hint">${text}</p></details>`;
  const abruf = `Letzter Abruf: ${when(last) || "–"}.`;
  const vr = `${nowNote(rows.length, ["VR-Wunsch nah am Tief", "VR-Wünsche nah am Tief"], `VR: Angebote bei Meta und Steam sowie günstige Preise bei gg.deals, höchstens 15 % oder 2 € über dem gemeinsamen Tief. ${abruf}`)}
    ${rows.length ? vrTable(rows) : `<p class="hint">${S.now.length ? "Kein Treffer." : "Gerade ist kein Wunschtitel nah am Tief reduziert."}</p>`}
`;
  // 0.8.27: „Alle“ als eine Liste. Ab 0.9.4 ohne die Gruppe der VR-Wünsche weit über dem Tief (keine Kaufempfehlung, Entscheidung 28.10.2026)
  const allPart = `${nowNote(rows.length + pc.length, ["Wunsch nah am Tief", "Wünsche nah am Tief"], `PC- und VR-Wünsche nah am Tief: VR höchstens 15 % oder 2 € über dem Tief beider Läden, PC höchstens 5 % über dem bisherigen Tief bei gg.deals. ${abruf}`)}
    ${rows.length || pc.length ? allTable(rows, pc, sort) : `<p class="hint">${S.now.length + pcAll.length ? "Kein Treffer." : "Gerade ist kein Wunsch nah am Tief."}</p>`}
`;
  // 0.9.0: nach Laden bündeln; zählt alle PC-Wünsche (ohne Besitz und VR), auch die, die bei gg.deals nicht am Tief sind
  // 0.11.85: genauso der Reiter Mitspieler, dort die Mehrspielerspiele der Sammlung (MATES, gebaut wie PC-Wünsche)
  const mates = kind === "mp";
  if(mates && MATES.of !== S) loadMates();
  const pcFree = mates ? MATES.rows || [] : (S.pcwish?.rows || []).filter(r => !pcIsVr(r) && !r.owned), shops = shopCounts(pcFree);
  const shop = shops.some(([n]) => n === V.nowShop) ? V.nowShop : "";
  const pcShop = shop ? pcPick(pcFree.map(r => atShop(r, shop)).filter(Boolean)) : [];
  const shopSel = (kind === "pc" || mates) && shops.length ? `<label class="kind">Laden <select data-shop aria-label="Nach Laden"><option value="">alle</option>${shops.map(([n, c]) => `<option value="${esc(n)}"${shop === n ? " selected" : ""}>${esc(n)} (${c})</option>`).join("")}</select></label>` : "";
  const pcPart = shop ? nowNote(pcShop.length, [`PC-Wunsch bei ${esc(shop)}`, `PC-Wünsche bei ${esc(shop)}`], `PC bei ${esc(shop)}: Wünsche, die dort höchstens 5 % über dem Tief der Händler liegen, mit dem Preis bei ${esc(shop)} (Läden laut IsThereAnyDeal). So lassen sich mehrere Spiele in einem Laden kaufen.`) + (pcShop.length ? pcTable(pcShop) : `<p class="hint">Kein Treffer.</p>`)
    : nowNote(pc.length, ["PC-Wunsch nah am Tief", "PC-Wünsche nah am Tief"], `PC: Wünsche deiner gg.deals-Wunschliste, die höchstens 5 % über dem bisherigen Tief liegen (Händler oder Keyshop). ${abruf}`) +
    (pc.length ? pcTable(pc) : `<p class="hint">${pcAll.length ? "Kein Treffer." : S.pcwish?.n ? "Gerade ist kein PC-Wunsch nah am Tief." : "Noch keine PC-Wunschliste (Einstellungen, Konten)."}</p>`);
  /* Reiter Mitspieler (0.11.83): Mehrspielerspiele deiner Sammlung (Online, Koop, LAN, MMO), die gerade höchstens 10 % über dem Tief
     liegen, für Mitspieler ohne eigene Fassung. Ab 0.11.85 (Entscheidung 23.12.2026) mit allem, was der Reiter PC kann: dieselben
     Spalten, Einzelheiten, Sortieren, Laden und Ansichten */
  const mp = mates ? shop ? pcShop : pcPick(pcFree) : [];
  const matesPart = nowNote(MATES.rows ? mp.length : S.mates_n || 0, ["Mehrspielerspiel für Mitspieler günstig", "Mehrspielerspiele für Mitspieler günstig"].map(x => shop ? `${x} bei ${esc(shop)}` : x),
      `Spiele deiner Sammlung mit Online, Koop, LAN oder MMO, die Mitspieler ohne eigene Fassung gerade günstig bekommen: ${shop ? `bei ${esc(shop)} höchstens 5 % über dem Tief der Händler` : "höchstens 10 % über dem Tief (gg.deals, IsThereAnyDeal)"}. Abgerufen nach deinen Wünschen. ${abruf}`) +
    (mp.length ? pcTable(mp, "mates") : `<p class="hint">${MATES.rows ? "Kein Treffer." : MATES.err ? `Nicht geladen: ${esc(MATES.err)}` : "Lädt …"}</p>`);
  return tabs + listBar({sorts: [["best", "Nah am Tief"], ["sale", "Rabatt"], ["rating", "Wertung"], ...(mates ? [["price", "Preis"]] : [])], sort, sortKey: "now", filters: kind === "pc" || mates ? [] : ["cb", "best", "good"], extra: shopSel + wFold()}) +
    (kind === "pc" ? pcPart : mates ? matesPart : kind === "vr" ? vr : allPart);
}

/* ---------------------------------------------------------------- Preisverlauf (0.9.1)
   Nach dem Vorbild des eShopKompass: Kurve je Laden aus dem eigenen Verlauf (VR: Meta, Steam, gg.deals; PC: gg.deals
   und je Laden von IsThereAnyDeal), Linien für Bestpreis und typischen Angebotspreis, darunter je Laden die Zahlen */
const VL_COLORS = {meta: "var(--brand)", steam: "var(--deal)", gg: "var(--muted)"};
const VL_SHOP = ["#2563eb", "#c2410c", "#9333ea", "#0891b2", "#be185d", "#4d7c0f", "#a16207", "#64748b", "#7c3aed", "#0d6b4f"];
const dm = iso => iso ? FMT.dm.format(new Date(iso)) : "";
async function openVerlauf(kind, key){
  let v;
  try{ v = await api(`/api/verlauf?${kind}=${encodeURIComponent(key)}`); }
  catch(e){ toast(e.message); return; }
  V.vl = {data: v, hide: new Set(v.series.length > 6 ? v.series.slice(6).map(s => s.name) : [])};
  drawVerlauf();
  const d = $("verlauf");
  if(!d.open) d.showModal();
}
// Klick auf den abgedunkelten Rand: das Ereignis trifft den Dialog selbst, aber außerhalb seines Kastens
$("verlauf").addEventListener("click", ev => {
  if(ev.target !== ev.currentTarget) return;
  const b = ev.currentTarget.getBoundingClientRect();
  if(ev.clientX < b.left || ev.clientX > b.right || ev.clientY < b.top || ev.clientY > b.bottom) ev.currentTarget.close();
});
function vlColor(v, s){
  if(VL_COLORS[s.kind]) return VL_COLORS[s.kind];
  const shops = v.series.filter(x => x.kind === "shop");
  return VL_SHOP[shops.indexOf(s) % VL_SHOP.length];
}
function drawVerlauf(){
  const v = V.vl.data, d = $("verlauf");
  // 0.10.3: ✕ bleibt beim Scrollen oben rechts stehen; ein Klick neben das Fenster schließt es auch
  let h = `<header><h2>${esc(v.name)}</h2><button class="vlx" data-act="vlclose" autofocus title="Schließen (auch Esc oder Klick daneben)" aria-label="Schließen">✕</button></header>`;
  if(!v.series.length){
    d.innerHTML = h + `<p class="hint">Noch kein Verlauf. Jeder Abgleich hält fest, wenn sich ein Preis ändert.</p>`;
    return;
  }
  const days = Math.round((new Date(v.today) - new Date(v.since)) / 864e5);
  h += `<p class="hint">Verlauf seit ${day(v.since)} (${days} ${days === 1 ? "Tag" : "Tage"}), höchstens 18 Monate. Ein Angebot ist jede Strecke mindestens 3 % unter dem Normalpreis. Die eigene Aufzeichnung kennt nur Zeiten, in denen das Tool lief${v.series.some(s => s.kind === "meta") ? "; Meta reicht über QuestStoreDB weiter zurück" : ""}${v.series.some(s => s.kind === "shop") ? "; die Läden einzeln kommen von IsThereAnyDeal" : ""}.</p>`;
  // 0.9.8: alle Läden auf einmal ein- oder ausblenden
  const allOn = v.series.every(s => !V.vl.hide.has(s.name));
  h += `<div class="lg">` + (v.series.length > 1 ? `<button class="vlall" data-act="vlall" data-v="${allOn ? "off" : "on"}" title="${allOn ? "Alle Läden ausblenden, dann einzeln wählen" : "Alle Läden einblenden"}">${allOn ? "alle abwählen" : "alle anwählen"}</button>` : "") +
    v.series.map(s => `<button class="${V.vl.hide.has(s.name) ? "off" : ""}" data-act="vltoggle" data-n="${esc(s.name)}" title="ein- oder ausblenden"><i style="background:${vlColor(v, s)}"></i>${esc(s.name)}</button>`).join("") + `</div>`;
  h += vlSvg(v);
  // 0.10.3: das letzte Angebot hervorgehoben, wenn es ein guter Preis war: höchstens 5 % über dem Tief aller Läden oder
  // unter dem, was gg.deals (Händler und Keyshops) zuletzt meist verlangte. 0.10.6: dann der Preis grün und der Rabatt
  // blau wie überall, sonst ohne Farbe
  const ggTyp = v.series.find(s => s.kind === "gg")?.typical;
  const good = l => (v.best != null && l.low <= v.best * 1.05 + 0.005) || (ggTyp != null && l.low < ggTyp - 0.005);
  const last = s => {
    const l = s.sales[s.sales.length - 1];
    if(!l) return "–";
    const ok = good(l), when = l.end ? `${dm(l.start)}–${dm(l.end)}` : `läuft seit ${dm(l.start)}`;
    return `<span${ok ? ` title="Guter Preis: nah am Tief aller Läden oder unter dem, was gg.deals zuletzt meist verlangte"` : ""}>${ok ? `<span class="b deal">−${l.pct} %</span> <b class="g-buy">${eur(l.low)}</b>` : `−${l.pct} %, ${eur(l.low)}`}</span><small>${when}</small>`;
  };
  // 0.10.6: Abstand zum Tief aller Läden wie in den Tabellen: grün „am Tief“ (höchstens 2 % darüber), sonst rot der Betrag
  // 0.10.7: Tooltips nennen das Tief selbst mit Laden und Tag (lowTip); „jetzt“ am Tief grün mit ★ wie in den Tabellen
  const bs = v.series.filter(s => s.low != null && Math.abs(s.low - v.best) < 0.005).sort((a, b) => (b.low_at || "").localeCompare(a.low_at || ""))[0];
  const atLow = s => v.best != null && s.now != null && s.now <= v.best * 1.02 + 0.005;
  const tipOf = s => lowTip(v.best, s.now, bs?.name, bs?.low_at).replace(/^Tief/, "Tief aller Läden");
  const over = s => {
    if(v.best == null || s.now == null) return "–";
    const d = Math.round((s.now - v.best) * 100) / 100;
    return atLow(s) ? `<span class="g-buy" title="${esc(tipOf(s))}">am Tief</span>` : `<span class="over" title="${esc(tipOf(s))}">+${eur(d)}</span>`;
  };
  const shopName = s => s.url ? extLink(s.url, esc(s.name), `${s.name} öffnen`) : esc(s.name);
  const nowCell = s => {
    if(s.now == null) return "–";
    const ok = atLow(s), inner = ok ? `<b class="g-buy">${eur(s.now)}</b>` : eur(s.now);
    return (ok ? `<span class="star" title="${esc(tipOf(s))}">★</span>` : "") + (s.url ? extLink(s.url, inner, `Preis jetzt bei ${s.name}`) : inner);
  };
  const typTip = "Median nach Tagen: die Hälfte der letzten 90 Tage war es günstiger, die Hälfte teurer; ein kurzer Ausreißer zählt kaum";
  h += `<div class="scroll"><table><thead><tr><th>Laden</th><th>jetzt</th><th title="Abstand zum Tief aller Läden">überm Tief</th><th>normal</th><th title="Niedrigster Preis der letzten 18 Monate">tiefster</th><th title="Angebote in diesem Zeitraum">Angebote</th><th title="Mittlere Dauer der abgeschlossenen Angebote">Dauer</th><th title="Anteil der Zeit im Angebot">im Angebot</th><th title="${esc(`Median der Tiefstwerte je Angebot, ab zwei Angeboten; bei gg.deals (Händler und Keyshops, kaum echte Angebote) der mittlere Preis der letzten 90 Tage. ${typTip}`)}">typisch</th><th title="Üblicher Abstand zwischen zwei Angeboten, ab drei Angeboten">Rhythmus</th><th title="Das letzte Angebot; Preis grün und Rabatt blau, wenn es ein guter Preis war">zuletzt</th></tr></thead><tbody>` +
    v.series.map(s => `<tr><td>${shopName(s)}</td><td>${nowCell(s)}</td><td>${over(s)}</td><td>${eur(s.regular)}</td><td>${eur(s.low)}<small>${day(s.low_at)}</small></td><td>${s.sale_count}</td><td>${s.typical_days == null ? "–" : s.typical_days + " T."}</td><td>${s.on_sale_pct} %</td><td${s.typical_how === "recent" ? ` title="${typTip}"` : ""}>${s.typical == null ? "–" : eur(s.typical)}${s.typical_how === "recent" && s.typical != null ? "<small>90 Tage</small>" : ""}</td><td>${gapText(s.gap)}</td><td>${last(s)}</td></tr>`).join("") + `</tbody></table></div>`;
  const mh = musterHtml();
  if(mh) h += `<details class="how" ${foldAttr("vlmuster", true)}><summary class="hint">Was der Verlauf aller Spiele zeigt</summary>${mh}</details>`;
  d.innerHTML = h;
}
const gapText = g => g == null ? "–" : g < 14 ? `alle ${g} T.` : `alle ${Math.round(g / 7)} Wo.`;
function vlSvg(v){
  // Breite nach Bildschirm, damit die Schrift auch am Handy lesbar bleibt (wie im eShopKompass)
  const W = Math.max(300, Math.min(860, window.innerWidth - 70)), H = W < 600 ? 220 : 260, L = 44, R = 10, T = 12, B = 26;
  const shown = v.series.filter(s => !V.vl.hide.has(s.name));
  const t0 = +new Date(v.since), t1 = Math.max(+new Date(v.today), t0 + 864e5);
  const refs = [];
  if(v.best != null) refs.push({y: v.best, label: "Tief", col: "var(--best)"});
  if(v.typical != null && v.typical > v.best + 0.005) refs.push({y: v.typical, label: "typisch", col: "var(--muted)"});
  const top = Math.max(1, ...shown.map(s => Math.max(s.regular || 0, ...s.points.map(p => p[1]))), ...refs.map(r => r.y)) * 1.08;
  const x = t => L + (W - L - R) * (t - t0) / (t1 - t0), y = e => T + (H - T - B) * (1 - e / top);
  let g = "";
  const step = top > 80 ? 20 : top > 40 ? 10 : top > 16 ? 5 : top > 6 ? 2 : 1;
  for(let e = 0; e <= top; e += step) g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(e)}" y2="${y(e)}"/><text x="${L - 6}" y="${y(e) + 4}" text-anchor="end">${e} €</text>`;
  const ticks = W < 600 ? 3 : 5;
  for(let i = 0; i <= ticks; i++){
    const t = t0 + (t1 - t0) * i / ticks;
    g += `<text x="${x(t)}" y="${H - 8}" text-anchor="${i === 0 ? "start" : i === ticks ? "end" : "middle"}">${new Date(t).toLocaleDateString("de-DE", {month: "2-digit", year: "2-digit"})}</text>`;
  }
  for(const r of refs) g += `<line class="ref" x1="${L}" x2="${W - R}" y1="${y(r.y)}" y2="${y(r.y)}" style="stroke:${r.col}"><title>${esc(r.label)}: ${eur(r.y)}</title></line><text x="${W - R}" y="${y(r.y) - 4}" text-anchor="end" style="fill:${r.col}">${esc(r.label)} ${eur(r.y)}</text>`;
  for(const s of shown){
    const pts = s.points, col = vlColor(v, s);
    let p = `M${x(+new Date(pts[0][0]))},${y(pts[0][1])}`;
    for(let i = 1; i < pts.length; i++) p += `H${x(+new Date(pts[i][0]))}V${y(pts[i][1])}`;
    p += `H${x(t1)}`;
    g += `<path class="ln" d="${p}" style="stroke:${col}"${s.kind === "gg" ? ` stroke-dasharray="6 4"` : ""}/>`;
    g += pts.map(q => `<circle cx="${x(+new Date(q[0]))}" cy="${y(q[1])}" r="3" style="fill:${col}"><title>${esc(s.name)} ${day(q[0])}: ${eur(q[1])}</title></circle>`).join("");
  }
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Preisverlauf in Euro">${g}</svg>`;
}
