<script setup lang="ts">
// Le remplissage du contexte, bien visible : un anneau teinté par son niveau, ce qu'il contient, ce qu'il reste, et le modèle servi
// (l'identifiant complet que Claude Code annonce, pas l'alias demandé), dont c'est la fenêtre.
import type { ContextView } from "../../utils/sessions";

const props = defineProps<{ context: ContextView }>();
const share = computed(() => contextShare(props.context));
</script>

<template>
  <div class="sess-context" data-test="context">
    <BaseGauge :value="share" :tone="contextTone(share)" :label="`${Math.round(share * 100)} %`" :caption="`${tokens(context.used)} / ${tokens(context.window)}`" />
    <p class="sess-context__left num">Reste <b>{{ tokens(Math.max(0, context.window - context.used)) }}</b></p>
    <p v-if="context.model" class="sess-context__model mono" data-test="context-model">{{ context.model }}</p>
  </div>
</template>
