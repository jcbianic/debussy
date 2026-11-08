<script setup lang="ts">
// Les caractéristiques d'une session sur une ligne : ID, owner, fil, dossier, modèle, coût.
defineProps<{ session: SessionView }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <SessionId :id="session.id" full />
    <span>owner {{ session.owner }}</span>
    <span>fil {{ session.thread || "—" }}</span>
    <span>{{ session.cwd || "—" }}</span>
    <span>{{ modelLabel(session) }}</span>
    <span>{{ usd(session.cost_usd) }}</span>
  </BaseMeta>
</template>
