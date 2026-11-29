// A skill's page (ADR 0077): its line of the catalogue, its SKILL.md, its files and what its update changes, and the agents it may be
// installed on (those with a file). Read when the page is shown (git is read: never polled), again after each act. A refusal stays in `failure`.
import type { AgentListing } from "../utils/assignments";
import type { SkillDetail } from "../utils/agentSkills";

export function useSkill(name: Ref<string>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const detail = useAsyncData<SkillDetail>(() => `skill-${name.value}`, () => api.skill(name.value), { server: false, lazy: true, watch: [name] });
  const agents = useAsyncData<AgentListing>("skill-agents", () => api.agents(), { server: false, lazy: true });

  /** Returns true when the act went through. */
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
