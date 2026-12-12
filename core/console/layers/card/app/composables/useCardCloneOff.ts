// The off-circuit group of a board's clone (card 472): the branches the brick put off circuit, read by the page's own key (so one timer, one
// read), and the act that arms a card from a branch's pull request: busy, then created (a toast, the clone read again, the row leaves and
// the focus goes on) or failed (the gateway's words stay in the row; a refusal of the state, 409, reads the page again). Nothing is decided
// here: the brick says which branches and which pull request; the gateway says whether the arming may be.
import { cloneMatches, type CloneOffRow } from "../utils/cardClone.ts";

export function useCardCloneOff(board: MaybeRefOrGetter<string>, repository: MaybeRefOrGetter<string>, query: MaybeRefOrGetter<string>, root: () => HTMLElement | undefined) {
  const clone = useCardClone(board, repository);
  const api = useCardsApi();
  const toast = useToast();
  const { t } = useI18n();
  const tongue = useTongue();
  const rows = ref<Record<string, CloneOffRow>>({});
  const live = ref("");   // what the polite region says: the creation, then the exit of the row
  const off = computed(() => clone.tree.value?.off ?? []);
  const shown = computed(() => off.value.filter((b) => cloneMatches(b, toValue(query))));
  const say = (text: string) => { live.value = text; };
  /** The focus goes to the arm button of the row that took the place of the one that left, else to the group's title: never into the void. */
  const refocus = async (index: number) => {
    await nextTick();
    const buttons = root()?.querySelectorAll<HTMLButtonElement>("[data-test=clone-off-arm]:not(:disabled)");
    const next = buttons ? [...buttons].find((b) => b.closest("[data-test=clone-off-row]") === root()?.querySelectorAll("[data-test=clone-off-row]")[index]) ?? buttons[0] : undefined;
    (next ?? root()?.querySelector<HTMLElement>("[data-test=clone-off-title]"))?.focus();
  };
  async function arm(name: string) {
    const b = off.value.find((x) => x.name === name);
    if (!b?.armable || rows.value[name]?.phase === "busy") return;
    const n = b.armable.number;
    const index = shown.value.findIndex((x) => x.name === name);
    rows.value = { ...rows.value, [name]: { phase: "busy" } };
    say(t("card.clone.off.announceBusy", { branch: name }));
    try {
      const card = (await api.armPull(toValue(board), b.armable.ref)).id;
      rows.value = { ...rows.value, [name]: { phase: "done", card } };
      say(t("card.clone.off.announceDone", { card, n }));
      toast.add({ title: t("card.clone.off.armedTitle", { card, n }), description: `${t("card.clone.off.armedBody", { branch: name, card })} · ${`⚠ ${t("card.clone.off.release", { path: shortPath(b.worktree) })}`}`, actions: [{ label: `#${card}`, to: cardPath({ id: card }) }] });
      await clone.refresh();
      const { [name]: _, ...rest } = rows.value;
      rows.value = rest;
      if (!off.value.some((x) => x.name === name)) {
        say(t("card.clone.off.announceLeft", { branch: name, card, left: off.value.length }));
        await refocus(index);
      }
    } catch (e) {
      rows.value = { ...rows.value, [name]: { phase: "failed", why: errorText(e, tongue.value) } };
      if ((e as { statusCode?: number }).statusCode === 409) await clone.refresh();
    }
  }
  const copy = async (path: string) => {
    const done = await copyText(path);
    toast.add(done ? { title: t("card.clone.pathCopied"), description: path } : { title: t("card.clone.copyFailed"), description: path, color: "error" });
  };
  return { tree: clone.tree, stale: clone.stale, off, shown, rows, live, arm, copy };
}
