<script setup lang="ts">
// What it takes to rank the intake in front: the board it will be armed on, the type of card it will be, its brief; then the four ways
// of deciding (rank it ready, make it precise, merge it, drop it), each with its key. Presenter: the region holds the form and acts.
import type { PlanAddressee, PlanBoard, PlanFeatureChoice, PlanFeatureView, PlanForm } from "../../utils/plan";

const props = defineProps<{ boards: readonly PlanBoard[]; features: readonly PlanFeatureView[]; addressees: readonly PlanAddressee[]; busy: boolean }>();
const form = defineModel<PlanForm>("form", { required: true });
const feature = defineModel<PlanFeatureChoice>("feature", { required: true });
const addressee = defineModel<string>("addressee", { required: true });   // the login its card is born in the name of; empty: whoever arms it
const name = computed(() => props.addressees.find((a) => a.login === addressee.value)?.name ?? addressee.value);
const address = (e: Event) => { addressee.value = (e.target as HTMLSelectElement).value; };
defineEmits<{ rank: []; clarify: []; merge: []; drop: [] }>();
const { t } = useI18n();
const types = computed(() => props.boards.find((b) => b.id === form.value.board)?.types ?? []);
const set = (field: keyof PlanForm, value: string) => { form.value = { ...form.value, [field]: value }; };
const pick = (e: Event) => { feature.value = { ...feature.value, feature: (e.target as HTMLSelectElement).value }; };
const write = (field: "title" | "destination", e: Event) => { feature.value = { ...feature.value, [field]: (e.target as HTMLInputElement).value }; };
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
      <label class="plan-decide__row">
        <span class="plan-decide__label">{{ t("plan.feature.field") }}</span>
        <select class="plan-select" :value="feature.feature" data-test="plan-feature-pick" @change="pick">
          <option value="">{{ t("plan.feature.noFeature") }}</option>
          <option v-for="f in features" :key="f.key" :value="f.key">{{ f.title }}</option>
          <option :value="PLAN_NEW_FEATURE">{{ t("plan.feature.new") }}</option>
        </select>
      </label>
      <label v-if="addressees.length > 1" class="plan-decide__row" data-test="plan-addressee-row">
        <span class="plan-decide__label">{{ t("plan.addressee.field") }}</span>
        <select class="plan-select" :value="addressee" data-test="plan-addressee" @change="address">
          <option value="">{{ t("plan.addressee.nobody") }}</option>
          <option v-for="a in addressees" :key="a.login" :value="a.login">{{ a.name }}</option>
        </select>
      </label>
      <p v-if="addressee" class="plan-decide__hint" data-test="plan-addressee-effect">{{ t("plan.addressee.effect", { who: name }) }}</p>
      <div v-if="feature.feature === PLAN_NEW_FEATURE" class="plan-decide__row plan-decide__new" data-test="plan-feature-new">
        <input class="plan-input" :value="feature.title" :placeholder="t('plan.feature.newTitle')" :aria-label="t('plan.feature.newTitle')" data-test="plan-feature-title" @input="write('title', $event)">
        <input class="plan-input" :value="feature.destination" :placeholder="t('plan.feature.newDestination')" :aria-label="t('plan.feature.newDestination')" data-test="plan-feature-destination" @input="write('destination', $event)">
      </div>
      <div class="plan-decide__row plan-decide__row--brief">
        <span class="plan-decide__label">{{ t("plan.decide.brief") }}</span>
        <BaseComposer :model-value="form.brief" surface="plan-brief" mode="form" optional :placeholder="t('plan.decide.briefPlaceholder')" data-test="plan-brief" @update:model-value="(v: string) => set('brief', v)" @submit="$emit('rank')" />
      </div>
      <p class="plan-decide__hint">{{ t("plan.decide.hint") }}</p>
    </template>
    <div class="plan-decide__foot">
      <UButton type="submit" icon="i-lucide-check" :label="t('plan.decide.rank')" :loading="busy" :disabled="!boards.length || (feature.feature === PLAN_NEW_FEATURE && !feature.title.trim())" data-test="plan-rank" />
      <UButton color="neutral" variant="outline" icon="i-lucide-help-circle" :label="t('plan.decide.clarify')" :disabled="busy" data-test="plan-clarify" @click="$emit('clarify')" />
      <span class="plan-decide__spacer" />
      <UButton color="neutral" variant="ghost" icon="i-lucide-git-merge" :label="t('plan.decide.merge')" :disabled="busy" data-test="plan-merge" @click="$emit('merge')" />
      <UButton color="neutral" variant="ghost" icon="i-lucide-x" :label="t('plan.decide.drop')" :disabled="busy" data-test="plan-drop" @click="$emit('drop')" />
    </div>
  </form>
</template>
