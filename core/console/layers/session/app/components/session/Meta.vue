<script setup lang="ts">
// Les caractéristiques d'une session sur une ligne : ID, owner (et qui l'a demandée, s'il diffère), rôle, fil, dossier, modèle, coût.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseShortId :id="session.id" full data-test="id" />
    <span>owner {{ session.owner }}</span>
    <span v-if="session.requester !== session.owner">demandée par {{ session.requester }}</span>
    <span v-if="session.role">rôle {{ session.role }}</span>
    <span>fil {{ session.thread || "—" }}</span>
    <span>{{ session.cwd || "—" }}</span>
    <span>{{ modelLabel(session) }}</span>
    <span>{{ usd(session.cost_usd) }}</span>
  </BaseMeta>
</template>
