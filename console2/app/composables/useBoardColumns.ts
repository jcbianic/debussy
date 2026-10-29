import { needsHuman } from "~/utils/home";
import type { Card, Context, Step } from "~/data/types";

// Les deux boards : l'auto-amélioration (Self, toujours entier) et la production (Data, Tempo…, filtrée par le contexte), en colonnes
// par étape. Les cartes repliées en une ligne : choix par carte, sinon densité du board.
export function useBoardColumns({ cards, steps, context }: { cards: Readonly<Ref<Card[]>>; steps: Readonly<Ref<Step[]>>; context: Readonly<Ref<Context | "all">> }) {
  const selfCards = computed(() => cards.value.filter((c) => c.context === "self"));
  const prodCards = computed(() => cards.value.filter((c) => c.context !== "self" && (context.value === "all" || context.value === "self" || c.context === context.value)));
  const cardsOf = (kind: "self" | "production") => (kind === "self" ? selfCards.value : prodCards.value);
  const columnsFor = (kind: "self" | "production") => steps.value.map((s) => ({ ...s, cards: cardsOf(kind).filter((c) => c.step === s.id) }));
  const needsYou = (l: Card[]) => l.filter(needsHuman).length;
  const pipeline = (kind: "self" | "production") => steps.value.filter((s) => s.id !== "delivered" && s.id !== "rejected").map((s) => ({ id: s.id, label: s.label, n: cardsOf(kind).filter((c) => c.step === s.id).length }));
  const waitingSelf = computed(() => needsYou(selfCards.value));
  const waitingProd = computed(() => needsYou(prodCards.value));
  const folded = useState<Record<string, boolean>>("folded-cards", () => ({}));
  const density = useState<"full" | "compact">("board-density", () => "full");
  return { selfCards, prodCards, columnsFor, pipeline, waitingSelf, waitingProd, folded, density };
}
