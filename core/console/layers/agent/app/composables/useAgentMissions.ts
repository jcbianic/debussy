// The missions of an agent, its default tab: the page the address says (`?page=`, `?size=`), read when the tab is shown (on the server too, as it
// is the one an address without `?view=` shows), never on a tick. A page read is not read again: leaving the tab and coming back to the same
// page shows what was read; another page, or `reload`, reads again (at once if the tab is shown, else when it next is). A page beyond the last
// is brought back to it.
import type { AgentAssignments } from "../utils/assignments";

export function useAgentMissions(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const list = useListPage();
  const { at } = list;
  const held: { data?: Ref<AgentAssignments | null | undefined>; read?: string } = {};
  let stale = false;
  const asyncData = useAsyncData(
    () => `agent-missions-${id.value}`,
    async () => {
      const wanted = `${at.value.page}/${at.value.size}`;
      if (!shown.value || (held.data?.value && !stale && held.read === wanted)) return held.data?.value ?? null;
      stale = false;
      held.read = wanted;
      return api.agentAssignments(id.value, { among: "own", limit: at.value.size, offset: (at.value.page - 1) * at.value.size });
    },
    { watch: [shown, at] },
  );
  held.data = asyncData.data as Ref<AgentAssignments | null | undefined>;
  const bounds = list.bound(() => (shown.value && asyncData.data.value ? asyncData.data.value.total : undefined));
  async function reload() {
    stale = true;
    if (shown.value) await asyncData.refresh();
  }
  /** To await in `<script setup>`: the first read is done on the server when the tab is the one the address shows. */
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error, at, bounds, show: list.show, resize: list.resize, reload };
}
