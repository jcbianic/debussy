// « Ajouter à un agent » for one server (ADR 0098), from the catalogue's row or the server's page: it reads the server's entry and the agents' names (the
// Library's own reads, by their keys), and ticking attaches the server to an agent, unticking detaches it, through the very act of the agent's own tab
// (`useAgentConnect`), so the file written is the same. An attach reads the agent first: its key says whether the strict dialog opens. After an act the
// catalogue, the agents and the server's page are read again.
import type { AgentConnectors, ConnectorCatalogue } from "../utils/agentConnectors";
import type { AgentListing } from "../utils/assignments";
import { LIBRARY_KEYS } from "../utils/library";

export function useAgentConnectorAdd(server: MaybeRefOrGetter<string>) {
  const api = useAssignmentsApi();
  const tongue = useTongue();
  const catalogue = useRead<ConnectorCatalogue>(LIBRARY_KEYS.connectors, () => api.connectors(), { lazy: true, server: false });
  const listing = useRead<AgentListing>(LIBRARY_KEYS.agents, () => api.agents(), { lazy: true, server: false });
  const entry = computed(() => catalogue.data.value?.entries.find((e) => e.server === toValue(server)) ?? null);
  const target = ref("");
  const name = ref("");
  const connectors = ref<AgentConnectors | null>(null);
  const act = useAgentConnect(target, name, connectors, async () => { await refreshNuxtData([LIBRARY_KEYS.connectors, LIBRARY_KEYS.agents, `library-connector-${toValue(server)}`]); });

  const named = (id: string) => ({ id, name: listing.data.value?.agents.find((a) => a.id === id)?.shown || id });
  async function toggle(id: string, on: boolean): Promise<boolean> {
    const agent = named(id);
    target.value = agent.id;
    name.value = agent.name;
    if (!on) return act.detach([toValue(server)]);
    try { connectors.value = (await api.agent(agent.id)).connectors; } catch (e) { act.failure.value = errorText(e, tongue.value); return false; }
    return act.attach([toValue(server)]);
  }
  return { ...act, entry, listing: listing.data, name, plan: computed(() => act.strict.value?.plan ?? null), attach: (id: string) => toggle(id, true), detach: (id: string) => toggle(id, false) };
}
