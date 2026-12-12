// The shape of a board's clone (`GET /api/cards/board/{board}/clone`), read again every minute while the tab is shown (git is asked, outside
// the ledger: the read is named in `TOUCHING`). The page draws `tree`: the last reading that said `read` while git is mute, which `stale`
// then says is an old one (greyed); `state` is what the latest reading said. A kept reading belongs to the board and repository it was read
// for. Nothing is computed here of the clone itself: the brick says which branches, at which side (utils/cardClone.ts).
import { onMounted, shallowRef } from "vue";
import { CLONE_PERIOD_MS, cloneShown, type CloneTree } from "../utils/cardClone.ts";

/** What the board's page shows of the default repository's clone: `alert` once read in the browser, `null` until then (shared by the two readers below). */
const alerted = (board: MaybeRefOrGetter<string>) => useState<boolean | null>(`card-clone-alert:${toValue(board)}`, () => null);

/** The sentence a screen reader says of the board's Clone tab when its clone asks for a look (`CloneTree.alert`), or `""`. Read once, after the
 * mount and in the browser alone (git can take seconds, the server draws no dot); the region's own readings keep it up to date, and a region
 * that read first spares the read. */
export function useCardCloneAlert(board: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const { t } = useI18n();
  const alert = alerted(board);
  onMounted(async () => {
    if (alert.value !== null) return;
    try {
      alert.value = (await api.clone(toValue(board), "")).alert;
    } catch {
      alert.value = false;   // a clone that cannot be read draws no dot: the Clone tab says why
    }
  });
  return computed(() => (alert.value ? t("card.clone.alert") : ""));
}

export function useCardClone(board: MaybeRefOrGetter<string>, repository: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const key = computed(() => `card-clone:${toValue(board)}:${toValue(repository)}`);
  const alert = alerted(board);
  const kept = shallowRef<{ key: string; tree: CloneTree }>();
  const { data, error, ready, refresh } = usePolledRead(
    key,
    async () => {
      const asked = key.value;
      const answer = await api.clone(toValue(board), toValue(repository));
      if (!import.meta.server && !toValue(repository)) alert.value = answer.alert;   // the default repository's reading is the tab's dot
      if (answer.state === "read") kept.value = { key: asked, tree: answer };
      return answer;
    },
    { ms: CLONE_PERIOD_MS, outside: true },
  );
  const shown = computed(() => cloneShown(data.value, kept.value?.key === key.value ? kept.value.tree : undefined));
  return { ready, error, refresh, state: computed(() => data.value?.state), tree: computed(() => shown.value.tree), stale: computed(() => shown.value.stale) };
}
