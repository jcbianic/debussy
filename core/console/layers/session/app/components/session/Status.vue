<script setup lang="ts">
// Le statut d'une session, et les messages qui l'attendent. Partout où l'on montre une session, on montre ça.
import type { SessionStatus } from "../../utils/sessions";

defineProps<{ status: SessionStatus; pending?: number }>();
</script>

<template>
  <span class="sess-status">
    <BasePill :tone="statusTone(status)" data-test="status">{{ status }}</BasePill>
    <span v-if="pending" class="sess-pending" :title="`${pending} message(s) en attente`">+{{ pending }}</span>
  </span>
</template>
