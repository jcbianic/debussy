import { needsHuman } from "~/utils/home";
import type { Card, Context, Step } from "~/data/types";

// Les deux boards : l'auto-amélioration (Self, toujours entier) et la production (Data, Tempo…, filtrée par le contexte), en colonnes
// par étape. Les cartes repliées en une ligne : choix par carte, sinon densité du board.
// Les deux boards ont la même forme (mêmes colonnes empilées, mêmes cartes) ; seules les étapes diffèrent : la production prend celles du
// workflow de son contexte (ses libellés), ou, sans contexte choisi, celles qu'emploie au moins un contexte de production. Un cœur qui ne
// sert pas les étapes d'un contexte : celles du snapshot, comme avant.
type Ctx = { id: string; steps?: Step[] };
export function useBoardColumns({ cards, steps, context, contexts }: { cards: Readonly<Ref<Card[]>>; steps: Readonly<Ref<Step[]>>; context: Readonly<Ref<Context | "all">>; contexts?: Readonly<Ref<Ctx[]>> }) {
  const selfCards = computed(() => cards.value.filter((c) => c.context === "self"));
  const prodCards = computed(() => cards.value.filter((c) => c.context !== "self" && (context.value === "all" || context.value === "self" || c.context === context.value)));
  const cardsOf = (kind: "self" | "production") => (kind === "self" ? selfCards.value : prodCards.value);
  const prodSteps = computed(() => {
    const prod = (contexts?.value ?? []).filter((c) => c.id !== "self" && c.steps);
    const chosen = prod.find((c) => c.id === context.value);
    if (chosen) return chosen.steps!;
    if (!prod.length) return steps.value;
    const used = new Set(prod.flatMap((c) => c.steps!.map((s) => s.id)));
    return steps.value.filter((s) => used.has(s.id));
  });
  const stepsFor = (kind: "self" | "production") => (kind === "self" ? steps.value : prodSteps.value);
  const columnsFor = (kind: "self" | "production") => stepsFor(kind).map((s) => ({ ...s, cards: cardsOf(kind).filter((c) => c.step === s.id) }));
  const needsYou = (l: Card[]) => l.filter(needsHuman).length;
  const pipeline = (kind: "self" | "production") => stepsFor(kind).filter((s) => s.id !== "delivered" && s.id !== "rejected").map((s) => ({ id: s.id, label: s.label, n: cardsOf(kind).filter((c) => c.step === s.id).length }));
  const waitingSelf = computed(() => needsYou(selfCards.value));
  const waitingProd = computed(() => needsYou(prodCards.value));
  const folded = useState<Record<string, boolean>>("folded-cards", () => ({}));
  const density = useState<"full" | "compact">("board-density", () => "full");
  return { selfCards, prodCards, columnsFor, pipeline, waitingSelf, waitingProd, folded, density };
}
