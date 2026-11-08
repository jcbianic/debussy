<script setup lang="ts">
// Sous le titre : de quoi reconnaître la session (ID, owner, fil). Le reste (dossier, modèle, coût) est dans le rail.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseShortId :id="session.id" full data-test="id" />
    <span>owner {{ session.owner }}</span>
    <span>fil {{ session.thread || "—" }}</span>
  </BaseMeta>
</template>
