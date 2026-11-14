<script setup lang="ts">
// The home page, a placeholder until it has a design of its own: it reads nothing and leads nowhere; one comes by the brand, `/` and the login.
definePageMeta({ crumbs: [{ label: "Accueil" }] });
useHead({ title: "Accueil" });
</script>

<template>
  <AppPage>
    <template #title>Accueil</template>
    <BaseEmpty>L'accueil viendra. En attendant, choisissez un board ou une section dans la barre.</BaseEmpty>
  </AppPage>
</template>
