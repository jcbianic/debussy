<script setup lang="ts">
import type { PlanRelease } from "../../utils/plan";

const props = defineProps<{ release: PlanRelease; viewer: string; busy?: boolean }>();
defineEmits<{ deliver: [key: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const state = computed(() => planReleaseWord(props.release.state));
const may = computed(() => isDirectorKey(props.viewer) && props.release.state === "ready");
</script>

<template>
  <article class="plan-release" :data-state="release.state" data-test="plan-release">
    <header class="plan-release__head">
      <h3 class="plan-release__name">{{ release.name }}</h3>
      <span v-if="release.date" class="plan-release__date" data-test="plan-release-date-shown">{{ release.date }}</span>
      <span class="plan-release__state" data-test="plan-release-state">{{ state ? tongue.label(state) : release.state }}</span>
    </header>
    <PlanFeatureProgress :progress="release.progress" />
    <p v-if="release.state === 'reopened'" class="plan-road__hint" data-test="plan-release-reopened">{{ t("plan.release.reopenedHint") }}</p>
    <UButton v-if="may" size="xs" icon="i-lucide-package-check" :label="t('plan.release.deliver')" :disabled="busy" data-test="plan-release-deliver" @click="$emit('deliver', release.key)" />
  </article>
</template>
