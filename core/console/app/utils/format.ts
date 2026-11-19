// Formatting shared by every brick, without Vue or Nuxt. Tested by `pnpm test`.

/** The first 8 characters of an identifier: enough to recognise it, and to address it (4 are enough for the CLI). */
export const shortId = (id: string) => id.slice(0, 8);

/** « 2026-11-08T15:00:04Z » → « 08/11 15:00 » (UTC, like the ledger). */
export function shortTime(iso: string | null | undefined): string {
  const m = /^\d{4}-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(iso ?? "");
  return m ? `${m[2]}/${m[1]} ${m[3]}:${m[4]}` : "—";
}

/** An instant as a person reads it, in French, to the minute (UTC): « 9 nov., 14:05 ». */
export function dayTime(at: string): string {
  return new Date(at).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
}

/** An amount in dollars, two decimals. */
/** « 2026-11-08T14:23:05Z » → « 14:23 » (UTC, like the ledger). */
export const hm = (iso: string) => /T(\d{2}:\d{2})/.exec(iso)?.[1] ?? "—";
/** Whole minutes from a stamp to another stamp, or to a time in ms. */
export const minutes = (a: string, b: string | number) => Math.round(((typeof b === "number" ? b : Date.parse(b)) - Date.parse(a)) / 60000);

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
