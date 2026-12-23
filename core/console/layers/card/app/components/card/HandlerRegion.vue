<script setup lang="ts">
// Region (ADR 0104 D3): what sets a card's handler going again. `relaunch`: the card stands still, and may be relieved as a second way; `start`: none was born;
// `reopen`: the card is over, the relief is kept under a menu; `plain`: the relief alone.
const props = defineProps<{ card: string; shape: "relaunch" | "start" | "reopen" | "plain" }>();
const { t } = useI18n();
const { relieving, relieve, relaunching, relaunch, held } = useCardRelief(() => props.card);
</script>

<template>
  <div v-if="shape === 'relaunch' || shape === 'start'" class="card-restart" data-test="card-restart">
    <UButton size="sm" color="primary" :icon="shape === 'start' ? 'i-lucide-play' : 'i-lucide-rotate-ccw'" :label="shape === 'start' ? t('shell.tile.start') : t('shell.tile.relaunch')" :loading="relaunching.busy.value" data-test="card-relaunch" @click="relaunch" />
    <CardRelieve v-if="shape === 'relaunch'" link :busy="relieving.busy.value" :failure="relieving.failure.value" @relieve="relieve" />
    <p v-if="held" class="rail-note" role="status" data-test="card-relaunch-held">{{ held }}</p>
    <BaseNotice v-if="relaunching.failure.value" tone="bad" icon="i-lucide-circle-alert" data-test="card-relaunch-failure">{{ relaunching.failure.value }}</BaseNotice>
  </div>
  <BaseDisclosure v-else-if="shape === 'reopen'" :label="t('card.relieve.reopen')" dense data-test="card-reopen">
    <CardRelieve :busy="relieving.busy.value" :failure="relieving.failure.value" @relieve="relieve" />
  </BaseDisclosure>
  <CardRelieve v-else :busy="relieving.busy.value" :failure="relieving.failure.value" @relieve="relieve" />
</template>
