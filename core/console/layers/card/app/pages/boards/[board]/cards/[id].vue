<script setup lang="ts">
// Orchestrateur : une carte, dans son board (elle s'y crée et s'y voit ; l'entrée du board reste la page courante de la barre latérale).
// Ce qui est demandé et son journal ; dans le rail, ses faits, son état, ses sessions et de quoi la supprimer. Une carte qui n'est pas de
// ce board est menée à sa page. Elle seule lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ param: "board", to: "/boards/[board]" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const { ready, data, error, busy, failure, setState, remove } = useCard(id);
await ready;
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
      </BaseMeta>
    </template>
    <template #actions><CardState :state="data.card.state" /></template>
    <CardBody :detail="data" />
    <template #rail>
      <CardRail :detail="data" :busy="busy" :failure="failure" @state="setState" @remove="remove" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Carte introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
