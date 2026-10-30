<script setup lang="ts">
useHead({ title: "Releases · Debussy" });
// Les releases du produit. Tant que le cœur ne les sert pas, la page le dit au lieu de les simuler (comme le panneau de contrôle).
const rel = useReleases();
const { available, simulated } = rel;
let stop: (() => void) | undefined;
onMounted(() => { stop = rel.poll(); });
onBeforeUnmount(() => stop?.());
</script>

<template>
  <ComingSoon v-if="!available" :title="L.releases.soonTitle" :text="L.releases.soon" />
  <div v-else class="r-page">
    <p v-if="rel.error.value" class="r-lock" role="alert"><UIcon name="i-lucide-triangle-alert" class="size-4" />{{ rel.error.value }}</p>
    <NuxtPage />
    <p v-if="simulated" class="r-cap">{{ L.releases.simulated }}</p>
  </div>
</template>
