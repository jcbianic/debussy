<script setup lang="ts">
// What can be done with a session: stop the live run (if there is one), archive it (it stays wakeable). The acts live only in the rail.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView; busy: boolean; failure: string }>();
defineEmits<{ stop: []; archive: [] }>();
</script>

<template>
  <div class="sess-actions">
    <UButton v-if="isRunning(session.status)" color="error" variant="outline" size="sm" :label="$t('session.actions.stop')" icon="i-lucide-square" :loading="busy" @click="$emit('stop')" />
    <UButton v-if="!session.archived" color="neutral" variant="outline" size="sm" :label="$t('session.actions.archive')" icon="i-lucide-archive" :loading="busy" @click="$emit('archive')" />
    <BasePill v-else>{{ $t('session.archived') }}</BasePill>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="session-act-failure">{{ failure }}</BaseNotice>
  </div>
</template>
