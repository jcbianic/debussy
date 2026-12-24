// Who speaks in a session, read once from the agent that owns it (GET /assignments/<owner>/persona). Not polled: it is a read of the agent's file, and a conversation shows it as it is today.
// An owner no agent is (the Director, a session) answers null, and so does a failed read: the agent is drawn generic, the conversation never breaks.
// Nothing is read while the owner is not known: `after`, the read that says who it is, the server waits for, and draws the conversation with its speaker.
import type { Persona } from "~/utils/persona";

export function usePersona(owner: MaybeRefOrGetter<string>, after?: Promise<unknown>) {
  const gateway = useGateway();
  const read = useRead(
    () => `persona-${toValue(owner)}`,
    async () => {
      const key = toValue(owner);
      return key ? await soon(gateway<Persona | null>(`/api/assignments/${encodeURIComponent(key)}/persona`).catch(() => null)) : null;
    },
    { after },
  );
  return { persona: computed(() => read.data.value ?? null), ready: readSoon(readReady(read), after) };
}
