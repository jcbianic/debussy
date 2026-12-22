<script setup lang="ts">
import type { SessionStatus } from "../../utils/sessions";

defineProps<{ status: SessionStatus; pending?: number }>();
const { t } = useI18n();
const label = useLabel();
</script>

<template>
  <span class="sess-status">
    <BasePill :tone="statusTone(status)" data-test="status">{{ STATUS_LABELS[status] ? label(STATUS_LABELS[status]) : status }}</BasePill>
    <span v-if="pending" class="sess-pending" :title="t('session.status.pending', { n: pending })">+{{ pending }}</span>
  </span>
</template>
