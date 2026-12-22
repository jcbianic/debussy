// read again only when another session writes
import type { Persona } from "~/utils/persona";

export function useSessionSenders(senders: MaybeRefOrGetter<string[]>) {
  const api = useSessionsApi();
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const { data } = useRead(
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
