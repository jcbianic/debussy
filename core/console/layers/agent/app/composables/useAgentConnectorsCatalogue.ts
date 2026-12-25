// read on demand, never polled
import { connectorMatch, seenMatch, type ConnectorCatalogue } from "../utils/agentConnectors";
import type { AgentListing } from "../utils/assignments";
import type { LibraryFilter } from "../../../../app/utils/libraryFilter";

export function useAgentConnectorsCatalogue(filter: MaybeRefOrGetter<LibraryFilter>) {
  const read = agentLibraryReads();
  const catalogue = useRead<ConnectorCatalogue | undefined>(...readOf(read.connectors()), { lazy: true });
  const agents = useRead<AgentListing | undefined>(...readOf(read.agents()), { lazy: true, server: false });
  const shown = computed<ConnectorCatalogue | null>(() => {
    const c = catalogue.data.value;
    return c ? { ...c, entries: c.entries.filter((e) => connectorMatch(e, toValue(filter))), seen: c.seen.filter((s) => seenMatch(s, toValue(filter))) } : null;
  });
  const refused = computed(() => !!catalogue.error.value && !catalogue.data.value);   // why, the Library's bar says it: the layout holds this very read
  return { whole: catalogue.data, shown, agents: agents.data, refused };
}
