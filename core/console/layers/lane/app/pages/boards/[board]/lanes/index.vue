<script setup lang="ts">
// Orchestrator: a board's lanes, newest first, under its route (the board's own page is the Board layer's; its entry stays the
// sidebar's current page). The archived ones are left out unless the address asks for them (`?archived=1`, as the cards' list does). A
// lane is opened here, with « Nouvelle lane »: of a type the brick lists for the board and landing in the trunk or in a lane it says can
// be one; it is born in the first state of its type's path. The brick says why it refuses one, and the form shows it. It alone reads and
// acts (useLaneList, useLaneOpening); the components present.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { label: "Lanes" }] });
const route = useRoute();
const router = useRouter();
const board = computed(() => String(route.params.board));
const archived = computed({
  get: () => lanesWithArchived(route.query),
  set: (on: boolean) => { void router.replace({ query: lanesArchivedQuery(on) }); },
});
const { ready, lanes, types, destinations } = useLaneList(board, archived);
const opening = useLaneOpening(board);
await ready;
useHead({ title: computed(() => `Lanes · ${board.value}`) });
</script>

<template>
  <AppPage>
    <template #title>Lanes</template>
    <template #meta>
      <BaseMeta class="num" data-test="lanes-meta">
        <span>board {{ board }}</span>
        <span>{{ lanes.length }} lane(s)</span>
      </BaseMeta>
    </template>
    <template #actions>
      <BaseCheck v-model="archived" data-test="lanes-archived">Avec les archivées</BaseCheck>
      <LaneNew v-model:open="opening.open.value" v-model:form="opening.form.value" :types="types" :destinations="destinations" :busy="opening.busy.value" :error="opening.failure.value" @submit="opening.submit" />
    </template>
    <LaneTable v-if="lanes.length" :lanes="lanes" />
    <BaseEmpty v-else data-test="lanes-none">Aucune lane sur ce board.</BaseEmpty>
  </AppPage>
</template>
