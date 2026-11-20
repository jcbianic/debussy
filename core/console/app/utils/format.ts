// Formatting shared by every brick, without Vue or Nuxt. Tested by `pnpm test`. A function that writes text takes the reader's `Tongue`
// (their language and the `t` of vue-i18n; `useFormat()` binds it for the components) and stays pure. Dates go through `Intl` and the
// durations and relative times through messages (`shell.time.*`): `Intl.RelativeTimeFormat`'s CLDR tables may differ between Node and the
// browser, and would break the hydration.
import fr from "../../i18n/locales/fr.json" with { type: "json" };
import type { MessageKey } from "./i18n";
import type { Language } from "./locale";

/** What a function that writes text needs of the reader: their language, and how to turn a message key into its text: `t` for a literal
 * key, `label` for a key a table carries (`tk`), the one dynamic call (composables/useLabel.ts builds both). */
export interface Tongue { language: Language; t: (key: MessageKey, params?: Record<string, unknown>) => string; label: (key: MessageKey, params?: Record<string, unknown>) => string; has: (key: string) => boolean }

/** French, from the reference catalogue. TRANSITION: the default of every function below while the bricks are not migrated (T16 removes it). */
const inFrench = (key: MessageKey, params: Record<string, unknown> = {}): string =>
  String(key.split(".").reduce<unknown>((messages, part) => (messages as Record<string, unknown>)[part], fr)).replace(/\{(\w+)\}/g, (_, k) => String(params[k]));
let french: Tongue["t"] = inFrench;
/** In the browser the locale files are compiled into message functions (the module above is no longer plain text): the console then lends
 * its own French messages (composables/useLabel.ts, `provideFrench`). TRANSITION, like FRENCH itself. */
export const speakFrenchWith = (t: Tongue["t"]): void => { french = t; };
const sayInFrench: Tongue["t"] = (key, params) => french(key, params);
const inFrenchCatalogue = (key: string): boolean => typeof key.split(".").reduce<unknown>((messages, part) => (messages as Record<string, unknown> | undefined)?.[part], fr) === "string";
export const FRENCH: Tongue = { language: "fr", t: sayInFrench, label: sayInFrench, has: inFrenchCatalogue };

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

/** The names of the calendar, by language: written here, never asked of `Intl`, whose tables may differ between Node and a browser. */
const NAMES: Record<Language, { months: string[]; short: string[]; weekdays: string[] }> = {
  fr: {
    months: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    short: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    weekdays: ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"],
  },
  en: {
    months: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    short: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    weekdays: ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
  },
};

/** An instant as a person reads it, in their language, to the minute: « 9 nov., 14:05 », « Nov 9, 14:05 »; « — » when unreadable. */
export function dayTime(at: string | number, zone: string, { language }: Tongue = FRENCH): string {
  const p = parts(at, zone);
  if (!p) return "—";
  const month = NAMES[language].short[Number(p.month) - 1];
  return language === "en" ? `${month} ${Number(p.day)}, ${p.hour}:${p.minute}` : `${Number(p.day)} ${month}, ${p.hour}:${p.minute}`;
}

/** The civil day of an instant in a zone, as a key: `2026-11-08`; empty when unreadable. */
export function dayOf(at: string | number | null | undefined, zone: string): string {
  const p = parts(at, zone);
  return p ? `${p.year}-${p.month}-${p.day}` : "";
}

/** A day's key in words, from `now` (ms): « Aujourd'hui », « Hier », « samedi 7 novembre »; « Today », « Yesterday », « Saturday, November 7 ». Yesterday is the eve of today's key on the
 *  calendar, never `now` minus 24 h, which is wrong around a change of hour. An unreadable key is given back as it is. */
export function dayLabel(day: string, now: number, zone: string, { language, t }: Tongue = FRENCH): string {
  const today = dayOf(now, zone);
  const noon = Date.parse(`${day}T12:00:00Z`);
  if (day === today) return t("shell.time.today");
  if (today && new Date(Date.parse(`${today}T12:00:00Z`) - 86_400_000).toISOString().slice(0, 10) === day) return t("shell.time.yesterday");
  if (Number.isNaN(noon)) return day;
  const d = new Date(noon);
  const names = NAMES[language];
  return language === "en" ? `${names.weekdays[d.getUTCDay()]}, ${names.months[d.getUTCMonth()]} ${d.getUTCDate()}` : `${names.weekdays[d.getUTCDay()]} ${d.getUTCDate()} ${names.months[d.getUTCMonth()]}`;
}

/** Whole minutes from a stamp to another stamp, or to a time in ms. */
export const minutes = (a: string, b: string | number) => Math.round(((typeof b === "number" ? b : Date.parse(b)) - Date.parse(a)) / 60000);

/** An amount in dollars, two decimals. */
export const usd = (n: number) => `$${n.toFixed(2)}`;

/** The time between two stamps of the ledger: « 45 s », « 3 min 36 s », « 2 h 54 »; with no end, until `now`. */
export function duration(start: string, end: string | null, now: number = Date.now(), { t }: Tongue = FRENCH): string {
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  if (Number.isNaN(from) || Number.isNaN(to)) return "—";
  const s = Math.max(0, Math.round((to - from) / 1000));
  if (s < 60) return t("shell.time.seconds", { n: s });
  if (s < 3600) return t("shell.time.minutesSeconds", { m: Math.floor(s / 60), s: String(s % 60).padStart(2, "0") });
  return t("shell.time.hoursMinutes", { h: Math.floor(s / 3600), m: String(Math.floor((s % 3600) / 60)).padStart(2, "0") });
}

/** A time spent, in seconds, short: « 51 min », « 4 h 09 », « 1 j 14 h »; « — » for none. */
export function lasting(seconds: number, { t }: Tongue = FRENCH): string {
  if (!(seconds > 0)) return "—";
  const m = Math.max(1, Math.round(seconds / 60));
  if (m < 60) return t("shell.time.minutes", { n: m });
  const h = Math.floor(m / 60);
  if (h < 24) return t("shell.time.hoursMinutes", { h, m: String(m % 60).padStart(2, "0") });
  return h % 24 ? t("shell.time.daysHours", { d: Math.floor(h / 24), h: h % 24 }) : t("shell.time.days", { n: Math.floor(h / 24) });
}

/** A number of tokens, short: « 950 », « 118.4k », « 1.0M ». */
export const tokens = (n: number) => (n < 1000 ? String(n) : n < 1_000_000 ? `${(n / 1000).toFixed(1)}k` : `${(n / 1_000_000).toFixed(1)}M`);

/** Since when, in words: « à l'instant », « il y a 5 min », « il y a 2 h », « il y a 3 j »; « — » without a readable date. */
export function ago(iso: string | null | undefined, now: number = Date.now(), { t }: Tongue = FRENCH): string {
  const at = Date.parse(iso ?? "");
  if (Number.isNaN(at)) return "—";
  const s = Math.max(0, Math.round((now - at) / 1000));
  if (s < 60) return t("shell.time.now");
  if (s < 3600) return t("shell.time.agoMinutes", { n: Math.floor(s / 60) });
  if (s < 86_400) return t("shell.time.agoHours", { n: Math.floor(s / 3600) });
  return t("shell.time.agoDays", { n: Math.floor(s / 86_400) });
}

/** A long path, short: its last two segments behind « … » (the whole path is read on hover, and copied). */
export function shortPath(path: string | null | undefined): string {
  const parts = (path ?? "").split("/").filter(Boolean);
  return parts.length > 2 ? `…/${parts.slice(-2).join("/")}` : (path ?? "");
}
