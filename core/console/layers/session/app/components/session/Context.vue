<script setup lang="ts">
// How full the context is, plainly: a ring tinted by its level, what it holds, what is left.
import type { ContextView } from "../../utils/sessions";

defineProps<{ context: ContextView }>();
</script>

<template>
  <div class="sess-context" data-test="context">
    <BaseGauge :value="context.share" :tone="contextTone(context.level)" :label="`${Math.round(context.share * 100)} %`" :caption="`${tokens(context.used)} / ${tokens(context.window)}`" />
    <p class="sess-context__left num">{{ $t('session.context.left') }} <b>{{ tokens(Math.max(0, context.window - context.used)) }}</b></p>
  </div>
</template>
