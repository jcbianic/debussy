<script setup lang="ts">
// The clone's old address, `/boards/<id>/clone[?repository=<r>]`, now the board's Clone tab (`?view=clone`, card 476): a redirection, nothing drawn.
const asked = (v: unknown) => String((Array.isArray(v) ? v[0] : v) ?? "");
definePageMeta({ redirect: (to) => boardClonePath(asked(to.params.id), asked(to.query.repository)) });
</script>

<template><AppPage /></template>
