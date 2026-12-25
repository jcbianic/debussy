// The evolution of a board asked from its « ⋯ » menu (card 669): the request's dialog, asked from `board:<id>`, and the board's open
// requests, read only while the menu or the dialog is open. `offered`: a post's board has none, nor an instance with no board of its own.
import type { Schemas } from "~/utils/gateway.gen";

export function useBoardEvolve(id: () => string, offered: () => boolean) {
  const evolution = useEvolution();
  const dialog = useEvolutionDialog(() => `board:${id()}`);
  const menu = ref(false);
  const there = computed(() => offered() && evolution.available.value);
  const wanted = () => there.value && (menu.value || dialog.open.value);
  const read = usePolledRead<Schemas["CardListing"] | null, null>(
    () => `board-evolve-${id()}`,
    () => (wanted() ? evolution.open(`board:${id()}`) : Promise.resolve(null)),
    { watch: [id], during: wanted, default: () => null },
  );
  const requests = computed(() => read.data.value?.cards ?? []);
  return {
    dialog, requests,
    /** What the menu draws of it, or nothing where it is not offered. */
    evolution: computed(() => (there.value ? { requests: requests.value } : undefined)),
    opened: (is: boolean) => { menu.value = is; },
    begin: () => { dialog.open.value = true; },
  };
}
