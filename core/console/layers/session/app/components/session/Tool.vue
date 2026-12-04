<script setup lang="ts">
// One tool call on one line: its icon, its name (a connector's under its connector), what it was given cut to the line (a pill with the
// whole size when the line leaves part of it out), « échec » when it failed; no chevron: the line is a button, the click unfolds.
// Unfolded, what it was given and what it answered. When the line or the output is only an extract (`input_cut`, `output_cut`: the brick says it, the
// console never decides it) the click asks the region for the whole (`unfold`) and the extract shows at once, marked « coupé ici »; `read` is the state of that
// reading (see ReadNote): once whole, the input as pairs and blocks and the output replace the extract, each with its Copier.
import type { StepRead } from "../../composables/useSessionVerbatim";
import type { ToolView } from "../../utils/sessions";

const props = defineProps<{ tool: ToolView; read?: Pick<StepRead, "state" | "step"> }>();
const emit = defineEmits<{ unfold: []; retry: [] }>();
const tongue = useTongue();
const { t } = useI18n();
const open = ref(false);
const cut = computed(() => props.tool.input_cut || props.tool.output_cut);
const whole = computed(() => (props.read?.state === "whole" ? props.read.step?.tool ?? null : null));
const parts = computed(() => (whole.value ? inputParts(whole.value.input) : null));
function toggle() {
  open.value = !open.value;
  if (open.value && cut.value) emit("unfold");   // each time: the region reads once, and again when the step changed
}
// What the light view says of the call now. When it changes while the call is open (the output of a call that was still going), the region is asked again:
// a whole read of the step as it was must not hide, unmarked, what came since (the extract shows while it reads, `whole` is only held for a state that is whole).
watch(() => [props.tool.input_size, props.tool.output_size, props.tool.output, props.tool.ok], () => { if (open.value && (cut.value || props.read)) emit("unfold"); });
</script>

<template>
  <div class="call" :data-failed="!tool.ok || undefined" data-test="tool">
    <button type="button" class="call__line" :aria-expanded="open" @click="toggle">
      <UIcon :name="toolIcon(tool.name)" class="icon-s call__icon" />
      <span class="call__name">{{ toolName(tool.name) }}</span>
      <span class="call__arg">{{ tool.arg }}</span>
      <span v-if="tool.input_cut" class="cut-pill" :title="$t('session.cut.pill', { size: textSize(tool.input_size, tongue) })" data-test="cut-pill">
        <UIcon name="i-lucide-ellipsis" class="icon-s" />{{ textSize(tool.input_size, tongue) }}
      </span>
      <span v-if="!tool.ok" class="call__failed">{{ $t('session.failed') }}</span>
    </button>
    <div v-if="open" class="call__more">
      <template v-if="whole && parts">
        <dl v-if="parts.pairs.length" class="kv"><template v-for="[k, v] in parts.pairs" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl>
        <SessionBlock v-for="[k, v] in parts.blocks" :key="k" :label="t('session.verbatim.input')" :name="k" :text="v" test-id="input-block" />
        <SessionBlock v-if="whole.output" :label="t('session.verbatim.output')" :text="whole.output" :out="true" :bad="!tool.ok" test-id="output-block" />
      </template>
      <template v-else>
        <SessionReadNote :state="read?.state" @retry="emit('retry')" />
        <pre class="tool-arg mono">{{ tool.arg || "—" }}</pre>
        <div v-if="tool.input_cut && read?.state !== 'reading' && read?.state !== 'slow'" class="cut" role="note">{{ $t('session.cut.input', { size: textSize(tool.input_size, tongue) }) }}</div>
        <div v-else-if="tool.input_cut" class="blk" data-test="input-skeleton">
          <div class="blk__head"><span class="blk__label">{{ t('session.verbatim.input') }}</span><span class="blk__size">{{ textSize(tool.input_size, tongue) }}</span></div>
          <div class="blk__skel" aria-hidden="true"><i /><i /><i /><i /></div>
        </div>
        <pre v-if="tool.output" class="tool-arg tool-output mono" data-test="tool-output">{{ tool.output }}</pre>
        <div v-if="tool.output_cut" class="cut" role="note">{{ shownOf(tool.output, tool.output_size, tongue) }}</div>
      </template>
    </div>
  </div>
</template>
