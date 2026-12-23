<script setup lang="ts">
import type { ContextView } from "../../utils/sessions";

const tongue = useTongue();
defineProps<{ context: ContextView }>();
</script>

<template>
  <div class="sess-context" data-test="context">
    <BaseGauge
      :value="context.share ?? 0"
      :tone="contextTone(context.level)"
      :label="context.share === null ? '—' : `${Math.round(context.share * 100)} %`"
      :caption="context.share === null ? `${$t('session.context.used', { used: whole(context.used, tongue) })} · ${$t('session.context.unknown')}` : $t('session.context.tokens', { used: whole(context.used, tongue), window: whole(context.window, tongue) })"
    />
    <p v-if="context.share !== null" class="sess-context__left num">{{ $t('session.context.left') }} <b>{{ whole(Math.max(0, context.window - context.used), tongue) }}</b></p>
  </div>
</template>
