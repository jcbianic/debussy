// A server's page (ADR 0098): its entry and its definition, and the agents it names its uses by. Read when the page is shown (`mcp.toml` and `.env.local`
// are files), never polled. A name no one knows is `missing` (the gateway's 404), not a failure.
import type { ConnectorPage } from "../utils/agentConnectors";
import type { AgentListing } from "../utils/assignments";
import { LIBRARY_KEYS } from "../utils/library";

export function useAgentConnector(name: MaybeRefOrGetter<string>) {
  const api = useAssignmentsApi();
  const page = useRead<ConnectorPage>(() => `library-connector-${toValue(name)}`, () => api.connector(toValue(name)), { lazy: true, server: false, watch: [() => toValue(name)] });
  const agents = useRead<AgentListing>(LIBRARY_KEYS.agents, () => api.agents(), { lazy: true, server: false });
  const missing = computed(() => !page.data.value && isNotFound(page.error.value));
  const failure = computed(() => (page.error.value && !page.data.value && !missing.value ? errorText(page.error.value, useTongue().value) : ""));
  return { page: page.data, agents: agents.data, missing, failure };
}
