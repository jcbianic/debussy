// read when the tab is shown (on the server too: it is what an address without `?view=` shows), never on a tick
import type { AgentAssignments } from "../utils/assignments";

export function useAgentMissions(id: Ref<string>, shown: Ref<boolean>, version?: Ref<number | null>) {
  const api = useAssignmentsApi();
  const list = useListPage();
  const { at } = list;
  const held: { data?: Ref<AgentAssignments | null | undefined>; read?: string } = {};
  let stale = false;
  const asyncData = useRead(
    () => (version ? `agent-missions-${id.value}-v${version.value}` : `agent-missions-${id.value}`),
    async () => {
      const wanted = `${at.value.page}/${at.value.size}/${version?.value ?? ""}`;
      if (!shown.value || (version && !version.value) || (held.data?.value && !stale && held.read === wanted)) return held.data?.value ?? null;
      stale = false;
      held.read = wanted;
      return api.agentAssignments(id.value, { among: "own", limit: at.value.size, offset: (at.value.page - 1) * at.value.size, ...(version?.value ? { version: version.value } : {}) });
    },
    { watch: version ? [shown, at, version] : [shown, at], fresh: true },   // its total brings the address's page back (useListPage): never a kept one's
  );
  held.data = asyncData.data as Ref<AgentAssignments | null | undefined>;
  const bounds = list.bound(() => (shown.value && asyncData.data.value ? asyncData.data.value.total : undefined));
  async function reload() {
    stale = true;
    if (shown.value) await asyncData.refresh();
  }
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error, at, bounds, show: list.show, resize: list.resize, reload };
}
