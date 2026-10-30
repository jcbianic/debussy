<script setup lang="ts">
useHead({ title: "Releases · Debussy" });
// Les releases du produit. Tant que le cœur ne les sert pas, la page le dit au lieu de les simuler (comme le panneau de contrôle).
const { available, simulated } = useReleases();
</script>

<template>
  <ComingSoon v-if="!available" :title="L.releases.soonTitle" :text="L.releases.soon" />
  <div v-else class="r-page">
    <NuxtPage />
    <p v-if="simulated" class="r-cap">{{ L.releases.simulated }}</p>
  </div>
</template>
