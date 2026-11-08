<script setup lang="ts">
// Les derniers pas du run : leur genre et leur texte, une ligne chacun. Rien quand il n'y en a pas.
import type { StepView } from "../../utils/sessions";

defineProps<{ steps: StepView[] }>();
</script>

<template>
  <BaseSection v-if="steps.length" title="Derniers pas">
    <BaseLog :entries="steps" data-test="steps" />
  </BaseSection>
</template>
