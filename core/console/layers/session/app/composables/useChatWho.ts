// without it a conversation draws the Director as « Directeur », with no image
import type { Who } from "../utils/chat";

export function useChatWho(messages: () => { sender: string }[] | undefined) {
  const { director } = useDirectorSpeaker();
  const { agents } = useSessionSenders(() => [...new Set((messages() ?? []).map((m) => m.sender).filter(isSessionSender))].sort());
  return computed<Who>(() => ({ director: director.value, agents: agents.value }));
}
