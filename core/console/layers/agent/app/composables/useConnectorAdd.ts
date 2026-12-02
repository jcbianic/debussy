// « Ajouter à un agent » for one server (ADR 0098), from the catalogue's row or the server's page: ticking attaches the server to an agent, unticking detaches
// it, through the very act of the agent's own tab (`useAgentConnect`), so the file written is the same. An attach reads the agent first: its key says
// whether the strict dialog opens. After an act the catalogue, the agents and the server's page are read again.
import type { AgentConnectors } from "../utils/agentConnectors";
import { LIBRARY_KEYS } from "../utils/library";

export function useConnectorAdd(server: MaybeRefOrGetter<string>) {
  const api = useAssignmentsApi();
  const tongue = useTongue();
  const target = ref("");
  const name = ref("");
  const connectors = ref<AgentConnectors | null>(null);
  const act = useAgentConnect(target, name, connectors, async () => { await refreshNuxtData([LIBRARY_KEYS.connectors, LIBRARY_KEYS.agents, `library-connector-${toValue(server)}`]); });

  async function toggle(agent: { id: string; name: string }, on: boolean): Promise<boolean> {
    target.value = agent.id;
    name.value = agent.name;
    if (!on) return act.detach([toValue(server)]);
    try { connectors.value = (await api.agent(agent.id)).connectors; } catch (e) { act.failure.value = errorText(e, tongue.value); return false; }
    return act.attach([toValue(server)]);
  }
  const plan = computed(() => connectors.value?.strict ?? null);
  return { ...act, name, plan, attach: (agent: { id: string; name: string }) => toggle(agent, true), detach: (agent: { id: string; name: string }) => toggle(agent, false) };
}
