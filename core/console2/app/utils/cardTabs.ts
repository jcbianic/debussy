// Les onglets de la page d'une carte : leurs groupes et le choix de l'onglet actif, sans Vue, sans route.
// La page (pages/board/tasks/[id].vue) dit quels onglets existent (`hasTab`, selon ce que le cœur sert) ; ce module dit
// comment ils se rangent, lequel s'ouvre par défaut pour une étape, et ce que veut dire un `?vue=`.
import type { ExchangesView } from "@contract";
import type { CardMode } from "./cardMode.ts";
import { awaitsYou, designOf, rowsOf } from "./exchanges.ts";
import { L } from "./labels.ts";

const T = L.card.tabs;
const G = L.card.groups;
// `pip` : l'étape dont la pastille teinte le groupe (vide : aucun). `collapsible` : le groupe est replié tant qu'on n'y est pas (mécanisme générique ; aucun groupe n'y recourt aujourd'hui, Observabilité reste toujours listée). Échanges est le premier onglet de Cadrage : un groupe d'un seul onglet n'en est pas un.
export const CARD_GROUPS = [
  { name: G.framing, pip: "framing", tabs: [{ id: "echanges", label: T.echanges }, { id: "cadrage", label: T.cadrage }, { id: "pistes", label: T.pistes }, { id: "questions", label: T.questions }, { id: "prototype", label: T.prototype }, { id: "conception", label: T.conception }] },
  { name: G.review, pip: "review", tabs: [{ id: "diff", label: T.diff }, { id: "tests", label: T.tests }, { id: "ecrans", label: T.ecrans }, { id: "metriques", label: T.metriques }] },
  { name: G.delivery, pip: "delivered", tabs: [{ id: "livraison", label: T.livraison }, { id: "livrables", label: T.livrables }, { id: "postmortem", label: T.postmortem }] },
  { name: G.observability, pip: "", tabs: [{ id: "dag", label: T.dag }, { id: "sessions", label: T.sessions }, { id: "orchestration", label: T.orchestration }, { id: "journal", label: T.journal }] },
] as const;

export type CardTabId = (typeof CARD_GROUPS)[number]["tabs"][number]["id"];
export type CardTabGroup = { name: string; pip: string; collapsible?: boolean; tabs: { id: CardTabId; label: string }[] };

// Les groupes dont au moins un onglet existe, réduits à ces onglets.
export const visibleGroups = (hasTab: (id: CardTabId) => boolean): CardTabGroup[] =>
  (CARD_GROUPS as unknown as CardTabGroup[]).map((g) => ({ ...g, tabs: g.tabs.filter((t) => hasTab(t.id)) })).filter((g) => g.tabs.length);

// Ce que le cœur sert pour une carte, réduit aux faits dont dépend l'existence des onglets : sans Vue, sans passerelle (la page les rassemble).
// Démo mock (`tabsFollowFeatures`) : la fiche complète est simulée, un onglet existe dès que la fonctionnalité l'est. Vrai cœur : un onglet n'existe que si le cœur a produit sa section.
export type TabFacts = {
  mode: CardMode;
  has: (feature: string) => boolean;     // la passerelle sert cette fonctionnalité
  can: { message: boolean; ask: boolean };
  exchanges: boolean;                    // le cœur sert `exchanges` (carte orchestrée)
  design: boolean;                       // le journal porte une question de conception
  pistes: boolean; questions: number; diff: boolean; metrics: boolean; postmortem: boolean; delivery: boolean;
  runs: number; thread: boolean; journal: number; coreJournal: boolean; graphNodes: number;
  proto: number; deliverables: number;
};

export function tabAvailable(id: CardTabId, f: TabFacts): boolean {
  switch (id) {
    // Le fil du journal et le DAG : seulement pour une carte orchestrée (le cœur ne sert `exchanges` que pour elle) ; jamais simulés.
    case "echanges": return f.has("card-exchanges") && f.exchanges;
    case "dag": return f.exchanges;
    case "cadrage": return true;
    case "pistes": return f.mode.tabsFollowFeatures ? f.has("card-pistes") : f.pistes;
    case "questions": return f.mode.tabsFollowFeatures ? f.has("card-questions") : f.questions > 0;
    // Le prototype et les livrables ne sont jamais simulés : seulement ce que le cœur sert.
    case "prototype": return f.has("card-proto") && f.proto > 0;
    case "livrables": return f.has("card-deliverables") && f.deliverables > 0;
    // La phase Conception (optionnelle) : une carte orchestrée dont le journal porte une question de conception.
    case "conception": return f.has("card-exchanges") && f.exchanges && f.design;
    case "diff": return f.mode.tabsFollowFeatures ? f.has("card-diff") : f.diff;
    case "tests": return f.runs > 0 || f.has("card-runs");
    case "ecrans": return f.has("card-visual");
    case "metriques": return f.mode.tabsFollowFeatures ? f.has("card-metrics") : f.metrics;
    // Démo : toujours l'onglet. Cœur : seulement pour une carte livrée (le cœur sert alors le post-mortem, « à écrire » ou « écrit »).
    case "postmortem": return f.mode.tabsFollowFeatures ? f.has("card-postmortem") : f.postmortem;
    case "livraison": return f.delivery;
    case "sessions": return f.graphNodes > 0;
    // Le fil n'existe qu'après le premier message humain : le cœur offre `message`, donc l'onglet sert à écrire le premier. Une carte orchestrée a Échanges à la place.
    case "orchestration": return f.exchanges ? false : f.mode.tabsFollowFeatures ? f.has("card-thread") : f.thread || f.can.message || f.can.ask;
    case "journal": return f.journal > 0 || f.coreJournal;
  }
}

