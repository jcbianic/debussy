export function useAgentTalkPanel() {
  const api = useAssignmentsApi();
  const { t } = useI18n();
  const agent = ref("");
  const { data, refresh } = useRead(() => `agent-talk-panel-${agent.value}`, () => (agent.value ? api.agent(agent.value) : Promise.resolve(null)), { watch: [agent] });
  const detail = computed(() => (data.value && data.value.agent.id === agent.value ? data.value : null));
  const talk = useAgentConversation(detail, refresh);
  const title = computed(() => t("agent.page.conversation", { name: detail.value?.agent.name || agent.value }));
  const show = (id: string) => {
    talk.pick("");
    agent.value = id;
    talk.open.value = true;
  };
  const send = (text: string, files: File[]) => talk.tell(agent.value, text, files);
  return { ...talk, agent, detail, title, show, send, reload: refresh };
}
