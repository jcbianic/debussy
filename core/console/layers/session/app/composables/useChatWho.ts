// Who speaks in a conversation, for every conversation that draws one: the Director (their login's name and image, read once) and the
// agent behind each session that wrote in it. Given the messages as a getter, it returns the `Who` that `buildChat` takes; without it a
// conversation draws the Director as « Directeur », with no image.
import type { Who } from "../utils/chat";

export function useChatWho(messages: () => { sender: string }[] | undefined) {
  const { director } = useDirectorSpeaker();
  const { agents } = useSessionSenders(() => [...new Set((messages() ?? []).map((m) => m.sender).filter(isSessionSender))].sort());
  return computed<Who>(() => ({ director: director.value, agents: agents.value }));
}
