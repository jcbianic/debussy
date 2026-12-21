// Read in its own read (`outside`: the gateway looks at a file, a process and a port, which nothing says moved) every 2 s while it starts and every 15 s while it runs, and not at all when it is off or failed: the console rests. `url` is where the Director's tab reaches it (the other host than the console's, ADR 0097 D5).
import type { CardLiveServer, CardServerState } from "../utils/cards";

export function useCardServer(id: () => string, type: () => string) {
  const { t } = useI18n();
  const toast = useToast();
  const host = useRequestURL().hostname;
  const api = useCardsApi();
  const { busy, failure: refusal, run } = useAct();
  const held: { data?: Ref<CardServerState | null | undefined> } = {};
  const asyncData = useRead(
    () => `card-server-${id()}-${type()}`,
    async () => keepSame(held.data?.value, await api.server(id(), type())),
    { watch: [id, type], lazy: true, server: false },
  );
  const { data, refresh } = asyncData;
  held.data = data as Ref<CardServerState | null | undefined>;
  const period = () => cardServerPeriod(data.value?.state);
  usePolling(refresh, { key: () => `card-server-${id()}-${type()}:starting`, ms: 2000, during: () => period() === 2000, outside: true });
  usePolling(refresh, { key: () => `card-server-${id()}-${type()}:up`, ms: 15000, during: () => period() === 15000, outside: true });
  /** Once a launch was refused at the ceiling (`SERVERS`): empty otherwise. Nothing relaunches by itself. */
  const full = ref<CardLiveServer[]>([]);
  /** What a refusal says, but at the ceiling: the list of servers above says it, a raw error beside it would say it twice. */
  const failure = computed(() => (full.value.length ? "" : refusal.value));
  const refused = (e: unknown) => (e as { data?: { code?: string } } | null)?.data?.code === "SERVERS";
  const start = () => run(async () => {
    try { data.value = await api.serve(id(), type()); full.value = []; } catch (e) {
      if (refused(e)) full.value = (await api.servers()).servers;
      throw e;
    }
  });
  const stop = () => run(async () => { data.value = await api.stopServer(id(), type()); });
  const stopOther = (card: number, kind: string) => run(async () => { await api.stopServer(String(card), kind); full.value = (await api.servers()).servers; });
  const url = computed(() => (data.value?.port ? cardServerUrl(host, data.value.port, data.value.path) : ""));
  const copy = async (text: string) => { toast.add((await copyText(text)) ? { title: t("card.server.copied") } : { title: t("card.server.copyFailed"), color: "error" }); };
  return { server: computed(() => data.value ?? null), url, copy, busy, failure, full, start, stop, stopOther, refresh };
}
