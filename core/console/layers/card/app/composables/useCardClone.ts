// Read by the browser alone, git being asked (it can take seconds: the server draws the clone's place), then again every minute while the tab is shown (outside the ledger: the read is named in `TOUCHING`). While git is mute the last good reading is kept and `stale` says it is old. A kept reading belongs to the board and repository it was read for.
import { onMounted, onScopeDispose, shallowRef } from "vue";
import { CLONE_PERIOD_MS, cloneShown, type CloneTree } from "../utils/cardClone.ts";

const alerted = (board: MaybeRefOrGetter<string>) => useState<boolean | null>(`card-clone-alert:${toValue(board)}`, () => null);
const defaulted = (board: MaybeRefOrGetter<string>) => useState<string>(`card-clone-default:${toValue(board)}`, () => "");
const lastRead = (board: MaybeRefOrGetter<string>) => useState<number | null>(`card-clone-read:${toValue(board)}`, () => null);

/** Read in the browser alone (git can take seconds, the server draws no dot), once `after` (what the page reads) has answered, only while `enabled`, and once a minute a board: a region's reading counts in that minute. */
export function useCardCloneAlert(board: MaybeRefOrGetter<string>, enabled: MaybeRefOrGetter<boolean> = true, after: Promise<unknown> = Promise.resolve()) {
  const api = useCardsApi();
  const { t } = useI18n();
  const alert = alerted(board);
  const last = lastRead(board);
  const home = defaulted(board);
  let left = false;
  onScopeDispose(() => { left = true; });
  const read = async () => {
    await after;
    if (left || !toValue(enabled) || (last.value !== null && Date.now() - last.value < CLONE_PERIOD_MS)) return;
    last.value = Date.now();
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
  const last = lastRead(board);
  const home = defaulted(board);
  const kept = shallowRef<{ key: string; tree: CloneTree }>();
  const { data, error, refresh } = browserReads(() => usePolledRead(
    key,
    async () => {
      const asked = key.value;
      const named = toValue(repository);
      // the default repository's reading is the tab's dot, which asks git nothing meanwhile: the address says it with no repository, or with the one an earlier reading said is the default
      const dot = !named || named === home.value;
      if (dot) last.value = Date.now();
      const answer = await api.clone(toValue(board), named);
      if (!named) home.value = answer.repository;
      if (dot) alert.value = answer.alert;
      if (answer.state === "read") kept.value = { key: asked, tree: answer };
      return answer;
    },
    { ms: CLONE_PERIOD_MS, outside: true },
  ));
  const shown = computed(() => cloneShown(data.value, kept.value?.key === key.value ? kept.value.tree : undefined));
  return { error, refresh, state: computed(() => data.value?.state), tree: computed(() => shown.value.tree), stale: computed(() => shown.value.stale) };
}
