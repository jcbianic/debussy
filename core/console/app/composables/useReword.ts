// The shell's reformulation (ADR 0081), provided to every composer by the layout: it posts a draft to the gateway, follows the
// proposal of each session it asked for (read again every second while its run works or a barrier holds it, in the browser, the page
// shown: usePolling) and stops one on request. It holds no text of the field: the composer decides what to do with a proposal.
export function useReword(): RewordService {
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const seen = reactive<Record<string, Reworded>>({});
  const read = async (session: string) => {
    const now = await gateway<Reworded>(`/api/agents/rewordings/${session}`);
    if (session in seen) seen[session] = now;   // forgotten meanwhile: nothing comes back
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
