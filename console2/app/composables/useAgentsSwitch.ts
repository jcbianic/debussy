import type { Receipt } from "@contract";

// Interrupteur d'arrêt des agents : global, puis par contexte. Démo : état local simulé. Cœur : l'état vient de `snapshot.agents`
// (relu du journal), jamais d'un état local : pendant l'envoi il est « en cours » (`agentsBusy`), puis le snapshot dit la vérité,
// même si le cœur a refusé.
export function useAgentsSwitch() {
  const gw = useGateway();
  const snap = gw.snapshot;
  const has = gw.has;

  const localOn = useState("agents-on", () => true);
  const localSince = useState<string | null>("agents-off-since", () => null);
  const agentsBusy = useState("agents-busy", () => false);
  const agentsOn = computed(() => (gw.live.value ? snap.value?.agents?.state !== "suspended" : localOn.value));
  const agentsOffSince = computed(() => (gw.live.value ? clock(snap.value?.agents?.since) : localSince.value));
  const agentsReason = computed(() => (gw.live.value ? snap.value?.agents?.reason : undefined));
  // Offert seulement si le cœur l'annonce (`agents` dans `capabilities`) ; la démo le simule.
  const agentsSwitch = computed(() => has("agents-switch") && (!gw.live.value || gw.can("agents")));
  async function setAgents(on: boolean, reason?: string): Promise<Receipt | undefined> {
    if (!gw.live.value) {
      localOn.value = on;
      localSince.value = on ? null : new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
      return undefined;
    }
    if (agentsBusy.value) return undefined;
    agentsBusy.value = true;
    try {
      const receipt = await gw.send({ kind: "agents", state: on ? "active" : "suspended", ...(!on && reason?.trim() ? { reason: reason.trim() } : {}) });
      // L'état affiché est celui du cœur : on le relit tout de suite, sans attendre le flux.
      await gw.refresh();
      return receipt;
    } finally {
      agentsBusy.value = false;
    }
  }
  // Interrupteur par contexte (`self` compris), à côté du global. Un contexte est à l'arrêt par son propre état (`ownOff`) ; il l'est aussi
  // quand l'instance l'est (`off`), mais on ne le relance alors qu'en relançant l'instance. Démo : état local simulé.
  const localContextOff = useState<Record<string, boolean>>("agents-context-off", () => ({}));
  const contextBusy = useState<Record<string, boolean>>("agents-context-busy", () => ({}));
  const contextAgents = (id: string) => {
    const ownOff = gw.live.value ? snap.value?.agents?.contexts?.[id]?.state === "suspended" : localContextOff.value[id] === true;
    return { ownOff, off: ownOff || !agentsOn.value, busy: contextBusy.value[id] === true };
  };
  async function setContextAgents(id: string, on: boolean, reason?: string): Promise<Receipt | undefined> {
    if (!gw.live.value) {
      localContextOff.value = { ...localContextOff.value, [id]: !on };
      return undefined;
    }
    if (contextBusy.value[id]) return undefined;
    contextBusy.value = { ...contextBusy.value, [id]: true };
    try {
      const receipt = await gw.send({ kind: "agents", state: on ? "active" : "suspended", context: id, ...(!on && reason?.trim() ? { reason: reason.trim() } : {}) });
      await gw.refresh();
      return receipt;
    } finally {
      contextBusy.value = { ...contextBusy.value, [id]: false };
    }
  }
  return { agentsOn, agentsOffSince, agentsReason, agentsBusy, agentsSwitch, setAgents, contextAgents, setContextAgents };
}
