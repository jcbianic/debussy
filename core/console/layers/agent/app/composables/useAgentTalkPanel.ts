// « Converser » from anywhere an agent is shown (ADR 0050): the panel of the Director's conversations with the agent chosen, read once it
// is (its file and its conversations, through the Agent brick's route) and opened on the spot, the choice of its conversation being the agent's
// page's (useAgentConversation), and the conversation itself the Session layer's region. Nobody is gated: when the brick refuses (the agent's file does not allow it, Debussy is paused) the
// panel says why, in the brick's own words, where the message was to go. One panel serves every agent of the page: choosing another
// shows it, at its default conversation.
export function useAgentTalkPanel() {
  const api = useAssignmentsApi();
  const { t } = useI18n();
  const agent = ref("");   // the agent whose panel it is; "": none yet
  const { data, refresh } = useRead(() => `agent-talk-panel-${agent.value}`, () => (agent.value ? api.agent(agent.value) : Promise.resolve(null)), { watch: [agent] });
  // The detail of the agent chosen only: while another is read, the previous one is not shown as its.
  const detail = computed(() => (data.value && data.value.agent.id === agent.value ? data.value : null));
  const talk = useAgentConversation(detail, refresh);
  const title = computed(() => t("agent.page.conversation", { name: detail.value?.agent.name || agent.value }));
  /** Open the panel on an agent, at its default conversation. */
  const show = (id: string) => {
    talk.pick("");
    agent.value = id;
    talk.open.value = true;
  };
  const send = (text: string, files: File[]) => talk.tell(agent.value, text, files);
  return { ...talk, agent, detail, title, show, send, reload: refresh };
}
