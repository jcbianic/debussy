<script setup lang="ts">
// Orchestrator: the cards. The table of cards, newest first; a card is created and seen in its board. It alone speaks to the brick's
// composables; the card/ components only show and emit.
definePageMeta({ crumbs: [{ label: "Cartes" }] });
useHead({ title: "Cartes · Debussy" });

const { ready, data, cards, total, error } = useCardList();
await ready;
</script>

<template>
  <AppPage>
    <template #title>Cartes</template>
    <template v-if="data" #meta><BaseMeta><span data-test="card-count">{{ total }} carte(s)</span></BaseMeta></template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!cards.length">Aucune carte.</BaseEmpty>
      <CardTable v-else :cards="cards" />
    </template>
  </AppPage>
</template>
