// Without Vue or Nuxt.
import { cardArtifactHasPage, cardArtifactPath, cardTabPath, type CardDetail, type CardQuestion, type CardWaitingLine, type CardView } from "./cards.ts";

export interface CardTalkAnswer { text: string; kind: string; label: string; at: string }
/** `line` is set while it waits (what its board says of it: who may answer and with which kinds); once answered, `answer` is. */
export interface CardTalkAsk {
  id: number; state: "pending" | "done"; text: string; label: string; who: string; at: string;
  line: CardWaitingLine | null; answer: CardTalkAnswer | null;
  questionnaire: { deposit: { id: number }; questions: readonly CardQuestion[] } | null;
}
export type CardTalkTarget = CardTalkAsk & { line: CardWaitingLine };

/** A line answered stays until a run has begun after its answer (`lastRunStart`): from then on the run carries the answer, said to whoever asked, and a line from before the runs would show after newer ones. */
export function cardTalkAsks(d: Pick<CardDetail, "waiting" | "journal" | "groups">, lastRunStart: string | null): CardTalkAsk[] {
  const pending = d.waiting.map((w): CardTalkAsk => ({ id: w.id, state: "pending", text: w.text, label: w.label, who: w.actor_name, at: w.at, line: w, answer: null, questionnaire: null }));
  const waiting = new Set(pending.map((a) => a.id));
  const done = d.journal.flatMap((l): CardTalkAsk[] => {
    const a = d.journal.find((x) => x.to === l.id);
    if (!a || waiting.has(l.id) || (lastRunStart && Date.parse(lastRunStart) > Date.parse(a.at))) return [];
    return [{ id: l.id, state: "done", text: l.text, label: l.label, who: l.actor_name, at: l.at, line: null, answer: { text: a.text, kind: a.kind, label: a.label, at: a.at }, questionnaire: null }];
  });
  return [...pending, ...done, ...questionnaires(d.groups, lastRunStart)].sort((a, b) => a.id - b.id);
}

/** Open while a question asked has no answer; answered (and kept until a run begins after the last answer) once every one has. */
function questionnaires(groups: CardDetail["groups"], lastRunStart: string | null): CardTalkAsk[] {
  return groups.flatMap((g) => g.types).filter((s) => s.form === "questionnaire").flatMap((s): CardTalkAsk[] => {
    const last = s.versions.flatMap((v) => v.deposits).reduce<CardDetail["groups"][number]["types"][number]["versions"][number]["deposits"][number] | null>((m, x) => (!m || x.id > m.id ? x : m), null);
    const asked = last?.questions.filter((q) => q.asked) ?? [];
    if (!last || !asked.length) return [];
    const open = asked.some((q) => !q.answer);
    const latest = Math.max(...asked.map((q) => Date.parse(q.answer?.at ?? "")));
    if (!open && lastRunStart && Date.parse(lastRunStart) > latest) return [];
    return [{ id: last.id, state: open ? "pending" : "done", text: last.name, label: s.label, who: last.actor_name, at: last.at, line: null, answer: null, questionnaire: { deposit: last, questions: last.questions } }];
  });
}

export function cardTalkTarget(asks: readonly CardTalkAsk[], chosen: number | null, dismissed: boolean): CardTalkTarget | null {
  if (dismissed) return null;
  const targets = asks.filter((a): a is CardTalkTarget => !!a.line?.answerable.length);
  return targets.find((a) => a.id === chosen) ?? targets.at(-1) ?? null;
}

export type CardTalkMark = CardDetail["marks"][number];

export const cardMarksAt = (marks: readonly CardTalkMark[], where: "lead" | "during" | "reply" | "message", run = 0, message = 0): CardTalkMark[] =>
  marks.filter((m) => m.where === where && (where === "lead" || (m.run === run && (where !== "message" || m.message === message))));

/** `to` is none when a file is pruned: there is nothing to open. A form with no page opens the tab of its type, on the card, for each. */
export function cardMarkLinks(card: Pick<CardView, "id">, m: CardTalkMark): { open: string | null; files: { id: number; name: string; pruned: boolean; to: string | null }[]; latest: string | null } {
  const page = cardArtifactHasPage({ form: m.form });
  if (m.kind === "cite") {
    const tab = cardTabPath(card, m.type);
    const version = (n: number) => (page ? cardArtifactPath(card, m.type, n) : tab);
    // a citation names a version, not a file: it opens that version (the latest when it is missing, the tab of its type while nothing is deposited)
    const open = m.state === "absent" ? tab : version(m.state === "missing" ? m.latest : m.version);
    return { open, files: [], latest: m.state === "replaced" ? version(m.latest) : null };
  }
  const to = (id: number) => (page ? `${cardArtifactPath(card, m.type, m.version)}?f=${id}` : cardTabPath(card, m.type));
  const files = m.files.map((f) => ({ ...f, to: f.pruned ? null : to(f.id) }));
  const first = m.files.find((f) => !f.pruned);
  return { open: first ? to(first.id) : null, files, latest: m.state !== "replaced" ? null : page ? cardArtifactPath(card, m.type, m.latest) : cardTabPath(card, m.type) };
}

export function cardMarkNote(m: CardTalkMark): { kind: "first" | "replaces" | "replaced" | "pruned" | "absent" | "missing" | "none"; n: number } {
  if (m.state === "replaced") return { kind: "replaced", n: m.latest };
  if (m.state === "absent") return { kind: "absent", n: 0 };
  if (m.state === "missing") return { kind: "missing", n: m.version };
  if (m.kind === "cite") return { kind: "none", n: 0 };
  if (m.files.length && m.files.every((f) => f.pruned)) return { kind: "pruned", n: 0 };
  return m.version > 1 ? { kind: "replaces", n: m.version - 1 } : { kind: "first", n: 1 };
}
