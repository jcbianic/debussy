<script setup lang="ts">
// A card's page under its header: what is asked; its course as a rail in the left column (« À toi », its stages, its decisions), in focus and out of it; beside it, the bar of the artifacts (the pieces of the stage chosen in the rail, then the Diff, the Metrics, the Contract, the Échange, the Journal and the Timeline) above the view open (a type's versions, or its questionnaire, or the talk with its handler, or the diff, or the measure, or the journal, or the journal told as time);
// and, held at its foot, what it awaits: the answer first (one line), then the decisions, and a line that leads to the questions of its handler that
// wait (CardWaiting; the questions are bubbles of the conversation, CardTalkAsks, where the field answers them; a questionnaire's questions are in its tab).
// The page reads and acts; this draws and asks.
import type { CardInstrumentsRead, CardRelationsRead, CardRingOpen } from "../../utils/cardRelations";
import type { CardDagFreshness } from "../../utils/dag";
import type { CardAnswerDrafts, CardBoxDrafts } from "../../utils/cardDrafts";
import type { CardTextView } from "../../utils/cardText";
import type { CardAnswers, CardSource, CardChoice, CardRefusal, CardDetail, CardLinkState, CardReply, CardCost, CardRecap } from "../../utils/cards";
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { CardForYouEntry } from "../../utils/cardForYou";
import type { CardPrototypeMessage } from "../../utils/cardPrototype";
import type { CardTimelineView } from "../../utils/cardTimeline";
import type { JournalDigest, JournalLine, JournalWho } from "~/utils/journal";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{
  detail: CardDetail; tab: string; now: number; reading: Readonly<{ texts: Readonly<Record<number, string>>; sources?: Readonly<Record<number, CardSource>> }>; shown?: number; fresh?: readonly number[]; timeline?: CardTimelineView | null; cost?: CardCost | null; recap?: CardRecap | null; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>;
  telling?: boolean; told?: string;
  lines: readonly JournalLine[]; more?: boolean; journalBusy?: boolean; journalFailure?: string; journalDigest?: JournalDigest;
  links?: Readonly<Record<number, CardLinkState>>; linksBusy?: boolean;
  deciding?: boolean; decideFailure?: string; stale?: CardRefusal | null; dagFresh?: Readonly<Record<string, CardDagFreshness>>; answering?: boolean; answerFailure?: string; review?: CardReview; feedbackWho?: Voice; replying?: boolean; replyFailure?: string;
  proposal?: CardPrototypeMessage | null; prototyping?: boolean; prototypeFailure?: string;
  asking?: { type: string; busy: boolean; failure: string };   // the gesture of the rail awaited or refused (536)
  forYou?: readonly CardForYouEntry[];   // « À toi », which the page reads from the browser
}>();
const decideOpen = defineModel<boolean>("decideOpen", { default: true });   // the verdict band, unfolded: the page holds it (`d`, « Décider »)
const consequences = defineModel<boolean>("consequences", { default: false });   // its consequences, open: the page keeps it for the session
const who = defineModel<JournalWho>("who", { default: "all" });
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const boxDrafts = defineModel<CardBoxDrafts>("boxDrafts", { default: () => ({}) });
const dagLast = defineModel<string>("dagLast", { default: "" });   // the box the arrows chose in the DAG
const box = defineModel<string>("box", { default: "" });
const view = defineModel<CardTextView>("view", { default: "formatted" });   // Formaté, Source or Changements of the texts of the version shown: the page holds it, in the address (`?view=`)
// The party whose conversation is joined from the star (its key; null: none): the page holds it.
const joined = defineModel<string | null>("joined", { default: null });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const emit = defineEmits<{ ask: [type: string]; require: [type: string, step: string]; dismiss: []; want: [parties: string[]]; tab: [id: string]; decide: [choice: CardChoice]; closeStale: []; answer: [a: CardAnswers]; reply: [r: CardReply]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number]; older: []; links: []; tell: []; tidy: []; session: [id: string]; frame: [el: HTMLIFrameElement, mounted: boolean]; version: [n: number]; sendPrototype: []; dropPrototype: [] }>();
// What the talk tab must keep while another tab is open: the replay's time, the ring unfolded and the pill chosen in it (CardTalk).
const talkView = defineModel<"chat" | "tree" | "relations">("lecture", { default: "chat" });
const pair = defineModel<string | null>("pair", { default: null });
const centreName = defineModel<string>("centre", { default: "" });
const at = ref<number | null>(null);
const unfolded = ref<CardRingOpen | null>(null);
const pill = ref<string | null>(null);
const shelf = computed(() => props.detail.groups.flatMap((g) => g.types).find((t) => t.type === props.tab));
/** « N PR » when each link read is a pull request, else « N liens »: one per address. */
const linksHead = computed(() => {
  const items = shelf.value ? cardLinkItems(shelf.value) : [];
  return items.length && items.every((d) => props.links?.[d.id]?.kind === "pull") ? t("card.dash.pulls", { n: items.length }) : t("card.versions.links", { n: items.length });
});
/** The dag of the open tab: the last deposit of its last version, which holds the boxes as they are now. */
const dag = computed(() => shelf.value?.form === "dag" ? shelf.value.versions.at(-1)?.deposits.at(-1) : undefined);
const lands = computed(() => cardLandings(props.detail.course));   // the step each decision goes on to, when it opens the stage the card is in
const opens = computed(() => cardOpensStages(props.detail.course));   // the stage each decision opens, for the consequences of its green option
// While an answer is awaited the verdict is held back: the Director chooses first.
const expected = computed(() => cardAnswerAwaited(props.detail.groups));
/** A box of the dag is open: the page is the answer being given, so the foot does not ask for it again. */
const inBox = computed(() => !!dag.value && !!box.value);
/** The verdicts the Director may take before he is asked (the brick's `ahead`: a questionnaire still waits, or its pieces predate the
 *  answers), offered behind a button so that the answer stays the first gesture; folded again on another card. */
