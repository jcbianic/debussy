<script setup lang="ts">
// The page of a type the card has no artifact of: a link kept after the board's file renamed the type.
const { t } = useI18n();
defineProps<{ card: number; type: string }>();
</script>

<template>
  <BaseEmpty data-test="artifact-none">
    {{ t("card.artifactPage.none", { type }) }}
    <UButton :to="cardPath({ id: card })" size="sm" color="neutral" variant="outline" icon="i-lucide-arrow-left" :label="t('card.artifactPage.backToCard')" data-test="artifact-none-back" />
  </BaseEmpty>
</template>
