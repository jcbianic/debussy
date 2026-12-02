<script setup lang="ts">
// A card's figures in the Metrics tab (card 263): Coût, Temps and Mesure, always in that order, each figure in the same reading. The brick says
// where a figure stands against its range or its target; nothing is compared here. Presenter: the card, its cost and its timeline come
// from the page (the timeline is read once this tab is open).
import type { CardCost, CardDetail } from "../../utils/cards";
import type { CardTimelineView } from "../../utils/cardTimeline";
import type { CardMeasureModule } from "../../utils/cardMeasure";
import { cardTimeAbsent, cardTimeCounts } from "../../utils/cardTime.ts";

const { t } = useI18n();
const tongue = useTongue();
// `rail`: the same figures for the rail, which keeps only what is out of range, or the value that sums a section up, and a way to the tab.
const props = defineProps<{ detail: CardDetail; cost: CardCost | null; timeline: CardTimelineView | null; rail?: boolean }>();
const emit = defineEmits<{ open: [] }>();
const split = computed(() => (props.cost ? cardRailCost(props.cost, tongue.value) : null));
const targets = computed(() => cardFigureTargets(props.detail.targets, tongue.value));
const ofCost = computed(() => targets.value.filter((r) => r.key.startsWith("cost:")));
const signal = computed(() => cardFigureSignal(props.detail.signal, tongue.value));
const ofTime = computed(() => targets.value.filter((r) => !r.key.startsWith("cost:")));
const modules = computed(() => (props.detail.measure ? cardMeasureModules(props.detail.measure, tongue.value, props.detail.signal.need) : []).map((m: CardMeasureModule) => ({ ...m, key: m.metric })));
const counts = computed(() => (props.timeline ? cardTimeCounts(props.timeline, tongue.value) : []));
const delay = computed(() => cardTimeSplit(props.timeline?.lead ?? null, tongue.value));
const railed = computed(() => cardFigureRail({ cost: ofCost.value, time: ofTime.value, measure: modules.value }));
const shown = (section: "cost" | "time") => (props.rail ? railed.value[section] : section === "cost" ? ofCost.value : ofTime.value);
</script>

<template>
  <div class="card-figures" :data-rail="rail ? '' : undefined" data-test="card-figures">
    <p v-if="signal" class="card-figures__signal" :data-attention="signal.attention ? '' : undefined" data-test="figures-signal">
      <UIcon :name="signal.attention ? 'i-lucide-triangle-alert' : 'i-lucide-check'" aria-hidden="true" /><span>{{ signal.text }}</span>
      <small v-if="signal.unranged">{{ signal.unranged }}</small>
    </p>
    <section class="card-figures__section" data-section="cost" data-test="figures-section">
      <h3>{{ t("card.figures.cost") }}</h3>
      <div v-if="cost && split && cost.total_usd && !(rail && shown('cost').length)">
        <p class="rail-cost__total"><b class="num" data-test="rail-cost-total">{{ usd(cost.total_usd) }}</b><small>{{ split.models }}</small></p>
        <CardStackBar v-if="!rail" name="rail-cost" :aria="split.parts.map((p) => `${p.label} ${p.pct} %`).join(', ')" :parts="split.parts.map((p) => ({ part: p.part, label: p.label, value: usd(p.cost_usd), grow: p.pct || 1, title: `${p.label} ${usd(p.cost_usd)}` }))" />
      </div>
      <p v-else-if="!(rail && shown('cost').length)" class="rail-note" data-test="rail-no-cost">{{ t("card.cost.none") }}</p>
      <ul v-if="shown('cost').length" class="card-measure__modules"><CardReading v-for="r in shown('cost')" :key="r.key" :reading="r" /></ul>
    </section>
    <section class="card-figures__section" data-section="time" data-test="figures-section">
      <h3>{{ t("card.figures.time") }}</h3>
      <template v-if="timeline">
        <CardTimeBar v-if="!rail" :split="timeline.lead" :why="timeline.lead_why" />
        <p v-else-if="!timeline.lead" class="rail-note" data-test="time-absent">{{ cardTimeAbsent(timeline.lead_why, tongue) }}</p>
        <p v-else-if="!shown('time').length && delay" class="rail-cost__total"><b class="num" data-test="time-total">{{ delay.total }}</b></p>
      </template>
      <p v-else class="rail-note" data-test="rail-metrics-wait">{{ t("card.metrics.reading") }}</p>
      <ul v-if="shown('time').length" class="card-measure__modules"><CardReading v-for="r in shown('time')" :key="r.key" :reading="r" /></ul>
      <BaseFacts v-if="timeline && !rail" :facts="counts" data-test="rail-metrics" />
    </section>
    <section class="card-figures__section" data-section="measure" data-test="figures-section">
      <h3>{{ t("card.figures.measure") }}</h3>
      <template v-if="rail && detail.measure">
        <ul v-if="railed.measure.length" class="card-measure__modules"><CardReading v-for="r in railed.measure" :key="r.key" :reading="r" /></ul>
        <p v-else-if="detail.signal.within" class="rail-note" data-test="figures-all-in">{{ t("card.figures.allIn") }}</p>
        <p v-else-if="!detail.signal.of" class="rail-note" data-test="figures-untracked">{{ t("card.figures.untracked") }}</p>
        <p v-else-if="signal?.unranged" class="rail-note" data-test="figures-unranged">{{ signal.unranged }}</p>
        <p v-else class="rail-note" data-test="figures-nothing-here">{{ t("card.figures.nothingHere") }}</p>
      </template>
      <CardMeasureReadings v-else :measure="detail.measure" :need="detail.signal.need" />
    </section>
    <p v-if="rail" class="card-figures__more" data-test="figures-others">
      <span v-if="detail.signal.others" data-test="figures-others-count">{{ t("card.figures.others", { n: detail.signal.others }, detail.signal.others) }}</span>
      <button type="button" class="rail-list__open" data-test="figures-open" @click="emit('open')">{{ t("card.measure.open") }}</button>
    </p>
  </div>
</template>
