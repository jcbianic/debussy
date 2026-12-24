import type { Schemas } from "~/utils/gateway.gen";

export function useReword(): RewordService {
  const gateway = useGateway();
  const seen = reactive<Record<string, Reworded>>({});
  const read = async (session: string) => {
    const now = await gateway<Reworded>(`/api/agents/rewordings/${session}`);
    if (session in seen) seen[session] = now;
  };
  usePolling(() => Promise.all(Object.keys(seen).filter((s) => rewordGoes(seen[s])).map(read)), { key: "reword", ms: 1000 });
  return {
    seen,
    async ask(request) {
      const told = await gateway<Schemas["Told"]>("/api/agents/rewordings", { method: "POST", body: request });
      seen[told.session] = { state: told.outcome === "held" ? "held" : "working", text: "", why: told.why };
      return told.session;
    },
    async cancel(session) {
      Reflect.deleteProperty(seen, session);   // at once: the field is the Director's again, whatever the stop answers
      await gateway(`/api/sessions/${session}/stop`, { method: "POST", body: { reason: "reformulation annulée" } });
    },
    forget(session) { Reflect.deleteProperty(seen, session); },
  };
}
