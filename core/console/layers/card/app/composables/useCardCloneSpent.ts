// The spent group of a board's clone (card 554: the worktrees of finished cards, *à nettoyer*): the branches the brick put there, read by the
// page's own key (so one timer, one read) and narrowed by the page's filter; and the gesture that cleans them: ask (the confirmation lists every
// worktree that may go, whatever the page's filter keeps), tidy (the names the confirmation listed, and only those, are sent), the report kept until it is closed, the clone read again. Nothing
// is decided here: the brick says which branches stay and why (`stays`, and the reason of each at the gesture), the gateway whether it may run.
import { cloneMatches, type CloneBranch } from "../utils/cardClone.ts";
import type { Schemas } from "~/utils/gateway.gen";

export type SpentPhase = "idle" | "confirm" | "busy" | "done";

export function useCardCloneSpent(board: MaybeRefOrGetter<string>, repository: MaybeRefOrGetter<string>, query: MaybeRefOrGetter<string>, root: () => HTMLElement | undefined = () => undefined) {
  const clone = useCardClone(board, repository);
  const api = useCardsApi();
  const { t } = useI18n();
  const tongue = useTongue();
  const spent = computed(() => clone.tree.value?.spent ?? []);
  const shown = computed(() => spent.value.filter((b) => cloneMatches(b, toValue(query))));
  const removable = computed(() => spent.value.filter((b) => !b.stays));
  const guarded = computed(() => spent.value.filter((b) => !!b.stays));
  const phase = ref<SpentPhase>("idle");
  const asked = ref<{ removable: CloneBranch[]; kept: CloneBranch[] }>({ removable: [], kept: [] });   // what the confirmation showed
  const report = ref<Schemas["CloneTidied"]>();
  const failed = ref("");
  const live = ref("");   // what the polite region says
  const can = computed(() => removable.value.length > 0 && !clone.stale.value && phase.value !== "busy");
  const button = () => root()?.querySelector<HTMLElement>("[data-test=clone-spent-clean]");
  function ask() {
    if (!can.value) return;
    asked.value = { removable: [...removable.value], kept: [...guarded.value] };
    report.value = undefined;
    failed.value = "";
    phase.value = "confirm";
  }
  async function cancel() {
    if (phase.value === "busy") return;   // Escape or Cancel while it runs: the request goes on and its report comes
    phase.value = "idle";
    await nextTick();
    button()?.focus();
  }
  async function tidy() {
    if (phase.value !== "confirm") return;
    const names = asked.value.removable.map((b) => b.name);   // only what was shown
    phase.value = "busy";
    live.value = t("card.clone.spent.cleaning");
    try {
      const done = await api.tidyClone(toValue(board), toValue(repository), names);
      report.value = done;
      phase.value = "done";
      live.value = spentSummary(done, t);
      await clone.refresh();
    } catch (e) {
      failed.value = errorText(e, tongue.value);
      phase.value = "idle";
      live.value = failed.value;
      if ((e as { statusCode?: number }).statusCode === 409) await clone.refresh();
    }
  }
  /** Closes the report: the next gesture starts clean. */
  function dismiss() {
    report.value = undefined;
    failed.value = "";
    phase.value = "idle";
  }
  const copy = async (path: string) => {
    const toast = useToast();
    const done = await copyText(path);
    toast.add(done ? { title: t("card.clone.pathCopied"), description: path } : { title: t("card.clone.copyFailed"), description: path, color: "error" });
  };
  return { tree: clone.tree, stale: clone.stale, spent, shown, removable, guarded, phase, asked, report, failed, live, can, ask, cancel, tidy, dismiss, copy };
}

/** "1 retiré · 2 gardés · 3 non traités : relancez": what a tidy did, the parts that are zero left out (the kept ones of a refusal of git count with them). */
export function spentSummary(done: Schemas["CloneTidied"], t: (key: string, named?: Record<string, unknown>, plural?: number) => string): string {
  const parts = [t("card.clone.spent.report.removed", { n: done.removed.length }, done.removed.length)];
  if (done.kept.length) parts.push(t("card.clone.spent.report.kept", { n: done.kept.length }, done.kept.length));
  if (done.left) parts.push(t("card.clone.spent.report.left", { n: done.left }, done.left));
  return parts.join(" · ");
}
