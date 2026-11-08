// La liste des cartes, relue en continu : les plus récentes d'abord (200 au plus pour l'instant). La barre latérale partage la même
// lecture (même clé) pour son badge.
export function useCardList() {
  const api = useCardsApi();
  const asyncData = useAsyncData("cards", () => api.list({ limit: 200 }));
  const { data, error, refresh } = asyncData;
  usePolling(refresh, { key: "cards" });
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, cards, total, error, refresh };
}
