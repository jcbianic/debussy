// Les familles d'une colonne du board : une carte découpée (la mère) et ses enfants (`orchestrated.children` / `parent`). Dans la colonne de la mère
// elle est dessinée avec ses enfants de cette colonne ; dans une colonne qui ne tient que des enfants, elle apparaît en copie fantôme.
// Fonction pure sans dépendance Vue : le gabarit ne porte aucune logique.
import type { Card } from "../data/types.ts";

export type FamilyBlock = { mother: Card; ghost: boolean; children: Card[]; done: number; total: number; waiting: number };

const sameCard = (a: Card, context: string, task: string) => a.context === context && a.task === task;
const isWaiting = (c: Card) => !!c.waitingDirector || !!c.orchestrated?.awaiting;

export function familyBlocks(column: Card[], all: Card[]): { families: FamilyBlock[]; rest: Card[] } {
  const mothers = new Map<Card, Card[]>(); // la mère → ses enfants de cette colonne, dans l'ordre de la colonne
  const inFamily = new Set<Card>();
  const motherOf = (c: Card) => {
    const parent = c.orchestrated?.parent;
    return parent === undefined ? undefined : all.find((m) => sameCard(m, c.context, parent) && m.orchestrated?.children?.includes(c.task));
  };
  for (const c of column) {
    if (c.orchestrated?.children?.length) {
      if (!mothers.has(c)) mothers.set(c, []);
      inFamily.add(c);
    }
  }
  for (const c of column) {
    const m = motherOf(c);
    if (!m) continue;
    const key = [...mothers.keys()].find((k) => k.context === m.context && k.task === m.task) ?? m;
    mothers.set(key, [...(mothers.get(key) ?? []), c]);
    inFamily.add(c);
  }
  const families = [...mothers].map(([mother, children]): FamilyBlock => {
    const ids = mother.orchestrated?.children ?? [];
    const members = ids.map((id) => all.find((c) => sameCard(c, mother.context, id)));
    return {
      mother, ghost: !column.some((c) => sameCard(c, mother.context, mother.task)), children,
      done: members.filter((c) => c?.step === "delivered").length,
      total: ids.length,
      waiting: members.filter((c) => c && isWaiting(c)).length,
    };
  });
  return { families, rest: column.filter((c) => !inFamily.has(c)) };
}

export const TERMINAL_STEPS = ["delivered", "closed", "rejected"];
// Une colonne terminée (Livré, Fermé, rejeté) n'a pas de halo : tout y reste dans le reste, comme une carte ordinaire.
export const columnFamilies = (column: Card[], all: Card[], terminal: boolean): { families: FamilyBlock[]; rest: Card[] } =>
  terminal ? { families: [], rest: column } : familyBlocks(column, all);

// Le bandeau d'une famille : de la première à la dernière colonne (indices de `stacks`) qui tient un halo d'elle, sur la ligne `row`
// (deux familles dont les colonnes se recouvrent ne partagent pas la ligne). Le compte vaut pour toute la famille.
export type FamilySpan = { mother: Card; from: number; to: number; row: number; done: number; total: number; waiting: number };
export function familySpans(stacks: { cards: Card[]; terminal: boolean }[][], all: Card[]): FamilySpan[] {
  const found = new Map<string, FamilySpan>();
  stacks.forEach((sections, i) => {
    for (const s of sections) {
      for (const f of columnFamilies(s.cards, all, s.terminal).families) {
        const key = `${f.mother.context}/${f.mother.task}`;
        const span = found.get(key);
        if (span) span.to = i;
        else found.set(key, { mother: f.mother, from: i, to: i, row: 0, done: f.done, total: f.total, waiting: f.waiting });
      }
    }
  });
  const spans = [...found.values()].sort((a, b) => a.from - b.from);
  const lastTo: number[] = []; // par ligne, la dernière colonne prise
  for (const span of spans) {
    let row = lastTo.findIndex((to) => to < span.from);
    if (row < 0) row = lastTo.length;
    lastTo[row] = span.to;
    span.row = row;
  }
  return spans;
}
export const familyPillText = (n: number) => (n <= 0 ? "" : n === 1 ? "1 attend toi" : `${n} attendent toi`);

// Les textes et segments du bloc, calculés ici pour que le gabarit n'ait que des liaisons.
export const familyProgressText = (done: number, total: number) => `${done} livrée${done > 1 ? "s" : ""} sur ${total}`;
export const familyWaitingText = (n: number) => (n <= 0 ? "" : n === 1 ? "1 sous-carte attend toi" : `${n} sous-cartes attendent toi`);
export type Segment = "done" | "you" | "todo";
// Une case par enfant : les livrées d'abord, puis celles qui attendent le Directeur, puis le reste.
export const familySegments = (f: { done: number; total: number; waiting: number }): Segment[] =>
  Array.from({ length: f.total }, (_, i): Segment => (i < f.done ? "done" : i < f.done + f.waiting ? "you" : "todo"));
// « famille d14 » : l'identifiant de la mère sans sa date.
export const familyTag = (task: string) => task.replace(/^\d{4}-\d{2}-\d{2}-/, "");
