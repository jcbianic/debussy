<script setup lang="ts">
// Ce qu'on peut faire d'une session : arrêter le run en cours (s'il y en a un), l'archiver (elle reste réveillable). Les actes ne vivent que dans le rail.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView; busy: boolean }>();
defineEmits<{ stop: []; archive: [] }>();
</script>

<template>
  <div class="sess-actions">
    <UButton v-if="isRunning(session.status)" color="error" variant="outline" size="sm" label="Arrêter" icon="i-lucide-square" :loading="busy" @click="$emit('stop')" />
    <UButton v-if="!session.archived" color="neutral" variant="outline" size="sm" label="Archiver" icon="i-lucide-archive" :loading="busy" @click="$emit('archive')" />
    <BasePill v-else>archivée</BasePill>
  </div>
</template>
