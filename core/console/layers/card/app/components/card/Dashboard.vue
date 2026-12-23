<script setup lang="ts">
// The page reads and acts; this draws and asks. The rail, the bar of the artifacts and the view open sit under the header; what the card awaits is held at the foot.
import type { CardInstrumentsRead, CardRelationsRead, CardRingOpen } from "../../utils/cardRelations";
import type { CardRailGesture } from "../../utils/cardCourse";
import type { CardDagFreshness } from "../../utils/dag";
import type { CardAnswerDrafts, CardBoxDrafts } from "../../utils/cardDrafts";
import type { CardTextView } from "../../utils/cardText";
import type { CardAnswers, CardSource, CardDetail, CardLinkState, CardReply, CardCost, CardRecap } from "../../utils/cards";
import type { CardFeedbackItem, CardReview } from "../../utils/cardFeedback";
import type { CardPrototypeMessage } from "../../utils/cardPrototype";
import type { CardTimelineView } from "../../utils/cardTimeline";
import type { JournalAttachment, JournalDigest, JournalLine, JournalWho } from "~/utils/journal";
import type { Voice } from "~/utils/persona";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{
  detail: CardDetail; tab: string; clock: () => number; reading: Readonly<{ texts: Readonly<Record<number, string>>; sources?: Readonly<Record<number, CardSource>> }>; shown?: number; fresh?: readonly number[]; timeline?: CardTimelineView | null; cost?: CardCost | null; recap?: CardRecap | null; relations?: CardRelationsRead | null; instruments?: Readonly<Record<string, CardInstrumentsRead>>;
  telling?: boolean; told?: string;
  lines: readonly JournalLine[]; more?: boolean; journalBusy?: boolean; journalFailure?: string; journalDigest?: JournalDigest;
  links?: Readonly<Record<number, CardLinkState>>; linksBusy?: boolean;
  dagFresh?: Readonly<Record<string, CardDagFreshness>>; answering?: boolean; answerFailure?: string; review?: CardReview; feedbackWho?: Voice; replying?: boolean; replyFailure?: string;
  proposal?: CardPrototypeMessage | null; prototyping?: boolean; prototypeFailure?: string;
  asking?: { type: string; busy: boolean; failure: string };
}>();
// The journal's links, functions of the dashboard: an arrow of its template is a new prop at each render, and every line is drawn again.
const fileTo = (l: JournalLine) => cardArtifactUrl(props.detail.card.id, l.id);
const attachmentTo = (_l: JournalLine, f: JournalAttachment) => cardFileUrl(props.detail.card.id, f.name);
const who = defineModel<JournalWho>("who", { default: "all" });
const message = defineModel<string>("message", { default: "" });
const files = defineModel<File[]>("files", { default: () => [] });
const answerDrafts = defineModel<CardAnswerDrafts>("answerDrafts", { default: () => ({}) });
const boxDrafts = defineModel<CardBoxDrafts>("boxDrafts", { default: () => ({}) });
const dagLast = defineModel<string>("dagLast", { default: "" });
const box = defineModel<string>("box", { default: "" });
const view = defineModel<CardTextView>("view", { default: "formatted" });
const joined = defineModel<string | null>("joined", { default: null });
const contexts = defineModel<Set<string>>("contexts", { default: () => new Set<string>() });
const emit = defineEmits<{ rail: [gesture: CardRailGesture]; want: [parties: string[]]; tab: [id: string]; answer: [a: CardAnswers]; reply: [r: CardReply]; buffer: [item: CardFeedbackItem]; amendFeedback: [index: number, text: string, files?: File[]]; discardFeedback: [index: number]; older: []; links: []; tell: []; session: [id: string]; frame: [el: HTMLIFrameElement, mounted: boolean]; version: [n: number]; sendPrototype: []; dropPrototype: [] }>();
const talkView = defineModel<"chat" | "tree" | "relations">("lecture", { default: "chat" });
const pair = defineModel<string | null>("pair", { default: null });
const centreName = defineModel<string>("centre", { default: "" });
const at = ref<number | null>(null);
const unfolded = ref<CardRingOpen | null>(null);
const pill = ref<string | null>(null);
const shelf = computed(() => props.detail.groups.flatMap((g) => g.types).find((t) => t.type === props.tab));
const linksHead = computed(() => {
  const items = shelf.value ? cardLinkItems(shelf.value) : [];
  return items.length && items.every((d) => props.links?.[d.id]?.kind === "pull") ? t("card.dash.pulls", { n: items.length }) : t("card.versions.links", { n: items.length });
});
const dag = computed(() => shelf.value?.form === "dag" ? shelf.value.versions.at(-1)?.deposits.at(-1) : undefined);
// While an answer is awaited the verdict is held back: the Director chooses first.
const expected = computed(() => cardAnswerAwaited(props.detail.groups));
const inBox = computed(() => !!dag.value && !!box.value);
const refer = computed(() => props.detail.waiting.some((l) => l.answerable.length) && !(props.tab === CARD_TALK_TAB && talkView.value === "chat"));
/** The stage chosen in the rail: that of the piece open at the load, else the stage the card is in. `[` and `]` to a piece of another stage move the choice; a tool keeps it; another card starts again. */
const stage = ref(cardStageChoice(props.detail, props.tab));
/** Under 900 px the talk folds the course behind a button (card.css); wider, it is always there. */
const courseOpen = ref(false);
const courseId = useId();
watch([() => props.detail.card.id, () => props.tab], () => { courseOpen.value = false; });
watch(() => props.detail.card.id, () => { stage.value = cardStageChoice(props.detail, props.tab); });
watch(() => props.tab, (to) => { const own = cardStageOf(props.detail, to); if (own) stage.value = own; });
const named = computed(() => props.tab !== CARD_TALK_TAB && (tools.value.includes(props.tab) || cardArtifactBar(props.detail, props.tab, stage.value).groups.some((g) => g.tabs.some((x) => x.tab === props.tab))));
function chooseStage(to: string) {
  stage.value = to;
  const bar = cardArtifactBar(props.detail, props.tab, to);
  if (bar.groups.some((g) => g.tabs.some((x) => x.tab === props.tab))) return;
  const first = bar.groups.find((g) => g.stage)?.tabs[0];
  if (first) emit("tab", first.tab);
}
const TOOLS: Record<string, { icon: string; label: MessageKey }> = {
  [CARD_DIFF_TAB]: { icon: "i-lucide-file-diff", label: tk("card.tabs.diff") },
  [CARD_METRICS_TAB]: { icon: "i-lucide-chart-no-axes-column", label: tk("card.tabs.metrics") }, [CARD_CONTRACT_TAB]: { icon: "i-lucide-list-checks", label: tk("card.tabs.contract") },
  [CARD_JOURNAL_TAB]: { icon: "i-lucide-scroll-text", label: tk("card.tabs.journal") }, [CARD_TIMELINE_TAB]: { icon: "i-lucide-chart-gantt", label: tk("card.tabs.timeline") },
};
const tools = computed(() => [...(props.detail.codes ? [CARD_DIFF_TAB] : []), CARD_METRICS_TAB, ...(props.detail.contract ? [CARD_CONTRACT_TAB] : []), CARD_JOURNAL_TAB, CARD_TIMELINE_TAB]);
const count = (tab: string) => (tab === CARD_JOURNAL_TAB ? props.detail.journal.length : tab === CARD_METRICS_TAB ? props.detail.measure?.rows.length ?? null : tab === CARD_CONTRACT_TAB ? props.detail.contract?.criteria ?? null : null);
// The tab clicked stays under the pointer: the page changes its geometry with the tab (the rail, the bar), so the click's place is noted and, once the tab has changed, the window is scrolled by the gap to the element clicked, measured again.
// A tab changed with no click (keys, the address) moves nothing.
const dash = ref<HTMLElement | null>(null);
let clicked: { tab: string; top: number; el: Element } | null = null;
let forgetting: ReturnType<typeof setTimeout> | undefined;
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
  const el = from.el.isConnected && from.el.getClientRects().length ? from.el : [...(dash.value?.querySelectorAll<HTMLElement>(`[data-tab="${CSS.escape(tab)}"]`) ?? [])].find((x) => x.getClientRects().length);
  const gap = el ? el.getBoundingClientRect().top - from.top : 0;
  if (gap) window.scrollBy(0, gap);
}, { flush: "post" });
onBeforeUnmount(() => clearTimeout(forgetting));
</script>

