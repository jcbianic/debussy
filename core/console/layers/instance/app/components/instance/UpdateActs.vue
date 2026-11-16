<script setup lang="ts">
// Debussy's acts, drawn by its panel on the Instance page and by the header's pill: check now, and update (confirmed: it restarts
// everything; nothing to do while one goes on). An installed Debussy goes to a version of its channel, the last by default, which
// the confirmation names and which is chosen when several are offered (`versions`; none for a checkout, which pulls its commits).
const props = defineProps<{ checking: boolean; updatable: boolean; applying: boolean; updating: boolean; versions?: readonly string[] }>();
const emit = defineEmits<{ check: []; apply: [version?: string] }>();
const confirming = ref(false);
const chosen = ref("");
const target = computed(() => (props.versions?.includes(chosen.value) ? chosen.value : props.versions?.at(-1) ?? ""));
function confirm() {
  confirming.value = false;
  if (target.value) emit("apply", target.value);
  else emit("apply");
}
</script>

<template>
  <div class="instance-acts">
    <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-refresh-cw" label="Vérifier maintenant" :loading="checking" data-test="check" @click="$emit('check')" />
    <template v-if="updatable">
      <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-download" label="Mettre à jour" :loading="applying || updating" :disabled="updating"
               data-test="apply" @click="confirming = true" />
      <template v-else>
        <select v-if="versions && versions.length > 1" :value="target" class="select" aria-label="Version" data-test="apply-version" @change="(e) => (chosen = (e.target as HTMLSelectElement).value)">
          <option v-for="v in versions" :key="v" :value="v">{{ v }}</option>
        </select>
        <UButton size="sm" icon="i-lucide-download" :label="target ? `Confirmer : passer à ${target} et redémarrer` : 'Confirmer : tirer le dépôt et redémarrer'" data-test="apply-confirm" @click="confirm" />
        <UButton size="sm" color="neutral" variant="ghost" label="Annuler" data-test="apply-cancel" @click="confirming = false" />
      </template>
    </template>
  </div>
</template>
