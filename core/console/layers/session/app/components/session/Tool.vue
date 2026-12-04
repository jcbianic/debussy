<script setup lang="ts">
// One tool call on one line: its icon, its name (a connector's under its connector), what it was given cut to the line (a pill with the
// whole size when the line leaves part of it out), « échec » when it failed; unfolded with a click, the line again and what it answered,
// each with a mark where it is only an extract: the brick says what is cut (`input_cut`, `output_cut`), the console never decides it.
import type { ToolView } from "../../utils/sessions";

defineProps<{ tool: ToolView }>();
const tongue = useTongue();
const open = ref(false);
</script>

<template>
  <div class="call" :data-failed="!tool.ok || undefined" data-test="tool">
    <button type="button" class="call__line" :aria-expanded="open" @click="open = !open">
      <UIcon :name="toolIcon(tool.name)" class="icon-s call__icon" />
      <span class="call__name">{{ toolName(tool.name) }}</span>
      <span class="call__arg">{{ tool.arg }}</span>
      <span v-if="tool.input_cut" class="cut-pill" :title="$t('session.cut.pill', { size: textSize(tool.input_size, tongue) })" data-test="cut-pill">
        <UIcon name="i-lucide-ellipsis" class="icon-s" />{{ textSize(tool.input_size, tongue) }}
      </span>
      <span v-if="!tool.ok" class="call__failed">{{ $t('session.failed') }}</span>
    </button>
    <div v-if="open" class="call__more">
      <pre class="tool-arg mono">{{ tool.arg || "—" }}</pre>
      <div v-if="tool.input_cut" class="cut" role="note">{{ $t('session.cut.input', { size: textSize(tool.input_size, tongue) }) }}</div>
      <pre v-if="tool.output" class="tool-arg tool-output mono" data-test="tool-output">{{ tool.output }}</pre>
      <div v-if="tool.output_cut" class="cut" role="note">{{ shownOf(tool.output, tool.output_size, tongue) }}</div>
    </div>
  </div>
</template>
