// A card's page, on its board or on none: the card (useCard), its open tab (`?vue=`, and `?v=`, the version of a type it shows, else the one it opens on: the first entry of « À toi », `cardOpening`; and `?view=`, how its texts are shown: Formaté, Source or Changements, which is not `?vue=`),
// its journal, the texts of the open tab's
// deposits, the state of its links (read from GitHub apart from the card), and its timeline (its journal told as time) and the split of its cost, which only
// its tab reads: it asks for the card's sessions' runs, so it is read when that tab opens, again when a line is written or a
// session's run starts or ends, and every 10 s while the card goes on; and the conversation with its handler, read while its tab is open, and its relations, read while the Relations view or the Tree is the one shown (the Tree is drawn from them). Both card pages orchestrate through here; the dashboard draws.
export function useCardPage(id: Ref<string>) {
  const tongue = useTongue();
  const route = useRoute();
  const card = useCard(id);
  const { data } = card;
  const waiting = useCardAwaiting(id, () => data.value?.card.board);
  const journal = useJournal(() => `card:${id.value}`, { changed: () => data.value?.journal.length });
  const talking = ref(false);   // whether the talk tab is open: set below, for the tab is computed from what is seen
  const pieces = computed(() => cardCourseRows(data.value ?? { course: [], groups: [] }).flatMap((r) => (r.kind === "piece" && r.version ? [{ type: r.tab, version: r.version }] : [])));
  const shownPiece = ref<{ type: string; version: number } | null>(null);   // the piece the reading shows and its version, read once shown: set below, from the tab and its version
  const seen = useCardSeen(() => id.value, () => (data.value ? data.value.handler?.runs ?? 0 : undefined), () => talking.value, { pieces: () => pieces.value, shown: () => shownPiece.value });
  // The tab it opens on is fixed once what was read is known: a verdict taken, or a message read, must not move the page off its tab.
  // Loaded directly (the page the server drew is hydrating) it keeps the tab the server chose (card 532): what only the browser knows, a message not read, a piece new, goes into « À toi » and does not change the tab under the Director's eyes.
  // A card reached from the console (not hydrating), and a card after it, take their news before they are drawn.
  let direct = import.meta.client && useNuxtApp().isHydrating;
  const opening = ref<string | null>(null);
  const opens = (news: CardNews) => (data.value ? cardOpening(data.value, news) : CARD_JOURNAL_TAB);   // the first entry of « À toi », from the same news as its first list (useCardForYou)
  const tab = computed(() => cardTab(route.query.vue, data.value?.groups ?? [], opening.value ?? opens({ talk: false, pieces: [] })));
  watch(id, () => { opening.value = null; direct = false; });
  watch(seen.taken, (t) => { if (t && opening.value === null) opening.value = opens(direct ? { talk: false, pieces: [] } : { talk: seen.opened.value, pieces: seen.arrived.value }); });
  watch(tab, (t) => { talking.value = t === CARD_TALK_TAB; }, { immediate: true });
  /** Opens a tab; the address keeps it. */
  const setTab = (t: string) => {
    const { v: _, view: __, ...rest } = route.query;   // a version, and the view of its texts, are a tab's: the next tab opens on its newest, Formatted
    return navigateTo({ query: { ...rest, vue: t } }, { replace: true });
  };
  const shelf = computed(() => data.value?.groups.flatMap((g) => g.types).find((t) => t.type === tab.value));
  const version = useCardVersion(() => shelf.value, () => `${id.value}/${tab.value}`);
  watch(() => { const n = version.shown.value; return shelf.value && n && shelf.value.versions.some((v) => v.n === n) ? `${shelf.value.type}:${n}` : ""; },
    (at) => { const i = at.lastIndexOf(":"); shownPiece.value = at ? { type: at.slice(0, i), version: Number(at.slice(i + 1)) } : null; }, { immediate: true });
  /** `f`: the card's focus, folded or unfolded: given on an artifact alone (the Échange and the Journal keep their three columns, and `f` is left to the browser). */
  const aside = useAside();
  const focus = () => (data.value && cardIsArtifact(data.value, tab.value) ? () => asideFocus(aside) : undefined);
  // « À toi »: what waits for the Director (the brick's, then the browser's: an unread message, the pieces new), see useCardForYou.
  const { forYou, tidy, next: forYouNext } = useCardForYou(() => id.value, () => data.value, seen);
  const box = ref("");   // the box of a dag that is open (empty: the DAG in full); the page holds it, the dag draws it
  watch([id, tab], () => { box.value = ""; });
  /** The ready box after the one open, when there is one and it is not the one open: the act of « Prochaine boîte prête ». */
  const dagNext = () => {
    const to = cardDagReady(shelf.value?.versions.at(-1)?.deposits.at(-1)?.nodes ?? [], box.value, 1);
    return to ? () => { box.value = to; } : undefined;
  };
  const dag = useCardDagNav(() => (shelf.value?.form === "dag" ? shelf.value.versions.at(-1)?.deposits.at(-1)?.nodes ?? [] : []), () => `${id.value}:${shelf.value?.type ?? ""}`, box);
  const widened = useCardContexts(() => cardContextDeposit(shelf.value, box.value));   // the wider contexts unfolded, and `c` on the current deposit of the open tab (of a dag, on the box open)
  const verdict = useCardVerdict(id);   // the verdict band at the foot: unfolded or not, and its consequences
  // What the Director has read, for his decision (`seen`, ADR 0102): the card as it was when it was first read, and as it is when the band opens again; an act of his own, and the reading that follows a refusal, move it too (useCard, useCardDecide), a read the ledger's changes bring never does.
  let readCard = "";
  watch([id, () => data.value?.card.id], () => { if (data.value && String(data.value.card.id) === id.value && readCard !== id.value) { readCard = id.value; card.catchUp(); } }, { immediate: true });
  watch(verdict.open, (o) => { if (o) card.catchUp(); });
  const pausing = useCardPause(id, card.refresh);
  const relieving = useCardRelief(id, card.refresh);
  const theming = useCardTheme(id, card.refresh, () => data.value?.card.board ?? "");
  /** The page of the parent card: given on a sub-card alone (not on the parent card, nor on a card out of any split). */
  const motherPage = () => {
    const split = data.value?.split;
    return split && split.parent !== data.value!.card.id ? () => void navigateTo(cardPath({ id: split.parent })) : undefined;
  };
  const togglePause = () => (data.value?.activity.paused_since ? pausing.resume() : pausing.pause());
  // The card's commands (ADR 0031; the pages' meta declares them): the focus (the Diff tab's are its region's, useCardDiff); unfolding or folding the verdict band, when a decision awaits; putting the card aside or back; unfolding the wider contexts of a questionnaire.
  useCommands(() => ({
    ...cardActs(
      focus(),
      data.value && !data.value.card.archived_at ? togglePause : undefined,
      widened.toggle(),
      box.value ? () => { box.value = ""; } : undefined,
      shelf.value?.form === "dag" ? dagNext() : undefined,
      data.value?.awaited.length && !data.value.card.archived_at && !cardAnswerAwaited(data.value.groups).length ? verdict.toggle : undefined,   // `d`: only where the band is drawn
      (by) => { const to = cardArtifactStep(data.value ?? { course: [], groups: [] }, tab.value, by); if (to) void setTab(to); },   // `[` and `]`: along the artifacts
      forYouNext(() => tab.value, (to) => void setTab(to)),   // `n`: the next entry of « À toi »
      motherPage(),   // `U`: from a sub-card, its parent card's page
    ),
    ...dag.acts(),
  }));
  // The texts of the version shown; a dag is always read at its last version (the boxes as they are now), whatever the version pinned.
  const texts = useCardTexts(() => id.value, () => (shelf.value?.form === "dag" ? shelf.value.versions.at(-1) : shelf.value?.versions.find((v) => v.n === version.shown.value))?.deposits.filter((d) => !d.pruned) ?? []);
  // The sources of the version's files of text when its form comments them by lines (`cardLineCommentable`): the tab draws them with their margin.
  const sources = useCardSources(() => id.value, () => (shelf.value && cardLineCommentable(shelf.value.form) ? shelf.value.versions.find((v) => v.n === version.shown.value)?.deposits.filter((d) => !d.pruned) ?? [] : []));
  // Formaté, Source or Changements of the version's texts, kept in the address (`?view=`, beside `?vue=`, the tab): what it offers is known once the sources are read, so the address is believed until then.
  const { view } = useCardView(() => {
    const open = shelf.value?.versions.find((v) => v.n === version.shown.value);
    return open && shelf.value && shelf.value.form !== "link" ? cardViewsOf(open.deposits, shelf.value.form, sources.value) : null;
  });
  /** What was read of the version's texts: their words and their sources, which the dashboard draws. */
  const reading = computed(() => ({ texts: texts.value, sources: sources.value }));
  const linked = () => data.value?.groups.flatMap((g) => g.types).filter((t) => t.form === "link").flatMap((t) => t.versions.flatMap((v) => v.deposits.map((d) => d.id))) ?? [];
  const links = useCardLinks(() => id.value, linked);
  const api = useCardsApi();
  const metricsOpen = ref(false);   // the rail's figures come from the timeline: read once they are asked for, like its tab
  const timing = computed(() => tab.value === CARD_TIMELINE_TAB || tab.value === CARD_METRICS_TAB || metricsOpen.value);
  const timed = usePolledRead(() => `card-timeline-${id.value}:${timing.value}`, () => (timing.value ? api.timeline(id.value) : Promise.resolve(null)), {
    watch: [id, timing], ms: 10_000, when: () => timing.value && !!data.value && !data.value.card.archived_at,
  });
  const timeline = computed(() => timed.data.value ?? null);
  const changes = computed(() => (data.value ? `${data.value.journal.length}|${data.value.sessions.map((s) => `${s.id}:${s.runs}:${s.status}`).join(",")}` : ""));
  const recapped = useCardRecap(id, () => data.value?.recapped_at);   // read once it exists and again when a new one is written
  const costed = useCardCost(id, computed(() => !!data.value), () => changes.value);   // the cost, in the rail and beside the timeline: read when the card moved, never on a tick
  watch(changes, (now, before) => { if (before && now !== before && timing.value) void timed.refresh(); });
  // The view of the talk tab (`?lecture=`, next to `?vue=`); its relations are read while it is the one shown, and again when the handler's runs change.
  const { lecture, centre } = useCardLecture();
  // The tree is drawn from the same reading, so it is read while either view is the one shown.
  const related = useCardRelations(() => id.value, () => tab.value === CARD_TALK_TAB && lecture.value !== "chat" && !!data.value?.handler,
    () => (data.value?.handler ? `${data.value.handler.runs}:${data.value.handler.status}` : null));
  // What the star's centre and the delegate chosen used (the dashboard says which): read on demand, again when their runs change, never on a tick.
  // The exchange chosen (`a|b`) is held here, above the star and the tree, which both show it: it stays chosen from one view to the other.
  const pair = ref<string | null>(null);
  watch(id, () => { pair.value = null; });
  // The party whose conversation is joined from the star: its key, let go of with the card and with the view. Its session is read on the relations as they are now, replay or not.
  const joined = ref<string | null>(null);
  watch(id, () => { joined.value = null; });
  watch(lecture, (v) => { if (v !== "relations") joined.value = null; });
  const wanting = ref<string[]>([]);
  const runsOf = (key: string) => related.relations.value?.parties.find((p) => p.key === key)?.runs.map((r) => `${r.session}:${r.n}:${r.status}`).join(",") ?? "";
  const instrumented = useCardInstruments(() => id.value, () => wanting.value.map((party) => ({ party, signature: runsOf(party) })),
    () => tab.value === CARD_TALK_TAB && lecture.value === "relations" && !!related.relations.value);
  const wantInstruments = (parties: string[]) => { wanting.value = parties; };
  /** Decided, the Director is led to the first card that waits in the column the card was decided in (the brick's order), else to the first of the board; if none waits the card stays (card 497). */
  const column = useCardColumn(id);
  const decide: typeof card.decide = async (choice) => {
    const from = column.rows();   // before the verdict: the card decided leaves its column
    const done = await card.decide(choice);
    if (done) {
      await waiting.refresh();
      const to = waiting.after(from);
      if (to) await navigateTo(cardPath(to.card));
    }
    return done;
  };
  const inbox = useCardPrototypeInbox(() => id.value);
  const feedback = useCardFeedback(() => id.value);
  useCommands(() => ({ "card.text.strike": feedback.strike.value }));   // ⌫: only while the text holds a selection
  const drafts = useCardDrafts(() => id.value);   // what is begun in the questionnaire and the boxes of a dag: the card's tab and its artifacts' pages draw the same
  /** The proposal of a prototype, sent: taken off the page first, so that the Director sees what comes of it and a next proposal may come. */
  const sendPrototype = async () => {
    const m = inbox.proposal.value;
    if (!m) return;
    inbox.drop();
    await card.prototyped(m);
  };
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([card.ready, journal.ready, timed.ready]).then(() => undefined);
  useCrumbs(() => (data.value?.card.board ? cardCrumbs(data.value.card, data.value.board_name, tab.value, data.value.groups, tongue.value) : undefined));
  /** A box sent, the Director is back at the DAG; a refusal leaves the box open, its why in `answering.failure`, its draft whole. */
  const answer: typeof card.answer = async (a) => {
    const done = await card.answer(a);
    if (done) box.value = "";
    return done;
  };
  return { ...card, decideOpen: verdict.open, consequences: verdict.consequences, unfoldVerdict: verdict.unfold, box, dagLast: dag.last, dagFresh: dag.fresh, boxDrafts: drafts.boxes, answer, metricsOpen, pausing, relieving, theming, answerDrafts: drafts.answers, contexts: widened.contexts, feedback, decide, frame: inbox.frame, proposal: inbox.proposal, dropPrototype: inbox.drop, sendPrototype, unread: seen.unread, forYou, tidy, pair, lecture, centre, joined, relations: related.relations, instruments: instrumented.reads, wantInstruments, awaitingCount: waiting.count, awaitingNext: waiting.next, ready, journal, tab, setTab, shown: version.shown, fresh: version.fresh, showVersion: version.show, reading, view, links, timeline, cost: costed.data, recap: recapped.data };
}
