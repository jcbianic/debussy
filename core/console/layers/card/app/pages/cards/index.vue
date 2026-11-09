<script setup lang="ts">
// Orchestrator: the cards. The table of cards, newest first, and a way to create one. It alone speaks to the brick's composables; the
// card/ components only show and emit.
definePageMeta({ crumbs: [{ label: "Cartes" }] });
useHead({ title: "Cartes · Debussy" });

const { ready, data, cards, total, error } = useCardList();
await ready;

const creation = useCardCreation();
async function create() {
  const id = await creation.submit();
  if (id !== null) await navigateTo(`/cards/${id}`);
}
</script>

<template>
  <AppPage>
    <template #title>Cartes</template>
    <template v-if="data" #meta><BaseMeta><span data-test="card-count">{{ total }} carte(s)</span></BaseMeta></template>
    <template #actions>
      <CardNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="data">
      <BaseEmpty v-if="!cards.length">Aucune carte.</BaseEmpty>
      <CardTable v-else :cards="cards" />
    </template>
  </AppPage>
</template>
