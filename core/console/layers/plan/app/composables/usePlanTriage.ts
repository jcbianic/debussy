// The sorting of the intakes still raw: the one in front (j, k), the form that ranks it (board, type, brief), the decisions (rank, make
// precise, merge, drop, each read again at once) and the undo of the last (z, or the toast's button). Its state is kept by name, so that
// the page (which binds the keys) and the region (which draws) share it. No card is born here: a decision changes the plan alone.
import type { PlanAddressee, PlanBoard, PlanChange, PlanFeatureChoice, PlanForm, PlanIntake, PlanIssue, PlanIssues, PlanMotive } from "../utils/plan";

export function usePlanTriage(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT) {
  const api = usePlanApi();
  const label = useLabel();
  const toast = useToast();
  const { busy, failure, run } = useAct();
  const scope = computed(() => toValue(cut).boards);   // the boards the page is limited to (none: all): the plan keeps their intakes and those without a board
  const { ready: planReady, plan, error, refresh } = usePlanRead(() => planTriageCut(toValue(cut)));
  const boardsRead = usePolledRead("plan-boards", () => api.boards(), { outside: true });   // the boards' files: on its period, whatever the ledger says
  // The issues are GitHub's: read once when the page opens (in the browser, so that the page is not held by it) and again only when asked,
  // never on a tick: not a polled read. `fresh` is what the next read asks of GitHub, given back to false once asked.
  let fresh = false;
  const issuesRead = useRead<PlanIssues>(() => `plan-issues:${scope.value.join(",")}`, () => { const asked = fresh; fresh = false; return api.issues(asked, scope.value); }, { server: false, lazy: true });
  const issues = computed<PlanIssue[]>(() => issuesRead.data.value?.issues ?? []);
  const issuesFailure = computed(() => issuesRead.data.value?.failure ?? "");
  // The Directors an intake may be addressed to: a file outside the ledger, read when the page opens, never on a tick.
  const addresseesRead = useRead<PlanAddressee[]>("plan-addressees", () => api.addressees(), { server: false, lazy: true });
  const addressees = computed<PlanAddressee[]>(() => addresseesRead.data.value ?? []);
  const reread = async () => { fresh = true; await issuesRead.refresh(); };
  const ready = Promise.all([planReady, boardsRead.ready]).then(() => undefined);

  const intakes = computed<PlanIntake[]>(() => plan.value?.triage ?? []);
  const boards = computed<PlanBoard[]>(() => planBoards(boardsRead.data.value));
  /** What the page can be limited to: every board, the instance's groups, each board. */
  const scopes = computed(() => planScopes(boardsRead.data.value));
  const front = useState<string>("plan:front", () => "");
  const form = useState<PlanForm>("plan:form", () => ({ board: "", type: "", brief: "" }));
  const dropping = useState("plan:dropping", () => false);
  const merging = useState("plan:merging", () => false);
  const motive = useState<PlanMotive | null>("plan:motive", () => null);
  const feature = useState<PlanFeatureChoice>("plan:feature", () => ({ feature: "", title: "", destination: "" }));
  const addressee = useState<string>("plan:addressee", () => "");   // the login the intake in front is addressed to, empty: whoever arms it
  const undoing = useState<{ key: string; before: PlanChange; then: PlanChange[] }[]>("plan:undo", () => []);   // `then`: what undoes what was done after the sorting (the attachment, the addressee), sent first, the last done first

  const index = computed(() => Math.max(0, intakes.value.findIndex((i) => i.key === front.value)));
  const current = computed<PlanIntake | null>(() => intakes.value[index.value] ?? null);
  /** The other intakes the plan holds that are not armed, where the one in front may be merged. */
  const targets = computed(() => (plan.value?.columns ?? []).flatMap((c) => c.tiles).flatMap((t) => (t.intake ? [t.intake] : [])).filter((i) => i.key !== current.value?.key && i.card === null && !i.progress));
  /** The features the plan has, where the one in front may be ranked. */
  const features = computed(() => planFeatures(plan.value));

  /** Nothing in the plan and nothing decided here: the page is not yet used (the empty list is then a welcome, not « all sorted »). */
  const first = computed(() => intakes.value.length === 0 && !(plan.value?.columns ?? []).some((c) => c.tiles.length) && undoing.value.length === 0);

  const settle = () => { dropping.value = false; merging.value = false; motive.value = null; };
  watch([() => current.value?.key, boards, () => scope.value.join(",")], () => { form.value = planForm(current.value ?? undefined, boards.value, scope.value); feature.value = { feature: current.value?.feature ?? "", title: "", destination: "" }; addressee.value = current.value?.addressee ?? ""; settle(); }, { immediate: true });
  watch(() => form.value.board, (board) => { if (!boards.value.find((b) => b.id === board)?.types.some((t) => t.id === form.value.type)) form.value = planFormOn(form.value, board, boards.value); });

  const move = (by: number) => { const to = intakes.value[Math.min(Math.max(index.value + by, 0), intakes.value.length - 1)]; if (to) front.value = to.key; };
  const open = (key: string) => { front.value = key; };

  /** `change` sent for the intake in front: the toast tells it and offers to undo it; the one after it comes in front. */
  async function decide(change: PlanChange, said: string, also?: (key: string) => Promise<PlanChange[]>) {
    const at = current.value;
    if (!at || busy.value) return false;
    const next = (intakes.value[index.value + 1] ?? intakes.value[index.value - 1])?.key ?? "";
    const done = await run(async () => {
      const changed = await api.change(at.key, change);
      const then = (await also?.(at.key)) ?? [];
      undoing.value = [...undoing.value, { key: at.key, before: changed.before, then }];
      await refresh();
    });
    if (!done) return false;
    front.value = next;
    toast.add({ title: said, actions: [{ label: label(tk("plan.done.undo")), onClick: () => void undo() }] });
    return true;
  }

  /** The feature the form picked, made first when it is new, the intake attached to it: the change that undoes the attachment, if there was one. */
  async function attach(key: string): Promise<PlanChange[]> {
    const pick = feature.value;
    if (!pick.feature || pick.feature === (current.value?.feature ?? "")) return [];
    const target = pick.feature === PLAN_NEW_FEATURE ? (await api.feature({ title: pick.title, destination: pick.destination })).key : pick.feature;
    return [(await api.change(key, { kind: "attached", feature: target })).before];
  }

  /** The Director the form picked, said to the plan when it differs from the intake's own (the plan refuses a login that is no longer active): the change that gives the former back. */
  async function address(key: string): Promise<PlanChange[]> {
    if (addressee.value === (current.value?.addressee ?? "")) return [];
    return [(await api.change(key, { kind: "addressed", addressee: addressee.value })).before];
  }

  const rank = async () => {
    const then = (key: string) => attach(key).then(async (attached) => [...attached, ...(await address(key))]);
    return decide({ kind: "triaged", triage: "ready", board: form.value.board, type: form.value.type, brief: form.value.brief }, label(tk("plan.done.ranked")), then);
  };
  const clarify = () => decide({ kind: "triaged", triage: "unclear" }, label(tk("plan.done.clarified")));
  const merge = (into: string) => decide({ kind: "merged", into }, label(tk("plan.done.merged"), { into: targets.value.find((i) => i.key === into)?.title ?? into }));
  async function drop() {
    if (!motive.value) return false;
    const found = PLAN_MOTIVES.find((m) => m.id === motive.value!.id);
    const reason = planReason(found ? label(found.label) : motive.value.id, motive.value.note);
    return decide({ kind: "dropped", reason }, label(tk("plan.done.dropped"), { reason }));
  }

  /** The last decision given back: what changed the plan is sent again as it was, and that intake is in front again. */
  async function undo() {
    const last = undoing.value.at(-1);
    if (!last || busy.value) return false;
    const done = await run(async () => {
      for (const back of [...last.then].reverse()) await api.change(last.key, { ...back });   // the addressee, the attachment: the intake leaves them before its sorting is given back
      await api.change(last.key, { ...last.before });   // a copy: what the state holds is reactive
      undoing.value = undoing.value.slice(0, -1);
      await refresh();
    });
    if (done) { front.value = last.key; toast.add({ title: label(tk("plan.done.undone")) }); }
    return done;
  }

  /** An issue taken into the plan: a raw intake like an idea, put in front; the issues are read again (not on GitHub: its answer is cached). */
  async function take(issue: PlanIssue) {
    return run(async () => { const made = await api.take(issue); await Promise.all([refresh(), issuesRead.refresh()]); front.value = made.key; });
  }

  /** An idea noted: a raw intake, put in front, born on the board of the scope when it has just one. True when the plan took it. */
  async function capture(idea: { title: string; brief: string }) {
    return run(async () => { const made = await api.idea({ ...idea, ...(planCaptureBoard(toValue(cut)) && { board: planCaptureBoard(toValue(cut)) }) }); await refresh(); front.value = made.key; });
  }

  return { ready, error, scopes, first, intakes, issues, issuesFailure, reread, take, current, index, boards, targets, features, feature, addressees, addressee, form, dropping, merging, motive, busy, failure, move, open, rank, clarify, merge, drop, undo, capture, refresh };
}
