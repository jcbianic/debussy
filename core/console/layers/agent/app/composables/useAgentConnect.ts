// the strict dialog (`strict`) writes only on `confirmStrict`; the page's reads are redone only when an act went through
import type { AgentConnectors, StrictPlan } from "../utils/agentConnectors";
import type { AgentEdit } from "../utils/assignments";

export type StrictAsk = { asked: string[]; picked: string[]; plan: StrictPlan };

export function useAgentConnect(id: Ref<string>, name: Ref<string>, connectors: Ref<AgentConnectors | null | undefined>, done: () => Promise<unknown> = async () => {}) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const { said: say } = useNotify();
  const { t } = useI18n();
  const tongue = useTongue();
  const strict = ref<StrictAsk | null>(null);

  async function write(body: AgentEdit, title: string, undo?: AgentEdit): Promise<boolean> {
    const target = id.value; // the Annuler may be clicked once another agent is looked at
    if (!(await run(() => api.edit(target, body)))) return false;
    const slot = `agent:${target}`;
    const back = undo && (async () => { if (await run(() => api.edit(target, undo))) { say(t("agent.connector.act.undone"), { slot }); await done(); } });
    say(title, { slot, action: back && { label: t("agent.connector.act.undo"), onClick: back } });
    await done();
    return true;
  }
  const who = () => name.value || id.value;
  const said = (attached: boolean, servers: string[]) => {
    const p = { server: servers.join(", "), agent: who() };
    return attached ? t("agent.connector.act.attached", p) : t("agent.connector.act.detached", p);
  };

  async function planFor(keep: string[]): Promise<StrictPlan | null> {
    try { return await api.strictPlan(id.value, keep); } catch (e) { failure.value = errorText(e, tongue.value); return null; }
  }
  async function pick(picked: string[]): Promise<void> {
    if (!strict.value) return;
    const plan = await planFor(picked);
    if (plan && strict.value) strict.value = { ...strict.value, picked, plan };
  }

  async function openStrict(empty: boolean): Promise<void> {
    const picked = empty ? [] : (connectors.value?.strict?.keeps ?? []).filter((k) => k.called).map((k) => k.server);
    const plan = await planFor(picked);
    if (!plan) return;
    strict.value = { asked: [], picked, plan };
    failure.value = "";
  }
  const held = () => connectors.value?.declared ?? [];
  const toAccount = () => write({ account: true }, t("agent.connector.act.toAccount", { agent: who() }), { strict: true, connect: held() });
  const toNone = () => write({ disconnect: held() }, t("agent.connector.act.toNone", { agent: who() }), { connect: held() });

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
    const title = picked.length ? said(true, picked) : t("agent.connector.act.toNone", { agent: who() });
    if (!(await write({ connect: picked, strict: true }, title, { account: true }))) return false;
    strict.value = null;
    return true;
  }
  const cancelStrict = () => { strict.value = null; failure.value = ""; };

  return { strict, busy, failure, attach, detach, pick, confirmStrict, cancelStrict, openStrict, toAccount, toNone };
}
