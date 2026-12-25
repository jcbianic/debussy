// read when the tab is first shown, never on a tick; a list is read again only when its own params change, or on `reload`
import type { AgentAssignments, Among } from "../utils/assignments";
import type { AgentDelegations, Side } from "../utils/agentDelegations";

const first = (v: unknown) => (Array.isArray(v) ? v[0] : v) ?? "";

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
    const held: { data?: Ref<AgentAssignments | null | undefined>; read?: string } = {};
    let stale = false;
    const asyncData = useRead(
      () => `agent-delegations-${among}-${id.value}`,
      async () => {
        const wanted = `${at.value.page}/${at.value.size}/${partner.value}`;
        if (!shown.value || (held.data?.value && !stale && held.read === wanted)) return held.data?.value ?? null;
        stale = false;
        held.read = wanted;
        return api.agentAssignments(id.value, { among, limit: at.value.size, offset: (at.value.page - 1) * at.value.size, ...(partner.value ? { partner: partner.value } : {}) });
      },
      { watch: [shown, at, partner], fresh: true },   // its total brings the address's page back (useListPage): never a kept one's
    );
    held.data = asyncData.data as Ref<AgentAssignments | null | undefined>;
    const bounds = page.bound(() => (shown.value && asyncData.data.value ? asyncData.data.value.total : undefined));
    lists.push({
      reload: () => { stale = true; },
      ready: asyncData.then(() => undefined),
    });
    return { data: asyncData.data, error: asyncData.error, at, bounds, show: page.show, resize: page.resize, refresh: asyncData.refresh };
  }
  const given = list("given");
  const received = list("received");
  let summaryStale = true;   // until the page itself asks: what its server drew may be the browser's own copy (`readRedrawn`)
  const heldSummary: { data?: Ref<AgentDelegations | null | undefined> } = {};
  const summary = useRead(
    () => `agent-delegations-summary-${id.value}`,
    async () => {
      if (!shown.value || (heldSummary.data?.value && !summaryStale)) return heldSummary.data?.value ?? null;
      summaryStale = false;
      return api.agentDelegations(id.value);
    },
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
    summaryStale = true;
    if (shown.value) await Promise.all([given.refresh(), received.refresh(), summary.refresh()]);
  }
  const ready = Promise.all([...lists.map((l) => l.ready), summary.then(() => undefined)]).then(() => undefined);
  return { ready, given, received, summary: { data: summary.data, error: summary.error }, partner, side, pick, clear, showSide, reload };
}
