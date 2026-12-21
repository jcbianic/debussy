<script setup lang="ts">
const asked = (v: unknown) => String((Array.isArray(v) ? v[0] : v) ?? "");
definePageMeta({ redirect: (to) => boardClonePath(asked(to.params.id), asked(to.query.repository)) });
</script>

<template><AppPage /></template>
