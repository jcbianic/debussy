// An open card: its read (read again and again) and its acts (change its state or its type, archive it). The detail page speaks to the
// gateway only through here.
export function useCard(id: Ref<string>) {
  const api = useCardsApi();
  const asyncData = useAsyncData(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const { busy, failure, run } = useAct();
  /** Returns true when the state is changed. */
  const setState = (to: string) => run(async () => { await api.setState(id.value, to); await refresh(); });
  /** Returns true when the type is changed; otherwise the board's refusal is in `failure`. */
  const setType = (to: string) => run(async () => { await api.setType(id.value, to); await refresh(); });
  /** Archived, the page leads back to where the card is seen: its board, or the cards. */
  const archive = () => run(async () => { const home = data.value ? cardHome(data.value.card) : "/cards"; await api.archive(id.value); await navigateTo(home); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, error, busy, failure, setState, setType, archive };
}
