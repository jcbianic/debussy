// The delegations of an agent, two lists each read one page at a time, the page its own address params say (`given_page`, `given_size`,
// `received_page`, …): when the tab is first shown (on the server too when the address asks for it), never on a tick. A page read is not
// read again: leaving the tab and coming back to it shows what was read; a list is read again only when its own params change, or on
// `reload` (both lists, at once if the tab is shown, else when it next is). A page beyond the last is brought back to it.
import type { AgentAssignments, Among } from "../utils/assignments";

export function useAgentDelegations(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const lists = [] as { reload: () => void; ready: Promise<void> }[];
  function list(among: Among) {
    const page = useListPage(`${among}_`);
    const { at } = page;
    const held: { data?: Ref<AgentAssignments | null | undefined>; read?: string } = {};
    let stale = false;
    const asyncData = useAsyncData(
      () => `agent-delegations-${among}-${id.value}`,
      async () => {
        const wanted = `${at.value.page}/${at.value.size}`;
        if (!shown.value || (held.data?.value && !stale && held.read === wanted)) return held.data?.value ?? null;
        stale = false;
        held.read = wanted;
        return api.agentAssignments(id.value, { among, limit: at.value.size, offset: (at.value.page - 1) * at.value.size });
      },
      { watch: [shown, at] },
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
  async function reload() {
    lists.forEach((l) => l.reload());
    if (shown.value) await Promise.all([given.refresh(), received.refresh()]);
  }
  /** To await in `<script setup>`: the first read is done on the server when the tab is the one the address shows. */
  const ready = Promise.all(lists.map((l) => l.ready)).then(() => undefined);
  return { ready, given, received, reload };
}
