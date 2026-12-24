import type { AgentListing } from "../utils/assignments";
import type { SkillDetail } from "../utils/agentSkills";

export function useSkill(name: Ref<string>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const { said: say } = useNotify();
  const detail = useRead<SkillDetail>(() => `skill-${name.value}`, () => api.skill(name.value), { server: false, lazy: true, watch: [name] });
  const agents = useRead<AgentListing>("skill-agents", () => api.agents(), { server: false, lazy: true });

  const act = (fn: () => Promise<unknown>) => run(async () => { await fn(); await detail.refresh(); });   // under way until it is read again: a drop between the two would take away what is read

  const { t } = useI18n();
  const tongue = useTongue();
  const missing = computed(() => !detail.data.value && isNotFound(detail.error.value));
  const unread = computed(() => (detail.error.value && !detail.data.value && !missing.value ? errorText(detail.error.value, tongue.value) : ""));
  // a box ticked or unticked is said once written, with the act that undoes it
  const tick = async (agent: string, on: boolean): Promise<boolean> => {
    if (!(await act(() => api.edit(agent, { [on ? "install" : "uninstall"]: [name.value] })))) return false;
    say(t("agent.skillPage.written"), { slot: "skill-tick", action: { label: t("agent.skillPage.undo"), onClick: () => { void tick(agent, !on); } } });
    return true;
  };

  return {
    /** `missing`: the library holds no such skill; `unread`: why it could not be read otherwise. */
    missing, unread,
    detail: detail.data, agents: computed(() => skillCandidates(agents.data.value)),
    busy, failure,
    pull: () => act(() => api.pull([name.value])),
    upgrade: () => act(() => api.upgrade([name.value])),
    own: () => act(() => api.ownSkill(name.value)),
    edit: (text: string) => act(() => api.editSkill(name.value, text)),
    drop: () => run(() => api.drop([name.value])),
    install: (agent: string) => tick(agent, true),
    uninstall: (agent: string) => tick(agent, false),
  };
}
