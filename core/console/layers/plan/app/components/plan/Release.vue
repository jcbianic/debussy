<script setup lang="ts">
import type { PlanRelease } from "../../utils/plan";

const SOON = 7;   // days: under it, a release with nothing in it is worth the eye; nothing is late for all that (ADR 0110, D7)
const props = defineProps<{ release: PlanRelease; viewer: string; clock: () => number; busy?: boolean }>();
defineEmits<{ deliver: [key: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const date = computed(() => props.release.date && aimedDay(props.release.date, props.clock(), zone.value, tongue.value));
const near = computed(() => { const n = daysUntil(props.release.date, props.clock(), zone.value); return n !== null && n < SOON; });
const state = computed(() => planReleaseWord(props.release.state));
const may = computed(() => isDirectorKey(props.viewer) && props.release.state === "ready");
</script>

<template>
  <article class="plan-release" :data-state="release.state" data-test="plan-release">
    <header class="plan-release__head">
      <h3 class="plan-release__name">{{ release.name }}</h3>
      <span v-if="date" class="plan-release__date" data-test="plan-release-date-shown">{{ date }}</span>
      <span class="plan-release__state" data-test="plan-release-state">{{ state ? tongue.label(state) : release.state }}</span>
    </header>
    <p v-if="!release.features?.length" class="plan-release__bare" :data-tone="near ? 'warn' : undefined" data-test="plan-release-bare">{{ t("plan.release.bare") }}</p>
    <PlanFeatureProgress v-else :progress="release.progress" />
    <p v-if="release.state === 'reopened'" class="plan-road__hint" data-test="plan-release-reopened">{{ t("plan.release.reopenedHint") }}</p>
    <UButton v-if="may" size="xs" icon="i-lucide-package-check" :label="t('plan.release.deliver')" :disabled="busy" data-test="plan-release-deliver" @click="$emit('deliver', release.key)" />
  </article>
</template>
