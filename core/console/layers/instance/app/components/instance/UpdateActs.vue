<script setup lang="ts">
// Debussy's acts, drawn by its panel on the Instance page and by the header's pill: check now, and update (from a checkout, in two
// steps: it pulls and restarts everything; nothing to do while one goes on).
defineProps<{ checking: boolean; updatable: boolean; applying: boolean; updating: boolean }>();
const emit = defineEmits<{ check: []; apply: [] }>();
const confirming = ref(false);
function confirm() { confirming.value = false; emit("apply"); }
</script>

<template>
  <div class="instance-acts">
    <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-refresh-cw" label="Vérifier maintenant" :loading="checking" data-test="check" @click="$emit('check')" />
    <template v-if="updatable">
      <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-download" label="Mettre à jour" :loading="applying || updating" :disabled="updating"
               data-test="apply" @click="confirming = true" />
      <template v-else>
        <UButton size="sm" icon="i-lucide-download" label="Confirmer : tirer le dépôt et redémarrer" data-test="apply-confirm" @click="confirm" />
        <UButton size="sm" color="neutral" variant="ghost" label="Annuler" data-test="apply-cancel" @click="confirming = false" />
      </template>
    </template>
  </div>
</template>
