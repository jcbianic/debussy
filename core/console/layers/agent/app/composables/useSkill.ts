export function useSkill(name: Ref<string>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const { said: say } = useNotify();
  const read = agentLibraryReads(api);
  const detail = useRead(...readOf(() => read.skill(name.value)));
  const agents = useRead(...readOf(read.candidates()));

  const act = (fn: () => Promise<unknown>) => run(async () => { await fn(); await detail.refresh(); });   // under way until it is read again: a drop between the two would take away what is read

  const { t } = useI18n();
  const tongue = useTongue();
  const missing = computed(() => !detail.data.value && isNotFound(detail.error.value));
  const why = (read: { data: Ref<unknown>; error: Ref<unknown> }) => (read.error.value && !read.data.value ? errorText(read.error.value, tongue.value) : "");
  const unread = computed(() => (missing.value ? "" : why(detail)));
  // a box ticked or unticked is said once written, with the act that undoes it
  const tick = async (agent: string, on: boolean): Promise<boolean> => {
    if (!(await act(() => api.edit(agent, { [on ? "install" : "uninstall"]: [name.value] })))) return false;
    say(t("agent.skillPage.written"), { slot: "skill-tick", action: { label: t("agent.skillPage.undo"), onClick: () => { void tick(agent, !on); } } });
    return true;
  };

  return {
    /** To await in `<script setup>`: a skill reached from the console is drawn once, whole. */
    ready: Promise.all([readSoon(readReady(detail)), readSoon(readReady(agents))]),
    /** `missing`: the library holds no such skill; `unread`: why it could not be read otherwise, and `agentsUnread` the agents it may be installed on. */
    missing, unread, agentsUnread: computed(() => why(agents)),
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
