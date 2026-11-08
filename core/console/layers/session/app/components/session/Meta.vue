<script setup lang="ts">
// Sous le titre : de quoi reconnaître la session (ID, owner et qui l'a demandée s'il diffère, rôle, fil). Le reste (dossier, modèle, coût) est dans le rail.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseShortId :id="session.id" full data-test="id" />
    <span>owner {{ session.owner_name }}</span>
    <span v-if="session.requester !== session.owner">demandée par {{ session.requester_name }}</span>
    <span v-if="session.role">rôle {{ session.role }}</span>
    <span>fil {{ session.thread || "—" }}</span>
  </BaseMeta>
</template>
