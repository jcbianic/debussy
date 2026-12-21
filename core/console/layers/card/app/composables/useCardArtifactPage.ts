// It shares the card's drafts and the proposal of its prototype with the card's tab (the same storage, per card) and acts as the tab does; `ArtifactPage` draws.
// `f` is the viewer's full screen where there is a viewer, the page's focus elsewhere: one act, never both.
export function useCardArtifactPage(id: Ref<string>, type: Ref<string>, n: Ref<number>) {
  const route = useRoute();
  const tongue = useTongue();
  const card = useCard(id);
  const { data } = card;
  const feedback = useCardFeedback(() => id.value);
  const drafts = useCardDrafts(() => id.value);
  const inbox = useCardPrototypeInbox(() => id.value);
  const proposal = computed(() => (inbox.proposal.value && data.value ? cardPrototypeProposal(inbox.proposal.value, data.value.groups, tongue.value) : ""));
  /** What the prototype proposed, sent: taken off the page first, so that a next proposal may come. */
  const sendPrototype = async () => {
    const m = inbox.proposal.value;
    if (!m) return;
    inbox.drop();
    await card.prototyped(m);
  };
  const shelf = computed(() => data.value?.groups.flatMap((g) => g.types).find((t) => t.type === type.value));
  const version = computed(() => shelf.value?.versions.find((v) => v.n === n.value));
  const latest = computed(() => !!version.value && version.value.n === shelf.value?.versions.at(-1)?.n);
  const deposit = computed(() => {
    const f = Number(route.query.f);
    return version.value?.deposits.find((d) => d.id === f) ?? version.value?.deposits[0];
  });
  const select = (file: number) => navigateTo({ query: { ...route.query, f: String(file) } }, { replace: true });
  const texts = useCardTexts(() => id.value, () => (deposit.value && !deposit.value.pruned && shelf.value?.form !== "link" ? [deposit.value] : []));
  const margin = computed(() => !!deposit.value && !deposit.value.pruned && cardArtifactIsText(deposit.value) && cardLineCommentable(shelf.value?.form ?? ""));
  const sourced = useCardSource(() => id.value, () => deposit.value?.id ?? 0, () => margin.value);
  /** The page's own choice, kept in the address (`?view=`), which the rail's outline follows. What the file offers is known once its source is read (Changements needs a version before it): until then the address is believed. */
  const offered = computed(() => (deposit.value ? cardViewsOf([deposit.value], shelf.value?.form ?? "", sourced.source.value ? { [deposit.value.id]: sourced.source.value } : {}) : null));
  const { view } = useCardView(() => offered.value);
  const outline = computed(() => (view.value === "formatted" && deposit.value && !deposit.value.pruned && cardArtifactIsMarkdown(deposit.value) ? markdownOutline(texts.value[deposit.value.id] ?? "") : []));
  const outlineCounts = computed(() => (deposit.value ? cardFeedbackBySection(feedback.items.value, deposit.value.id, outline.value) : {}));
  const crumbs = computed(() => (data.value ? cardArtifactCrumbs(data.value.card, data.value.board_name, type.value, shelf.value?.label ?? type.value, n.value, tongue.value) : undefined));
  const back = computed(() => parentPath(crumbs.value ?? []) ?? undefined);
  const box = ref("");
  const full = ref(false);
  const zoning = ref(false);
  watch([id, type, n], () => { box.value = ""; full.value = false; zoning.value = false; });
  const dag = useCardDagNav(() => (shelf.value?.form === "dag" ? version.value?.deposits.at(-1)?.nodes ?? [] : []), () => `${id.value}:${type.value}`, box);
  const widened = useCardContexts(() => cardContextDeposit({ form: shelf.value?.form ?? "", versions: version.value ? [version.value] : [] }, box.value));
  const next = () => {
    const to = cardDagReady(version.value?.deposits.at(-1)?.nodes ?? [], box.value, 1);
    return shelf.value?.form === "dag" && to ? () => { box.value = to; } : undefined;
  };
  const aside = useAside();
  const viewed = () => !!version.value && cardArtifactViewed(shelf.value?.form ?? "", deposit.value);
  useCommands(() => ({ "card.focus": viewed() ? undefined : () => asideFocus(aside), "card.text.strike": feedback.strike.value, "thread.next": feedback.steps.value && (() => feedback.steps.value!(1)), "thread.prev": feedback.steps.value && (() => feedback.steps.value!(-1)), "card.question.context": widened.toggle(), "card.dag.back": box.value ? () => { box.value = ""; } : undefined, "card.dag.next": next(), "card.viewer.full": viewed() ? () => { full.value = !full.value; } : undefined, ...(version.value && shelf.value?.form === "prototype" && deposit.value && !deposit.value.pruned ? { "card.viewer.zone": () => { zoning.value = !zoning.value; } } : {}), ...dag.acts() }));
  const answer: typeof card.answer = async (a) => {
    const done = await card.answer(a);
    if (done) box.value = "";
    return done;
  };
  const talking = ref(false);
  const authorArchived = ref(false);
  const authorPrefill = computed(() => (data.value && deposit.value ? cardAuthorMessage(data.value.card, type.value, n.value, deposit.value.name, tongue.value) : ""));
  return { full, zoning, view, outline, outlineCounts, read: sourced.source, feedback, talking, authorArchived, authorPrefill, back, data: card.data, error: card.error, ready: card.ready, answering: card.answering, answer, box, dagLast: dag.last, dagFresh: dag.fresh, boxDrafts: drafts.boxes, prototyping: card.prototyping, answerDrafts: drafts.answers, contexts: widened.contexts, frame: inbox.frame, proposal, dropPrototype: inbox.drop, sendPrototype, shelf, version, latest, deposit, select, texts, crumbs };
}
