<script setup lang="ts">
// Vers main : la fusion reste une décision du Directeur, une fois toutes les portes vertes.
import { buildDone, checksDone, ciDone, grillDone, notesDone, readyToShip, reviewDone, type Release } from "~/utils/releases";
import { mergeRelease } from "~/utils/releaseOps";
const props = defineProps<{ release: Release }>();
const R = L.releases.ship;
const rel = useReleases();
const s = computed(() => props.release.state);
const version = computed(() => rel.versions.value[props.release.id] ?? "");
const items = computed(() => [["scope", s.value.scope.frozen], ["grill", grillDone(s.value)], ["build", buildDone(s.value)], ["review", reviewDone(s.value)], ["straighten", checksDone(s.value)], ["ci", !!ciDone(s.value)], ["notes", notesDone(s.value)]] as [string, boolean][]);
const ready = computed(() => readyToShip(s.value));
</script>

<template>
  <section class="r-panel">
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro(version) }}</p></div><span class="r-pill" :data-t="(release.live ? release.merged : s.merged) ? 'ok' : (release.live ? release.live.detail?.ship?.ready : ready) ? 'you' : undefined">{{ (release.live ? release.merged : s.merged) ? R.merged : (release.live ? release.live.detail?.ship?.ready : ready) ? R.ready : R.waiting }}</span></div>
    <div v-if="release.live" class="r-pbody"><h4 class="r-cap" style="margin: 0">{{ L.releases.live.shipChecks }}</h4><ReleaseChecks :checks="release.live.detail?.ship?.checks ?? []" />
      <div class="r-row"><button type="button" class="r-btn" data-k="human" disabled>{{ R.merge }}</button><span class="r-cap">{{ release.live.detail?.ship?.ready ? R.ready : R.hintWaiting }}</span></div></div>
    <div v-else class="r-pbody"><div class="r-list"><div v-for="[id, ok] in items" :key="id" class="r-li"><span class="r-ic" :data-t="ok ? 'ok' : undefined">{{ ok ? "✓" : "·" }}</span><b style="font-weight: 500">{{ R.items[id] }}</b><NuxtLink :to="`/releases/${release.id}/${id}`" class="r-link">{{ R.open }}</NuxtLink></div></div>
      <div class="r-row"><button type="button" class="r-btn" data-k="human" :disabled="!ready || s.merged" @click="mergeRelease(s)">{{ s.merged ? R.mergedBtn : R.merge }}</button>
        <span class="r-cap">{{ s.merged ? R.hintMerged : ready ? R.hintReady : R.hintWaiting }}</span>
        <NuxtLink v-if="s.merged" :to="`/releases/${release.id}/publish`" class="r-btn" data-k="main" style="text-decoration: none">{{ R.toPublish }}</NuxtLink></div></div>
  </section>
</template>