<template>
  <div ref="dash" class="card-dash" data-test="card-dashboard" :data-talk="tab === CARD_TALK_TAB || undefined" data-fill="true" @click.capture="note">
    <BaseClamp v-if="recap" data-test="card-recap-clamp"><CardRecapText :recap="recap" /></BaseClamp>
    <UButton class="card-course-fold" size="sm" color="neutral" variant="outline" :label="t('card.course.fold')" :trailing-icon="courseOpen ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" :aria-expanded="courseOpen" :aria-controls="courseId" data-test="card-course-fold" @click="courseOpen = !courseOpen" />
    <div class="card-split" :data-course="courseOpen || undefined" :data-talk="tab === CARD_TALK_TAB || undefined" data-fill="true">
      <CardCourse :id="courseId" :detail="detail" :stage="stage" :tab="tab" :asking="asking" @stage="chooseStage" @tab="(to) => emit('tab', to)" @ask="(type) => emit('rail', { ask: type })" @require="(type, step) => emit('rail', { require: type, step })" @dismiss="emit('rail', { dismiss: true })">
        <template v-if="$slots['for-you']" #head><slot name="for-you" /></template>
      </CardCourse>
      <div class="card-main">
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
          <CardQuestionnaireRegion v-if="shelf.form === 'questionnaire'" v-model:drafts="answerDrafts" v-model:contexts="contexts" :card="String(detail.card.id)" :shelf="shelf" :busy="answering ?? false" :failure="answerFailure ?? ''" @answer="(a) => emit('answer', a)" />
          <CardDag
            v-else-if="shelf.form === 'dag' && dag" v-model:box="box" v-model:last="dagLast" v-model:drafts="boxDrafts" v-model:contexts="contexts" :fresh="dagFresh" :nodes="dag.nodes" :tally="dag.tally" :deposit="dag" :type="shelf.type" :version="{ n: shelf.versions.at(-1)!.n, at: dag.at }" :label="shelf.label"
            :busy="answering ?? false" :failure="answerFailure ?? ''" :working="!!detail.handler && isOngoing(detail.handler.status)" shortcut
            @answer="(a) => emit('answer', a)" @buffer="(item) => emit('buffer', item)"
          />
          <CardCapturesRegion v-else-if="shelf.form === 'captures'" :card="String(detail.card.id)" :shelf="shelf" />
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
          v-model:message="message" v-model:files="files" v-model:answer-drafts="answerDrafts" v-model:contexts="contexts" v-model:at="at" v-model:open="unfolded" v-model:pill="pill" :detail="detail" :clock="clock" :relations="relations" :instruments="instruments"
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
          <BaseJournal v-model:who="who" :lines="lines" :clock="clock" :scope="`card:${detail.card.id}`" :owner="false" :file-to="fileTo" :attachment-to="attachmentTo" :digest="journalDigest" :more="more" :busy="journalBusy" :failure="journalFailure" @older="emit('older')" />
        </template>
      </section>
      </div>
    </div>
    <div v-if="($slots.verdict || refer || expected.length || detail.held.length || detail.contract?.judged) && !(inBox && !refer && !$slots.verdict) && !detail.card.archived_at" class="card-foot" data-foot-bar>
      <CardWaiting v-if="refer" :lines="detail.waiting" :other="detail.for_reader ? '' : detail.card.director_name" @open="talkView = 'chat'; emit('tab', CARD_TALK_TAB)" />
      <CardExpected v-if="expected.length && !inBox" :shelves="expected" :other="detail.for_reader ? '' : detail.card.director_name" @open="(t) => emit('tab', t)" />
      <CardContractTally v-if="detail.contract?.judged" :tally="detail.contract.tally" />
      <slot name="verdict" />
      <CardHeld v-if="detail.held.length && !detail.awaited.length" :held="detail.held" />
    </div>
  </div>
</template>
