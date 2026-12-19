// A journal as the shell draws it, without Vue or Nuxt: the line the gateway gives (`/api/journal`, ADR 0070), the read's query, a line in
// words (the console writes the sentence, from the line's owner and kind), its icon (its role's) and hour, and the lines by day. The pages
// that show a journal (a card's, a board's, the instance's) share it; the links are theirs. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { dayLabel, dayOf, type Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
import { isDirectorKey } from "./role.ts";

/** A line of a journal, as a person reads it: its owner (a card, a board), the state it was at, who wrote it, its data. */
export type JournalLine = Schemas["Line"];
export type JournalAttachment = Schemas["FileRef"];
/** A journal read at a scope: a page of its lines, oldest first, and whether older ones remain. */
export type JournalPage = Schemas["Page"];
/** Whose lines a journal shows: everyone's, or the Director's alone (the gateway keeps them: `actor=director`). */
export type JournalWho = "all" | "director";
/** What a journal is read for: `card:12`, `board:debussy` (its cards' lines and its own), or `*` (the instance). */
export type JournalScope = string;
/** Where a read goes on from the lines already held: those before a place (older), or after it (newer). */
export type JournalCursor = { before?: number; after?: number; day?: string };

/** The kinds the « Incidents » filter keeps: a kind of the core (ADR 0070, D2), which the gateway filters as it does any other. */
export const JOURNAL_INCIDENTS: readonly string[] = ["incident"];

/** A journal's read as the gateway takes it: its scope, whose lines, the cursor, a state put forward (none: all) and the kinds kept (none: all;
 *  the gateway takes `kind` repeated). */