const early = ref(false);
/** The line at the foot that leads to a question that waits: not on the conversation, where the question is a bubble and the field answers it. */
const refer = computed(() => props.detail.waiting.some((l) => l.answerable.length) && !(props.tab === CARD_TALK_TAB && talkView.value === "chat"));
watch(() => props.detail.card.id, () => { early.value = false; });
/** The stage chosen in the rail (E2): that of the piece open at the load, else the stage the card is in; a click on a stage shows its pieces and opens the first (unless the piece open is one of them); `[` and `]` to a piece of another
 *  stage move the choice; a tool keeps it; another card starts again. */
const stage = ref(cardStageChoice(props.detail, props.tab));
watch(() => props.detail.card.id, () => { stage.value = cardStageChoice(props.detail, props.tab); });
watch(() => props.tab, (to) => { const own = cardStageOf(props.detail, to); if (own) stage.value = own; });
/** The open view has its tab in the bar (a piece of the stage chosen, or a tool): the panel is named by it; else, a piece of another stage, it names itself. */
const named = computed(() => props.tab !== CARD_TALK_TAB && (tools.value.includes(props.tab) || cardArtifactBar(props.detail, props.tab, stage.value).groups.some((g) => g.tabs.some((x) => x.tab === props.tab))));
function chooseStage(to: string) {
  stage.value = to;
  const bar = cardArtifactBar(props.detail, props.tab, to);
  if (bar.groups.some((g) => g.tabs.some((x) => x.tab === props.tab))) return;
  const first = bar.groups.find((g) => g.stage)?.tabs[0];
  if (first) emit("tab", first.tab);
}
/** The card's own views, after the pieces in the bar: what they count is theirs (the files of the Diff, the lines of the Journal, the metrics measured, the criteria of the contract). The Diff, which belongs to no stage, leads them. */
const TOOLS: Record<string, { icon: string; label: MessageKey }> = {
  [CARD_DIFF_TAB]: { icon: "i-lucide-file-diff", label: tk("card.tabs.diff") },
  [CARD_METRICS_TAB]: { icon: "i-lucide-chart-no-axes-column", label: tk("card.tabs.metrics") }, [CARD_CONTRACT_TAB]: { icon: "i-lucide-list-checks", label: tk("card.tabs.contract") },
  [CARD_JOURNAL_TAB]: { icon: "i-lucide-scroll-text", label: tk("card.tabs.journal") }, [CARD_TIMELINE_TAB]: { icon: "i-lucide-chart-gantt", label: tk("card.tabs.timeline") },
};
const tools = computed(() => [CARD_DIFF_TAB, CARD_METRICS_TAB, ...(props.detail.contract ? [CARD_CONTRACT_TAB] : []), CARD_JOURNAL_TAB, CARD_TIMELINE_TAB]);
const count = (tab: string) => (tab === CARD_JOURNAL_TAB ? props.detail.journal.length : tab === CARD_METRICS_TAB ? props.detail.measure?.rows.length ?? null : tab === CARD_CONTRACT_TAB ? props.detail.contract?.criteria ?? null : null);
// The tab clicked stays under the pointer (card 532): the page changes its geometry with the tab (the rail, the bar), so the click's place is noted, and once the tab has changed the window is
// scrolled by the gap to the element clicked, measured again (or, if the change replaced it, the element of that tab that is drawn). A tab changed with no click (keys, the address) moves nothing.
const dash = ref<HTMLElement | null>(null);
let clicked: { tab: string; top: number; el: Element } | null = null;
let forgetting: ReturnType<typeof setTimeout> | undefined;   // a click that no tab change follows within 2 s is no longer the one that moved the page
const note = (e: MouseEvent) => {
  const el = (e.target as Element | null)?.closest?.("[data-tab]");
  clicked = el && el.getAttribute("data-tab") !== props.tab ? { tab: el.getAttribute("data-tab")!, top: el.getBoundingClientRect().top, el } : null;
  clearTimeout(forgetting);
  forgetting = setTimeout(() => { clicked = null; }, 2000);
};
watch(() => props.tab, (tab) => {
  const from = clicked;
  clicked = null;
  if (!from || from.tab !== tab) return;
  // the element clicked, if it is still in the page and drawn; else (the change replaced it) the one of that tab that is drawn
  const el = from.el.isConnected && from.el.getClientRects().length ? from.el : [...(dash.value?.querySelectorAll<HTMLElement>(`[data-tab="${CSS.escape(tab)}"]`) ?? [])].find((x) => x.getClientRects().length);
  const gap = el ? el.getBoundingClientRect().top - from.top : 0;
  if (gap) window.scrollBy(0, gap);
}, { flush: "post" });
onBeforeUnmount(() => clearTimeout(forgetting));
</script>

