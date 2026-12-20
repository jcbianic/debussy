<script setup lang="ts">
// A card's lot in its page's rail (ADR 0104 D3; card 568): the lot that carries it with its goal, and the field that changes it: the open lots of the board, and « Sans lot ».
// A landed lot the card holds stays shown, not offered. The region reads the card by the key its page reads (useCardLot) and says why a change was refused.
const props = defineProps<{ id: string }>();
const { t } = useI18n();
const { lot, open, busy, failure, set } = useCardLot(() => props.id);
const held = computed(() => lot.value?.name ?? "");
const field = ref<HTMLSelectElement>();
const choose = async (e: Event) => {
  const to = (e.target as HTMLSelectElement).value;
  if (to === held.value) return;
  if (!(await set(to)) && field.value) field.value.value = held.value;   // refused: the field keeps what the card holds
};
</script>

<template>
  <div v-if="lot || open.length" class="cardlot">
    <select ref="field" class="cardlot__field" :value="held" :aria-label="t('card.lot.field')" :disabled="busy" data-test="card-lot-field" @change="choose">
      <option value="">{{ t("card.lot.none") }}</option>
      <option v-for="name in open" :key="name" :value="name">{{ name }}</option>
      <option v-if="lot && lot.state !== 'open'" :value="lot.name" disabled>{{ t("card.lot.landed", { name: lot.name }) }}</option>
    </select>
    <p v-if="lot?.goal" class="cardlot__goal" data-test="card-lot-goal">{{ lot.goal }}</p>
    <span v-if="failure" class="cardlot__failure" role="alert" data-test="card-lot-failure">{{ failure }}</span>
  </div>
  <p v-else class="cardlot__none" data-test="card-lot-none">{{ t("card.lot.none") }}</p>
</template>
