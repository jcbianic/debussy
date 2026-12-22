// read on demand, never polled
import { attachable, type ConnectorCatalogue } from "../utils/agentConnectors";
import { LIBRARY_KEYS } from "../utils/library";

export function useAgentConnectors(agent: MaybeRefOrGetter<string>) {
  const api = useAssignmentsApi();
  const id = computed(() => toValue(agent));
  const page = useAgent(id);
  const catalogue = useRead<ConnectorCatalogue>(LIBRARY_KEYS.connectors, () => api.connectors(), { lazy: true, server: false });
  const connectors = computed(() => page.data.value?.connectors ?? null);
  const name = computed(() => page.data.value?.agent.name || id.value);
  const act = useAgentConnect(id, name, connectors, () => Promise.all([page.refresh(), catalogue.refresh()]));
  const candidates = computed(() => (catalogue.data.value && connectors.value ? attachable(catalogue.data.value, connectors.value.attachable) : []));
  const version = computed(() => page.data.value?.versions.find((v) => v.declared)?.number);
  return { connectors, name, version, candidates, ...act };
}
