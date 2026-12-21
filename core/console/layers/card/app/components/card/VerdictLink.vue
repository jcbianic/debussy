<script setup lang="ts">
// Where a decision awaits, the way out of the review's buffer is the verdict band, not a send of its own. This only leads there (`go`); the region that draws it knows the band (useCardVerdictBand). Presenter.
defineProps<{ count: number; block?: boolean }>();
const emit = defineEmits<{ go: [] }>();
const { t } = useI18n();
</script>

<template>
  <UButton color="success" icon="i-lucide-gavel" :block="block" :label="t('card.decisions.go', { n: count })" class="card-verdict-link" data-test="verdict-link" @click="emit('go')" />
</template>
