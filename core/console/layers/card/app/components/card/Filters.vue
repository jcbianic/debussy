<script setup lang="ts">
import type { CardsShown } from "../../utils/cardLists";

const shown = defineModel<CardsShown>("shown", { required: true });
const { t } = useI18n();
const OPTIONS = computed<{ id: CardsShown; label: string }[]>(() => [{ id: "current", label: t("card.filters.current") }, { id: "mine", label: t("card.filters.mine") }, { id: "archived", label: t("card.filters.archived") }, { id: "frozen", label: t("card.filters.frozen") }]);
</script>

<template>
  <BaseToolbar data-test="card-filters"><BaseSegmented v-model="shown" :options="OPTIONS" :label="t('card.filters.label')" /></BaseToolbar>
</template>
