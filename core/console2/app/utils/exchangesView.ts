// L'onglet Échanges d'une carte orchestrée tel qu'il se montre : le fil (avec ou sans les apartés des superviseurs), ce qui attend le Director,
// quelles options on peut encore choisir, et où part le texte libre. Sans Vue ni passerelle (composables/useExchangesOrchestrator donne les faits,
// components/card/ExchangesView.vue affiche). Les lignes elles-mêmes sont celles d'utils/exchanges (`rowsOf`).
import type { ExchangeAskView, ExchangesView } from "@contract";
import { awaitsYou, designOf, type ExchangeRow } from "./exchanges.ts";
import { L } from "./labels.ts";

const E = L.card.exchanges;

export type ExchangesFacts = {
  x: ExchangesView | undefined;
  rows: ExchangeRow[];
  can: { answer: boolean; message: boolean };
  closed: boolean;                        // la carte est close : plus de texte libre
  canVerdict: boolean;                    // le cœur accepte un verdict et aucun n'est en vol
  sending: (key: string) => boolean;      // `answer:<id>`, `message`
};

export type ExchangesVM = {
  x: ExchangesView | undefined;
  rows: ExchangeRow[];
  awaiting: boolean;                      // « à toi » : l'attente de la carte, moins celle de la seule conception
  notes: number;                          // les apartés de superviseur
  canVerdict: boolean;
  canPick: (a: ExchangeAskView, r: ExchangeRow) => boolean;
  design?: ExchangeAskView;               // la question de conception ouverte : le texte libre lui répond
  canReply: boolean;
  replySending: boolean;
  closed: boolean;
};

export function presentExchanges(f: ExchangesFacts): ExchangesVM {
  const design = designOf(f.x).open;
  return {
    x: f.x, rows: f.rows, awaiting: awaitsYou(f.x, f.rows), notes: f.rows.filter((r) => r.side === "aside").length, canVerdict: f.canVerdict,
    // Une option d'une question ouverte (hors demande de validation) : la commande `answer`.
    canPick: (a, r) => a.status === "open" && !r.closed.includes(a.id) && !a.validate && f.can.answer && !f.sending(`answer:${a.id}`),
    design,
    canReply: (design ? f.can.answer : f.can.message) && !f.closed,
    replySending: f.sending(design ? `answer:${design.id}` : "message"),
    closed: f.closed,
  };
}

// Le fil affiché : sans les apartés quand on les a masqués.
export const visibleRows = (rows: ExchangeRow[], showNotes: boolean): ExchangeRow[] => (showNotes ? rows : rows.filter((r) => r.side !== "aside"));

export const verdictWord = (v?: string): string | undefined =>
  ({ go: "Go", reframe: "Ajuster", close: "Rejeter", later: "Pas maintenant", validate: "Valider", refuse: "Refuser" } as Record<string, string>)[v ?? ""];

// Ce que fait une ligne, en toutes lettres.
export function rowLabel(r: ExchangeRow): string {
  switch (r.kind) {
    case "say": return E.say[r.say ?? "update"] ?? E.say.update!;
    case "armed": return E.armed;
    case "frame": return E.framed;
    case "ask": return r.asks[0]?.validate ? E.validate : E.ask;
    case "answer": return E.answerOf;
    case "phase": return E.phase;
    case "proof": return r.proof?.note ? E.note : E.proof;
    case "build": return E.build;
    case "ready": return E.ready;
    case "blocked": return E.blocked;
    case "note": return [E.noteOf, E.noteTopic[r.topic ?? ""]].filter(Boolean).join(" · ");
  }
}

// Le texte d'une ligne : celui du journal, ou pour une réponse le verdict, la question et ce qui a été dit.
export function rowText(r: ExchangeRow): string {
  if (r.kind !== "answer" || !r.answer) return r.text ?? "";
  return [verdictWord(r.answer.verdict), r.about?.label, r.answer.text].filter(Boolean).join(" · ");
}

export const rowWhen = (iso: string): string => new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
