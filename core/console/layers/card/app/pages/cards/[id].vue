<script setup lang="ts">
// Orchestrateur : une carte. Ce qui est demandé et son journal ; dans le rail, ses faits, son état, ses sessions et de quoi l'archiver.
// Elle seule lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ label: "Cartes", to: "/cards" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const { ready, data, error, busy, failure, setState, archive } = useCard(id);
await ready;
useHead({ title: computed(() => `${data.value?.card.title ?? id.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Carte">
    <template #title>{{ data.card.title }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span>n° {{ data.card.id }}</span>
        <span>board {{ data.card.board || "—" }}</span>
        <span>créée par {{ data.card.requester }}</span>
        <span v-if="data.card.archived_at" data-test="card-archived">archivée</span>
      </BaseMeta>
    </template>
    <template #actions><CardState :state="data.card.state" /></template>
    <section class="card-section">
      <h2>Ce qui est demandé</h2>
      <p v-if="data.card.brief" class="card-brief" data-test="card-brief">{{ data.card.brief }}</p>
      <BaseEmpty v-else>Rien n'est écrit.</BaseEmpty>
    </section>
    <section class="card-section">
      <h2>Journal</h2>
      <CardJournal :journal="data.journal" />
    </section>
    <template #rail>
      <CardRail :detail="data" :busy="busy" :failure="failure" @state="setState" @archive="archive" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Carte introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
