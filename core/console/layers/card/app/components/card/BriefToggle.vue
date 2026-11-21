<script setup lang="ts">
// The description's button in a card's header: a ghost button with the icon of the description and its word, which the header drops when it is
// narrow (`.card-head__label`, card.css) and the name stays. It says whether the description is open; the page remembers it (`briefOpen`).
const { t } = useI18n();
const open = defineModel<boolean>("open", { default: false });
</script>

<template>
  <UButton
    size="sm" color="neutral" variant="ghost" icon="i-lucide-align-left" :aria-label="t('card.dash.description')" :aria-expanded="open" data-test="card-brief-toggle"
    @click="open = !open"
  ><span class="card-head__label">{{ t("card.dash.description") }}</span></UButton>
</template>
