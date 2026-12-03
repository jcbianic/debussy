// The Library's view Connectors (ADR 0098): the catalogue of the instance's connectors, and the agents it names its uses by. Both are the layout's reads
// (once on each arrival on a view of the Library, by their keys); the region takes them by key and reads them itself when it is shown alone. Never
// polled: `mcp.toml` and `.env.local` are files. The term of the Library's bar narrows the rows; the head counts the whole.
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
