<script setup lang="ts">
// The old address `/library`: it leads to the first view, `/library/skills`; an old `?kind=` or `?tab=` leads to its view (card 214), the rest of the query stays.
definePageMeta({ redirect: (to) => libraryRedirect({}, to.query, to.hash) });
</script>

<template><AppPage /></template>
