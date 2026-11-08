<script setup lang="ts">
// Redémarrer Debussy (la passerelle et la console), pour qu'il relise la définition de l'instance : en deux temps, et rien à faire
// tant qu'un redémarrage est en cours. Les sessions qui tournent continuent.
defineProps<{ busy: boolean; restarting: boolean }>();
const emit = defineEmits<{ restart: [] }>();
const confirming = ref(false);
function confirm() { confirming.value = false; emit("restart"); }
</script>

<template>
  <div class="instance-restart">
    <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-rotate-cw" label="Redémarrer"
             :loading="busy || restarting" :disabled="restarting" data-test="instance-restart" @click="confirming = true" />
    <template v-else>
      <UButton size="sm" icon="i-lucide-rotate-cw" label="Confirmer le redémarrage" data-test="instance-restart-confirm" @click="confirm" />
      <UButton size="sm" color="neutral" variant="ghost" label="Annuler" @click="confirming = false" />
    </template>
  </div>
</template>
