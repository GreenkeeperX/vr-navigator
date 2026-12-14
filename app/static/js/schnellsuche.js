/* ---------------------------------------------------------------- Schnellsuche
   Schnellsuche (0.11.4, Entscheidung 14.12.2026): Strg+K (am Mac ⌘K) oder „/“ öffnet von überall eine Suche über
   die Sammlung (alle Systeme, VR-Titel) und beide Wunschlisten. Enter oder ein Klick führt zu den Einzelheiten, wie die
   Namen unter „Zu erledigen“ (todogo). „/“ zählt nicht, solange ein Eingabefeld den Fokus hat. Lädt die Sammlung bei
   Bedarf nach; fragt sonst nichts beim Server an. */
const QS_MAX = 30;
const QS = {q: "", hits: [], i: 0, more: 0};
// Kleinschreibung, ohne Akzente und Satzzeichen: „Pokémon: Blau“ findet man mit „pokemon blau“
const qsNorm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
let QI = null;
// Alle Ziele einmal je Stand von S und C (wie allGames): Name, Ort, und wohin der Klick führt
function qsIndex(){
  if(QI && QI.s === S && QI.c === C) return QI.list;
  const list = [], seen = new Set();
  const add = (name, where, w, key, sys, rank) => {
    const id = w + "|" + key;
    if(!name || !key || seen.has(id)) return;
    seen.add(id);
    list.push({name, n: qsNorm(name), where, w, key, sys: sys || "", rank});
  };
  for(const r of S?.wishlist || []) add(r.name, "Wunschliste VR", "vr", r.key, "", 0);
  for(const r of (S?.pcwish?.rows || []).filter(r => !pcIsVr(r))) add(r.name, "Wunschliste PC", "pc", r.key, "", 1);
  for(const g of allGames()){
    const sys = g.system || "";
    const shop = (g.stores || []).length > 1 ? g.stores.join(", ") : g.store || "";
    add(g.name, `Sammlung · ${sys}${shop && shop !== sys && sys !== "VR" ? " · " + shop : ""}`, "lib", g.key, sys, sys === "VR" ? 2 : 3);
  }
  QI = {s: S, c: C, list};
  return list;
}
// Rangfolge: ganzer Name, Anfang, Anfang eines Worts, irgendwo, alle Wörter in beliebiger Reihenfolge
function qsFind(q){
  const n = qsNorm(q);
  if(!n) return {hits: [], more: 0};
  const words = n.split(" ");
  const out = [];
  for(const x of qsIndex()){
    const at = x.n.indexOf(n);
    const score = x.n === n ? 0 : at === 0 ? 1 : at > 0 && x.n[at - 1] === " " ? 2 : at > 0 ? 3
      : words.length > 1 && words.every(wd => x.n.includes(wd)) ? 4 : -1;
    if(score >= 0) out.push([score, x]);
  }
  out.sort((a, b) => a[0] - b[0] || a[1].rank - b[1].rank || a[1].n.length - b[1].n.length || a[1].n.localeCompare(b[1].n));
  return {hits: out.slice(0, QS_MAX).map(x => x[1]), more: Math.max(0, out.length - QS_MAX)};
}
function qsMark(name, q){
  // Treffer im Namen fett, nur wenn er ohne Umformung im Namen steht
  const i = q ? name.toLowerCase().indexOf(q.trim().toLowerCase()) : -1;
  return i < 0 ? esc(name) : esc(name.slice(0, i)) + "<b>" + esc(name.slice(i, i + q.trim().length)) + "</b>" + esc(name.slice(i + q.trim().length));
}
function qsDraw(){
  const r = qsFind(QS.q);
  QS.hits = r.hits; QS.more = r.more; QS.i = Math.min(QS.i, Math.max(0, QS.hits.length - 1));
  const box = $("qsList"), inp = $("qsIn");
  const loading = !C && cLoading;
  box.innerHTML = !QS.q.trim() ? `<p class="hint">Name eines Spiels aus der Sammlung oder einer Wunschliste.${loading ? " Die Sammlung lädt …" : ""}</p>`
    : !QS.hits.length ? `<p class="hint">${loading ? "Die Sammlung lädt …" : "Kein Spiel gefunden."}</p>`
    : QS.hits.map((x, i) => `<button type="button" role="option" id="qs-${i}" class="qs-hit${i === QS.i ? " on" : ""}" aria-selected="${i === QS.i}" data-act="todogo" data-w="${x.w}" data-s="${esc(x.key)}" data-sys="${esc(x.sys)}" data-n="${esc(x.name)}"><span class="qs-n">${qsMark(x.name, QS.q)}</span><span class="qs-w">${esc(x.where)}</span></button>`).join("")
      + (QS.more ? `<p class="hint">und ${QS.more} weitere, genauer suchen</p>` : "");
  inp.setAttribute("aria-activedescendant", QS.hits.length ? "qs-" + QS.i : "");
  box.querySelector(".qs-hit.on")?.scrollIntoView({block: "nearest"});
}
function qsOpen(){
  const d = $("qs");
  if(d.open) { $("qsIn").select(); return; }
  document.querySelectorAll("dialog[open]").forEach(x => x.close());
  QS.i = 0;
  d.showModal();
  const inp = $("qsIn");
  inp.value = QS.q; inp.select();
  qsDraw();
  if(!C && !cLoading) loadCollection().then(() => { if(d.open) qsDraw(); });
}
// Tippt jemand gerade? Dann ist „/“ ein Zeichen und keine Abkürzung
const qsTyping = el => !!el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));
document.addEventListener("keydown", ev => {
  const k = ev.key;
  if((k === "k" || k === "K") && (ev.ctrlKey || ev.metaKey) && !ev.altKey && !ev.shiftKey){ ev.preventDefault(); qsOpen(); return; }
  if(k === "/" && !ev.ctrlKey && !ev.metaKey && !ev.altKey && !qsTyping(ev.target) && !document.querySelector("dialog[open]")){ ev.preventDefault(); qsOpen(); }
});
$("qsIn").addEventListener("input", ev => { QS.q = ev.target.value; QS.i = 0; qsDraw(); });
$("qsIn").addEventListener("keydown", ev => {
  if(ev.key === "ArrowDown" || ev.key === "ArrowUp"){
    ev.preventDefault();
    if(QS.hits.length){ QS.i = (QS.i + (ev.key === "ArrowDown" ? 1 : -1) + QS.hits.length) % QS.hits.length; qsDraw(); }
  }
  else if(ev.key === "Enter"){ ev.preventDefault(); $("qs-" + QS.i)?.click(); }
});
$("qs").addEventListener("click", ev => { if(ev.target === $("qs")) $("qs").close(); });     // Klick neben den Kasten
