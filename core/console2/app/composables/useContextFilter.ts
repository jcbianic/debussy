import type { Context } from "~/data/types";

// Contexte actif : filtre cartes, sessions et fils. « all » = aucun filtre. Mémorisé ; sans contextes, toujours « all ».
export function useContextFilter<C extends { id: string }>(contexts: Readonly<Ref<C[]>>) {
  const { has } = useGateway();
  const context = usePref<Context | "all">("debussy-context", "all", { key: "context", accept: (q) => (q === "all" || typeof q === "string" && contexts.value.some((c) => c.id === q) ? (q as Context | "all") : undefined) });
  if (!has("contexts") && context.value !== "all") context.value = "all";
  const inCtx = <T extends { context: Context }>(l: T[]) => (context.value === "all" ? l : l.filter((x) => x.context === context.value));
  const contextInfo = computed(() => contexts.value.find((c) => c.id === context.value));
  return { context, contextInfo, inCtx };
}
