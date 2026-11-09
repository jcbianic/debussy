<script setup lang="ts">
// Orchestrator: a card with no board (a card is created and seen in its board: one that has a board is led to its page there). What
// is asked and its journal; in the rail, its facts, its state, its sessions and a way to archive it (or to unarchive it). It alone reads and acts; the
// components present.
definePageMeta({ crumbs: [{ label: "Observabilité", to: "/observability" }, { label: "Cartes", to: "/observability/cards" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const { ready, data, error, busy, failure, setState, archive, unarchive, deciding, decide, telling, message, tell, writing, line, write } = useCard(id);
await ready;
if (data.value?.card.board) await navigateTo(cardPath(data.value.card), { replace: true });
useHead({ title: computed(() => `${data.value?.card.title ?? id.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Carte">
    <template #title>{{ data.card.title }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span>n° {{ data.card.id }}</span>
        <span>sans board</span>
        <span>créée par {{ data.card.requester }}</span>
        <span v-if="data.card.archived_at" data-test="card-archived">archivée</span>
      </BaseMeta>
    </template>
    <template #actions><CardState :state="data.card.state" /></template>
    <CardBody :detail="data" :busy="deciding.busy.value" :failure="deciding.failure.value" @decide="decide" />
    <template #rail>
      <CardRail
        v-model:message="message" v-model:line="line" :detail="data" :busy="busy" :failure="failure" :telling="telling.busy.value" :told="telling.failure.value"
        :writing="writing.busy.value" :wrote="writing.failure.value" @state="setState" @archive="archive" @unarchive="unarchive" @tell="tell" @write="write"
      />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Carte introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
