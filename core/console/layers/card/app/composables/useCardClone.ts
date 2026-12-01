// The shape of a board's clone (`GET /api/cards/board/{board}/clone`), read again every minute while the tab is shown (git is asked, outside
// the ledger: the read is named in `TOUCHING`). The page draws `tree`: the last reading that said `read` while git is mute, which `stale`
// then says is an old one (greyed); `state` is what the latest reading said. A kept reading belongs to the board and repository it was read
// for. Nothing is computed here of the clone itself: the brick says which branches, at which side (utils/cardClone.ts).
import { shallowRef } from "vue";
import { CLONE_PERIOD_MS, cloneShown, type CloneTree } from "../utils/cardClone.ts";

export function useCardClone(board: MaybeRefOrGetter<string>, repository: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const key = computed(() => `card-clone:${toValue(board)}:${toValue(repository)}`);
  const kept = shallowRef<{ key: string; tree: CloneTree }>();
  const { data, error, ready, refresh } = usePolledRead(
    key,
    async () => {
      const asked = key.value;
      const answer = await api.clone(toValue(board), toValue(repository));
      if (answer.state === "read") kept.value = { key: asked, tree: answer };
      return answer;
    },
    { ms: CLONE_PERIOD_MS, outside: true },
  );
  const shown = computed(() => cloneShown(data.value, kept.value?.key === key.value ? kept.value.tree : undefined));
  return { ready, error, refresh, state: computed(() => data.value?.state), tree: computed(() => shown.value.tree), stale: computed(() => shown.value.stale) };
}