<template>
  <div ref="dash" class="card-dash" data-test="card-dashboard" :data-talk="tab === CARD_TALK_TAB || undefined" data-fill="true" @click.capture="note">
    <BaseClamp v-if="recap" data-test="card-recap-clamp"><CardRecapText :recap="recap" /></BaseClamp>
    <div class="card-split" :data-talk="tab === CARD_TALK_TAB || undefined" data-fill="true">
      <!-- The one rail, in focus and out of it: « À toi », the stages, the decisions. -->
      <CardCourse :detail="detail" :stage="stage" :tab="tab" :asking="asking" @stage="chooseStage" @tab="(to) => emit('tab', to)" @ask="(type) => emit('ask', type)" @require="(type, step) => emit('require', type, step)" @dismiss="emit('dismiss')">
        <template v-if="forYou?.length" #head><CardForYou :items="forYou" :active="tab" @open="(t) => emit('tab', t)" @tidy="emit('tidy')" /></template>
      </CardCourse>
      <div class="card-main">
      <!-- The bar of the artifacts, above the panel in both modes, not in it (the panel is the tabpanel its tabs name): the pieces, then the card's own views. The page puts « Revue N » and « Déplier » in `bar-end`. -->
      <CardArtifactBar :detail="detail" :tab="tab" :stage="stage" :tools="tools" @tab="(to) => emit('tab', to)">
        <template #tools="slot">
          <span class="card-artifact-bar__sep" role="presentation" />
          <button
            v-for="x in tools" :id="`card-tab-${x}`" :key="x" type="button" role="tab" class="card-artifact-bar__tab card-artifact-bar__tab--tool" :aria-selected="tab === x" :tabindex="slot.stop(x) ? 0 : -1" :data-test="`card-tab-${x}`" @click="emit('tab', x)"
          ><UIcon :name="TOOLS[x]!.icon" />{{ tongue.label(TOOLS[x]!.label) }}<slot v-if="x === CARD_DIFF_TAB" name="diff-tally" /><span v-if="count(x) != null" class="card-line__meta num">{{ count(x) }}</span></button>
        </template>
        <template #end><slot name="bar-end" /></template>
      </CardArtifactBar>
      <section class="card-panel" role="tabpanel" :aria-labelledby="named ? `card-tab-${tab}` : undefined" :aria-label="named ? undefined : shelf?.label ?? t('card.tabs.talk')" data-test="card-panel">
        <template v-if="shelf">
          <header v-if="!['file', 'prototype', 'captures', 'server'].includes(shelf.form)" class="card-panel__head">
            <h2>{{ shelf.label }}</h2>
            <small>{{ shelf.form === "link" ? linksHead : `${t("card.dash.versions", { n: shelf.versions.length })} · ${t("card.versions.files", { n: shelf.count })}` }}<template v-if="shelf.open"> · {{ t("card.questions.open", { n: shelf.open }) }}</template></small>
            <UButton
              v-if="shelf.form === 'link' && shelf.count" size="xs" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('card.dash.refresh')"
              :loading="linksBusy" data-test="card-links-refresh" @click="emit('links')"
            />
          </header>
          <p v-if="shelf.description && !shelf.count" class="card-panel__description" data-test="card-description">{{ shelf.description }}</p>
          <CardQuestionnaire v-if="shelf.form === 'questionnaire'" v-model:drafts="answerDrafts" v-model:contexts="contexts" :shelf="shelf" :busy="answering ?? false" :failure="answerFailure ?? ''" @answer="(a) => emit('answer', a)" />
          <CardDag
            v-else-if="shelf.form === 'dag' && dag" v-model:box="box" v-model:last="dagLast" v-model:drafts="boxDrafts" v-model:contexts="contexts" :fresh="dagFresh" :nodes="dag.nodes" :tally="dag.tally" :deposit="dag" :type="shelf.type" :version="{ n: shelf.versions.at(-1)!.n, at: dag.at }" :label="shelf.label"
            :busy="answering ?? false" :failure="answerFailure ?? ''" :working="!!detail.handler && isOngoing(detail.handler.status)" shortcut
            @answer="(a) => emit('answer', a)" @buffer="(item) => emit('buffer', item)"
          />
          <CardCaptures v-else-if="shelf.form === 'captures'" :shelf="shelf" :card="detail.card.id" :pending="review?.items ?? []" @buffer="(item) => emit('buffer', item)" @amend="(i, text) => emit('amendFeedback', i, text)" @discard="(i) => emit('discardFeedback', i)" />
          <template v-else>
            <template v-if="shelf.form === 'prototype'">
              <CardPrototypeProposal v-if="proposal" :text="cardPrototypeProposal(proposal, detail.groups, tongue)" :busy="prototyping ?? false" @send="emit('sendPrototype')" @ignore="emit('dropPrototype')" />
              <BaseNotice v-if="prototypeFailure" tone="bad" icon="i-lucide-circle-alert" data-test="card-prototype-failure">{{ prototypeFailure }}</BaseNotice>
            </template>
            <slot v-if="cardIsWalkthrough(shelf)" name="walkthrough" :type="shelf.type" :n="shelf.versions.at(-1)!.n" />
            <slot v-else-if="shelf.form === 'link' && $slots.links" name="links" :shelf="shelf" />
            <CardVersions v-else v-model:view="view" :shelf="shelf" :card="detail.card.id" :board="detail.card.board" :texts="reading.texts" :sources="reading.sources" :links="links" :shown="shown" :fresh="fresh" :review="review" :who="feedbackWho" @buffer="(item) => emit('buffer', item)" @amend-feedback="(i, text, files) => emit('amendFeedback', i, text, files)" @discard-feedback="(i) => emit('discardFeedback', i)" @show="(n) => emit('version', n)" @frame="(el, mounted) => emit('frame', el, mounted)">
              <template v-if="$slots.server" #server="slot"><slot name="server" :type="shelf.type" :label="shelf.label" :quote="slot.quote" /></template>
            </CardVersions>
          </template>
        </template>
        <CardTalk
          v-else-if="tab === CARD_TALK_TAB" v-model:lecture="talkView" v-model:pair="pair" v-model:centre="centreName" v-model:joined="joined"
          v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:at="at" v-model:open="unfolded" v-model:pill="pill" :detail="detail" :now="now" :relations="relations" :instruments="instruments"
          :telling="telling" :told="told" :replying="replying" :reply-failure="replyFailure" :answering="answering" :answer-failure="answerFailure" @answer="(a) => emit('answer', a)" @reply="(r) => emit('reply', r)" @want="(p) => emit('want', p)" @session="(k) => emit('session', k)" @tab="(to) => emit('tab', to)" @tell="emit('tell')"
        />
        <template v-else-if="tab === CARD_DIFF_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.diff") }}</h2>
            <small>{{ t("card.panel.diffHint") }}</small>
          </header>
          <slot name="diff" />
        </template>
        <template v-else-if="tab === CARD_METRICS_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.metrics") }}</h2>
            <small>{{ t("card.panel.metricsHint") }}</small>
          </header>
          <CardFigures :detail="detail" :cost="cost ?? null" :timeline="timeline ?? null" />
        </template>
        <template v-else-if="tab === CARD_CONTRACT_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.contract") }}</h2>
            <small>{{ t("card.panel.contractHint") }}</small>
          </header>
          <slot name="contract" />
        </template>
        <template v-else-if="tab === CARD_TIMELINE_TAB">
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.timeline") }}</h2>
            <small>{{ t("card.panel.timelineHint") }}</small>
          </header>
          <CardCostSplit v-if="cost" :cost="cost" />
          <CardTimeline v-if="timeline" :timeline="timeline" :outcome="detail.outcome" />
          <BaseEmpty v-else>{{ t("card.panel.readingTimeline") }}</BaseEmpty>
        </template>
        <template v-else>
          <header class="card-panel__head">
            <h2>{{ t("card.tabs.journal") }}</h2>
          </header>
          <BaseJournal v-model:who="who" :lines="lines" :now="now" :scope="`card:${detail.card.id}`" :owner="false" :file-to="(l) => cardArtifactUrl(detail.card.id, l.id)" :attachment-to="(l, f) => cardFileUrl(detail.card.id, f.name)" :digest="journalDigest" :more="more" :busy="journalBusy" :failure="journalFailure" @older="emit('older')" />
        </template>
      </section>
      </div>
    </div>
    <div v-if="(detail.awaited.length || refer || expected.length || detail.ahead.length || stale || detail.contract?.judged) && !(inBox && !refer) && !detail.card.archived_at" class="card-foot">
      <CardStale v-if="stale" :stale="stale" @close="emit('closeStale')" />
      <CardWaiting v-if="refer" :lines="detail.waiting" @open="talkView = 'chat'; emit('tab', CARD_TALK_TAB)" />
      <CardExpected v-if="expected.length && !inBox" :shelves="expected" :card="detail.card" :board-icon="detail.board_icon" :board-name="detail.board_name" @open="(t) => emit('tab', t)" />
      <CardContractTally v-if="detail.contract?.judged" :tally="detail.contract.tally" />
      <CardDecisions
        v-if="detail.awaited.length && !expected.length" v-model:open="decideOpen" v-model:consequences="consequences" :decisions="detail.awaited" :groups="detail.groups" :viewing="tab" :busy="deciding ?? false" :failure="decideFailure ?? ''" :stale="stale" :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" :opens="opens" :lands="lands"
        @decide="(c) => emit('decide', c)" @open="(t) => emit('tab', t)"
      />
      <template v-if="detail.ahead.length && !detail.awaited.length">
        <CardDecisions
          v-if="early" v-model:open="decideOpen" v-model:consequences="consequences" :decisions="detail.ahead" :groups="detail.groups" :viewing="tab" :busy="deciding ?? false" :failure="decideFailure ?? ''" :stale="stale" :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" :opens="opens" :lands="lands"
          @decide="(c) => emit('decide', c)" @open="(t) => emit('tab', t)"
        />
        <UButton v-else color="neutral" variant="outline" icon="i-lucide-gavel" :label="cardAheadText(expected.length > 0, tongue)" data-test="card-ahead-open" @click="early = true" />
      </template>
    </div>
  </div>
</template>
