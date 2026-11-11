<script setup lang="ts">
// « Apprendre de ses affectations » (ADR 0042, D8): the Director chooses which of its assignments a learning reads (those born of its
// version now, the last ones and how many, or all) and launches it. Presenter: the page holds the form (v-model:form) and sends it
// (useAgentLearning); the brick says why it refuses, and the dialog shows it.
import type { Learning, LearningAmong } from "../../utils/assignments";

defineProps<{ busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<Required<Learning>>("form", { required: true });
const among = (v: LearningAmong) => { form.value = { ...form.value, among: v }; };
const last = (v: string | number) => { form.value = { ...form.value, last: Math.max(1, Math.min(100, Math.trunc(Number(v)) || 1)) }; };
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" title="Apprendre de ses affectations" trigger="Apprendre" trigger-icon="i-lucide-sparkles" submit="Lancer" :busy="busy" :error="error" data-test="agent-learn" @submit="$emit('submit')">
    <p class="agent-learn-help">L'agent RH relit les affectations choisies et propose une nouvelle version de son fichier. Rien ne change sans vous : la proposition attend votre décision.</p>
    <UFormField label="Les affectations à relire">
      <BaseSegmented :model-value="form.among" :options="LEARNING_AMONG" label="Les affectations à relire" data-test="agent-learn-among" @update:model-value="among" />
    </UFormField>
    <UFormField v-if="form.among === 'last'" label="Combien" help="les plus récentes, de 1 à 100">
      <UInput type="number" :min="1" :max="100" :model-value="form.last" data-test="agent-learn-last" @update:model-value="last" />
    </UFormField>
  </BaseFormDialog>
</template>
