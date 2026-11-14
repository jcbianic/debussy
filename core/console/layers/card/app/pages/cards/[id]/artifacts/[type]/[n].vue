<script setup lang="ts">
// Orchestrator: one version of an artifact type of a card, on a page of its own, for a card with no board (one that has a board is led to its page there). Under its header (the type, the version, who
// deposited it, when, the commit), the file; in the rail, the way back to the card, on the tab of the type. It alone reads
// (useCardArtifactPage); ArtifactPage presents.
definePageMeta({ crumbs: [{ label: "Observabilité", to: "/observability" }, { label: "Cartes", to: "/observability/cards" }, { param: "id" }] });
const route = useRoute();
const id = computed(() => String(route.params.id));
const type = computed(() => String(route.params.type));
const n = computed(() => Number(route.params.n));
const page = useCardArtifactPage(id, type, n);
const { data, error, shelf, version, latest, deposit, select, texts, crumbs, back } = page;
await page.ready;
useCrumbs(() => crumbs.value);
if (data.value?.card.board) await navigateTo(cardArtifactPath(data.value.card, type.value, n.value), { replace: true });
useHead({ title: computed(() => `${shelf.value?.label ?? type.value} · version ${n.value}`) });
</script>

<template>
  <AppPage v-if="data" rail-label="Version">
    <template #title>{{ shelf?.label ?? type }} · version {{ n }}</template>
    <template #meta>
      <BaseMeta v-if="deposit" class="num" data-test="artifact-meta">
        <span>{{ deposit.actor_name }}</span>
        <span>{{ shortTime(deposit.at) }}</span>
        <span v-if="version?.commit || deposit.commit" data-test="artifact-commit">{{ (version?.commit || deposit.commit).slice(0, 7) }}</span>
      </BaseMeta>
    </template>
    <CardArtifactPage :shelf="shelf!" :version="version" :latest="latest" :deposit="deposit" :card="data.card.id" :texts="texts" @file="select" />
    <template #rail>
      <BaseFold title="Retour" icon="i-lucide-arrow-left">
        <UButton v-if="back" :to="back" size="sm" color="neutral" variant="outline" icon="i-lucide-arrow-left" label="Retour à la carte" data-test="artifact-back" />
      </BaseFold>
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Carte introuvable : {{ id }}</BaseNotice>
  </AppPage>
</template>