// Onglet par défaut d'une étape (clic sur l'étape, onglet initial de la page) : le premier de sa liste qui existe.
// Avant le Go (cadrage, à trancher) Cadrage passe avant Échanges : c'est le cadrage que le Director vient lire et trancher.
const PREFER: Record<string, CardTabId[]> = {
  framing: ["cadrage", "echanges"], "awaiting-verdict": ["cadrage", "questions", "echanges"], building: ["echanges", "dag", "sessions", "livraison", "journal"], "go-sent": ["echanges", "dag", "journal", "sessions"], validation: ["echanges", "ecrans", "diff", "tests", "metriques"],
  review: ["diff", "tests", "livraison", "sessions"], delivering: ["postmortem", "livraison", "tests"], delivered: ["postmortem", "livraison", "tests"],
};

// `stopped` : la livraison de la carte est arrêtée à cette étape ; elle s'ouvre sur Livraison, où l'arrêt et sa cause se lisent.
// `design` : une question de conception est ouverte ; c'est elle que le Director vient trancher, l'onglet Conception passe avant la préférence de l'étape.
// `questions` : une question est ouverte ; l'onglet Questions passe avant la préférence de l'étape, après Conception.
// `proofs` : à l'étape Validation, l'onglet de preuve qui existe (Écrans si des captures sont déposées, sinon Tests) s'ouvre avant la préférence de l'étape, après Questions.
// Ordre : Livraison (arrêtée), Conception, Questions, preuves (Validation), puis la préférence de l'étape.
export const defaultTabFor = (step: string, visibleIds: readonly string[], opts: { stopped?: boolean; design?: boolean; questions?: boolean; proofs?: "ecrans" | "tests" } = {}): CardTabId => {
  if (opts.stopped && visibleIds.includes("livraison")) return "livraison";
  const prefer = [...(opts.design ? (["conception"] as const) : []), ...(opts.questions ? (["questions"] as const) : []), ...(opts.proofs && step === "validation" ? [opts.proofs] : []), ...(PREFER[step] ?? ["sessions"])];
  return prefer.find((t) => visibleIds.includes(t)) ?? "cadrage";
};

// La phase Conception d'une carte orchestrée (ses questions sont hors des lignes d'Échanges) : l'onglet existe dès qu'une question de conception
// a été posée (`present`, que la page recoupe avec `card-exchanges`) ; son nombre vaut 1 tant qu'une reste ouverte, avec son point « à toi » ;
// le point d'Échanges ignore l'attente de la seule conception (`awaitsYou`).
export const designTabs = (x: ExchangesView | undefined, task: string): { present: boolean; open: boolean; conception: { count: number; state: TabState }; echanges: TabState } => {
  const d = designOf(x);
  const open = !!d.open;
  const E = L.card.exchanges;
  return {
    present: d.asks.length > 0,
    open,
    conception: { count: open ? 1 : 0, state: { dot: open ? E.awaiting : undefined } },
    echanges: { dot: awaitsYou(x, rowsOf(x, task)) ? E.awaiting : undefined },
  };
};

// Anciens noms de `?vue=` encore valables.
const ALIAS: Record<string, CardTabId> = { preuves: "tests" };

// L'onglet que demande `?vue=` s'il existe (alias compris), sinon le repli.
export const resolveTab = (vue: string, visibleIds: readonly string[], fallback: CardTabId): CardTabId => {
  const id = ALIAS[vue] ?? vue;
  return (visibleIds.find((x) => x === id) as CardTabId | undefined) ?? fallback;
};

