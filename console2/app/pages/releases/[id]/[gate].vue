<script setup lang="ts">
// Une release et sa porte ouverte : l'en-tête (chiffres, « À toi », parcours) reste, l'écran de la porte change.
import { GATE_ORDER, type GateId } from "~/utils/releases";
import { deliverAll, greenToMain } from "~/utils/releaseOps";
const route = useRoute();
const rel = useReleases();
const release = computed(() => rel.byId(String(route.params.id)));
const gate = computed(() => String(route.params.gate) as GateId);
const known = computed(() => GATE_ORDER.includes(gate.value));
useHead(() => ({ title: `${release.value ? rel.versions.value[release.value.id] : "Release"} · ${L.releases.gateName[gate.value] ?? ""} · Debussy` }));
const pane = { scope: resolveComponent("ReleaseScope"), grill: resolveComponent("ReleaseGrill"), build: resolveComponent("ReleaseBuild"), review: resolveComponent("ReleaseReview"), straighten: resolveComponent("ReleaseStraighten"), ci: resolveComponent("ReleaseCi"), notes: resolveComponent("ReleaseNotes"), ship: resolveComponent("ReleaseShip"), publish: resolveComponent("ReleasePublish"), postmortem: resolveComponent("ReleasePostmortem") };
</script>

<template>
  <template v-if="release && known">
    <ReleaseHead :release="release" :gate="gate" />
    <component :is="pane[gate]" :release="release" />
    <div v-if="rel.simulated.value" class="r-row" role="group" aria-label="Démonstration">
      <button type="button" class="r-btn" data-sm @click="deliverAll(release.state)">{{ L.releases.demo.deliver }}</button>
      <button type="button" class="r-btn" data-sm @click="greenToMain(release.state)">{{ L.releases.demo.green }}</button>
      <button type="button" class="r-btn" data-sm @click="rel.reset()">{{ L.releases.demo.reset }}</button>
    </div>
  </template>
  <div v-else class="r-empty">{{ L.card.notFound }} · <NuxtLink to="/releases" class="r-link">{{ L.releases.listCrumb }}</NuxtLink></div>
</template>
