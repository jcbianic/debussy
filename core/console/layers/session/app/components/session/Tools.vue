<script setup lang="ts">
// A run's tool calls: folded into a summary line (« 9 appels d'outils · Read ×3, Edit »), unfolded to see each call, which unfolds in
// turn to show what was given to the tool and what it answered. Nothing when there are none.
import type { ToolView } from "../../utils/sessions";

defineProps<{ tools: ToolView[] }>();
</script>

<template>
  <BaseDisclosure v-if="tools.length" :label="`${tools.length} appel${tools.length > 1 ? 's' : ''} d'outils`" :hint="toolSummary(tools)" data-test="tools">
    <BaseDisclosure v-for="(t, i) in tools" :key="i" dense :data-failed="!t.ok || undefined" data-test="tool">
      <template #label><UIcon :name="toolIcon(t.name)" class="icon-m" />{{ t.name }}<span v-if="!t.ok" class="tool-failed">échec</span></template>
      <template #default>
        <pre class="tool-arg mono">{{ t.arg || "—" }}</pre>
        <pre v-if="t.output" class="tool-arg tool-output mono" data-test="tool-output">{{ t.output }}</pre>
      </template>
    </BaseDisclosure>
  </BaseDisclosure>
</template>
