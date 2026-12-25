// What a tab of an agent shows, read once the tab is shown, never on a tick; an answer that says the same leaves the data as it is (`keepSame`), so nothing is drawn again. The server
// draws the tab the address opens with it; the page reached from the console waits for it a moment (`ready`).
import type { ConsoleRead } from "../../../../app/composables/useRead";

export function useAgentShown<T>(shown: () => boolean, read: () => ConsoleRead<T | undefined>) {
  const held: { data?: Ref<T | null | undefined> } = {};
  const asyncData = useRead<T | null | undefined>(
    () => read().key,
    async () => (shown() ? keepSame(held.data?.value, await read().fetch()) : (held.data?.value ?? null)),
    { watch: [shown], server: shown() },
  );
  held.data = asyncData.data as Ref<T | null | undefined>;
  return { data: held.data, error: asyncData.error, refresh: asyncData.refresh, ready: readSoon(readReady(asyncData)) };
}
