<script setup lang="ts">
// Why an intake is dropped: one motive among four, and what to add. Nothing is dropped without a motive. Presenter: it emits the decision.
import type { PlanMotive } from "../../utils/plan";

defineProps<{ busy: boolean }>();
const motive = defineModel<PlanMotive | null>("motive", { required: true });
defineEmits<{ submit: []; cancel: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const pick = (id: string) => { motive.value = { id, note: motive.value?.note ?? "" }; };
const write = (e: Event) => { if (motive.value) motive.value = { ...motive.value, note: (e.target as HTMLInputElement).value }; };
</script>

<template>
  <div class="plan-drop" data-test="plan-drop-panel" @keydown.esc.stop="$emit('cancel')">
    <p class="plan-drop__title">{{ t("plan.drop.title") }}</p>
    <div class="plan-drop__motives" role="group" :aria-label="t('plan.drop.title')">
      <button v-for="m in PLAN_MOTIVES" :key="m.id" type="button" class="plan-motive" :aria-pressed="motive?.id === m.id" :data-test="`plan-motive-${m.id}`" @click="pick(m.id)">{{ tongue.label(m.label) }}</button>
    </div>
    <input v-if="motive" class="plan-drop__note" :value="motive.note" :aria-label="t('plan.drop.note')" :placeholder="t('plan.drop.note')" data-test="plan-drop-note" @input="write" @keydown.enter.prevent="$emit('submit')">
    <div class="plan-drop__foot">
      <UButton color="error" icon="i-lucide-x" :label="t('plan.drop.submit')" :loading="busy" :disabled="!motive" data-test="plan-drop-submit" @click="$emit('submit')" />
      <UButton color="neutral" variant="ghost" :label="t('plan.drop.cancel')" data-test="plan-drop-cancel" @click="$emit('cancel')" />
    </div>
  </div>
</template>
