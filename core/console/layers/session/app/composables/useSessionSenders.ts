// Who the sessions that wrote in a conversation are: for each, the persona of the agent that owns it (the sender is read through its
// session for its owner, then GET /api/assignments/<owner>/persona). Read again only when another session writes; a sender no agent
// owns, or a failed read, answers null: it is drawn by its name.
import type { Persona } from "~/utils/persona";

export function useSessionSenders(senders: MaybeRefOrGetter<string[]>) {
  const api = useSessionsApi();
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const { data } = useAsyncData(
    () => `session-senders-${toValue(senders).join(",")}`,
    async () => {
      const read = async (key: string): Promise<[string, Persona | null]> => {
        const owner = (await api.detail(key).catch(() => null))?.session.owner ?? "";
        return [key, owner ? await gateway<Persona | null>(`/api/assignments/${encodeURIComponent(owner)}/persona`).catch(() => null) : null];
      };
      return Object.fromEntries(await Promise.all(toValue(senders).map(read)));
    },
  );
  return { agents: computed<Record<string, Persona | null>>(() => data.value ?? {}) };
}
