<script setup lang="ts">
// La favicon est l'icône de l'instance (snapshot.brand) ; à défaut, celle de Debussy (aussi en démo ou si le cœur ne répond pas).
const { snapshot } = useCapabilities();
useHead(() => brandHead(snapshot.value));
</script>

<template>
  <UApp :toaster="{ position: 'top-right' }">
    <NuxtLayout>
      <NuxtPage />
    </NuxtLayout>
  </UApp>
</template>
