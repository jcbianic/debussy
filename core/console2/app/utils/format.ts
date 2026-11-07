// Formats de chiffres de la console (auto-importés par Nuxt).
export const fmtDuration = (min: number) =>
  min < 1 ? "< 1 min" : min < 60 ? `${Math.round(min)} min` : min < 1440 ? `${Math.floor(min / 60)} h ${String(Math.round(min % 60)).padStart(2, "0")}` : `${Math.floor(min / 1440)} j ${Math.floor((min % 1440) / 60)} h`;
export const fmtTokens = (n: number) => (n < 1000 ? String(n) : n < 1_000_000 ? `${(n / 1000).toFixed(n < 10_000 ? 1 : 0).replace(".", ",")} k` : `${(n / 1_000_000).toFixed(2).replace(".", ",")} M`);
export const fmtCost = (usd: number) => `${usd.toFixed(2).replace(".", ",")} $`;
export const sumTokens = (l: { in: number; out: number; cache: number }[]) => l.reduce((a, t) => ({ in: a.in + t.in, out: a.out + t.out, cache: a.cache + t.cache }), { in: 0, out: 0, cache: 0 });

// Formats d'affichage du panneau de contrôle (fr-FR). Sans dépendance Nuxt.
export const nf = (n: number, d = 0) => n.toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
export const usd = (n: number, d = n < 10 ? 2 : 0) => `${nf(n, d)} $`;
export const pct = (ratio: number, d = 0) => `${nf(ratio * 100, d)} %`;
// 95 → « 1 h 35 », 12 → « 12 min », 0,4 → « < 1 min ».
export const dur = (min: number) => (min < 1 ? "< 1 min" : min < 60 ? `${Math.round(min)} min` : `${Math.floor(min / 60)} h ${String(Math.round(min % 60)).padStart(2, "0")}`);
export const signedPct = (ratio: number) => `${ratio > 0 ? "+" : ratio < 0 ? "−" : ""}${nf(Math.abs(ratio) * 100)} %`;
// Jour de l'historique (0 = aujourd'hui) en date courte, relativement au jour de référence des données simulées.
export const dayLabel = (day: number, today: number) => new Date(today - day * 864e5).toLocaleDateString("fr-FR", { day: "numeric", month: "short", timeZone: "UTC" });
export const hhmm = (min: number) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(Math.round(min % 60)).padStart(2, "0")}`;
// Heure locale (hh:mm) d'un instant ISO ; vide quand il manque.
export const clock = (iso: string | undefined) => (iso ? new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) : "");
// Âge en minutes, dit en toutes lettres : « à l'instant », « il y a 5 min », « il y a 3 h », « il y a 2 j ».
export const ago = (min: number) =>
  min < 1 ? "à l'instant" : min < 60 ? `il y a ${Math.round(min)} min` : min < 1440 ? `il y a ${Math.floor(min / 60)} h` : `il y a ${Math.floor(min / 1440)} j`;
