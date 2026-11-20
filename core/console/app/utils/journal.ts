// A journal as the shell draws it, without Vue or Nuxt: the line the gateway gives (`/api/cards/journal`), the read's query, a line in
// words, its icon and hour, and the lines by day. The pages that show a journal (a card's, a board's, the instance's) share it; the
// links are theirs. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";

/** A line of a journal, as a person reads it: its card, the state it was at, who wrote it, its data. */
export type JournalLine = Schemas["JournalLine"];
/** A journal read at a scope: a page of its lines, oldest first, and whether older ones remain. */
export type JournalPage = Schemas["JournalPage"];
/** Whose lines a journal shows: everyone's, or the Director's alone (the gateway keeps them: `actor=director`). */
export type JournalWho = "all" | "director";
/** What a journal is read for: a card (and, put forward, one of its states), a board (and one of its states), or every
 *  card (nothing). */
export type JournalScope = { card?: number | string; board?: string; state?: string };
/** The lines a journal shows at first, then adds at each « plus anciennes »; the gateway gives 500 at most. */
export const JOURNAL_PAGE = 50;
export const JOURNAL_MAX = 500;

/** A journal's read as the gateway takes it: its scope, whose lines, how many of the last ones. */
export function journalQuery(scope: JournalScope, who: JournalWho, limit = JOURNAL_PAGE): Record<string, string | number> {
  const q: Record<string, string | number> = { limit: Math.min(limit, JOURNAL_MAX) };
  if (scope.card !== undefined && scope.card !== "") q.card = String(scope.card);
  if (scope.board) q.board = scope.board;
  if (scope.state && (q.card || scope.board)) q.state = scope.state;
  if (who === "director") q.actor = "director";
  return q;
}

/** A line in words, after who wrote it: « a passé la carte à Construction ». */
export function journalLineText(l: Pick<JournalLine, "kind" | "text"> & Partial<Pick<JournalLine, "state_label" | "label">>): string {
  if (l.kind === "created") return `a créé la carte « ${l.text} »`;
  if (l.kind === "renamed") return `a renommé la carte : « ${l.text} »`;
  if (l.kind === "split") return `a découpé la carte en sous-cartes : ${l.text.split(" : ").pop()}`;
  if (l.kind === "archived") return l.text ? `a archivé la carte : ${l.text}` : "a archivé la carte";
  if (l.kind === "unarchived") return l.text ? `a désarchivé la carte : ${l.text}` : "a désarchivé la carte";
  if (l.kind === "paused") return l.text ? `a mis la carte en pause : ${l.text}` : "a mis la carte en pause";
  if (l.kind === "resumed") return "a repris la carte";
  if (l.kind === "recap") return `a écrit le récap : ${l.text}`;
  if (l.kind === "pruned") return `a élagué les anciennes versions : ${l.text}`;
  if (l.kind === "artifact") return `a déposé « ${l.text} »`;
  if (l.kind === "decision") return `a décidé : ${l.text}`;
  if (l.kind === "reply") return `a répondu : ${l.text}`;
  if (l.kind === "progress") return `a dit où en est la carte : ${l.text}`;
  if (l.kind === "state") return `a passé la carte à ${l.state_label || l.text}`;
  if (l.kind === "type") return `a changé le type de la carte : ${l.text}`;
  return `${l.label || l.kind} : ${l.text}`;   // a kind its card type declares, as it names it
}

const LINE_ICONS: Record<JournalLine["kind"], string> = {
  created: "i-lucide-file-plus-2", state: "i-lucide-milestone", artifact: "i-lucide-paperclip", decision: "i-lucide-gavel",
  archived: "i-lucide-archive", unarchived: "i-lucide-archive-restore", reply: "i-lucide-message-circle-reply", progress: "i-lucide-signpost",
  type: "i-lucide-shapes", renamed: "i-lucide-pencil-line", recap: "i-lucide-scroll-text", pruned: "i-lucide-scissors", split: "i-lucide-split",
};
/** A line's icon, by its kind. */
export const journalLineIcon = (l: Pick<JournalLine, "kind">) => LINE_ICONS[l.kind] ?? "i-lucide-dot";

/** A line's hour, as the ledger writes it (UTC): « 14:02 ». */
export const journalLineHour = (iso: string) => /T(\d{2}:\d{2})/.exec(iso)?.[1] ?? "—";

const DAY = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
/** A day of the ledger (UTC, `2026-11-07`) in words, from `now`: « Aujourd'hui », « Hier », « samedi 7 novembre ». */
export function journalDayLabel(day: string, now: number): string {
  const today = new Date(now).toISOString().slice(0, 10);
  const yesterday = new Date(now - 86_400_000).toISOString().slice(0, 10);
  if (day === today) return "Aujourd'hui";
  if (day === yesterday) return "Hier";
  const t = Date.parse(`${day}T12:00:00Z`);
  return Number.isNaN(t) ? day : DAY.format(t);
}

/** A journal's lines (given oldest first) as they are read: by day, the newest day first, the newest line first in it. */
export function journalDays(lines: readonly JournalLine[], now: number): { day: string; label: string; lines: JournalLine[] }[] {
  const days: { day: string; label: string; lines: JournalLine[] }[] = [];
  for (const l of [...lines].reverse()) {
    const day = l.at.slice(0, 10);
    const last = days[days.length - 1];
    if (last && last.day === day) last.lines.push(l);
    else days.push({ day, label: journalDayLabel(day, now), lines: [l] });
  }
  return days;
}
