import type { Context } from "~/data/types";

// Contexte actif : filtre cartes, sessions et fils. « all » = aucun filtre. Mémorisé ; sans contextes, toujours « all ».
export function useContextFilter<C extends { id: string }>(contexts: Readonly<Ref<C[]>>) {
  const { has } = useGateway();
  const context = useCookie<Context | "all">("debussy-context", { default: () => "all", maxAge: 60 * 60 * 24 * 365 });
  const q = useRoute().query.context;
  if (q === "all" || typeof q === "string" && contexts.value.some((c) => c.id === q)) context.value = q as Context | "all";
  if (!has("contexts") && context.value !== "all") context.value = "all";
  const inCtx = <T extends { context: Context }>(l: T[]) => (context.value === "all" ? l : l.filter((x) => x.context === context.value));
  const contextInfo = computed(() => contexts.value.find((c) => c.id === context.value));
  return { context, contextInfo, inCtx };
}
