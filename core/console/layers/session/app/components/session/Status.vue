<script setup lang="ts">
import type { SessionStatus } from "../../utils/sessions";

defineProps<{ status: SessionStatus; pending?: number }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <span class="sess-status">
    <BasePill :tone="statusTone(status)" data-test="status">{{ sessionStatusLabel(status, tongue) }}</BasePill>
    <span v-if="pending" class="sess-pending" :title="t('session.status.pending', { n: pending })">+{{ pending }}</span>
  </span>
</template>
