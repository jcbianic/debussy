import type { AgentListing } from "../utils/assignments";
import type { SkillDetail } from "../utils/agentSkills";

export function useSkill(name: Ref<string>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const detail = useRead<SkillDetail>(() => `skill-${name.value}`, () => api.skill(name.value), { server: false, lazy: true, watch: [name] });
  const agents = useRead<AgentListing>("skill-agents", () => api.agents(), { server: false, lazy: true });

  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await detail.refresh();
    return true;
  }

  return {
    detail: detail.data, agents: computed(() => skillCandidates(agents.data.value)),
    busy, failure,
    pull: () => act(() => api.pull([name.value])),
    upgrade: () => act(() => api.upgrade([name.value])),
    own: () => act(() => api.ownSkill(name.value)),
    edit: (text: string) => act(() => api.editSkill(name.value, text)),
    drop: () => run(() => api.drop([name.value])),
    install: (agent: string) => act(() => api.edit(agent, { install: [name.value] })),
    uninstall: (agent: string) => act(() => api.edit(agent, { uninstall: [name.value] })),
  };
}
