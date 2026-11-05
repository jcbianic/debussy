// Les onglets de la page d'une carte : leurs groupes et le choix de l'onglet actif, sans Vue, sans route.
// La page (pages/board/tasks/[id].vue) dit quels onglets existent (`hasTab`, selon ce que le cœur sert) ; ce module dit
// comment ils se rangent, lequel s'ouvre par défaut pour une étape, et ce que veut dire un `?vue=`.
import { L } from "./labels.ts";

const T = L.card.tabs;
const G = L.card.groups;
// `pip` : l'étape dont la pastille teinte le groupe (vide : aucun). Échanges est le premier onglet de Cadrage : un groupe d'un seul onglet n'en est pas un.
export const CARD_GROUPS = [
  { name: G.framing, pip: "framing", tabs: [{ id: "echanges", label: T.echanges }, { id: "cadrage", label: T.cadrage }, { id: "pistes", label: T.pistes }, { id: "questions", label: T.questions }, { id: "prototype", label: T.prototype }] },
  { name: G.review, pip: "review", tabs: [{ id: "diff", label: T.diff }, { id: "tests", label: T.tests }, { id: "ecrans", label: T.ecrans }, { id: "metriques", label: T.metriques }] },
  { name: G.delivery, pip: "delivered", tabs: [{ id: "livraison", label: T.livraison }, { id: "livrables", label: T.livrables }, { id: "postmortem", label: T.postmortem }] },
  { name: G.observability, pip: "", tabs: [{ id: "dag", label: T.dag }, { id: "sessions", label: T.sessions }, { id: "orchestration", label: T.orchestration }, { id: "journal", label: T.journal }] },
] as const;

export type CardTabId = (typeof CARD_GROUPS)[number]["tabs"][number]["id"];
export type CardTabGroup = { name: string; pip: string; tabs: { id: CardTabId; label: string }[] };

// Les groupes dont au moins un onglet existe, réduits à ces onglets.
export const visibleGroups = (hasTab: (id: CardTabId) => boolean): CardTabGroup[] =>
  (CARD_GROUPS as unknown as CardTabGroup[]).map((g) => ({ ...g, tabs: g.tabs.filter((t) => hasTab(t.id)) })).filter((g) => g.tabs.length);

// Onglet par défaut d'une étape (clic sur l'étape, onglet initial de la page) : le premier de sa liste qui existe.
const PREFER: Record<string, CardTabId[]> = {
  framing: ["echanges", "cadrage"], "awaiting-verdict": ["echanges", "questions", "cadrage"], building: ["echanges", "dag", "sessions", "livraison", "journal"], "go-sent": ["echanges", "dag", "journal", "sessions"], validation: ["echanges", "ecrans", "diff", "tests", "metriques"],
  review: ["diff", "tests", "livraison", "sessions"], landing: ["postmortem", "livraison", "tests"], delivered: ["postmortem", "livraison", "tests"],
};

// `stopped` : la livraison de la carte est arrêtée à cette étape ; elle s'ouvre sur Livraison, où l'arrêt et sa cause se lisent.
export const defaultTabFor = (step: string, visibleIds: readonly string[], opts: { stopped?: boolean } = {}): CardTabId => {
  if (opts.stopped && visibleIds.includes("livraison")) return "livraison";
  return (PREFER[step] ?? ["sessions"]).find((t) => visibleIds.includes(t)) ?? "cadrage";
};

// Anciens noms de `?vue=` encore valables.
const ALIAS: Record<string, CardTabId> = { preuves: "tests" };

// L'onglet que demande `?vue=` s'il existe (alias compris), sinon le repli.
export const resolveTab = (vue: string, visibleIds: readonly string[], fallback: CardTabId): CardTabId => {
  const id = ALIAS[vue] ?? vue;
  return (visibleIds.find((x) => x === id) as CardTabId | undefined) ?? fallback;
};
