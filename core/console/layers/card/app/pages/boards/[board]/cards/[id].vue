<script setup lang="ts">
// Orchestrator: a card, in its board (it is created and seen there; the board's entry stays the sidebar's current page). What is asked
// and its journal (read apart, by day); in the rail, its facts, its state, its sessions and a way to archive it (or to unarchive it). A card that is not this board's is led to
// its page. It alone reads and acts; the components present.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const { ready, data, error, busy, failure, setState, archive, unarchive, deciding, decide, telling, message, tell } = useCard(id);
// Its journal, read again when it grew; the Director's lines alone, or everyone's.
const journal = useCardJournal(() => ({ card: id.value }), { changed: () => data.value?.journal.length });
const { who, lines, more, older } = journal;
await Promise.all([ready, journal.ready]);
const now = useNow();
if (data.value && data.value.card.board !== route.params.board) await navigateTo(cardPath(data.value.card), { replace: true });
useHead({ title: computed(() => `${data.value?.card.title ?? id.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Carte">
    <template #title>{{ data.card.title }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="card-meta">
        <span>n° {{ data.card.id }}</span>
        <span>board {{ data.card.board }}</span>
        <span>créée par {{ data.card.requester }}</span>
        <span v-if="data.card.archived_at" data-test="card-archived">archivée</span>
      </BaseMeta>
    </template>
    <template #actions><CardState :state="data.card.state" /></template>
    <CardBody :detail="data" :busy="deciding.busy.value" :failure="deciding.failure.value" @decide="decide" />
    <section class="card-section">
      <h2>Journal</h2>
      <CardJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :now="now" @older="older" />
    </section>
    <template #rail>
      <CardRail
        v-model:message="message" :detail="data" :busy="busy" :failure="failure" :telling="telling.busy.value" :told="telling.failure.value"
        @state="setState" @archive="archive" @unarchive="unarchive" @tell="tell"
      />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Carte introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
