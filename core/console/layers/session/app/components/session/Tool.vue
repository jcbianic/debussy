<script setup lang="ts">
// One tool call on one line: its icon, its name (a connector's under its connector), what it was given cut to the line, « échec » when
// it failed; unfolded with a click, what it was given and what it answered, whole.
import type { ToolView } from "../../utils/sessions";

defineProps<{ tool: ToolView }>();
const open = ref(false);
</script>

<template>
  <div class="call" :data-failed="!tool.ok || undefined" data-test="tool">
    <button type="button" class="call__line" :aria-expanded="open" @click="open = !open">
      <UIcon :name="toolIcon(tool.name)" class="icon-s call__icon" />
      <span class="call__name">{{ toolName(tool.name) }}</span>
      <span class="call__arg">{{ tool.arg }}</span>
      <span v-if="!tool.ok" class="call__failed">{{ $t('session.failed') }}</span>
    </button>
    <div v-if="open" class="call__more">
      <pre class="tool-arg mono">{{ tool.arg || "—" }}</pre>
      <pre v-if="tool.output" class="tool-arg tool-output mono" data-test="tool-output">{{ tool.output }}</pre>
    </div>
  </div>
</template>
