<script setup lang="ts">
// How full the context is, plainly: a ring tinted by its level, what it holds, what is left.
import type { ContextView } from "../../utils/sessions";

defineProps<{ context: ContextView }>();
</script>

<template>
  <div class="sess-context" data-test="context">
    <BaseGauge
      :value="context.share ?? 0"
      :tone="contextTone(context.level)"
      :label="context.share === null ? '—' : `${Math.round(context.share * 100)} %`"
      :caption="context.share === null ? `${tokens(context.used)} · ${$t('session.context.unknown')}` : `${tokens(context.used)} / ${tokens(context.window)}`"
    />
    <p v-if="context.share !== null" class="sess-context__left num">{{ $t('session.context.left') }} <b>{{ tokens(Math.max(0, context.window - context.used)) }}</b></p>
  </div>
</template>
