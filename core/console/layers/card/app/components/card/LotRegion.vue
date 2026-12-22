<script setup lang="ts">
// Region (ADR 0104 D3): reads the card by the key its page reads (useCardLot) and says why a change was refused. A lot put away that the card holds stays shown, not offered.
const props = defineProps<{ id: string }>();
const { t } = useI18n();
const { lot, board, open, busy, failure, set } = useCardLot(() => props.id);
const held = computed(() => lot.value?.name ?? "");
const field = ref<HTMLSelectElement>();
const choose = async (e: Event) => {
  const to = (e.target as HTMLSelectElement).value;
  if (to === held.value) return;
  if (!(await set(to)) && field.value) field.value.value = held.value;
};
</script>

<template>
  <div v-if="lot || open.length" class="cardlot">
    <select ref="field" class="cardlot__field" :value="held" :aria-label="t('card.lot.field')" :disabled="busy" data-test="card-lot-field" @change="choose">
      <option value="">{{ t("card.lot.none") }}</option>
      <option v-for="name in open" :key="name" :value="name">{{ name }}</option>
      <option v-if="lot && lot.state !== 'open'" :value="lot.name" disabled>{{ lot.state === "abandoned" ? t("card.lot.abandoned", { name: lot.name }) : t("card.lot.landed", { name: lot.name }) }}</option>
    </select>
    <NuxtLink v-if="lot && board" :to="boardLotPath(board, lot.name)" class="cardlot__page" data-test="card-lot-page">{{ t("card.lot.page", { name: lot.name }) }}</NuxtLink>
    <p v-if="lot?.goal" class="cardlot__goal" data-test="card-lot-goal">{{ lot.goal }}</p>
    <span v-if="failure" class="cardlot__failure" role="alert" data-test="card-lot-failure">{{ failure }}</span>
  </div>
  <p v-else class="cardlot__none" data-test="card-lot-none">{{ t("card.lot.none") }}</p>
</template>