export function journalQuery(scope: JournalScope, who: JournalWho, cursor: JournalCursor = {}, state = "", kinds: readonly string[] = []): Record<string, string | number | string[]> {
  const q: Record<string, string | number | string[]> = { scope };
  if (who === "director") q.actor = "director";
  if (state) q.state = state;
  if (kinds.length) q.kind = [...kinds];
  if (cursor.before) q.before = cursor.before;
  if (cursor.after) q.after = cursor.after;
  if (cursor.day) q.day = cursor.day;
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

type Said = Pick<JournalLine, "kind" | "text"> & Partial<Pick<JournalLine, "state_label" | "label" | "owner" | "note" | "about">>;

/** What a board's lot line says, by its act. */
const BOARD_LOT: Record<string, MessageKey> = {
  created: tk("shell.journal.line.boardLot.created"), goal: tk("shell.journal.line.boardLot.goal"), landed: tk("shell.journal.line.boardLot.landed"),
  opened: tk("shell.journal.line.boardLot.opened"), removed: tk("shell.journal.line.boardLot.removed"),
};

/** A board's line in words, after who signed it. */
function boardText(l: Said, { t, label }: Tongue): string {
  const text = l.text;
  if (l.kind === "created") return t("shell.journal.line.boardCreated", { text });
  if (l.kind === "defined") return text ? t("shell.journal.line.boardDefined", { text }) : t("shell.journal.line.boardDefinedBare");
  if (l.kind === "told") return t("shell.journal.line.boardTold", { text });
  if (l.kind === "handover") return t("shell.journal.line.boardHandover", { text });   // a relief of a post that leaves (ADR 0042, D5)
  if (l.kind === "rotation") return t("shell.journal.line.boardRotation", { text });   // a task steward's rotation ends (it keeps no card)
  if (l.kind === "incident") {   // a snag of the frame: its cause is the line's note, the card it speaks of its `about` (`card:<n>`)
    const cause = l.note ?? "";
    const card = l.about?.startsWith("card:") ? l.about.slice(5) : "";
    const args = { text, cause, card };
    if (cause) return card ? t("shell.journal.line.boardIncidentCauseCard", args) : t("shell.journal.line.boardIncidentCause", args);
    return card ? t("shell.journal.line.boardIncidentCard", args) : t("shell.journal.line.boardIncident", args);
  }
  if (l.kind === "lot") return label(BOARD_LOT[l.note ?? ""] ?? tk("shell.journal.line.boardLot.bare"), { text });   // a gesture on a lot (card 568): the act is the line's note
  return t("shell.journal.line.boardNoted", { text });
}

/** A line in words, after who wrote it, by what it belongs to and its kind: « a passé la carte à Construction ». A line given no owner
 *  (a row of a card's timeline) is a card's. */
export function journalLineText(l: Said, tongue: Tongue): string {
  const { t } = tongue;
  const text = l.text;
  if (l.owner && journalOwner({ owner: l.owner }).kind === "board") return boardText(l, tongue);
  if (l.kind === "created") return t("shell.journal.line.created", { text });
  if (l.kind === "renamed") return t("shell.journal.line.renamed", { text });
  if (l.kind === "theme") return text ? t("shell.journal.line.theme", { text }) : t("shell.journal.line.themeBare");
  if (l.kind === "lot") return text ? t("shell.journal.line.lot", { text }) : t("shell.journal.line.lotBare");
  if (l.kind === "split") return t("shell.journal.line.split", { text: text.split(" : ").pop() });
  if (l.kind === "archived") return text ? t("shell.journal.line.archived", { text }) : t("shell.journal.line.archivedBare");
  if (l.kind === "unarchived") return text ? t("shell.journal.line.unarchived", { text }) : t("shell.journal.line.unarchivedBare");
  if (l.kind === "paused") return text ? t("shell.journal.line.paused", { text }) : t("shell.journal.line.pausedBare");
  if (l.kind === "resumed") return t("shell.journal.line.resumed");
  if (l.kind === "relieved") return t("shell.journal.line.relieved", { text });
  if (l.kind === "recap") return t("shell.journal.line.recap", { text });
  if (l.kind === "pruned") return t("shell.journal.line.pruned", { text });
  if (l.kind === "measured") return t("shell.journal.line.measured", { text });
  if (l.kind === "artifact") return t("shell.journal.line.artifact", { text });
  if (l.kind === "decision") return t("shell.journal.line.decision", { text });
  if (l.kind === "reply") return t("shell.journal.line.reply", { text });
  if (l.kind === "told") return t("shell.journal.line.cardTold", { text });   // a message of the Director to the card's handler (544)
  if (l.kind === "progress") return t("shell.journal.line.progress", { text });
  if (l.kind === "state") return t("shell.journal.line.state", { state: l.state_label || text });
  if (l.kind === "type") return t("shell.journal.line.type", { text });
  if (l.kind === "staged") return l.text;   // the core's own line (« annoncée à Lander, relève 3 »)
  if (l.kind === "walk") return l.text;   // the core's own line (« étape 2 « … » validée »)
  if (l.kind === "merge") return l.text;   // the core's own line (« PR #18 fusionnée (code 0) »)
  if (l.kind === "watch") return l.text;   // the core's own line (« signalée à task-x-1, essai 2/2 »), as the CLI says it
  if (l.kind === "closing") return t("shell.journal.line.closing", { text });
  if (l.kind === "demand") return t("shell.journal.line.demand", { text });
  if (l.kind === "comment") return t("shell.journal.line.comment", { text });
  return t("shell.journal.line.other", { kind: l.label || l.kind, text });   // a kind its card type declares, as it names it
}

const ROLE_ICONS: Record<JournalLine["role"], string> = {
  opens: "i-lucide-file-plus-2", moves: "i-lucide-milestone", edits: "i-lucide-pencil-line", holds: "i-lucide-archive",
  keeps: "i-lucide-scroll-text", attaches: "i-lucide-paperclip", reports: "i-lucide-signpost", judges: "i-lucide-gavel",
  asks: "i-lucide-message-circle-question", answers: "i-lucide-message-circle-reply", says: "i-lucide-message-square",
  hands: "i-lucide-handshake", flags: "i-lucide-triangle-alert", closes: "i-lucide-flag",
};
// A row of a card's timeline has no role, only its kind: the icons it has always had.
const KIND_ICONS: Record<string, string> = {
  created: "i-lucide-file-plus-2", state: "i-lucide-milestone", artifact: "i-lucide-paperclip", decision: "i-lucide-gavel",
  archived: "i-lucide-archive", unarchived: "i-lucide-archive-restore", reply: "i-lucide-message-circle-reply", progress: "i-lucide-signpost",
  type: "i-lucide-shapes", watch: "i-lucide-bell-ring", staged: "i-lucide-handshake", merge: "i-lucide-git-merge", renamed: "i-lucide-pencil-line", theme: "i-lucide-tag", lot: "i-lucide-package", recap: "i-lucide-scroll-text", pruned: "i-lucide-scissors", split: "i-lucide-split", measured: "i-lucide-ruler",
};
/** A line's icon, by its role (a row of a timeline, which has none, by its kind). */
export const journalLineIcon = (l: { kind: string; role?: JournalLine["role"] }) => (l.role ? ROLE_ICONS[l.role] : KIND_ICONS[l.kind]) ?? "i-lucide-dot";

/** The most that separates two lines of one episode. */
const EPISODE_GAP = 25 * 60_000;

/** An episode: the lines of one owner and one side (the Director's, or the others') written close together, in the order they came. */
export type JournalEpisode = { id: number; owner: string; side: "director" | "others"; day: string; lines: JournalLine[] };

/** Lines (given oldest first) as episodes, the newest first (by their last line). A line joins the episode of its owner and side when it
 *  follows that episode's last line by 25 minutes at most, the same day in the reader's zone; a line of a board is an episode alone. */
export function journalEpisodes(lines: readonly JournalLine[], zone: string): JournalEpisode[] {
  const all: JournalEpisode[] = [];
  const open = new Map<string, JournalEpisode>();   // the last episode of each owner and side
  for (const l of lines) {
    const side = isDirectorKey(l.actor) ? "director" : "others";
    const day = dayOf(l.at, zone);
    const key = `${l.owner}|${side}`;
    const last = open.get(key);
    const prev = last?.lines[last.lines.length - 1];
    if (last && prev && journalOwner(l).kind !== "board" && last.day === day && Date.parse(l.at) - Date.parse(prev.at) <= EPISODE_GAP) last.lines.push(l);
    else {
      const fresh: JournalEpisode = { id: l.id, owner: l.owner, side, day, lines: [l] };
      all.push(fresh);
      open.set(key, fresh);
    }
  }
  const lastId = (e: JournalEpisode) => e.lines[e.lines.length - 1]!.id;
  return all.sort((a, b) => lastId(b) - lastId(a));
}

/** What an episode is, for its pastille: a verdict (`ok`), a return (`bad`), an end (the card closed or delivered), the Director's act or a
 *  question that waits for him, a board's line, a move of state (`state`, coloured by the state it reached); else none. */
export function journalEpisodeTone(e: JournalEpisode): "ok" | "bad" | "end" | "director" | "board" | "state" | "" {
  const judged = e.lines.filter((l) => l.role === "judges");
  if (judged.some((l) => l.tone === "not_green")) return "bad";
  if (judged.length) return "ok";
  if (e.lines.some((l) => l.role === "closes" || (l.role === "moves" && l.state_end === "success"))) return "end";
  if (e.lines.some((l) => l.role === "asks")) return "director";
  if (journalOwner({ owner: e.owner }).kind === "board") return "board";
  if (e.side === "director") return "director";
  return e.lines.some((l) => l.role === "moves") ? "state" : "";
}

/** The icon of an episode's pastille, by what it is. */
export function journalEpisodeIcon(e: JournalEpisode): string {
  const tone = journalEpisodeTone(e);
  const last = e.lines[e.lines.length - 1]!;
  if (tone === "ok") return "i-lucide-check";
  if (tone === "bad") return "i-lucide-x";
  if (tone === "end") return "i-lucide-flag";
  if (tone === "state") return "i-lucide-milestone";
  if (tone === "director") return e.lines.some((l) => l.role === "asks") ? "i-lucide-message-circle-question" : "i-lucide-message-circle-reply";
  return journalLineIcon(last);
}

/** The step of the last state an episode's lines were written at (none: they were at none). */
export function journalEpisodeStep(e: JournalEpisode): JournalStep {
  for (let i = e.lines.length - 1; i >= 0; i--) {
    const step = journalStateStep(e.lines[i]!);
    if (step !== null) return step;
  }
  return null;
}

/** What an episode shows at once: a fact, or the replies grouped (the first three, and how many more). */
export type JournalItem = { type: "line"; line: JournalLine } | { type: "replies"; shown: JournalLine[]; rest: number; more: JournalLine[] };
/** A file a fold holds: its versions (each a deposit), the latest one last. */
export type JournalFile = { name: string; label: string; image: boolean; versions: JournalLine[]; latest: JournalLine };
/** An episode split in facts (`items`) and traces (its fold): `summary` says the traces, `thin` that there is nothing else. */
export type JournalFold = { items: JournalItem[]; files: JournalFile[]; progress: JournalLine[]; others: JournalLine[]; summary: string; parts: string[]; thin: boolean };

const REPLIES_SHOWN = 3;

/** An episode's lines split: the facts as they come (its replies grouped), and the traces (deposits put together by file name with their
 *  versions, progress notes, the others) in a fold the summary names. */
export function journalFold(e: JournalEpisode, { t }: Tongue): JournalFold {
  const items: JournalItem[] = [];
  let replies: Extract<JournalItem, { type: "replies" }> | undefined;
  const files = new Map<string, JournalFile>();
  const progress: JournalLine[] = [];
  const others: JournalLine[] = [];
  let deposits = 0;
  for (const l of e.lines) {
    if (l.weight === "trace") {
      if (l.role === "attaches" && l.file) {
        deposits++;
        const f = files.get(l.file.name);
        if (f) { f.versions.push(l); f.latest = l; }
        else files.set(l.file.name, { name: l.file.name, label: l.file.label, image: l.file.image, versions: [l], latest: l });
      } else if (l.role === "reports") progress.push(l);
      else others.push(l);
    } else if (l.kind === "reply") {
      if (!replies) { replies = { type: "replies", shown: [], rest: 0, more: [] }; items.push(replies); }
      if (replies.shown.length < REPLIES_SHOWN) replies.shown.push(l);
      else { replies.rest++; replies.more.push(l); }
    } else items.push({ type: "line", line: l });
  }
  const parts = [
    deposits && t("shell.journal.fold.deposits", { n: deposits }),
    progress.length && t("shell.journal.fold.progress", { n: progress.length }),
    others.length && t("shell.journal.fold.others", { n: others.length }),
  ].filter((p): p is string => !!p);
  const summary = parts.join(" · ");
  return { items, files: [...files.values()], progress, others, summary, parts, thin: !items.length && !!summary };
}

/** A state's step on the colour ramp: 0 to 5 along its owner's course; `end` for an end state that succeeded, `closed` for a failure;
 *  none for a line with no state. */
export type JournalStep = 0 | 1 | 2 | 3 | 4 | 5 | "end" | "closed" | null;
export function journalStateStep(l: Pick<JournalLine, "state_rank" | "state_ranks" | "state_end">): JournalStep {
  if (l.state_end === "success") return "end";
  if (l.state_end === "failure") return "closed";
  if (l.state_rank < 0 || l.state_ranks < 1) return null;
  return l.state_ranks === 1 ? 0 : (Math.round((l.state_rank / (l.state_ranks - 1)) * 5) as JournalStep);
}

/** A journal's lines (given oldest first) as they are read: by day in the reader's zone, the newest day first, each day its episodes, the newest first. */
export function journalDays(lines: readonly JournalLine[], now: number, zone: string, tongue: Tongue): { day: string; label: string; episodes: JournalEpisode[] }[] {
  const days: { day: string; label: string; episodes: JournalEpisode[] }[] = [];
  for (const e of journalEpisodes(lines, zone)) {
    const last = days[days.length - 1];
    if (last && last.day === e.day) last.episodes.push(e);
    else days.push({ day: e.day, label: dayLabel(e.day, now, zone, tongue), episodes: [e] });
  }
  return days;
}

/** What a scope did over some days, as the gateway gives it (`/api/journal/digest`, T3a). */
export type JournalDigest = Schemas["Digest"];
export type JournalDigestDay = Schemas["DigestDay"];
export type JournalWait = Schemas["Wait"];
/** An owner named for a link: its address (`card:42`) and its name. */
export type JournalOwnerRef = { owner: string; name: string };

/** One day of a digest as the Director's glance: the owners that moved, were judged (green or sent back), were delivered or closed that
 *  day, the waits that began (their count and the longest, in seconds), and every wait still open (whatever the day). A day the digest
 *  does not hold is an empty glance. */
export function journalToday(digest: JournalDigest, day: string) {
  const d = digest.days.find((x) => x.day === day);
  const names = new Map(digest.owners.map((o) => [o.owner, o.owner_name]));
  const ref = (owner: string): JournalOwnerRef => ({ owner, name: names.get(owner) ?? "" });
  return {
    day,
    lines: d ? d.facts + d.traces : 0,
    traces: d?.traces ?? 0,
    moved: (d?.moved ?? []).map(ref),
    green: (d?.green ?? []).map(ref),
    notGreen: (d?.not_green ?? []).map(ref),
    delivered: (d?.ended ?? []).filter((e) => e.end === "success").map((e) => ({ owner: e.owner, name: e.owner_name })),
    closed: (d?.ended ?? []).filter((e) => e.end === "failure").map((e) => ({ owner: e.owner, name: e.owner_name })),
    waits: d?.waits ?? 0,
    longest: d?.longest ?? 0,
    waiting: digest.waiting_now.map((w) => ({ owner: w.owner, name: w.owner_name, since: w.since, what: w.what })),
  };
}

/** A duration in seconds, in words, the two largest units at most: « 40 min », « 2 h 10 », « 1 j 2 h ». */
export function journalDuration(seconds: number, { t }: Tongue): string {
  const m = Math.floor(seconds / 60);
  if (m < 1) return t("shell.journal.duration.under");
  const [j, h, mn] = [Math.floor(m / 1440), Math.floor((m % 1440) / 60), m % 60];
  if (j) return h ? t("shell.journal.duration.daysHours", { d: j, h }) : t("shell.journal.duration.days", { d: j });
  if (h) return mn ? t("shell.journal.duration.hoursMinutes", { h, m: String(mn).padStart(2, "0") }) : t("shell.journal.duration.hours", { h });
  return t("shell.journal.duration.minutes", { m: mn });
}

/** How dark an hour's cell is: 0 for no line, else 1 to 4 against the busiest hour (the root keeps small hours visible). */
export function journalIntensity(n: number, max: number): 0 | 1 | 2 | 3 | 4 {
  if (n <= 0 || max <= 0) return 0;
  return Math.min(4, Math.max(1, Math.ceil(4 * Math.sqrt(n / max)))) as 1 | 2 | 3 | 4;
}

/** The digest's waits by owner. */
export function journalWaits(digest: JournalDigest): Map<string, JournalWait[]> {
  return new Map(digest.owners.filter((o) => o.waits.length).map((o) => [o.owner, o.waits]));
}

/** The waits of an owner that began on one of an episode's lines (a wait starts at the line that opens it). */
export function journalEpisodeWaits(e: JournalEpisode, waits: readonly JournalWait[] | undefined): JournalWait[] {
  return (waits ?? []).filter((w) => e.lines.some((l) => l.at === w.start));
}

/** The UTC civil day of an instant in milliseconds, as the ledger writes days: `2026-11-09`. */
export const journalUtcDay = (ms: number) => new Date(ms).toISOString().slice(0, 10);
