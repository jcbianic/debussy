<script setup lang="ts">
// Le nom d'une session, qui mène à sa page ; « archivée » dessous si elle l'est.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView }>();
</script>

<template>
  <span>
    <NuxtLink :to="`/sessions/${encodeURIComponent(session.name)}`" class="sess-link">{{ session.name }}</NuxtLink>
    <small v-if="session.archived" class="sess-tag">archivée</small>
  </span>
</template>
