// Formatting shared by every brick, without Vue or Nuxt. A function that writes text takes the reader's `Tongue` (their language and the `t` of vue-i18n; `useFormat()` binds it for the components) and stays pure.
// Dates go through `Intl`, durations and relative times through messages (`shell.time.*`):
// `Intl.RelativeTimeFormat`'s CLDR tables may differ between Node and the browser, and would break the hydration.
import type { MessageKey } from "./i18n";
import type { Language } from "./locale";

export interface Tongue { language: Language; t: (key: MessageKey, params?: Record<string, unknown>) => string; label: (key: MessageKey, params?: Record<string, unknown>) => string }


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

export const localZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

export function zoneOr(value: string | null | undefined, fallback: string): string {
  if (!value) return fallback;
  try { new Intl.DateTimeFormat("en-US", { timeZone: value }); return value; } catch { return fallback; }
}

export function hour(iso: string | null | undefined, zone: string): string {
  const p = parts(iso, zone);
  return p ? `${p.hour}:${p.minute}` : "—";
}

/** The names of the calendar, by language: written here, never asked of `Intl`, whose tables may differ between Node and a browser. */
const NAMES: Record<Language, { months: string[]; short: string[]; weekdays: string[]; days: string[] }> = {
  fr: {
    months: ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
    short: ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    weekdays: ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"],
    days: ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."],
  },
  en: {
    months: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    short: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    weekdays: ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
    days: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
  },
};

/** When something happened, in a list or under a message. The one rule: the hour alone the day it is read (`now`, when the caller has it), else the short day
 *  then the hour, « 14/12 08:55 » or « Dec 14, 08:55 »: never 14/12 in English, where nobody can tell the day from the month. */
export function shortTime(iso: string | null | undefined, zone: string, { language }: Pick<Tongue, "language">, now?: number): string {
  const p = parts(iso, zone);
  if (!p) return "—";
  const at = `${p.hour}:${p.minute}`;
  if (now !== undefined && dayOf(iso, zone) === dayOf(now, zone)) return at;
  return `${shortDay(iso, zone, { language })}${language === "en" ? "," : ""} ${at}`;
}

/** The day alone, as `shortTime` writes it: « 14/12 », « Dec 14 ». */
export function shortDay(iso: string | null | undefined, zone: string, { language }: Pick<Tongue, "language">): string {
  const p = parts(iso, zone);
  if (!p) return "—";
  return language === "en" ? `${NAMES.en.short[Number(p.month) - 1]} ${Number(p.day)}` : `${p.day}/${p.month}`;
}

/** An instant in the middle of a sentence or on an axis, its month in letters: « 9 nov., 14:05 », « Nov 9, 14:05 ». */
export function dayTime(at: string | number, zone: string, { language }: Tongue): string {
  const p = parts(at, zone);
  if (!p) return "—";
  const month = NAMES[language].short[Number(p.month) - 1];
  return language === "en" ? `${month} ${Number(p.day)}, ${p.hour}:${p.minute}` : `${Number(p.day)} ${month}, ${p.hour}:${p.minute}`;
}

export function dayOf(at: string | number | null | undefined, zone: string): string {
  const p = parts(at, zone);
  return p ? `${p.year}-${p.month}-${p.day}` : "";
}

/** A day's key in words, from `now` (ms): « Aujourd'hui », « Hier », « samedi 7 novembre »; « Today », « Yesterday », « Saturday, November 7 ». Yesterday is the eve of today's key on the
 *  calendar, never `now` minus 24 h, which is wrong around a change of hour. An unreadable key is given back as it is. */
export function dayLabel(day: string, now: number, zone: string, { language, t }: Tongue): string {
  const today = dayOf(now, zone);
  const noon = Date.parse(`${day}T12:00:00Z`);
  if (day === today) return t("shell.time.today");
  if (today && new Date(Date.parse(`${today}T12:00:00Z`) - 86_400_000).toISOString().slice(0, 10) === day) return t("shell.time.yesterday");
  if (Number.isNaN(noon)) return day;
  const d = new Date(noon);
  const names = NAMES[language];
  return language === "en" ? `${names.weekdays[d.getUTCDay()]}, ${names.months[d.getUTCMonth()]} ${d.getUTCDate()}` : `${names.weekdays[d.getUTCDay()]} ${d.getUTCDate()} ${names.months[d.getUTCMonth()]}`;
}

/** How many days of the calendar from today, in the reader's zone, to `day` (« 2026-12-18 »): below 0 once it is past, null when it is no day. */
export function daysUntil(day: string, now: number, zone: string): number | null {
  const to = Date.parse(`${day}T12:00:00Z`), from = Date.parse(`${dayOf(now, zone)}T12:00:00Z`);
  return Number.isNaN(to) || Number.isNaN(from) ? null : Math.round((to - from) / 86_400_000);
}

/** A day aimed at, and how far it is: « ven. 18 déc. · dans 4 j », « Fri, Dec 18 · in 4 d ». It places the day and judges nothing: no lateness is computed (ADR 0110, D7).
 *  An unreadable day is given back as it is. */
