// read on demand, only while its tab is shown (the use reads every session's stream), and again after each act
import type { SkillDetail } from "../utils/agentSkills";

export function useAgentSkills(id: Ref<string>, shown: Ref<boolean>, done: () => Promise<unknown> = async () => {}) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const tongue = useTongue();
  const readFailure = ref("");

  const reads = agentReads(api);
  const usage = useAgentShown(() => shown.value, () => reads.usage(id.value));
  const catalogue = useAgentShown(() => shown.value, () => reads.skills(id.value));
  const open = ref("");
  const detail = ref<SkillDetail | null>(null);

  const again = () => Promise.all([usage.refresh(), catalogue.refresh(), done()]);
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await again();
    return true;
  }

  async function explore(name: string): Promise<boolean> {
    open.value = name;
    detail.value = null;
    readFailure.value = "";
    failure.value = "";
    if (!name) return true;
    try {
      const read = await api.skill(name);
      if (open.value === name) detail.value = read;
      return true;
    } catch (e) {
      if (open.value === name) readFailure.value = errorText(e, tongue.value);
      return false;
    }
  }

  return {
    ready: Promise.all([usage.ready, catalogue.ready]),
    usage: usage.data, catalogue: catalogue.data, open, detail, busy, failure, readFailure, explore,
    install: (names: string[]) => act(() => api.edit(id.value, { install: names })),
    unlock: (name: string) => act(() => api.unlockSkill(name)),
    uninstall: (names: string[]) => act(() => api.edit(id.value, { uninstall: names })),
  };
}
