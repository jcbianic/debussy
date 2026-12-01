<script setup lang="ts">
// Which intake the one in front joins: the others the plan holds, one button each. Presenter: choosing one emits its key.
import type { PlanIntake } from "../../utils/plan";

defineProps<{ targets: readonly PlanIntake[]; busy: boolean }>();
defineEmits<{ merge: [key: string]; cancel: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="plan-merge" data-test="plan-merge-panel" @keydown.esc.stop="$emit('cancel')">
    <p class="plan-merge__title">{{ t("plan.merge.title") }}</p>
    <p v-if="!targets.length" class="plan-merge__none" data-test="plan-merge-none">{{ t("plan.merge.none") }}</p>
    <ul v-else class="plan-merge__list">
      <li v-for="i in targets" :key="i.key"><button type="button" class="plan-merge__target" :disabled="busy" data-test="plan-merge-target" @click="$emit('merge', i.key)">{{ i.title }}</button></li>
    </ul>
    <UButton color="neutral" variant="ghost" :label="t('plan.merge.cancel')" data-test="plan-merge-cancel" @click="$emit('cancel')" />
  </div>
</template>
