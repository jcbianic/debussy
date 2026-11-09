<script setup lang="ts">
// PROTOTYPE (throwaway): one tool call on one line (its icon, its name, its argument shortened, « échec »), unfolded to see what it was
// given and what it answered. Shared by the variants A, C and D of the conversation.
import type { ToolView } from "../../../utils/sessions";

defineProps<{ tool: ToolView }>();
const open = ref(false);
</script>

<template>
  <div class="proto-tool" :data-failed="!tool.ok || undefined">
    <button type="button" class="proto-tool__line" :aria-expanded="open" @click="open = !open">
      <UIcon :name="toolIcon(tool.name)" class="icon-s proto-tool__icon" />
      <span class="proto-tool__name">{{ protoChatTool(tool.name) }}</span>
      <span class="proto-tool__arg">{{ protoChatArg(tool) }}</span>
      <span v-if="!tool.ok" class="proto-tool__bad">échec</span>
    </button>
    <div v-if="open" class="proto-tool__more">
      <pre class="tool-arg mono">{{ tool.arg || "—" }}</pre>
      <pre v-if="tool.output" class="tool-arg tool-output mono">{{ tool.output }}</pre>
    </div>
  </div>
</template>
