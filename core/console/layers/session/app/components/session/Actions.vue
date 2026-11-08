<script setup lang="ts">
// Le statut d'une session et ce qu'on peut en faire : arrêter le run en cours (s'il y en a un), fermer la session.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView; busy: boolean }>();
defineEmits<{ stop: []; close: [] }>();
</script>

<template>
  <!-- Sans enveloppe : PageHeader range déjà ses actions. -->
  <SessionStatus :status="session.status" />
  <UButton v-if="isRunning(session.status)" color="error" variant="outline" label="Arrêter" icon="i-lucide-square" :loading="busy" @click="$emit('stop')" />
  <UButton v-if="!session.closed" color="neutral" variant="outline" label="Fermer" icon="i-lucide-archive" :loading="busy" @click="$emit('close')" />
  <BasePill v-else>fermée</BasePill>
</template>
