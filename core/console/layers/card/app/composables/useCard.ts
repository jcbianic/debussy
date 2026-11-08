// Une carte ouverte : sa lecture (relue en continu) et ses actes (changer son état, la supprimer). La page de détail ne parle à la
// passerelle que par ici.
export function useCard(id: Ref<string>) {
  const api = useCardsApi();
  const asyncData = useAsyncData(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const { busy, failure, run } = useAct();
  /** Rend true quand l'état est changé. */
  const setState = (to: string) => run(async () => { await api.setState(id.value, to); await refresh(); });
  /** Supprimée, la page mène là où on la voyait : son board, ou les cartes. */
  const remove = () => run(async () => { const home = data.value ? cardHome(data.value.card) : "/cards"; await api.remove(id.value); await navigateTo(home); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, error, busy, failure, setState, remove };
}
