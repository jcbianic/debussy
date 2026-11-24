// The missions of an agent, its default tab: the newest 50, read when the tab is shown (on the server too, as it is the one an address
// without `?view=` shows), never on a tick. A tab read is not read again: leaving it and coming back shows what was read. `more` reads the
// next page and appends it; `reload` reads the first page again at once if the tab is shown, else when it next is.
import { MISSIONS_PAGE, type AgentAssignments } from "../utils/assignments";

export function useAgentMissions(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const held: { data?: Ref<AgentAssignments | null | undefined> } = {};
  let stale = false;
  const page = (offset = 0) => api.agentAssignments(id.value, { among: "own", limit: MISSIONS_PAGE, offset });
  const asyncData = useAsyncData(
    () => `agent-missions-${id.value}`,
    async () => {
      if (!shown.value || (held.data?.value && !stale)) return held.data?.value ?? null;
      stale = false;
      return page();
    },
    { watch: [shown] },
  );
  held.data = asyncData.data as Ref<AgentAssignments | null | undefined>;
  const busy = ref(false);
  const failed = ref(false);
  async function more() {
    const now = asyncData.data.value;
    if (!now || busy.value) return;
    busy.value = true;
    failed.value = false;
    try {
      const next = await page(now.assignments.length);
      asyncData.data.value = { assignments: [...now.assignments, ...next.assignments], total: next.total };
    } catch {
      failed.value = true;
    } finally {
      busy.value = false;
    }
  }
  async function reload() {
    stale = true;
    if (shown.value) await asyncData.refresh();
  }
  /** To await in `<script setup>`: the first read is done on the server when the tab is the one the address shows. */
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error, busy, failed, more, reload };
}
