<script setup lang="ts">
// A session's status, and the messages that wait for it. Wherever a session is shown, this is shown.
import type { SessionStatus } from "../../utils/sessions";

defineProps<{ status: SessionStatus; pending?: number }>();
</script>

<template>
  <span class="sess-status">
    <BasePill :tone="statusTone(status)" data-test="status">{{ status }}</BasePill>
    <span v-if="pending" class="sess-pending" :title="`${pending} message(s) en attente`">+{{ pending }}</span>
  </span>
</template>
