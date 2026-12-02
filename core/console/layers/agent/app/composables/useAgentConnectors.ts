// An agent's Connectors tab (ADR 0098, card 307): its connectors, read from the key the page reads (`agent-<id>`: one request for both, ADR 0104 D1), the
// instance's catalogue for the servers it could attach, and the act (`useAgentConnect`), after which both are read again. Never polled: `mcp.toml` is a file.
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
  const candidates = computed(() => (catalogue.data.value && connectors.value ? attachable(catalogue.data.value, connectors.value.declared) : []));
  return { connectors, name, candidates, ...act };
}
