<script setup lang="ts">
// Le remplissage du contexte, bien visible : un anneau teinté par son niveau, ce qu'il contient, ce qu'il reste.
import type { ContextView } from "../../utils/sessions";

const props = defineProps<{ context: ContextView }>();
const share = computed(() => contextShare(props.context));
</script>

<template>
  <div class="sess-context" data-test="context">
    <BaseGauge :value="share" :tone="contextTone(share)" :label="`${Math.round(share * 100)} %`" :caption="`${tokens(context.used)} / ${tokens(context.window)}`" />
    <p class="sess-context__left num">Reste <b>{{ tokens(Math.max(0, context.window - context.used)) }}</b></p>
  </div>
</template>
