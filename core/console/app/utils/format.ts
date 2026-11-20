// Formatting shared by every brick, without Vue or Nuxt. Tested by `pnpm test`.

/** The first 8 characters of an identifier: enough to recognise it, and to address it (4 are enough for the CLI). */
export const shortId = (id: string) => id.slice(0, 8);

// Time. This file is the only one of the console that reads a time zone (ESLint's `debussy/time-zone` holds it): every function that
// does receives the zone as an argument (required: a caller that forgets it does not type), and `useFormat()` binds the reader's.

const formatters = new Map<string, Intl.DateTimeFormat>();
/** The one primitive: an instant as its civil parts in a zone (24 h clock, `h23`), or null when it is unreadable. Formatters are cached
 *  by zone, and the strings are assembled below, never left to a locale's pattern: Node and a browser may not agree on one. */
function parts(at: string | number | null | undefined, zone: string): Record<string, string> | null {
  const t = typeof at === "number" ? at : Date.parse(at ?? "");
  if (Number.isNaN(t)) return null;
  let f = formatters.get(zone);
  if (!f) {
    f = new Intl.DateTimeFormat("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
    formatters.set(zone, f);
  }
  return Object.fromEntries(f.formatToParts(t).map((p) => [p.type, p.value]));
}

/** The zone the runtime runs in: the browser's in the browser, the machine's on the server. */
export const localZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

/** A zone name if it is a valid IANA one, else the fallback (like `paletteOr`). */
export function zoneOr(value: string | null | undefined, fallback: string): string {
  if (!value) return fallback;
  try { new Intl.DateTimeFormat("en-US", { timeZone: value }); return value; } catch { return fallback; }
}

/** « 2026-11-08T13:05:00Z » → « 14:05 » in Europe/Paris; « — » when unreadable. */
export function hour(iso: string | null | undefined, zone: string): string {
  const p = parts(iso, zone);
  return p ? `${p.hour}:${p.minute}` : "—";
}

/** « 2026-11-08T15:00:04Z » → « 08/11 15:00 ». */
export function shortTime(iso: string | null | undefined, zone: string): string {
  const p = parts(iso, zone);
  return p ? `${p.day}/${p.month} ${p.hour}:${p.minute}` : "—";
}

const MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
const MONTHS_SHORT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const WEEKDAYS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];

/** An instant as a person reads it, in French, to the minute: « 9 nov., 14:05 »; « — » when unreadable. */
export function dayTime(at: string | number, zone: string): string {
  const p = parts(at, zone);
  return p ? `${Number(p.day)} ${MONTHS_SHORT[Number(p.month) - 1]}, ${p.hour}:${p.minute}` : "—";
}

/** The civil day of an instant in a zone, as a key: `2026-11-08`; empty when unreadable. */
export function dayOf(at: string | number | null | undefined, zone: string): string {
  const p = parts(at, zone);
  return p ? `${p.year}-${p.month}-${p.day}` : "";
}

/** A day's key in words, from `now` (ms): « Aujourd'hui », « Hier », « samedi 7 novembre ». Yesterday is the eve of today's key on the
 *  calendar, never `now` minus 24 h, which is wrong around a change of hour. An unreadable key is given back as it is. */
export function dayLabel(day: string, now: number, zone: string): string {
  const today = dayOf(now, zone);
  const noon = Date.parse(`${day}T12:00:00Z`);
  if (day === today) return "Aujourd'hui";
  if (today && new Date(Date.parse(`${today}T12:00:00Z`) - 86_400_000).toISOString().slice(0, 10) === day) return "Hier";
  if (Number.isNaN(noon)) return day;
  const d = new Date(noon);
  return `${WEEKDAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;
}

/** Whole minutes from a stamp to another stamp, or to a time in ms. */
export const minutes = (a: string, b: string | number) => Math.round(((typeof b === "number" ? b : Date.parse(b)) - Date.parse(a)) / 60000);

/** An amount in dollars, two decimals. */
export const usd = (n: number) => `$${n.toFixed(2)}`;

/** The time between two stamps of the ledger: « 45 s », « 3 min 36 s », « 2 h 54 »; with no end, until `now`. */
export function duration(start: string, end: string | null, now: number = Date.now()): string {
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  if (Number.isNaN(from) || Number.isNaN(to)) return "—";
  const s = Math.max(0, Math.round((to - from) / 1000));
  if (s < 60) return `${s} s`;
  if (s < 3600) return `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
  return `${Math.floor(s / 3600)} h ${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}`;
}

/** A time spent, in seconds, short: « 51 min », « 4 h 09 », « 1 j 14 h »; « — » for none. */
export function lasting(seconds: number): string {
  if (!(seconds > 0)) return "—";
  const m = Math.max(1, Math.round(seconds / 60));
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} h ${String(m % 60).padStart(2, "0")}`;
  return `${Math.floor(h / 24)} j${h % 24 ? ` ${h % 24} h` : ""}`;
}

/** A number of tokens, short: « 950 », « 118.4k », « 1.0M ». */
export const tokens = (n: number) => (n < 1000 ? String(n) : n < 1_000_000 ? `${(n / 1000).toFixed(1)}k` : `${(n / 1_000_000).toFixed(1)}M`);

/** Since when, in words: « à l'instant », « il y a 5 min », « il y a 2 h », « il y a 3 j »; « — » without a readable date. */
export function ago(iso: string | null | undefined, now: number = Date.now()): string {
  const t = Date.parse(iso ?? "");
  if (Number.isNaN(t)) return "—";
  const s = Math.max(0, Math.round((now - t) / 1000));
  if (s < 60) return "à l'instant";
  if (s < 3600) return `il y a ${Math.floor(s / 60)} min`;
  if (s < 86_400) return `il y a ${Math.floor(s / 3600)} h`;
  return `il y a ${Math.floor(s / 86_400)} j`;
}

/** A long path, short: its last two segments behind « … » (the whole path is read on hover, and copied). */
export function shortPath(path: string | null | undefined): string {
  const parts = (path ?? "").split("/").filter(Boolean);
  return parts.length > 2 ? `…/${parts.slice(-2).join("/")}` : (path ?? "");
}