// Ouverture d'un groupe : un groupe repliable (`collapsible`, aucun aujourd'hui) est replié par défaut ; il s'ouvre si l'onglet actif y est (et se
// referme quand l'onglet en sort) ou après un clic explicite (`manual`, propre à la visite de la carte). Les autres, dont les quatre groupes de la carte, sont toujours ouverts.
export const groupOpen = (g: { collapsible?: boolean; tabs: readonly { id: string }[] }, activeId: string, manual: boolean): boolean =>
  !g.collapsible || manual || g.tabs.some((t) => t.id === activeId);

// L'en-tête d'un groupe repliable (`collapsible`) est inerte tant que l'onglet actif est dans le groupe : il reste ouvert quoi qu'on demande.
export const toggleLocked = (g: { collapsible?: boolean; tabs: readonly { id: string }[] }, activeId: string): boolean =>
  !!g.collapsible && g.tabs.some((t) => t.id === activeId);

// Les onglets joignables au clavier, dans l'ordre du rail : ceux d'un groupe repliable replié n'y sont pas (aucun aujourd'hui : tous y sont).
export const navTabs = (groups: readonly CardTabGroup[], activeId: string, manual: boolean): CardTabId[] =>
  groups.filter((g) => groupOpen(g, activeId, manual)).flatMap((g) => g.tabs.map((t) => t.id));

// Touche → indice visé parmi `n` onglets depuis `i` : flèches avec bouclage, Début, Fin ; toute autre touche : rien.
export const keyTarget = (key: string, i: number, n: number): number | undefined => {
  switch (key) {
    case "ArrowDown": case "ArrowRight": return (i + 1) % n;
    case "ArrowUp": case "ArrowLeft": return (i - 1 + n) % n;
    case "Home": return 0;
    case "End": return n - 1;
    default: return undefined;
  }
};

// Le résumé d'un groupe repliable replié : le nombre d'onglets VISIBLES, pas les déclarés.
export const groupSummary = (count: number): string => `${count} ${count === 1 ? "vue" : "vues"}`;

// Ce que le rail signale sur un onglet, hors nombre : brouillons de commentaire (`draft`, leur nombre), run en cours (`running`),
// dernier run en échec (`fail`), point à traiter (`dot`, son texte), alerte (`warn`, son texte). `countWarn` teinte le nombre, sans marque.
export type TabState = { draft?: number; running?: boolean; fail?: boolean; dot?: string; warn?: string; countWarn?: boolean };
export type TabMark = { kind: "draft" | "ring" | "fail" | "dot" | "warn"; label: string };

// Les marques d'un onglet dans l'ordre d'affichage, chacune avec son texte (alternative pour un lecteur d'écran, fin du titre).
// L'anneau « en cours » exclut l'échec : un run qui tourne dit plus que le précédent qui a échoué.
export const marksOf = (s: TabState): TabMark[] => {
  const M = L.card.marks;
  const out: TabMark[] = [];
  if (s.draft) out.push({ kind: "draft", label: M.draft(s.draft) });
  if (s.running) out.push({ kind: "ring", label: M.running });
  else if (s.fail) out.push({ kind: "fail", label: M.fail });
  if (s.dot) out.push({ kind: "dot", label: s.dot });
  if (s.warn) out.push({ kind: "warn", label: s.warn });
  return out;
};

// Le mot du nombre d'un onglet (« runs », « fichiers »…), au singulier pour 1 ; vide pour un onglet sans nombre.
export const unitFor = (id: CardTabId, count: number | string): string => {
  const u = (L.card.tabUnit as Record<string, [string, string]>)[id];
  return u ? u[Number(count) === 1 ? 0 : 1] : "";
};

// L'infobulle d'un onglet, qui dit aussi ce que ses signes et son nombre veulent dire : « Tests · 7 runs · en cours · dernier run en échec ».
// Sans nombre : le libellé, suivi des seules marques s'il y en a.
export const tabTitle = (label: string, count: number | string | undefined, unit: string, marks: readonly TabMark[]): string =>
  [label, count ? `${count}${unit ? ` ${unit}` : ""}` : "", ...marks.map((m) => m.label)].filter(Boolean).join(" · ");

// Le défilement horizontal de la bande d'onglets (mobile) qui montre l'onglet actif, au plus près (comme `scrollIntoView({ inline: "nearest" })`)
// mais sans jamais toucher à la page : `scrollIntoView` fait aussi défiler la fenêtre quand la bande est hors écran. `pad` : la marge gardée
// de chaque côté. Plus large que la bande : son début se montre d'abord.
export const stripScrollLeft = (scrollLeft: number, viewWidth: number, elLeft: number, elWidth: number, pad: number): number => {
  if (elLeft < scrollLeft + pad || elWidth > viewWidth - 2 * pad) return Math.max(0, elLeft - pad);
  if (elLeft + elWidth > scrollLeft + viewWidth - pad) return elLeft + elWidth - viewWidth + pad;
  return scrollLeft;
};
