<script setup lang="ts">
// The time a column would take to empty at its pace of the last 30 days, in its head beside its limit (card 175, ADR 0078 D11): « ≈ 12 j »,
// « < 1 j », « 0 j » or « — » when the exits are too few. A quiet figure, not a control; its tooltip says what it rests on and that it is
// optimistic (UTooltip: Escape and focus come with it). Nothing until the page has read the drain. Presenter.
import type { BoardDrain } from "../../utils/boardDrain";

const props = defineProps<{ drain: BoardDrain | undefined; label: string }>();
const tongue = useTongue();
const said = computed(() => (props.drain ? boardDrain(props.drain, props.label, tongue.value) : undefined));
</script>

<template>
  <UTooltip v-if="said" :content="{ side: 'bottom', align: 'end' }" :ui="{ content: 'column-drain__bubble' }">
    <span class="column-drain num" tabindex="0" role="img" :aria-label="said.label" :data-unknown="said.unknown || undefined" data-test="column-drain">
      <UIcon name="i-lucide-hourglass" class="icon-s" aria-hidden="true" /><span>{{ said.value }}</span>
    </span>
    <template #content>
      <div class="column-drain__tip" data-test="column-drain-tip">
        <b class="num">{{ said.head }}</b>{{ said.body }}<small v-if="said.note">{{ said.note }}</small>
      </div>
    </template>
  </UTooltip>
</template>
