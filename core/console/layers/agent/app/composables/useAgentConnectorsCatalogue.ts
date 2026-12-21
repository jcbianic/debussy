// read on demand, never polled
import { connectorMatch, seenMatch, type ConnectorCatalogue } from "../utils/agentConnectors";
import { LIBRARY_KEYS } from "../utils/library";
import type { AgentListing } from "../utils/assignments";
import type { LibraryFilter } from "../../../../app/utils/libraryFilter";

export function useAgentConnectorsCatalogue(filter: MaybeRefOrGetter<LibraryFilter>) {
  const api = useAssignmentsApi();
  const catalogue = useRead<ConnectorCatalogue>(LIBRARY_KEYS.connectors, () => api.connectors(), { lazy: true, server: false });
  const agents = useRead<AgentListing>(LIBRARY_KEYS.agents, () => api.agents(), { lazy: true, server: false });
  const shown = computed<ConnectorCatalogue | null>(() => {
    const c = catalogue.data.value;
    return c ? { ...c, entries: c.entries.filter((e) => connectorMatch(e, toValue(filter))), seen: c.seen.filter((s) => seenMatch(s, toValue(filter))) } : null;
  });
  const failure = computed(() => (catalogue.error.value && !catalogue.data.value ? errorText(catalogue.error.value, useTongue().value) : ""));
  return { whole: catalogue.data, shown, agents: agents.data, failure };
}
