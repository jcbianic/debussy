// Read again every minute while the tab is shown (git is asked, outside the ledger: the read is named in `TOUCHING`). While git is mute the last good reading is kept and `stale` says it is old. A kept reading belongs to the board and repository it was read for.
import { onMounted, shallowRef } from "vue";
import { CLONE_PERIOD_MS, cloneShown, type CloneTree } from "../utils/cardClone.ts";

const alerted = (board: MaybeRefOrGetter<string>) => useState<boolean | null>(`card-clone-alert:${toValue(board)}`, () => null);
const defaulted = (board: MaybeRefOrGetter<string>) => useState<string>(`card-clone-default:${toValue(board)}`, () => "");
const freshened = (board: MaybeRefOrGetter<string>) => useState<boolean>(`card-clone-fresh:${toValue(board)}`, () => false);

/** Read at each mount of the page, in the browser alone (git can take seconds, the server draws no dot), and only while `enabled`; a region that read since the mount spares the read. */
export function useCardCloneAlert(board: MaybeRefOrGetter<string>, enabled: MaybeRefOrGetter<boolean> = true) {
  const api = useCardsApi();
  const { t } = useI18n();
  const alert = alerted(board);
  const fresh = freshened(board);
  const home = defaulted(board);
  fresh.value = false;   // setup runs before the region's: what was read in an earlier visit is not this one's
  const read = async () => {
    if (fresh.value || !toValue(enabled)) return;
    fresh.value = true;
    try {
      const answer = await api.clone(toValue(board), "");
      home.value = answer.repository;
      alert.value = answer.alert;
    } catch {
      alert.value = false;
    }
  };
  onMounted(read);
  watch(() => toValue(enabled), read);
  return computed(() => (alert.value ? t("card.clone.alert") : ""));
}

export function useCardClone(board: MaybeRefOrGetter<string>, repository: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const key = computed(() => `card-clone:${toValue(board)}:${toValue(repository)}`);
  const alert = alerted(board);
  const fresh = freshened(board);
  const home = defaulted(board);
  const kept = shallowRef<{ key: string; tree: CloneTree }>();
  const { data, error, ready, refresh } = usePolledRead(
    key,
    async () => {
      const asked = key.value;
      const answer = await api.clone(toValue(board), toValue(repository));
      // the default repository's reading is the tab's dot: the address says it with no repository, or with the one an earlier reading said is the default
      if (!toValue(repository)) home.value = answer.repository;
      if (!import.meta.server && (!toValue(repository) || toValue(repository) === home.value)) { alert.value = answer.alert; fresh.value = true; }
      if (answer.state === "read") kept.value = { key: asked, tree: answer };
      return answer;
    },
    { ms: CLONE_PERIOD_MS, outside: true },
  );
  const shown = computed(() => cloneShown(data.value, kept.value?.key === key.value ? kept.value.tree : undefined));
  return { ready, error, refresh, state: computed(() => data.value?.state), tree: computed(() => shown.value.tree), stale: computed(() => shown.value.stale) };
}
