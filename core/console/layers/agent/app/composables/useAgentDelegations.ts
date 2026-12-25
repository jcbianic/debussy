// read when the tab is first shown, never on a tick; a list is read again only when its own params change, or on `reload`
import type { AgentAssignments, Among } from "../utils/assignments";
import type { AgentDelegations, Side } from "../utils/agentDelegations";

const first = (v: unknown) => (Array.isArray(v) ? v[0] : v) ?? "";

/** What a tab asks once, until it is let go (`forget`), or until it asks for something else (`of`). Asked again while its answer is on its way (the tab left, then shown), that answer is given, not what
 *  is drawn meanwhile: the last ask alone is drawn. One that fails is let go. */
function askedOnce<T>() {
  let held: { of: string; answer: Promise<T> } | undefined;
  return {
    ask(of: string, fetch: () => Promise<T>): Promise<T> {
      if (held?.of === of) return held.answer;
      const mine = (held = { of, answer: fetch() });
      mine.answer.catch(() => { if (held === mine) held = undefined; });
      return mine.answer;
    },
    last: () => held?.answer,
    forget: () => { held = undefined; },
  };
}

export function useAgentDelegations(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const route = useRoute();
  const router = useRouter();
  const partner = computed(() => String(first(route.query.avec)));
  const side = computed<Side | "">(() => {
    const sens = first(route.query.sens);
    return partner.value && (sens === "given" || sens === "received") ? sens : "";
  });
  const lists = [] as { reload: () => void; ready: Promise<void> }[];
  function list(among: Among) {
    const page = useListPage(`${among}_`);
    const { at } = page;
    const held: { data?: Ref<AgentAssignments | null | undefined> } = {};
    const once = askedOnce<AgentAssignments>();
    const asyncData = useRead(
      () => `agent-delegations-${among}-${id.value}`,
      async () => {
        const { page: nth, size } = at.value;
        if (!shown.value) return once.last() ?? held.data?.value ?? null;
        return once.ask(`${id.value}/${nth}/${size}/${partner.value}`, () => api.agentAssignments(id.value, { among, limit: size, offset: (nth - 1) * size, ...(partner.value ? { partner: partner.value } : {}) }));
      },
      { watch: [shown, at, partner], fresh: true },   // its total brings the address's page back (useListPage): never a kept one's
    );
    held.data = asyncData.data as Ref<AgentAssignments | null | undefined>;
    const bounds = page.bound(() => (shown.value && asyncData.data.value ? asyncData.data.value.total : undefined));
    lists.push({
      reload: once.forget,
      ready: asyncData.then(() => undefined),
    });
    return { data: asyncData.data, error: asyncData.error, at, bounds, show: page.show, resize: page.resize, refresh: asyncData.refresh };
  }
  const given = list("given");
  const received = list("received");
  const heldSummary: { data?: Ref<AgentDelegations | null | undefined> } = {};
  const onceSummary = askedOnce<AgentDelegations>();   // by the page itself: what its server drew may be the browser's own copy (`readRedrawn`)
  const summary = useRead(
    () => `agent-delegations-summary-${id.value}`,
    async () => (shown.value ? onceSummary.ask(id.value, () => api.agentDelegations(id.value)) : (onceSummary.last() ?? heldSummary.data?.value ?? null)),
    { watch: [shown], fresh: true },   // a summary held is not read again, and the partner it does not know is let go: never a kept one
  );
  heldSummary.data = summary.data as Ref<AgentDelegations | null | undefined>;
  const write = (agent: string, way: Side | "", pages = true) => {
    const { avec: _a, sens: _s, given_page: _g, received_page: _r, ...rest } = route.query;
    const query: Record<string, unknown> = pages ? { ...rest } : { ...rest, given_page: _g, received_page: _r };
    if (agent) query.avec = agent;
    if (agent && way) query.sens = way;
    return router.replace({ query: query as never });
  };
  const pick = (agent: string, way: Side | null) => (agent === partner.value && (way ?? "") === side.value ? write("", "") : write(agent, way ?? ""));
  const clear = () => write("", "");
  const showSide = (way: Side | "") => write(partner.value, way);
  watch(() => summary.data.value, (d) => { if (d && partner.value && !d.partners.some((p) => p.agent === partner.value)) void write("", "", false); }, { immediate: true });
  async function reload() {
    lists.forEach((l) => l.reload());
    onceSummary.forget();
    if (shown.value) await Promise.all([given.refresh(), received.refresh(), summary.refresh()]);
  }
  const ready = Promise.all([...lists.map((l) => l.ready), summary.then(() => undefined)]).then(() => undefined);
  return { ready, given, received, summary: { data: summary.data, error: summary.error }, partner, side, pick, clear, showSide, reload };
}
