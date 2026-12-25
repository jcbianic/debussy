// The evolution of a board asked from its « ⋯ » menu (card 669): a free request or one over its last ended cards, both asked from
// `board:<id>`, and the board's open requests, read with how many of its cards ended only while the menu or a dialog is open.
// `offered`: a post's board has none, nor an instance with no board of its own.
import type { BoardStats } from "../utils/boardStats";
import type { Schemas } from "~/utils/gateway.gen";

type Read = { listing: Schemas["CardListing"]; stats: BoardStats };

export function useBoardEvolve(id: () => string, offered: () => boolean) {
  const evolution = useEvolution();
  const api = useBoardsApi();
  const from = () => `board:${id()}`;
  const last = ref(10);
  const dialog = useEvolutionDialog(from);
  const learn = useEvolutionDialog(from, last);
  const menu = ref(false);
  const there = computed(() => offered() && evolution.available.value);
  const wanted = () => there.value && (menu.value || dialog.open.value || learn.open.value);
  const read = usePolledRead<Read | null, null>(
    () => `board-evolve-${id()}`,
    async () => {
      if (!wanted()) return null;
      const [listing, stats] = await Promise.all([evolution.open(from()), api.stats(id())]);
      return { listing, stats };
    },
    { watch: [id], during: wanted, default: () => null },
  );
  const requests = computed(() => read.data.value?.listing.cards ?? []);
  /** How many of the board's cards ended, delivered or failed; unknown while unread. */
  const ended = computed(() => { const s = read.data.value?.stats; return s && s.delivered + s.failed; });
  return {
    dialog, learn, last, requests, ended,
    /** What the menu draws of it, or nothing where it is not offered. */
    evolution: computed(() => (there.value ? { requests: requests.value, ended: ended.value } : undefined)),
    opened: (is: boolean) => { menu.value = is; },
    begin: (what: "ask" | "learn") => { (what === "ask" ? dialog : learn).open.value = true; },
  };
}
