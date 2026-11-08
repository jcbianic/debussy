<script setup lang="ts">
// Les mises à jour de Debussy : vérifier (le dépôt de Debussy est interrogé), et ce que la dernière vérification a trouvé.
import { updateVerdict, type UpdateCheck } from "../../utils/instance";

defineProps<{ update: UpdateCheck | null; busy: boolean; error: string }>();
defineEmits<{ check: [] }>();
</script>

<template>
  <section class="instance-updates" data-test="updates">
    <BaseToolbar>
      <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-refresh-cw" label="Vérifier les mises à jour" :loading="busy" data-test="check" @click="$emit('check')" />
    </BaseToolbar>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ error }}</BaseNotice>
    <template v-else-if="update">
      <BaseMeta data-test="verdict">
        <BasePill :tone="updateVerdict(update).tone">{{ updateVerdict(update).text }}</BasePill>
      </BaseMeta>
      <BaseFacts :facts="[{ label: 'Source', value: update.source, mono: true }, { label: 'Vérifié', value: update.checked_at, mono: true }]" />
    </template>
  </section>
</template>
