<script setup lang="ts">
// Les appels d'outils d'un run : repliés en une ligne de résumé (« 9 appels d'outils · Read ×3, Edit »), qu'on déplie pour voir chaque
// appel, qui se déplie à son tour pour montrer ce qu'on a donné à l'outil en entier. Rien quand il n'y en a pas.
import type { Tool } from "../../utils/chat";

defineProps<{ tools: Tool[] }>();
</script>

<template>
  <BaseDisclosure v-if="tools.length" :label="`${tools.length} appel${tools.length > 1 ? 's' : ''} d'outils`" :hint="toolSummary(tools)" data-test="tools">
    <BaseDisclosure v-for="(t, i) in tools" :key="i" dense data-test="tool">
      <template #label><UIcon :name="toolIcon(t.name)" class="icon-m" />{{ t.name }}</template>
      <pre class="tool-arg mono">{{ t.arg || "—" }}</pre>
    </BaseDisclosure>
  </BaseDisclosure>
</template>
