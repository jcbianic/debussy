<script setup lang="ts">
// Les mises à jour de Debussy : vérifier (le dépôt de Debussy est interrogé), ce que la dernière vérification a trouvé, et, quand Debussy
// tourne depuis un checkout (`canApply`), le mettre à jour : en deux temps, rien à faire tant qu'une mise à jour est en cours.
import { updateVerdict, type UpdateCheck } from "../../utils/instance";

defineProps<{ update: UpdateCheck | null; busy: boolean; error: string; canApply: boolean; applying: boolean; updating: boolean; applyError: string }>();
const emit = defineEmits<{ check: []; apply: [] }>();
const confirming = ref(false);
function confirm() { confirming.value = false; emit("apply"); }
</script>

<template>
  <section class="instance-updates" data-test="updates">
    <BaseToolbar>
      <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-refresh-cw" label="Vérifier les mises à jour" :loading="busy" data-test="check" @click="$emit('check')" />
      <template v-if="canApply">
        <UButton v-if="!confirming" size="sm" icon="i-lucide-download" label="Mettre à jour Debussy" :loading="applying || updating" :disabled="updating"
                 data-test="apply" @click="confirming = true" />
        <template v-else>
          <UButton size="sm" icon="i-lucide-download" label="Confirmer : tirer le dépôt et redémarrer" data-test="apply-confirm" @click="confirm" />
          <UButton size="sm" color="neutral" variant="ghost" label="Annuler" @click="confirming = false" />
        </template>
      </template>
    </BaseToolbar>
    <BaseNotice v-if="applyError" tone="bad" icon="i-lucide-circle-alert">{{ applyError }}</BaseNotice>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ error }}</BaseNotice>
    <template v-else-if="update">
      <BaseMeta data-test="verdict">
        <BasePill :tone="updateVerdict(update).tone">{{ updateVerdict(update).text }}</BasePill>
      </BaseMeta>
      <BaseFacts :facts="[{ label: 'Source', value: update.source, mono: true }, { label: 'Vérifié', value: update.checked_at, mono: true }]" />
    </template>
  </section>
</template>
