<script setup lang="ts">
// The lots strip of a board's page (card 584): the open lots as chips (name, cards, goal on hover), « Nouveau lot » that opens the form in place, and a link to Configurer.
// A name already taken (folded) is stopped here: nothing is sent, the screen says so. Presenter: the region holds the form (v-model:form) and acts.
import type { BoardLot, BoardLotForm } from "../../utils/boardLots";

const props = defineProps<{ lots: readonly BoardLot[]; busy: boolean; failure: string; to: string }>();
const { t } = useI18n();
const form = defineModel<BoardLotForm>("form", { required: true });
const emit = defineEmits<{ set: [] }>();
const adding = ref(false);
const opened = computed(() => props.lots.filter((l) => l.state === "open"));
const taken = computed(() => boardLotNamed(props.lots, form.value.name));
const takenText = computed(() => {
  const l = taken.value;
  if (!l) return "";
  return l.state === "open" ? t("board.lotStrip.taken", { name: l.name, cards: t("board.lotStrip.cards", { n: l.cards }, l.cards) }) : t("board.lotStrip.takenLanded", { name: l.name });
});
const submit = () => { if (form.value.name.trim() && !taken.value) emit("set"); };
// the form closes once the lot is declared: the region empties it only on success
watch(() => props.busy, (now, was) => { if (was && !now && !form.value.name) adding.value = false; });
</script>

<template>
  <section class="board-lotstrip" data-test="board-lotstrip">
    <span class="board-lotstrip__label">{{ t('board.lotStrip.title') }}</span>
    <template v-if="opened.length">
      <span v-for="l in opened" :key="l.name" class="board-lotstrip__chip" :title="l.goal || undefined" data-test="board-lotchip">{{ l.name }} <small>{{ l.cards }}</small></span>
    </template>
    <span v-else class="board-lotstrip__none" data-test="board-lotstrip-none">{{ t('board.lotStrip.none') }}</span>
    <button v-if="!adding" type="button" class="board-lotstrip__add" data-test="board-lotstrip-add" @click="adding = true">{{ t('board.lotStrip.add') }}</button>
    <NuxtLink :to="to" class="board-lotstrip__manage" data-test="board-lotstrip-manage">{{ t('board.lotStrip.manage') }}</NuxtLink>
    <form v-if="adding" class="board-lotstrip__form" data-test="board-lotstrip-form" @submit.prevent="submit">
      <UInput :model-value="form.name" size="sm" :placeholder="t('board.lots.namePlaceholder')" :aria-label="t('board.lots.nameLabel')" maxlength="40" data-test="board-lot-name" @update:model-value="(v) => (form = { ...form, name: String(v) })" />
      <BaseComposer :model-value="form.goal" surface="capture" mode="form" optional :placeholder="t('board.lots.goalPlaceholder')" :aria-label="t('board.lots.goalLabel')" data-test="board-lot-goal-text" @update:model-value="(v) => (form = { ...form, goal: v })" @submit="submit" />
      <UButton type="submit" size="sm" :label="t('board.lots.set')" :loading="busy" :disabled="!form.name.trim() || !!taken" data-test="board-lot-set" />
      <BaseNotice v-if="taken" tone="warn" icon="i-lucide-circle-alert" data-test="board-lotstrip-taken">{{ takenText }}</BaseNotice>
    </form>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-lotstrip-error">{{ failure }}</BaseNotice>
  </section>
</template>
