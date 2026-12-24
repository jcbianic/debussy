<script setup lang="ts">
// Section order: where is it, split, description, feedback waiting (`feedback` slot: the page draws it, the rail counts it and opens it whenever one joins), conversations, tuning (locked, ADR 0115), figures (read when opened, open by itself when one is out of range), demands, then the folded settings.
// Archiving keeps the journal, but the state no longer changes; no move in the facts: the handler moves it (ADR 0065).
import type { CardCost, CardDetail, CardLinkState, CardWrite } from "../../utils/cards";
import type { CardTimelineView } from "../../utils/cardTimeline";
import type { AskBody } from "../../../../../app/utils/ask";
const { shortTime, shortDay } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = withDefaults(
  defineProps<{
    detail: CardDetail; busy: boolean; failure: string; writing?: boolean; wrote?: string; asking?: boolean; askFailure?: string;
    clock?: () => number; links?: Readonly<Record<number, CardLinkState>>; cost?: CardCost | null; timeline?: CardTimelineView | null;
    pending?: number;
    unread?: boolean; evolve?: boolean; talking?: boolean; talkFailure?: string; talked?: string;
  }>(),
  { pending: 0, unread: false, evolve: false, writing: false, wrote: "", asking: false, askFailure: "", clock: () => 0, links: () => ({}), cost: null, timeline: null, talking: false, talkFailure: "", talked: "" },
);
const line = defineModel<CardWrite>("line", { default: () => ({ kind: "", text: "" }) });
const metricsOpen = defineModel<boolean>("metrics", { default: false });
const emit = defineEmits<{ evolve: []; type: [to: string]; archive: [reason: string]; unarchive: []; write: []; demand: [ask: AskBody]; open: [tab: string]; decide: []; talk: [say: { agent: string; text: string; files?: File[] }] }>();
const lineFiles = computed({ get: () => line.value.files ?? [], set: (files: File[]) => { line.value = { ...line.value, files }; } });
const lineText = computed({ get: () => line.value.text, set: (text: string) => { line.value = { ...line.value, text }; } });
const lineKind = computed({ get: () => line.value.kind || props.detail.writable[0]?.id || "", set: (kind: string) => { line.value = { ...line.value, kind }; } });
const retype = ref("");
const ask = ref(emptyAsk());
const asked = computed(() => askBody(ask.value));
const askable = computed(() => !!card.value.board && !card.value.archived_at && !!props.detail.type?.artifacts.length);
function submitAsk() { if (asked.value) emit("demand", asked.value); }
watch(() => props.asking, (now, was) => { if (was && !now && !props.askFailure) ask.value = emptyAsk(); });
// The refusal of an act is said at the section's foot, under the strip that stays at the rail's: it is brought to the screen.
const refusal = useTemplateRef<{ $el: HTMLElement }>("refusal");
watch(() => props.failure, async (why) => { if (!why) return; await nextTick(); refusal.value?.$el.scrollIntoView?.({ block: "nearest" }); });
const card = computed(() => props.detail.card);
const feedbackCount = computed(() => props.pending);
const feedbackOpen = ref(true);
watch(feedbackCount, (n, was) => { if (n > was) feedbackOpen.value = true; });
/** A card that is over asks for nothing more: its fold says how it ended and when, nothing in the rail calls the Director (UX 46). */
const over = computed(() => cardOver(props.detail));
const awaits = computed(() => !over.value && !!props.detail.handler?.awaits);
const where = computed(() => (props.detail.outcome && props.detail.activity.since ? t("card.rail.ended", { state: card.value.state_label || card.value.state, at: shortDay(props.detail.activity.since) }) : t("card.rail.summary")));
const restart = computed(() => cardRestart(props.detail));
const agentsFlag = computed(() => (awaits.value ? { kind: "awaits" as const, label: t("card.rail.awaitsOne") } : props.unread ? { kind: "new" as const, label: t("card.rail.newMessage") } : undefined));
const summaryFlag = computed(() => (tileTheirs(props.detail) ? { kind: "other" as const, label: t("card.rail.awaitsOther", { name: card.value.director_name }) } : cardRailAction(props.detail, props.links, tongue.value)?.decide ? { kind: "awaits" as const, label: t("card.rail.awaitsYou") } : undefined));
const signal = computed(() => cardFigureSignal(props.detail.signal, tongue.value));
watch(() => props.detail.signal.outside, (out) => { if (out) metricsOpen.value = true; }, { immediate: true });   // a figure out of range opens the fold; folded again by hand, it stays so until another comes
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
  <BaseFold name="card-rail-summary" :title="where" icon="i-lucide-gauge" :flag="summaryFlag"><CardRailSummary :detail="detail" :links="links" :clock="clock" @open="(tab) => emit('open', tab)" @decide="emit('decide')" /><CardHandlerRegion v-if="restart" :card="String(card.id)" :shape="restart" /></BaseFold>
  <slot name="dependencies" />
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
    <slot name="feedback" />
  </BaseFold>
  <BaseFold v-if="card.board" name="card-rail-agents" :title="t('card.rail.agents')" icon="i-lucide-message-circle" :count="detail.agents.length" :flag="agentsFlag">
    <CardRailAgents :agents="detail.agents" :handler="detail.activity.handler_agent" :awaits="awaits" :other="detail.for_reader ? '' : card.director_name" :card="detail.card.id" :busy="talking" :failure="talkFailure" :told="talked" @talk="(say) => emit('talk', say)" @open="(tab) => emit('open', tab)" />
    <UButton v-if="evolve" size="sm" color="neutral" variant="outline" icon="i-lucide-sprout" :label="t('card.rail.evolve')" data-test="rail-evolve" @click="emit('evolve')" />
    <CardHandlerRegion v-if="detail.handler && !card.archived_at && !restart" :card="String(card.id)" :shape="over ? 'reopen' : 'plain'" />
  </BaseFold>
  <CardRailTuning v-if="card.board" :detail="detail" />
  <BaseFold v-if="detail.gates.length" name="card-rail-gates" :open="detail.gates.some((g) => g.holds.some((h) => h.who === 'director'))" :title="t('card.rail.gates')" icon="i-lucide-door-open" :count="detail.gates.filter((g) => !g.open).length"><CardRailGates :gates="detail.gates" /></BaseFold>
  <BaseFold v-model:open="metricsOpen" name="card-rail-metrics" :title="t('card.rail.metrics')" icon="i-lucide-chart-no-axes-column" :count="signal ? props.detail.signal.out : undefined" :tone="signal?.attention ? 'warn' : undefined" :count-label="signal?.text" :count-title="signal?.text">
    <CardFigures rail :detail="detail" :cost="cost" :timeline="timeline" @open="emit('open', CARD_METRICS_TAB)" />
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
        <select v-if="detail.writable.length > 1" v-model="lineKind" class="select" :aria-label="t('card.rail.lineKind')" data-test="card-line-kind">
          <option v-for="k in detail.writable" :key="k.id" :value="k.id">{{ k.label }}</option>
        </select>
        <BaseComposer v-model="lineText" v-model:files="lineFiles" surface="card-journal" :about="`card:${detail.card.id}`" :busy="writing" :failure="wrote" :label="detail.writable.length > 1 ? t('card.rail.writeJournal') : t('card.rail.write', { kind: detail.writable[0]!.label })"
          :placeholder="t('card.rail.linePlaceholder')" data-test="card-line" @submit="emit('write')" />
      </template>
      <div v-if="card.archived_at" class="archive">
        <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-archive-restore" :label="t('card.rail.unarchive')" :loading="busy" data-test="card-unarchive" @click="emit('unarchive')" />
      </div>
      <BaseArchive v-else :busy="busy" @archive="(reason) => emit('archive', reason)" />
    </div>
    <BaseNotice v-if="failure" ref="refusal" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  </BaseFold>
</template>
