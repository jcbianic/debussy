<script setup lang="ts">
// A card's rail, from « where is it? » to the settings: what it is doing or awaits, where it is on its course and what it cost
// (RailSummary), its split when it is in one (RailSplit, ADR 0069), its description (a fold of four lines, files included), the Director's feedback waiting to be sent (CardFeedback, opened again whenever one joins it), the conversations: the agents that intervened, the handler first, each one a click from a conversation with the card in its context and unfolding on its sessions (RailAgents), what it cost and to whom (RailCost), its board's targets and where it stands to them, open when one is over (RailTargets, ADR 0078), its figures (RailMetrics, read when opened), its measure (RailQuality) under « N hors plage » (RangeSignal, card 262), open when one figure is out, what the Director asked for
// (Demandes), and, folded, its settings: its facts (no move: its handler moves it, ADR 0065), its type (a stray says so, its board's steward puts it back), a line to its journal, and archiving it
// (BaseArchive, in two steps; it is kept with its journal, but its state no longer changes), or, archived, unarchiving it (one step).
import type { CardCost, CardDetail, CardLinkState, CardWrite } from "../../utils/cards";
import type { CardFeedbackGroup, CardFeedbackItem } from "../../utils/cardFeedback";
import type { CardTimelineView } from "../../utils/cardTimeline";
import type { AskBody } from "../../../../../app/utils/ask";
import type { Voice } from "~/utils/persona";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = withDefaults(
  defineProps<{
    detail: CardDetail; busy: boolean; failure: string; writing?: boolean; wrote?: string; asking?: boolean; askFailure?: string;
    now?: number; links?: Readonly<Record<number, CardLinkState>>; cost?: CardCost | null; timeline?: CardTimelineView | null;
    feedback?: readonly CardFeedbackGroup[]; feedbackTo?: string; feedbackWho?: Voice; feedbackSending?: boolean; feedbackFailure?: string;
    unread?: boolean; evolve?: boolean; talking?: boolean; talkFailure?: string; talked?: string; relieving?: boolean; relieveFailure?: string;
  }>(),
  { feedback: () => [], feedbackTo: "", feedbackWho: () => directorVoice(null), feedbackSending: false, feedbackFailure: "", unread: false, evolve: false, writing: false, wrote: "", asking: false, askFailure: "", now: 0, links: () => ({}), cost: null, timeline: null, talking: false, talkFailure: "", talked: "", relieving: false, relieveFailure: "" },
);
const line = defineModel<CardWrite>("line", { default: () => ({ kind: "", text: "" }) });
const metricsOpen = defineModel<boolean>("metrics", { default: false });
const emit = defineEmits<{ evolve: []; type: [to: string]; archive: []; unarchive: []; write: []; demand: [ask: AskBody]; open: [tab: string]; decide: []; talk: [say: { agent: string; text: string; files?: File[] }]; relieve: [reason: string]; sendFeedback: [summary: string]; discardFeedback: [index: number]; amendFeedback: [index: number, text: string, files?: File[]]; openFeedback: [group: CardFeedbackGroup, item: CardFeedbackItem] }>();
const lineFiles = computed({ get: () => line.value.files ?? [], set: (files: File[]) => { line.value = { ...line.value, files }; } });
const lineText = computed({ get: () => line.value.text, set: (text: string) => { line.value = { ...line.value, text }; } });
function pickKind(e: Event) { line.value = { ...line.value, kind: (e.target as HTMLSelectElement).value }; }
const retype = ref("");
const ask = ref(emptyAsk());
const asked = computed(() => askBody(ask.value));
const askable = computed(() => !!card.value.board && !card.value.archived_at && !!props.detail.type?.artifacts.length);
function submitAsk() { if (asked.value) emit("demand", asked.value); }
watch(() => props.asking, (now, was) => { if (was && !now && !props.askFailure) ask.value = emptyAsk(); });   // done: empty again; refused: kept, to be corrected
const card = computed(() => props.detail.card);
const feedbackCount = computed(() => props.feedback.reduce((n, g) => n + g.rows.length, 0));
const feedbackOpen = ref(true);   // the buffer's section, right under « where is it? »: opened again whenever a comment joins it
watch(feedbackCount, (n, was) => { if (n > was) feedbackOpen.value = true; });
const agentsFlag = computed(() => (props.detail.handler?.awaits ? { kind: "awaits" as const, label: t("card.rail.awaitsOne") } : props.unread ? { kind: "new" as const, label: t("card.rail.newMessage") } : undefined));   // what waits, said in the head even folded: the handler awaits the Director, else it spoke unread
const summaryFlag = computed(() => (cardRailAction(props.detail, props.links, tongue.value)?.decide ? { kind: "awaits" as const, label: t("card.rail.awaitsYou") } : undefined));   // a decision awaits
const targets = computed(() => cardRailTargets(props.detail.targets, tongue.value));
const rangeHead = computed(() => cardRangeSignal(props.detail.signal, tongue.value).head);   // « N hors plage », said by the head of the fold even shut
const facts = computed(() => [
  ...(card.value.board ? [{ label: t("card.rail.factType"), value: props.detail.type?.label || card.value.type || t("card.rail.noType") }] : []),
  ...(card.value.board ? [{ label: t("card.rail.factIssue"), value: cardOutcomeText(props.detail.outcome, tongue.value) }] : []),
  { label: t("card.rail.factBy"), value: card.value.requester_name },
  { label: t("card.rail.factCreated"), value: shortTime(card.value.created_at) },
  { label: t("card.rail.factUpdated"), value: shortTime(card.value.updated_at) },
  ...(card.value.archived_at ? [{ label: t("card.rail.factArchived"), value: shortTime(card.value.archived_at) }] : []),
]);
function submitType() { if (retype.value) { emit("type", retype.value); retype.value = ""; } }
</script>

