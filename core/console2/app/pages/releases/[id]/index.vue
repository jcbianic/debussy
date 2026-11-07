<script setup lang="ts">
// /releases/<id> : on ouvre la première porte qui attend le Directeur.
const route = useRoute();
const rel = useReleases();
const r = rel.byId(String(route.params.id));
await navigateTo(r ? `/releases/${r.id}/${rel.firstGate(r.state)}` : "/releases", { replace: true });
</script>
<template><div /></template>
