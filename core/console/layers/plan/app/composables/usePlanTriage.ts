// state kept by name, so that the page (which binds the keys) and the region (which draws) share it
import type { PlanAddressee, PlanBoard, PlanChange, PlanFeatureChoice, PlanForm, PlanIntake, PlanIssue, PlanIssues, PlanMotive } from "../utils/plan";

export function usePlanTriage(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT) {
  const api = usePlanApi();
  const label = useLabel();
  const tongue = useTongue();
  const { said: say } = useNotify();
  const { busy, failure, run } = useAct();
  const scope = computed(() => toValue(cut).boards);   // the boards the page is limited to (none: all): the plan keeps their intakes and those without a board
  const { ready: planReady, plan, error, refresh } = usePlanRead(() => planTriageCut(toValue(cut)));
  const boardsRead = usePlanBoards();
  // The issues are GitHub's: read once when the page opens (in the browser, so that the page is not held by it) and again only when asked,
  // never on a tick: not a polled read. `fresh` is what the next read asks of GitHub, given back to false once asked.
  let fresh = false;
  const issuesRead = useRead<PlanIssues>(() => `plan-issues:${scope.value.join(",")}`, () => { const asked = fresh; fresh = false; return api.issues(asked, scope.value); }, { server: false, lazy: true });
  const issues = computed<PlanIssue[] | undefined>(() => issuesRead.data.value?.issues);
  const issuesFailure = computed(() => (issuesRead.error.value ? errorText(issuesRead.error.value, tongue.value) : issuesRead.data.value?.failure ?? ""));
  // The Directors an intake may be addressed to: a file outside the ledger, read when the page opens, never on a tick.
  const addresseesRead = useRead(...readOf(planReads(api).addressees()));
  const addressees = computed<PlanAddressee[]>(() => addresseesRead.data.value ?? []);
  const reread = async () => { fresh = true; await issuesRead.refresh(); };
  const ready = Promise.all([planReady, boardsRead.ready]).then(() => undefined);

  const intakes = computed<PlanIntake[]>(() => plan.value?.triage ?? []);
  const boards = computed<PlanBoard[]>(() => planBoards(boardsRead.listing.value));
  const scopes = computed(() => planScopes(boardsRead.listing.value));
  const front = useState<string>("plan:front", () => "");
  const form = useState<PlanForm>("plan:form", () => ({ board: "", type: "", brief: "" }));
  const dropping = useState("plan:dropping", () => false);
  const merging = useState("plan:merging", () => false);
  const motive = useState<PlanMotive | null>("plan:motive", () => null);
  const feature = useState<PlanFeatureChoice>("plan:feature", () => ({ feature: "", title: "", destination: "" }));
  const addressee = useState<string>("plan:addressee", () => "");
  const undoing = useState<{ key: string; before: PlanChange; then: PlanChange[] }[]>("plan:undo", () => []);

  const index = computed(() => Math.max(0, intakes.value.findIndex((i) => i.key === front.value)));
  const current = computed<PlanIntake | null>(() => intakes.value[index.value] ?? null);
  const targets = computed(() => (plan.value?.columns ?? []).flatMap((c) => c.tiles).flatMap((t) => (t.intake ? [t.intake] : [])).filter((i) => i.key !== current.value?.key && i.card === null && !i.progress));
  const features = computed(() => planFeatures(plan.value));

  const first = computed(() => intakes.value.length === 0 && !(plan.value?.columns ?? []).some((c) => c.tiles.length) && undoing.value.length === 0);

  const settle = () => { dropping.value = false; merging.value = false; motive.value = null; };
  /** What the intake in front says of itself, as the form does. */
  const said = computed(() => ({ key: current.value?.key, form: planForm(current.value ?? undefined, boards.value, scope.value), feature: current.value?.feature ?? "", addressee: current.value?.addressee ?? "" }));
  // Another intake in front fills the form. The same one that says something else (an agent made it precise, the boards were read) is followed where the Director wrote
  // nothing: « Ranger » would give it back what it said before.
  watch(said, (now, before) => {
    if (!before || before.key !== now.key) { form.value = now.form; feature.value = { feature: now.feature, title: "", destination: "" }; addressee.value = now.addressee; settle(); return; }
    form.value = planFormNext(form.value, before.form, now.form);
    if (feature.value.feature === before.feature) feature.value = { ...feature.value, feature: now.feature };
    if (addressee.value === before.addressee) addressee.value = now.addressee;
  }, { immediate: true });
  watch(() => form.value.board, (board) => { if (!boards.value.find((b) => b.id === board)?.types.some((t) => t.id === form.value.type)) form.value = planFormOn(form.value, board, boards.value); });

  const move = (by: number) => { const to = intakes.value[Math.min(Math.max(index.value + by, 0), intakes.value.length - 1)]; if (to) front.value = to.key; };
  const open = (key: string) => { front.value = key; };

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
    say(said, { action: { label: label(tk("plan.done.undo")), onClick: () => void undo() }, slot: "plan:triage" });
    return true;
  }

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
    if (!planRankable(form.value, feature.value)) return false;   // the key and the form's Enter pass here too, not the button alone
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

  async function undo() {
    const last = undoing.value.at(-1);
    if (!last || busy.value) return false;
    const done = await run(async () => {
      for (const back of [...last.then].reverse()) await api.change(last.key, { ...back });
      await api.change(last.key, { ...last.before });
      undoing.value = undoing.value.slice(0, -1);
      await refresh();
    });
    if (done) { front.value = last.key; say(label(tk("plan.done.undone")), { slot: "plan:triage" }); }
    return done;
  }

  /** An issue taken into the plan: a raw intake like an idea, put in front; the issues are read again (not on GitHub: its answer is cached). */
  async function take(issue: PlanIssue) {
    return run(async () => { const made = await api.take(issue); await Promise.all([refresh(), issuesRead.refresh()]); front.value = made.key; });
  }

  async function capture(idea: { title: string; brief: string }) {
    return run(async () => { const made = await api.idea({ ...idea, ...(planCaptureBoard(toValue(cut)) && { board: planCaptureBoard(toValue(cut)) }) }); await refresh(); front.value = made.key; });
  }

  return { ready, error, scopes, first, intakes, issues, issuesFailure, reread, take, current, index, boards, targets, features, feature, addressees, addressee, form, dropping, merging, motive, busy, failure, move, open, rank, clarify, merge, drop, undo, capture, refresh };
}
