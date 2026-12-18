<script setup lang="ts">
// The region of the verdict at a card's foot (ADR 0104 D3; card 560): the band of its decisions and, just above it, the notice of a refusal STALE. It reads the card under the page's own key (`card-<n>`), decides alone and
// leads to the next card that waits (useCardVerdict); the dashboard that holds it in its `verdict` slot knows nothing of the verdict. `tab` is the view open, for « Ouvrir » on the piece the decision is taken on; the event `tab` opens it.
const props = defineProps<{ card: string; tab: string }>();
const emit = defineEmits<{ tab: [id: string] }>();
const verdict = useCardVerdict(() => props.card);
const { detail, open, waits, consequences, deciding, stale, opens, lands, carried } = verdict;
const aside = useAside();
onMounted(verdict.drawn.mount);
onBeforeUnmount(verdict.drawn.leave);
await verdict.ready;
</script>

<template>
  <template v-if="detail">
    <CardStale v-if="stale" :stale="stale" @close="verdict.dismiss" />
    <CardDecisions
      v-if="waits" v-model:open="open" v-model:consequences="consequences" :decisions="detail.awaited" :groups="detail.groups" :viewing="tab" :busy="deciding.busy.value" :failure="deciding.failure.value" :stale="stale" :types="detail.type?.artifacts ?? []" :steps="detail.ask_steps" :opens="opens" :lands="lands" :carried="carried"
      @decide="verdict.decide" @open="(t) => emit('tab', t)" @carried="(which) => which === 'diff' ? emit('tab', CARD_DIFF_TAB) : asideShow(aside, 'card-rail-feedback')"
    />
  </template>
</template>
