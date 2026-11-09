<script setup lang="ts">
// Orchestrator: the cards, explored by type. Each board's card types with their cards counted by outcome; a type chosen (in the URL,
// ?board=&type=) narrows the table below to its cards, newest first; none, all the cards. A card is created and seen in its board. It
// alone speaks to the brick's composables; the card/ components only show.
definePageMeta({ crumbs: [{ label: "Cartes" }] });
useHead({ title: "Cartes · Debussy" });

const route = useRoute();
const chosen = computed(() => ({ board: String(route.query.board ?? ""), type: String(route.query.type ?? "") }));
const types = useCardTypes();
const { ready, data, cards, total, error } = useCardList(chosen);
await Promise.all([ready, types.ready]);
</script>

<template>
  <AppPage>
    <template #title>Cartes</template>
    <template v-if="data" #meta><BaseMeta><span data-test="card-count">{{ total }} carte(s)</span></BaseMeta></template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <CardTypes v-if="types.data.value" :types="types.data.value" :chosen="chosen" />
      <section class="card-section">
        <h2 data-test="card-list-title">{{ chosen.type ? `Les cartes ${chosen.type} de ${chosen.board}` : "Toutes les cartes" }}</h2>
        <NuxtLink v-if="chosen.type" to="/cards" class="card-link" data-test="card-all">Toutes les cartes</NuxtLink>
        <BaseEmpty v-if="!cards.length">Aucune carte.</BaseEmpty>
        <CardTable v-else :cards="cards" />
      </section>
    </template>
  </AppPage>
</template>
