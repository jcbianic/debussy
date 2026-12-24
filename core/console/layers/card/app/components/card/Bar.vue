<script setup lang="ts">
// The bar of a card's page: « Échange », the open piece and its place, the card's tools (its one tablist), then what the page puts at the end. The pieces are the rail's.
import { type CardDetail, CARD_CONTRACT_TAB, CARD_DIFF_TAB, CARD_JOURNAL_TAB, CARD_METRICS_TAB, CARD_TIMELINE_TAB } from "../../utils/cards.ts";
import { cardPieces, type CardPiecesOf } from "../../utils/cardPieces.ts";

const props = defineProps<{ detail: CardPiecesOf & Pick<CardDetail, "contract" | "handler" | "journal" | "measure" | "waiting"> & Partial<Pick<CardDetail, "codes">>; tab: string }>();
const emit = defineEmits<{ tab: [tab: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const pieces = computed(() => cardPieces(props.detail, props.tab));
const open = computed(() => props.detail.groups.flatMap((g) => g.types).find((s) => s.type === props.tab));
const TOOLS: Record<string, { icon: string; label: MessageKey }> = {
  [CARD_DIFF_TAB]: { icon: "i-lucide-file-diff", label: tk("card.tabs.diff") },
  [CARD_METRICS_TAB]: { icon: "i-lucide-chart-no-axes-column", label: tk("card.tabs.metrics") }, [CARD_CONTRACT_TAB]: { icon: "i-lucide-list-checks", label: tk("card.tabs.contract") },
  [CARD_JOURNAL_TAB]: { icon: "i-lucide-scroll-text", label: tk("card.tabs.journal") }, [CARD_TIMELINE_TAB]: { icon: "i-lucide-chart-gantt", label: tk("card.tabs.timeline") },
};
const tools = computed(() => [...(props.detail.codes === false ? [] : [CARD_DIFF_TAB]), CARD_METRICS_TAB, ...(props.detail.contract ? [CARD_CONTRACT_TAB] : []), CARD_JOURNAL_TAB, CARD_TIMELINE_TAB]);
const count = (tab: string) => (tab === CARD_JOURNAL_TAB ? props.detail.journal.length : tab === CARD_METRICS_TAB ? props.detail.measure?.rows.length ?? null : tab === CARD_CONTRACT_TAB ? props.detail.contract?.criteria ?? null : null);
const stop = computed(() => (tools.value.includes(props.tab) ? props.tab : tools.value[0]));
const onKey = (e: KeyboardEvent) => cardRoveFocus(e, ["ArrowLeft", "ArrowRight"]);
</script>

<template>
  <nav class="card-artifact-bar" :aria-label="t('card.bar.label')" data-test="card-artifact-bar">
    <CardBarTalk :tab="tab" :handler="detail.handler" :waits="detail.waiting.length > 0" @tab="(to) => emit('tab', to)">
      <template #mark><slot name="talk-mark" /></template>
    </CardBarTalk>
    <div class="card-artifact-bar__open" data-test="card-bar-open">
      <template v-if="open"><UIcon :name="open.count ? formIconClass(open.form) : 'i-lucide-file'" aria-hidden="true" /><span>{{ open.label }}</span></template>
    </div>
    <CardBarStep :at="pieces.at" :count="pieces.count" :prev="pieces.prev" :next="pieces.next" @tab="(to) => emit('tab', to)" />
    <div class="card-artifact-bar__tools" role="tablist" data-test="card-bar-tabs" @keydown="onKey">
      <span class="card-artifact-bar__sep" role="presentation" />
      <button
        v-for="x in tools" :id="`card-tab-${x}`" :key="x" type="button" role="tab" class="card-artifact-bar__tab card-artifact-bar__tab--tool" :title="tongue.label(TOOLS[x]!.label)" :aria-selected="tab === x" :tabindex="stop === x ? 0 : -1" :data-tab="x" :data-test="`card-tab-${x}`" @click="emit('tab', x)"
      ><UIcon :name="TOOLS[x]!.icon" /><span class="card-artifact-bar__name">{{ tongue.label(TOOLS[x]!.label) }}</span><slot v-if="x === CARD_DIFF_TAB" name="diff-tally" /><span v-if="count(x) != null" class="card-line__meta num">{{ count(x) }}</span></button>
    </div>
    <div v-if="$slots.end" class="card-artifact-bar__end"><slot name="end" /></div>
  </nav>
</template>
