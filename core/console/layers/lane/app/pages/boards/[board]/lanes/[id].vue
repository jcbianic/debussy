<script setup lang="ts">
// Orchestrator: a lane, in its board: under its header (title; its type, state, where it lands, its branch), what it covers (its
// brief) and its journal, what happened to it, each line signed; in its rail, where it can go, as its board judges it now, and archiving
// it. A lane that is not this board's is led to its page. It alone reads and acts (useLane); the components present.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { label: "Lanes", to: "/boards/[board]/lanes" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const { ready, data, error, busy, failure, setState, archive } = useLane(id);
await ready;
if (data.value && data.value.lane.board !== route.params.board) await navigateTo(lanePath(data.value.lane), { replace: true });
useHead({ title: computed(() => `${data.value?.lane.title ?? id.value}`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Lane">
    <template #title>{{ data.lane.title }}</template>
    <template #meta><LaneMeta :detail="data" /></template>
    <LaneBrief :brief="data.lane.brief" />
    <LaneJournal :journal="data.journal" />
    <template #rail><LaneRail :detail="data" :busy="busy" :failure="failure" @state="setState" @archive="archive" /></template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Lane introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
