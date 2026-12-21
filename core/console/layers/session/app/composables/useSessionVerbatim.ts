// never read in a loop; `down`: the Hub did not answer, only the extract remains
import type { Chat } from "../utils/chat";
import type { VerbatimStep } from "../utils/sessions";

export type ReadState = "reading" | "slow" | "whole" | "down" | "gone";
export interface StepRead { state: ReadState; step?: VerbatimStep; signature: string }

const SLOW_MS = 150;

export function useSessionVerbatim(session: () => string, signature: (n: number, i: number) => string = () => "") {
  const api = useSessionsApi();
  // Held whole and replaced, never edited in place: forgetting every step (another session) is a new empty record.
  const store = shallowRef<Record<string, StepRead>>({});
  const put = (id: string, r: StepRead) => { store.value = { ...store.value, [id]: r }; };
  const waiting = new Map<string, ReturnType<typeof setTimeout>>();
  const asked = new Map<string, number>();

  async function fetchStep(n: number, i: number) {
    const id = `${n}:${i}`;
    const ask = (asked.get(id) ?? 0) + 1;
    asked.set(id, ask);
    const sig = signature(n, i);
    clearTimeout(waiting.get(id));
    const before = store.value[id]?.step;
    put(id, { state: "reading", signature: sig, ...(before ? { step: before } : {}) });
    waiting.set(id, setTimeout(() => { const now = store.value[id]; if (now?.state === "reading") put(id, { ...now, state: "slow" }); }, SLOW_MS));
    let next: StepRead;
    try {
      const run = (await api.verbatim(session(), n, i)).runs.find((r) => r.n === n);
      const step = run?.read ? run.steps.find((s) => s.i === i) : undefined;
      next = step ? { state: "whole", step, signature: sig } : { state: "gone", signature: sig };
    } catch (e) {
      next = { state: (e as { statusCode?: number }).statusCode === 404 ? "gone" : "down", signature: sig };
    }
    if (asked.get(id) !== ask) return;
    clearTimeout(waiting.get(id));
    put(id, next);
  }

  function read(n: number, i: number) {
    const was = store.value[`${n}:${i}`];
    if (was && !(was.state === "whole" && was.signature !== signature(n, i))) return;
    void fetchStep(n, i);
  }
  const retry = (n: number, i: number) => { void fetchStep(n, i); };

  watch(session, () => {
    waiting.forEach((t) => clearTimeout(t));
    waiting.clear();
    asked.forEach((v, k) => asked.set(k, v + 1));
    store.value = {};
  });

  onBeforeUnmount(() => { waiting.forEach((t) => clearTimeout(t)); waiting.clear(); });
  return { get reads() { return store.value; }, read, retry };
}

export function useChatVerbatim(session: () => string, chat: () => Chat | null | undefined) {
  return useSessionVerbatim(session, (n, i) => {
    const s = chat()?.runs.find((r) => r.n === n)?.steps[i];
    return `${s?.say_size}:${s?.tool?.input_size}:${s?.tool?.output_size}`;
  });
}
