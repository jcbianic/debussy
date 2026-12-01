<script setup lang="ts">
// What a card cost: the total, and in a bar who it went to (the handler, the delegations, what was given by hand), the models
// in a line; the detail is the timeline's tab. Presenter: the cost is read by the page.
import type { CardCost } from "../../utils/cards";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ cost: CardCost | null }>();
const emit = defineEmits<{ open: [] }>();
const split = computed(() => (props.cost ? cardRailCost(props.cost, tongue.value) : null));
</script>

<template>
  <div v-if="cost && split && cost.total_usd" data-test="rail-cost">
    <p class="rail-cost__total"><b class="num" data-test="rail-cost-total">{{ usd(cost.total_usd) }}</b><small>{{ split.models }}</small></p>
    <CardStackBar name="rail-cost" :aria="split.parts.map((p) => `${p.label} ${p.pct} %`).join(', ')" :parts="split.parts.map((p) => ({ part: p.part, label: p.label, value: usd(p.cost_usd), grow: p.pct || 1, title: `${p.label} ${usd(p.cost_usd)}` }))" />
    <button type="button" class="rail-list__open" data-test="rail-cost-open" @click="emit('open')">{{ t("card.cost.detail") }}</button>
  </div>
  <p v-else class="rail-note" data-test="rail-no-cost">{{ t("card.cost.none") }}</p>
</template>
