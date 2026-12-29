"use strict";
/* Einstellungen: Störungen aufs Handy, über einen eigenen ntfy-Server (0.11.94). Was gemeldet wird, steht in app/melden.py, der Aufbau der
   Karte in js/meldeform.js (gemeinsamer Baustein, 0.11.98) */
const MELDEN_HILFE = "https://github.com/GreenkeeperX/vr-navigator/blob/main/docs/benachrichtigungen.md";
const MELDEN_ARTEN = [["Störungen", [["sicherung", "Sicherung: seit drei Tagen keine neue oder Wiederherstellungstest fehlgeschlagen"],
  ["speicher", "Speicher: weniger als 1 GB frei oder Datenordner nicht beschreibbar"],
  ["abgleich", "Abgleich: seit zwei Tagen keiner vollständig, obwohl der Zeitplan an ist"],
  ["quelle", "Quelle: liefert seit einer Woche nichts mehr, davor schon"]]]];
function meldenCard(){
  const m = V.betrieb?.melden;
  if(!m) return card("melden", "Benachrichtigungen", V.betrieb ? "nicht geladen" : "lädt …", "", true);
  const [art, text] = Meldeform.marke(m);
  return card("melden", "Benachrichtigungen", art ? marke(art, text) : text, Meldeform.html(m, {was: "Störungen", hilfe: MELDEN_HILFE, kanal: "vr-navigator",
    fuer: "den VR-Navigator", von: "des VR-Navigators", darf: m.darf, arten: MELDEN_ARTEN, zeit: when}), true);
}
async function meldenSubmit(f, test){
  const r = await Meldeform.senden(f, test, api);
  if(!r) return;
  if(r.m) V.betrieb.melden = r.m; else await loadBetrieb(true);     // der Grund steht dann unter „Zuletzt“
  toast(r.text);
  if(V.tab === "settings") render();
}
