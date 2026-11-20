// A journal as the shell draws it, without Vue or Nuxt: the line the gateway gives (`/api/journal`, ADR 0070), the read's query, a line in
// words (the console writes the sentence, from the line's owner and kind), its icon (its role's) and hour, and the lines by day. The pages
// that show a journal (a card's, a board's, the instance's) share it; the links are theirs. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";

/** A line of a journal, as a person reads it: its owner (a card, a board), the state it was at, who wrote it, its data. */
export type JournalLine = Schemas["Line"];
/** A journal read at a scope: a page of its lines, oldest first, and whether older ones remain. */
export type JournalPage = Schemas["Page"];
/** Whose lines a journal shows: everyone's, or the Director's alone (the gateway keeps them: `actor=director`). */
export type JournalWho = "all" | "director";
/** What a journal is read for: `card:12`, `board:debussy` (its cards' lines and its own), or `*` (the instance). */
export type JournalScope = string;
/** Where a read goes on from the lines already held: those before a place (older), or after it (newer). */
export type JournalCursor = { before?: number; after?: number };

/** A journal's read as the gateway takes it: its scope, whose lines, the cursor, and a state put forward (none: all). */
export function journalQuery(scope: JournalScope, who: JournalWho, cursor: JournalCursor = {}, state = ""): Record<string, string | number> {
  const q: Record<string, string | number> = { scope };
  if (who === "director") q.actor = "director";
  if (state) q.state = state;
  if (cursor.before) q.before = cursor.before;
  if (cursor.after) q.after = cursor.after;
  return q;
}

/** Pages put together: each line once, whichever page holds it, in the order of the places. */
export function journalMerge(pages: readonly { lines: readonly JournalLine[] }[]): JournalLine[] {
  const seen = new Map<number, JournalLine>();
  for (const p of pages) for (const l of p.lines) if (!seen.has(l.id)) seen.set(l.id, l);
  return [...seen.values()].sort((a, b) => a.id - b.id);
}

/** What a line belongs to, read from its owner (`card:12`, `board:debussy`): its kind and its reference. */
export function journalOwner(l: Pick<JournalLine, "owner">): { kind: string; ref: string } {
  const [kind = "", ...ref] = l.owner.split(":");
  return { kind, ref: ref.join(":") };
}

type Said = Pick<JournalLine, "kind" | "text"> & Partial<Pick<JournalLine, "state_label" | "label" | "owner">>;

/** A board's line in words, after who signed it. */
function boardText(l: Said): string {
  if (l.kind === "created") return `a enregistré le board « ${l.text} »`;
  if (l.kind === "defined") return l.text ? `a adopté une définition : états ${l.text}` : "a adopté une définition, sans changer ses états";
  if (l.kind === "told") return `a dit au master : ${l.text}`;
  if (l.kind === "handover") return `a passé la main à sa relève : ${l.text}`;   // a relief of a post that leaves (ADR 0042, D5)
  return `a noté : ${l.text}`;
}

/** A line in words, after who wrote it, by what it belongs to and its kind: « a passé la carte à Construction ». A line given no owner
 *  (a row of a card's timeline) is a card's. */
export function journalLineText(l: Said): string {
  if (l.owner && journalOwner({ owner: l.owner }).kind === "board") return boardText(l);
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
  if (l.kind === "closing") return `a clos la carte : ${l.text}`;
  if (l.kind === "demand") return `a demandé : ${l.text}`;
  if (l.kind === "comment") return `a commenté : ${l.text}`;
  return `${l.label || l.kind} : ${l.text}`;   // a kind its card type declares, as it names it
}

const ROLE_ICONS: Record<JournalLine["role"], string> = {
  opens: "i-lucide-file-plus-2", moves: "i-lucide-milestone", edits: "i-lucide-pencil-line", holds: "i-lucide-archive",
  keeps: "i-lucide-scroll-text", attaches: "i-lucide-paperclip", reports: "i-lucide-signpost", judges: "i-lucide-gavel",
  asks: "i-lucide-message-circle-question", answers: "i-lucide-message-circle-reply", says: "i-lucide-message-square",
  hands: "i-lucide-handshake", closes: "i-lucide-flag",
};
// A row of a card's timeline has no role, only its kind: the icons it has always had.
const KIND_ICONS: Record<string, string> = {
  created: "i-lucide-file-plus-2", state: "i-lucide-milestone", artifact: "i-lucide-paperclip", decision: "i-lucide-gavel",
  archived: "i-lucide-archive", unarchived: "i-lucide-archive-restore", reply: "i-lucide-message-circle-reply", progress: "i-lucide-signpost",
  type: "i-lucide-shapes", renamed: "i-lucide-pencil-line", recap: "i-lucide-scroll-text", pruned: "i-lucide-scissors", split: "i-lucide-split",
};
/** A line's icon, by its role (a row of a timeline, which has none, by its kind). */
export const journalLineIcon = (l: { kind: string; role?: JournalLine["role"] }) => (l.role ? ROLE_ICONS[l.role] : KIND_ICONS[l.kind]) ?? "i-lucide-dot";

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
