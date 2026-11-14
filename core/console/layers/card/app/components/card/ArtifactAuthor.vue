<script setup lang="ts">
// The author of a version, in the rail of its page: who made it, and, when it is a session, the way to talk to it. A Director's or the
// engine's deposit has nobody to talk to. An archived session is woken by the message, and the section says so once it is known.
defineProps<{ name: string; kind: string; archived?: boolean }>();
defineEmits<{ discuss: [] }>();
</script>

<template>
  <div class="card-author" data-test="artifact-author">
    <span class="card-author__name" data-test="artifact-author-name">{{ name }}</span>
    <template v-if="kind === 'session'">
      <span v-if="archived" class="card-author__hint" data-test="artifact-author-archived">Session archivée : l'envoi la réveille.</span>
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-message-square" label="Discuter avec l'auteur" data-test="artifact-author-discuss" @click="$emit('discuss')" />
    </template>
    <span v-else class="card-author__hint" data-test="artifact-author-none">{{ kind === 'engine' ? "Déposé par le moteur" : "Déposé par le Directeur" }} : pas de session à qui parler.</span>
  </div>
</template>
