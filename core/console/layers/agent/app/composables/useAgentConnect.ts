// The act of attaching and detaching an agent's MCP servers (ADR 0098), from its Connectors tab: one `PATCH` of the agent (`connect`, `disconnect`, `strict`,
// `account`), whose effect comes at its next mission. On an agent with no key, an attach is not made: it opens the strict dialog (`strict`, what is asked
// and what is ticked) and writes only on `confirmStrict`. Each act says so in a toast; only the passage to strict has an « Annuler », the key removed (the way back to the account's connectors). A refusal of the brick stays in `failure`; the page's reads are done again only when an act went through.
import type { AgentConnectors, StrictPlan } from "../utils/agentConnectors";
import type { AgentEdit } from "../utils/assignments";

export type StrictAsk = { asked: string[]; picked: string[]; plan: StrictPlan };

export function useAgentConnect(id: Ref<string>, name: Ref<string>, connectors: Ref<AgentConnectors | null | undefined>, done: () => Promise<unknown> = async () => {}) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const toast = useToast();
  const { t } = useI18n();
  const tongue = useTongue();
  const strict = ref<StrictAsk | null>(null);

  async function write(body: AgentEdit, title: string, undo?: AgentEdit): Promise<boolean> {
    if (!(await run(() => api.edit(id.value, body)))) return false;
    toast.add({ title, ...(undo ? { actions: [{ label: t("agent.connector.act.undo"), onClick: async () => { if (await run(() => api.edit(id.value, undo))) await done(); } }] } : {}) });
    await done();
    return true;
  }
  const who = () => name.value || id.value;
  const said = (attached: boolean, servers: string[]) => {
    const p = { server: servers.join(", "), agent: who() };
    return attached ? t("agent.connector.act.attached", p) : t("agent.connector.act.detached", p);
  };

  /** The brick's plan of the passage to strict for a key naming `keep`; none (and `failure` said) when it cannot be read. */
  async function planFor(keep: string[]): Promise<StrictPlan | null> {
    try { return await api.strictPlan(id.value, keep); } catch (e) { failure.value = errorText(e, tongue.value); return null; }
  }
  /** Ticks or unticks servers of the key the dialog would write: the brick draws its plan again. */
  async function pick(picked: string[]): Promise<void> {
    if (!strict.value) return;
    const plan = await planFor(picked);
    if (plan && strict.value) strict.value = { ...strict.value, picked, plan };
  }

  /** Attaches `servers`; false when nothing was written (the strict dialog is open, or the brick refused). */
  async function attach(servers: string[]): Promise<boolean> {
    const c = connectors.value;
    if (c?.mode === "account") {
      const picked = [...new Set([...servers, ...(c.strict?.keeps ?? []).filter((k) => k.called).map((k) => k.server)])];
      const plan = await planFor(picked);
      if (!plan) return false;
      strict.value = { asked: servers, picked, plan };
      failure.value = "";
      return false;
    }
    return write({ connect: servers }, said(true, servers));
  }
  const detach = (servers: string[]) => write({ disconnect: servers }, said(false, servers));
  async function confirmStrict(): Promise<boolean> {
    if (!strict.value) return false;
    const { picked } = strict.value;
    if (!(await write({ connect: picked, strict: true }, said(true, picked), { account: true }))) return false;
    strict.value = null;
    return true;
  }
  const cancelStrict = () => { strict.value = null; failure.value = ""; };

  return { strict, busy, failure, attach, detach, pick, confirmStrict, cancelStrict };
}
