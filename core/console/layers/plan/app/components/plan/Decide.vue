<script setup lang="ts">
// What it takes to rank the intake in front: the board it will be armed on, the type of card it will be, its brief; then the four ways
// of deciding (rank it ready, make it precise, merge it, drop it), each with its key. Presenter: the region holds the form and acts.
import type { PlanBoard, PlanForm } from "../../utils/plan";

const props = defineProps<{ boards: readonly PlanBoard[]; busy: boolean }>();
const form = defineModel<PlanForm>("form", { required: true });
defineEmits<{ rank: []; clarify: []; merge: []; drop: [] }>();
const { t } = useI18n();
const types = computed(() => props.boards.find((b) => b.id === form.value.board)?.types ?? []);
const set = (field: keyof PlanForm, value: string) => { form.value = { ...form.value, [field]: value }; };
const choose = (field: "board" | "type", e: Event) => set(field, (e.target as HTMLSelectElement).value);
</script>

<template>
  <form class="plan-decide" data-test="plan-decide" @submit.prevent="$emit('rank')">
    <p v-if="!boards.length" class="plan-decide__none" data-test="plan-no-board">{{ t("plan.decide.noBoard") }}</p>
    <template v-else>
      <label class="plan-decide__row">
        <span class="plan-decide__label">{{ t("plan.decide.board") }}</span>
        <select class="plan-select" :value="form.board" data-test="plan-board" @change="choose('board', $event)">
          <option v-for="b in boards" :key="b.id" :value="b.id">{{ b.name }}</option>
        </select>
      </label>
      <label class="plan-decide__row">
        <span class="plan-decide__label">{{ t("plan.decide.type") }}</span>
        <select class="plan-select" :value="form.type" data-test="plan-type" @change="choose('type', $event)">
          <option v-for="ty in types" :key="ty.id" :value="ty.id">{{ ty.label }}</option>
        </select>
      </label>
      <div class="plan-decide__row plan-decide__row--brief">
        <span class="plan-decide__label">{{ t("plan.decide.brief") }}</span>
        <BaseComposer :model-value="form.brief" surface="plan-brief" mode="form" optional :placeholder="t('plan.decide.briefPlaceholder')" data-test="plan-brief" @update:model-value="(v: string) => set('brief', v)" @submit="$emit('rank')" />
      </div>
      <p class="plan-decide__hint">{{ t("plan.decide.hint") }}</p>
    </template>
    <div class="plan-decide__foot">
      <UButton type="submit" icon="i-lucide-check" :label="t('plan.decide.rank')" :loading="busy" :disabled="!boards.length" data-test="plan-rank" />
      <UButton color="neutral" variant="outline" icon="i-lucide-help-circle" :label="t('plan.decide.clarify')" :disabled="busy" data-test="plan-clarify" @click="$emit('clarify')" />
      <span class="plan-decide__spacer" />
      <UButton color="neutral" variant="ghost" icon="i-lucide-git-merge" :label="t('plan.decide.merge')" :disabled="busy" data-test="plan-merge" @click="$emit('merge')" />
      <UButton color="neutral" variant="ghost" icon="i-lucide-x" :label="t('plan.decide.drop')" :disabled="busy" data-test="plan-drop" @click="$emit('drop')" />
    </div>
  </form>
</template>