export function aimedDay(day: string, now: number, zone: string, { language, t }: Tongue): string {
  const n = daysUntil(day, now, zone);
  if (n === null) return day;
  const d = new Date(`${day}T12:00:00Z`), { days, short } = NAMES[language];
  const said = language === "en" ? `${days[d.getUTCDay()]}, ${short[d.getUTCMonth()]} ${d.getUTCDate()}` : `${days[d.getUTCDay()]} ${d.getUTCDate()} ${short[d.getUTCMonth()]}`;
  return `${said} · ${n > 0 ? t("shell.time.inDays", { n }) : n < 0 ? t("shell.time.pastDays", { n: -n }) : t("shell.time.sameDay")}`;
}

export const minutes = (a: string, b: string | number) => Math.round(((typeof b === "number" ? b : Date.parse(b)) - Date.parse(a)) / 60000);

/** A measure of a chart's axis: whole from ten up, else two decimals at most, « 2,5 », « 2.5 ». */
export const decimal = (n: number, tongue: Pick<Tongue, "language">): string => (Math.abs(n) >= 10 || Number.isInteger(n) ? whole(n, tongue) : String(Number(n.toFixed(2))).replace(".", tongue.language === "en" ? "." : ","));

/** An amount in dollars, two decimals: « 1 234,50 $US », « $1,234.50 ». Written here as `Intl` writes it, so that Node and every browser agree. */
export function usd(n: number, { language }: Pick<Tongue, "language">): string {
  const [dollars, cents] = Math.abs(n).toFixed(2).split(".") as [string, string];
  const sign = Number(n.toFixed(2)) < 0 ? "-" : "";
  const grouped = whole(Number(dollars), { language });
  return language === "en" ? `${sign}$${grouped}.${cents}` : `${sign}${grouped},${cents}\u00A0$US`;
}

/** How long a run took, or takes: to the second under an hour, then as `lasting` says every other duration. */
export function duration(start: string, end: string | null, now: number, tongue: Tongue): string {
  const { t } = tongue;
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  if (Number.isNaN(from) || Number.isNaN(to)) return "—";
  const s = Math.max(0, Math.round((to - from) / 1000));
  if (s < 60) return t("shell.time.seconds", { n: s });
  if (s < 3600) return t("shell.time.minutesSeconds", { m: Math.floor(s / 60), s: String(s % 60).padStart(2, "0") });
  return lasting(s, tongue);
}

/** How long since a stamp, or between two, to the minute: what a tile, a rail and a page say of one wait, in the same words. */
export function elapsed(start: string, end: string | null, now: number, tongue: Tongue): string {
  const from = Date.parse(start);
  const to = end === null ? now : Date.parse(end);
  return Number.isNaN(from) || Number.isNaN(to) ? "—" : lasting(Math.max(1, (to - from) / 1000), tongue);
}

/** The one writing of a duration, its units always there: « 51 min », « 8 h 31 min » (never « 8 h 31 », which reads as a time), « 1 j 14 h ». Nothing is « — ». */
export function lasting(seconds: number, { t }: Tongue): string {
  if (!(seconds > 0)) return "—";
  const m = Math.max(1, Math.floor(seconds / 60));
  if (m < 60) return t("shell.time.minutes", { n: m });
  const h = Math.floor(m / 60);
  if (h < 24) return m % 60 ? t("shell.time.hoursMinutes", { h, m: String(m % 60).padStart(2, "0") }) : t("shell.time.hours", { n: h });
  return h % 24 ? t("shell.time.daysHours", { d: Math.floor(h / 24), h: h % 24 }) : t("shell.time.days", { n: Math.floor(h / 24) });
}

/** A whole number, its thousands grouped as the reader's language does: « 26 400 », « 26,400 ». Written here for the same reason as `usd`. */
export const whole = (n: number, { language }: Pick<Tongue, "language">): string => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, language === "en" ? "," : "\u202F");

export function ago(iso: string | null | undefined, now: number, { t }: Tongue): string {
  const at = Date.parse(iso ?? "");
  if (Number.isNaN(at)) return "—";
  const s = Math.max(0, Math.floor((now - at) / 1000));
  const unit = spanUnit(s);
  const n = Math.floor(s / unit);
  if (unit === 1) return t("shell.time.now");
  if (unit === 60) return t("shell.time.agoMinutes", { n });
  return unit === 3600 ? t("shell.time.agoHours", { n }) : t("shell.time.agoDays", { n });
}

const spanUnit = (s: number): number => (s < 60 ? 1 : s < 3600 ? 60 : s < 86_400 ? 3600 : 86_400);

export function shortPath(path: string | null | undefined): string {
  const parts = (path ?? "").split("/").filter(Boolean);
  return parts.length > 2 ? `…/${parts.slice(-2).join("/")}` : (path ?? "");
}

export function splitPath(path: string): { name: string; dir: string } {
  const i = path.lastIndexOf("/");
  return i < 0 ? { name: path, dir: "" } : { name: path.slice(i + 1), dir: path.slice(0, i) };
}
