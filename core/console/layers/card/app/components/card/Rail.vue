<script setup lang="ts">
// A card's rail, from « where is it? » to the settings: what it is doing or awaits, where it is on its course and what it cost
// (RailSummary), the agents that intervened, each one a click from a conversation with the card in its context (RailAgents), what it
// holds (RailArtifacts), what it cost and to whom (RailCost), its board's targets and where it stands to them, open when one is over (RailTargets, ADR 0078), its figures (RailMetrics, read when opened), its measure (RailQuality), what the Director asked for
// (Demandes), its sessions, and, folded, its settings: its facts (no move: its handler moves it, ADR 0065), its type (a stray says so, its board's steward puts it back), a line to its journal, and archiving it
// (BaseArchive, in two steps; it is kept with its journal, but its state no longer changes), or, archived, unarchiving it (one step).
import type { CardCost, CardDetail, CardLinkState, CardTimelineView, CardWrite } from "../../utils/cards";
import type { AskBody } from "../../../../../app/utils/ask";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = withDefaults(
  defineProps<{
    detail: CardDetail; busy: boolean; failure: string; writing?: boolean; wrote?: string; asking?: boolean; askFailure?: string;
    now?: number; links?: Readonly<Record<number, CardLinkState>>; cost?: CardCost | null; timeline?: CardTimelineView | null;
    talking?: boolean; talkFailure?: string; talked?: string; relieving?: boolean; relieveFailure?: string;
  }>(),
  { writing: false, wrote: "", asking: false, askFailure: "", now: 0, links: () => ({}), cost: null, timeline: null, talking: false, talkFailure: "", talked: "", relieving: false, relieveFailure: "" },
);
const line = defineModel<CardWrite>("line", { default: () => ({ kind: "", text: "" }) });
const metricsOpen = defineModel<boolean>("metrics", { default: false });
const emit = defineEmits<{ type: [to: string]; archive: []; unarchive: []; write: []; demand: [ask: AskBody]; open: [tab: string]; talk: [say: { agent: string; text: string; files?: File[] }]; relieve: [reason: string] }>();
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
const targets = computed(() => cardRailTargets(props.detail.targets, tongue.value));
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
  <BaseFold :title="t('card.rail.summary')" icon="i-lucide-gauge"><CardRailSummary :detail="detail" :links="links" :now="now" @open="(tab) => emit('open', tab)" /></BaseFold>
  <BaseFold v-if="card.board" :title="t('card.rail.agents')" icon="i-lucide-users" :count="detail.agents.length">
    <CardRailAgents :agents="detail.agents" :card="detail.card.id" :busy="talking" :failure="talkFailure" :told="talked" @talk="(say) => emit('talk', say)" />
    <CardRelieve v-if="detail.handler && !card.archived_at" :busy="relieving" :failure="relieveFailure" @relieve="(reason) => emit('relieve', reason)" />
  </BaseFold>
  <BaseFold :title="t('card.rail.artifacts')" icon="i-lucide-package"><CardRailArtifacts :groups="detail.groups" :links="links" @open="(tab) => emit('open', tab)" /></BaseFold>
  <BaseFold :title="t('card.rail.cost')" icon="i-lucide-circle-dollar-sign"><CardRailCost :cost="cost" @open="emit('open', CARD_TIMELINE_TAB)" /></BaseFold>
  <BaseFold v-if="detail.targets.length" :open="targets.over > 0" :title="t('card.rail.targets')" icon="i-lucide-target" :count="targets.over"><CardRailTargets :targets="detail.targets" /></BaseFold>
  <BaseFold v-model:open="metricsOpen" :title="t('card.rail.metrics')" icon="i-lucide-chart-no-axes-column"><CardRailMetrics :timeline="timeline" /></BaseFold>
  <BaseFold :open="false" :title="t('card.rail.quality')" icon="i-lucide-gauge"><CardRailQuality :rows="detail.measure" /></BaseFold>
  <BaseFold v-if="askable || detail.demands.length" :open="false" :title="t('card.rail.demands')" icon="i-lucide-hand-helping" :count="detail.demands.length">
    <ul v-if="detail.demands.length" class="card-demands" data-test="card-demands">
      <li v-for="(d, i) in detail.demands" :key="i" :data-missing="d.missing || undefined">{{ cardDemandText(d, tongue) }}</li>
    </ul>
    <form v-if="askable" class="form-stack" @submit.prevent="submitAsk">
      <BaseAsk v-model:form="ask" :types="detail.type!.artifacts" :steps="detail.ask_steps" :title="t('card.rail.askTitle')" />
      <UButton type="submit" size="sm" color="neutral" variant="outline" :label="t('card.rail.ask')" :loading="asking" :disabled="!asked" data-test="card-demand-submit" />
      <BaseNotice v-if="askFailure" tone="bad" icon="i-lucide-circle-alert" data-test="card-demand-failure">{{ askFailure }}</BaseNotice>
    </form>
  </BaseFold>
  <BaseFold :open="false" :title="t('card.rail.sessions')" icon="i-lucide-radar" :count="detail.sessions.length">
    <ul v-if="detail.sessions.length" class="card-sessions" data-test="card-sessions">
      <li v-for="s in detail.sessions" :key="s.id">
        <SessionLink :session="s" />
        <BasePill>{{ s.status }}</BasePill>
      </li>
    </ul>
    <i18n-t v-else keypath="card.rail.noSession" tag="p" class="rail-note"><template #owner><code>{{ `card:${card.id}` }}</code></template></i18n-t>
  </BaseFold>
  <BaseFold :open="false" :title="t('card.rail.settings')" icon="i-lucide-settings-2">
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
  </BaseFold>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
</template>
