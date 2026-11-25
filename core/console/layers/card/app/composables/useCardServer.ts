// A card's server (ADR 0097) as the artifact's page reads and drives it: its state read now (a read of its own, `outside`: the gateway looks
// at a file, a process and a port, which nothing says moved), every 2 s while it starts and every 15 s while it runs, and not at all when it
// is off or failed: the console rests. `start` and `stop` are the Director's acts; the answer is shown at once, and a refusal's why is kept.
import type { CardServerState } from "../utils/cards";

/** `shown`: whether the page is a server's (nothing is read otherwise). */
export function useCardServer(id: () => string, type: () => string, shown: () => boolean) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const held: { data?: Ref<CardServerState | null | undefined> } = {};
  const asyncData = useAsyncData(
    () => `card-server-${id()}-${type()}`,
    async () => (shown() ? keepSame(held.data?.value, await api.server(id(), type())) : null),
    { watch: [id, type, shown], lazy: true, server: false },
  );
  const { data, refresh } = asyncData;
  held.data = data as Ref<CardServerState | null | undefined>;
  const period = () => cardServerPeriod(data.value?.state);
  usePolling(refresh, { key: () => `card-server-${id()}-${type()}:starting`, ms: 2000, during: () => shown() && period() === 2000, outside: true });
  usePolling(refresh, { key: () => `card-server-${id()}-${type()}:up`, ms: 15000, during: () => shown() && period() === 15000, outside: true });
  const start = () => run(async () => { data.value = await api.serve(id(), type()); });
  const stop = () => run(async () => { data.value = await api.stopServer(id(), type()); });
  return { server: computed(() => data.value ?? null), busy, failure, start, stop, refresh };
}