<template>
  <BaseFold name="card-rail-summary" :title="t('card.rail.summary')" icon="i-lucide-gauge" :flag="summaryFlag"><CardRailSummary :detail="detail" :links="links" :now="now" @open="(tab) => emit('open', tab)" @decide="emit('decide')" /></BaseFold>
  <BaseFold v-if="detail.split" name="card-rail-split" :title="t('card.split.title')" icon="i-lucide-split" :count="detail.split.total"><CardRailSplit :split="detail.split" :card="card.id" /></BaseFold>
  <BaseFold v-if="card.brief || card.brief_files.length" name="card-rail-brief" :title="t('card.dash.description')" icon="i-lucide-align-left">
    <BaseClamp class="card-brief" data-test="card-brief">
      <BaseMarkdown v-if="card.brief" :text="card.brief" />
      <ul v-if="card.brief_files.length" class="card-brief__files">
        <li v-for="f in card.brief_files" :key="f.name"><a :href="cardFileUrl(card.id, f.name)" target="_blank" rel="noopener" class="card-link" data-test="card-brief-file"><img v-if="f.image" :src="cardFileUrl(card.id, f.name)" :alt="attachedName(f.name)" loading="lazy">{{ attachedName(f.name) }}</a></li>
      </ul>
    </BaseClamp>
  </BaseFold>
  <BaseFold v-if="card.board" v-model:open="feedbackOpen" name="card-rail-feedback" :title="t('card.feedback.title')" icon="i-lucide-message-square-text" :count="feedbackCount" :tone="feedbackCount ? 'active' : undefined">
    <CardFeedback :groups="feedback" :to="feedbackTo" :who="feedbackWho" :sending="feedbackSending" :failure="feedbackFailure" @send="(summary) => emit('sendFeedback', summary)" @discard="(i) => emit('discardFeedback', i)" @amend="(i, text, files) => emit('amendFeedback', i, text, files)" @open="(g, item) => emit('openFeedback', g, item)" />
  </BaseFold>
  <BaseFold v-if="card.board" name="card-rail-agents" :title="t('card.rail.agents')" icon="i-lucide-message-circle" :count="detail.agents.length" :flag="agentsFlag">
    <CardRailAgents :agents="detail.agents" :handler="detail.activity.handler_agent" :card="detail.card.id" :busy="talking" :failure="talkFailure" :told="talked" @talk="(say) => emit('talk', say)" @open="(tab) => emit('open', tab)" />
    <UButton v-if="evolve" size="sm" color="neutral" variant="outline" icon="i-lucide-sprout" :label="t('card.rail.evolve')" data-test="rail-evolve" @click="emit('evolve')" />
    <CardRelieve v-if="detail.handler && !card.archived_at" :busy="relieving" :failure="relieveFailure" @relieve="(reason) => emit('relieve', reason)" />
  </BaseFold>
  <BaseFold v-if="detail.gates.length" name="card-rail-gates" :open="detail.gates.some((g) => g.holds.some((h) => h.who === 'director'))" :title="t('card.rail.gates')" icon="i-lucide-door-open" :count="detail.gates.filter((g) => !g.open).length"><CardRailGates :gates="detail.gates" /></BaseFold>
  <BaseFold name="card-rail-cost" :title="t('card.rail.cost')" icon="i-lucide-circle-dollar-sign"><CardRailCost :cost="cost" @open="emit('open', CARD_TIMELINE_TAB)" /></BaseFold>
  <BaseFold v-if="detail.targets.length" name="card-rail-targets" :open="targets.over > 0" :title="t('card.rail.targets')" icon="i-lucide-target" :count="targets.over" :tone="targets.over > 0 ? 'warn' : undefined" :count-label="targets.over > 0 ? t('card.rail.targetsOver', { n: targets.over }) : undefined"><CardRailTargets :targets="detail.targets" /></BaseFold>
  <BaseFold v-model:open="metricsOpen" name="card-rail-metrics" :title="t('card.rail.metrics')" icon="i-lucide-chart-no-axes-column"><CardRailMetrics :timeline="timeline" /></BaseFold>
  <BaseFold name="card-rail-quality" :open="detail.signal.out > 0" :title="t('card.rail.quality')" icon="i-lucide-ruler" :count="detail.signal.out || undefined" :tone="detail.signal.out > 0 ? 'warn' : undefined" :count-label="detail.signal.out > 0 ? rangeHead : undefined">
    <CardRangeSignal v-if="detail.measure || detail.signal.of" :signal="detail.signal" />
    <CardRailQuality :measure="detail.measure" @open="emit('open', CARD_METRICS_TAB)" />
  </BaseFold>
  <BaseFold v-if="askable || detail.demands.length" name="card-rail-demands" :open="false" :title="t('card.rail.demands')" icon="i-lucide-hand-helping" :count="detail.demands.length">
    <ul v-if="detail.demands.length" class="card-demands" data-test="card-demands">
      <li v-for="(d, i) in detail.demands" :key="i" :data-missing="d.missing || undefined">{{ cardDemandText(d, tongue) }}</li>
    </ul>
    <form v-if="askable" class="form-stack" @submit.prevent="submitAsk">
      <BaseAsk v-model:form="ask" :types="detail.type!.artifacts" :steps="detail.ask_steps" :title="t('card.rail.askTitle')" />
      <UButton type="submit" size="sm" color="neutral" variant="outline" :label="t('card.rail.ask')" :loading="asking" :disabled="!asked" data-test="card-demand-submit" />
      <BaseNotice v-if="askFailure" tone="bad" icon="i-lucide-circle-alert" data-test="card-demand-failure">{{ askFailure }}</BaseNotice>
    </form>
  </BaseFold>
  <BaseFold name="card-rail-settings" :open="false" :title="t('card.rail.settings')" icon="i-lucide-settings-2">
    <div class="rail-settings">
      <BaseFacts :facts="facts" data-test="card-facts" />
      <template v-if="card.board && !card.archived_at && (detail.retypes.length || detail.stray)">
        <h4 class="rail-settings__head">{{ t("card.rail.retypeHead") }}</h4>
        <p v-if="detail.stray" class="rail-note" data-test="card-stray">{{ t("card.rail.stray") }}</p>
        <form v-if="detail.retypes.length" class="inline-form" @submit.prevent="submitType">
          <select v-model="retype" class="select" :aria-label="t('card.rail.retypeLabel')" data-test="card-retype">
            <option value="">{{ t("card.rail.retypePlaceholder") }}</option>
            <option v-for="r in detail.retypes" :key="r.type" :value="r.type" :disabled="!!r.refused">{{ cardRetypeText(r) }}</option>
          </select>
          <UButton type="submit" size="sm" color="neutral" variant="outline" :label="t('card.rail.retype')" :loading="busy" :disabled="!retype" data-test="card-retype-submit" />
        </form>
      </template>
      <template v-if="detail.writable.length && !card.archived_at">
        <h4 class="rail-settings__head">{{ t("card.rail.journalHead") }}</h4>
        <select v-if="detail.writable.length > 1" :value="line.kind || detail.writable[0]!.id" class="select" :aria-label="t('card.rail.lineKind')" data-test="card-line-kind" @change="pickKind">
          <option v-for="k in detail.writable" :key="k.id" :value="k.id">{{ k.label }}</option>
        </select>
        <BaseComposer v-model="lineText" v-model:files="lineFiles" surface="card-journal" :about="`card:${detail.card.id}`" :busy="writing" :failure="wrote" :label="detail.writable.length > 1 ? t('card.rail.writeJournal') : t('card.rail.write', { kind: detail.writable[0]!.label })"
          :placeholder="t('card.rail.linePlaceholder')" data-test="card-line" @submit="emit('write')" />
      </template>
      <div v-if="card.archived_at" class="archive">
        <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-archive-restore" :label="t('card.rail.unarchive')" :loading="busy" data-test="card-unarchive" @click="emit('unarchive')" />
      </div>
      <BaseArchive v-else :busy="busy" @archive="emit('archive')" />
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </BaseFold>
</template>
