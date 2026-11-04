// Le fil d'une carte orchestrée (`card-exchanges`, patch local n° 9) : les entrées de son journal, déjà dans l'ordre du fichier, mises en lignes
// d'affichage. Pur : rien n'est lu ni écrit ici ; les mots viennent du composant (L.card.exchanges).
import type { ExchangeAnswerView, ExchangeAskView, ExchangesView, ExchangeView } from "@contract";
import { proofUrl } from "./cardView.ts";

export type ExchangeProofRow = { name: string; src: string; kind: "image" | "video" | "text"; note: boolean; caption?: string };
export type ExchangeRow = {
  id: string;
  at: string;
  side: "left" | "right" | "center";   // l'orchestrateur à gauche, le Director à droite, le moteur au centre
  from: ExchangeView["from"];
  kind: ExchangeView["kind"];
  say?: ExchangeView["say"];
  title?: string;
  text?: string;
  asks: ExchangeAskView[];
  answer?: ExchangeAnswerView;
  about?: { text: string; label?: string };   // pour une réponse : la question posée et le libellé de l'option choisie
  proof?: ExchangeProofRow;
  closed: string[];   // les questions d'un cadrage restées sans réponse, que le Go a tranché (ou qu'un nouveau cadrage remplace) : aucun geste
  awaiting: boolean;   // ce qui attend le Director : une question ouverte, une demande de validation, un cadrage à trancher
};

const SIDE = { orchestrator: "left", director: "right", engine: "center" } as const;

export function rowsOf(x: ExchangesView | undefined, task: string): ExchangeRow[] {
  if (!x) return [];
  const asked = new Map<string, ExchangeAskView>();
  for (const e of x.entries) for (const a of [...(e.asks ?? []), ...(e.ask ? [e.ask] : [])]) asked.set(a.id, a);
  // Le cadrage à trancher : le dernier, tant que le journal attend le Director et qu'aucun Go, Ajuster ou Rejeter ne le suit.
  const lastFrame = x.entries.map((e, i) => (e.kind === "frame" ? i : -1)).filter((i) => i >= 0).pop() ?? -1;
  const decided = x.entries.some((e, i) => i > lastFrame && e.kind === "answer" && ["go", "reframe", "close"].includes(e.answer?.verdict ?? ""));
  return x.entries.flatMap((e, i): ExchangeRow[] => {
    const asks = e.asks ?? (e.ask ? [e.ask] : []);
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
    }];
  });
}

// Les questions encore ouvertes, validations comprises.
export const openAsks = (rows: ExchangeRow[]): ExchangeAskView[] => rows.flatMap((r) => r.asks.filter((a) => a.status === "open" && !r.closed.includes(a.id)));
// La zone de réponse libre : ouverte seulement si la carte attend le Director ET que la passerelle sait recevoir le geste (commit suivant).
export const canAnswer = (x: ExchangesView | undefined, served: boolean): boolean => !!x && x.awaiting && served;
