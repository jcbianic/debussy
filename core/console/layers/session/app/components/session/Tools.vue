<script setup lang="ts">
// Les appels d'outils d'un run : repliés en une ligne de résumé (« 9 appels d'outils · Read ×3, Edit »), qu'on déplie pour voir chaque
// appel, qui se déplie à son tour pour montrer ce qu'on a donné à l'outil et ce qu'il a répondu. Rien quand il n'y en a pas.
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
