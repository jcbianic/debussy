<script setup lang="ts">
// A card's figures in the Metrics tab (card 263): Coût, Temps and Mesure, always in that order, each figure in the same reading. The brick says
// where a figure stands against its range or its target; nothing is compared here. Presenter: the card, its cost and its timeline come
// from the page (the timeline is read once this tab is open).
import type { CardCost, CardDetail } from "../../utils/cards";
import type { CardTimelineView } from "../../utils/cardTimeline";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ detail: CardDetail; cost: CardCost | null; timeline: CardTimelineView | null }>();
const split = computed(() => (props.cost ? cardRailCost(props.cost, tongue.value) : null));
const targets = computed(() => cardFigureTargets(props.detail.targets, tongue.value));
const ofCost = computed(() => targets.value.filter((r) => r.key.startsWith("cost:")));
const signal = computed(() => cardFigureSignal(props.detail.signal, tongue.value));
const ofTime = computed(() => targets.value.filter((r) => !r.key.startsWith("cost:")));
</script>

<template>
  <div class="card-figures" data-test="card-figures">
    <p v-if="signal" class="card-figures__signal" :data-attention="signal.attention ? '' : undefined" data-test="figures-signal">
      <UIcon :name="signal.attention ? 'i-lucide-triangle-alert' : 'i-lucide-check'" aria-hidden="true" /><span>{{ signal.text }}</span>
      <small v-if="signal.unranged">{{ signal.unranged }}</small>
    </p>
    <section class="card-figures__section" data-section="cost" data-test="figures-section">
      <h3>{{ t("card.figures.cost") }}</h3>
      <div v-if="cost && split && cost.total_usd">
        <p class="rail-cost__total"><b class="num" data-test="rail-cost-total">{{ usd(cost.total_usd) }}</b><small>{{ split.models }}</small></p>
        <CardStackBar name="rail-cost" :aria="split.parts.map((p) => `${p.label} ${p.pct} %`).join(', ')" :parts="split.parts.map((p) => ({ part: p.part, label: p.label, value: usd(p.cost_usd), grow: p.pct || 1, title: `${p.label} ${usd(p.cost_usd)}` }))" />
      </div>
      <p v-else class="rail-note" data-test="rail-no-cost">{{ t("card.cost.none") }}</p>
      <ul v-if="ofCost.length" class="card-measure__modules"><CardReading v-for="r in ofCost" :key="r.key" :reading="r" /></ul>
    </section>
    <section class="card-figures__section" data-section="time" data-test="figures-section">
      <h3>{{ t("card.figures.time") }}</h3>
      <CardTimeBar v-if="timeline" :split="timeline.lead" />
      <p v-else class="rail-note">{{ t("card.metrics.reading") }}</p>
      <ul v-if="ofTime.length" class="card-measure__modules"><CardReading v-for="r in ofTime" :key="r.key" :reading="r" /></ul>
    </section>
    <section class="card-figures__section" data-section="measure" data-test="figures-section">
      <h3>{{ t("card.figures.measure") }}</h3>
      <CardMeasureReadings :measure="detail.measure" :need="detail.signal.need" />
    </section>
  </div>
</template>
