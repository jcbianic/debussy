<script setup lang="ts">
// How full the context is, plainly: a ring tinted by its level, what it holds, what is left.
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
