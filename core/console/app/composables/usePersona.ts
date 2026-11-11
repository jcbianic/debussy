// Who speaks in a session, read once from the agent that owns it (GET /assignments/<owner>/persona): its name, face and function. Not
// polled: it is a read of the agent's file, and a conversation shows it as it is today. An owner no agent is (the Director, a session)
// answers null: no persona, the agent is drawn generic. A failed read does the same: it never breaks the conversation. Nothing is read
// while the owner is not known.
import type { Persona } from "~/utils/persona";

export function usePersona(owner: MaybeRefOrGetter<string>) {
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const { data } = useAsyncData(
    () => `persona-${toValue(owner)}`,
    async () => {
      const key = toValue(owner);
      return key ? await gateway<Persona | null>(`/api/assignments/${encodeURIComponent(key)}/persona`).catch(() => null) : null;
    },
  );
  return { persona: computed(() => data.value ?? null) };
}
