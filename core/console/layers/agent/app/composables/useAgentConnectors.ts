// read on demand, never polled
import { attachable, type ConnectorCatalogue } from "../utils/agentConnectors";

export function useAgentConnectors(agent: MaybeRefOrGetter<string>) {
  const id = computed(() => toValue(agent));
  const page = useAgent(id);
  const catalogue = useRead<ConnectorCatalogue | undefined>(...readOf(agentLibraryReads().connectors()), { lazy: true, server: false });
  const connectors = computed(() => page.data.value?.connectors ?? null);
  const name = computed(() => page.data.value?.agent.shown ?? "");
  const act = useAgentConnect(id, name, connectors, () => Promise.all([page.refresh(), catalogue.refresh()]));
  // Undefined while the agent's own page says that some may be attached and the catalogue, which describes them, is not read.
  const candidates = computed(() => { const some = connectors.value?.attachable ?? []; return some.length ? catalogue.data.value && attachable(catalogue.data.value, some) : []; });
  const tongue = useTongue();
  const unread = computed(() => (catalogue.error.value && !catalogue.data.value ? errorText(catalogue.error.value, tongue.value) : ""));
  const version = computed(() => page.data.value?.versions.find((v) => v.declared)?.number);
  return { connectors, name, version, candidates, unread, ...act };
}
