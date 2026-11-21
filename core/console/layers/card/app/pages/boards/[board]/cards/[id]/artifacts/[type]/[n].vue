<script setup lang="ts">
// The old address `/boards/<board>/cards/<n>/artifacts/<type>/<n>`: it leads to the card's own, `/cards/<n>/artifacts/<type>/<n>`. The board in the address is never read (it may be wrong).
definePageMeta({ redirect: (to) => ({ path: cardRedirectPath(to.params), query: to.query, hash: to.hash }) });
</script>

<template><AppPage /></template>
