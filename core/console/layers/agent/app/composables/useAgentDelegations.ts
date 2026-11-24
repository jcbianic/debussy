// The delegations of an agent, two lists read by pages of 50 on demand: when the tab is first shown (read on the server too when the
// address asks for it), never on a tick. A tab read is not read again: leaving it and coming back shows what was read. `more` reads the
// next page of a list and appends it; `reload` reads both again from the first page, at once if the tab is shown, else when it next is.
import { DELEGATIONS_PAGE, type AgentAssignments, type Among } from "../utils/assignments";

type Delegations = Record<Among, AgentAssignments>;

export function useAgentDelegations(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const held: { data?: Ref<Delegations | null | undefined> } = {};
  let stale = false;
  const page = (among: Among, offset = 0) => api.agentAssignments(id.value, { among, limit: DELEGATIONS_PAGE, offset });
  const asyncData = useAsyncData(
    () => `agent-delegations-${id.value}`,
    async () => {
      if (!shown.value || (held.data?.value && !stale)) return held.data?.value ?? null;
      stale = false;
      const [given, received] = await Promise.all([page("given"), page("received")]);
      return { given, received };
    },
    { watch: [shown] },
  );
  held.data = asyncData.data as Ref<Delegations | null | undefined>;
  const busy = ref<Among | null>(null);
  const failed = ref<Among | null>(null);
  async function more(among: Among) {
    const now = asyncData.data.value;
    if (!now || busy.value) return;
    busy.value = among;
    failed.value = null;
    try {
      const next = await page(among, now[among].assignments.length);
      asyncData.data.value = { ...now, [among]: { assignments: [...now[among].assignments, ...next.assignments], total: next.total } };
    } catch {
      failed.value = among;
    } finally {
      busy.value = null;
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
