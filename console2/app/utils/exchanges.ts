// Le fil d'une carte orchestrée (`card-exchanges`, patch local n° 9) : les entrées de son journal, déjà dans l'ordre du fichier, mises en lignes
// d'affichage. Pur : rien n'est lu ni écrit ici ; les mots viennent du composant (L.card.exchanges).
import type { ExchangeAnswerView, ExchangeAskView, ExchangesView, ExchangeView } from "@contract";
import { proofUrl } from "./cardView.ts";

export type ExchangeProofRow = { name: string; src: string; kind: "image" | "video" | "text"; note: boolean; caption?: string };
export type ExchangeRow = {
  id: string;
  at: string;
  side: "left" | "right" | "center" | "aside";   // l'orchestrateur à gauche, le Director à droite, le moteur au centre, un superviseur en aparté
  from: ExchangeView["from"];
  kind: ExchangeView["kind"];
  say?: ExchangeView["say"];
  title?: string;
  text?: string;
  asks: ExchangeAskView[];
  answer?: ExchangeAnswerView;
  about?: { text: string; label?: string };   // pour une réponse : la question posée et le libellé de l'option choisie
  proof?: ExchangeProofRow;
  topic?: ExchangeView["topic"];   // la note d'un superviseur : flag, diagnosis, act, escalated
  by?: string;                     // et qui la signe
  closed: string[];   // les questions d'un cadrage restées sans réponse, que le Go a tranché (ou qu'un nouveau cadrage remplace) : aucun geste
  awaiting: boolean;   // ce qui attend le Director : une question ouverte, une demande de validation, un cadrage à trancher
};

// La note d'un superviseur de carte (`taskmaster`, SUP-6) : un aparté, un avis, jamais une réponse ni ce qui attend le Director.
const SIDE = { orchestrator: "left", director: "right", engine: "center", taskmaster: "aside" } as const;

const asksOf = (e: ExchangeView): ExchangeAskView[] => e.asks ?? (e.ask ? [e.ask] : []);
const designAsksOf = (x: ExchangesView): ExchangeAskView[] => x.entries.flatMap(asksOf).filter((a) => a.topic === "conception");

export function rowsOf(x: ExchangesView | undefined, task: string): ExchangeRow[] {
  if (!x) return [];
  const asked = new Map<string, ExchangeAskView>();
  for (const e of x.entries) for (const a of [...(e.asks ?? []), ...(e.ask ? [e.ask] : [])]) asked.set(a.id, a);
  // Le cadrage à trancher : le dernier, tant que le journal attend le Director et qu'aucun Go, Ajuster ou Rejeter ne le suit.
  // La phase Conception (LOCAL-PATCHES n° 12) a son propre onglet : ni sa question, ni sa réponse, ni son écran n'entrent dans Échanges.
  const designIds = new Set(designAsksOf(x).map((a) => a.id));
  const lastFrame = x.entries.map((e, i) => (e.kind === "frame" ? i : -1)).filter((i) => i >= 0).pop() ?? -1;
  const decided = x.entries.some((e, i) => i > lastFrame && e.kind === "answer" && ["go", "reframe", "close"].includes(e.answer?.verdict ?? ""));
  return x.entries.flatMap((e, i): ExchangeRow[] => {
    const asks = e.asks ?? (e.ask ? [e.ask] : []);
    if ((asks.length > 0 && asks.every((a) => a.topic === "conception")) || e.proof?.topic === "conception" || (e.answer?.question && designIds.has(e.answer.question))) return [];
    let proof: ExchangeProofRow | undefined;
    if (e.proof) {
      const src = proofUrl(e.proof.url, task);
      if (!src) return [];   // une URL hors de la route `artifact` de la carte n'est jamais affichée
      proof = { name: e.proof.name, src, kind: e.proof.kind, note: e.proof.note, ...(e.proof.caption ? { caption: e.proof.caption } : {}) };
    }
    let about: ExchangeRow["about"];
    const q = e.answer?.question ? asked.get(e.answer.question) : undefined;
    if (q) about = { text: q.text, ...(e.answer?.optionId ? { label: q.options.find((o) => o.id === e.answer!.optionId)?.label } : {}) };
    // Les questions d'un cadrage que le Go (ou un Ajuster, un Rejeter) a tranché, ou qu'un cadrage plus récent remplace, ne se répondent plus.
    const closed = e.kind === "frame" && (decided || i < lastFrame) ? asks.filter((a) => a.status === "open").map((a) => a.id) : [];
    const awaiting = asks.some((a) => a.status === "open" && !closed.includes(a.id)) || (e.kind === "frame" && i === lastFrame && x.awaiting && !decided);
    return [{
      id: e.id, at: e.at, side: SIDE[e.from], from: e.from, kind: e.kind,
      ...(e.say ? { say: e.say } : {}), ...(e.title ? { title: e.title } : {}),
      ...(e.text ? { text: e.text } : e.label ? { text: e.label } : {}),
      asks, closed, ...(e.answer ? { answer: e.answer } : {}), ...(about ? { about } : {}), ...(proof ? { proof } : {}), awaiting,
      ...(e.topic ? { topic: e.topic } : {}), ...(e.by ? { by: e.by } : {}),
    }];
  });
}

// Les questions encore ouvertes, validations comprises.
export const openAsks = (rows: ExchangeRow[]): ExchangeAskView[] => rows.flatMap((r) => r.asks.filter((a) => a.status === "open" && !r.closed.includes(a.id)));
// La zone de réponse libre : ouverte seulement si la carte attend le Director ET que la passerelle sait recevoir le geste (commit suivant).
export const canAnswer = (x: ExchangesView | undefined, served: boolean): boolean => !!x && x.awaiting && served;

// Ce qui attend le Director dans Échanges : l'attente de la carte, moins celle de la seule conception (sa question ouverte s'allume dans son onglet).
export const awaitsYou = (x: ExchangesView | undefined, rows: ExchangeRow[]): boolean =>
  !!x && x.awaiting && (rows.some((r) => r.awaiting) || !designAsksOf(x).some((a) => a.status === "open"));

// La conception d'une carte : ses questions de conception, la plus ancienne d'abord, chacune avec ses réponses, et celle qui reste ouverte.
export type DesignAsk = { ask: ExchangeAskView; answers: ExchangeAnswerView[] };
export function designOf(x: ExchangesView | undefined): { asks: DesignAsk[]; open: ExchangeAskView | undefined } {
  if (!x) return { asks: [], open: undefined };
  const byId = new Map<string, ExchangeAskView>();
  for (const a of designAsksOf(x)) byId.set(a.id, a);
  const asks = [...byId.values()].map((ask) => {
    const said = x.entries.flatMap((e) => (e.answer?.question === ask.id ? [e.answer] : []));
    return { ask, answers: said.length ? said : ask.answer ? [ask.answer] : [] };
  });
  return { asks, open: asks.map((d) => d.ask).filter((a) => a.status === "open").pop() };
}

// Où va le texte libre : la question de conception ouverte, s'il y en a une (commande `answer`, qui la ferme), sinon nulle part (c'est un message).
export const replyTarget = (x: ExchangesView | undefined): string | undefined => designOf(x).open?.id;
