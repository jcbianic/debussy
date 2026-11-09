<script setup lang="ts">
// Log Claude Code out, in two steps: every session of this machine runs under this account (Debussy refuses while one runs).
defineProps<{ busy: boolean }>();
const emit = defineEmits<{ logout: [] }>();
const confirming = ref(false);
function confirm() { confirming.value = false; emit("logout"); }
</script>

<template>
  <div class="account-logout">
    <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-log-out" label="Se déconnecter" :loading="busy"
             data-test="account-logout" @click="confirming = true" />
    <template v-else>
      <UButton size="sm" icon="i-lucide-log-out" label="Confirmer la déconnexion" data-test="account-logout-confirm" @click="confirm" />
      <UButton size="sm" color="neutral" variant="ghost" label="Annuler" @click="confirming = false" />
    </template>
  </div>
</template>
