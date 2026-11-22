<script setup lang="ts">
// The old address `/skills`: it leads to the page Library, `/library` (its tab « libraries » is « sources » now; the rest of the query stays).
definePageMeta({ redirect: (to) => libraryRedirect({}, to.query, to.hash) });
</script>

<template><AppPage /></template>
