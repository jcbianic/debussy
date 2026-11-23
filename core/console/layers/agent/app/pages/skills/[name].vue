<script setup lang="ts">
// The old address `/skills/<name>`: it leads to the skill's page, `/library/skills/<name>`.
definePageMeta({ redirect: (to) => libraryRedirect(to.params, to.query, to.hash) });
</script>

<template><AppPage /></template>
