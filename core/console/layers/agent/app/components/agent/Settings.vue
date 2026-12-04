<script setup lang="ts">
// The fold of an agent's settings: the harness its sessions run on (`SettingsHarness`: two halves, the switch confirmed in the fold), then the model and the
// effort, each a group of segments with the line that says where its value comes from. A click emits `edit` with the one field changed
// (« Default » is the empty value); the page writes the file. While it writes (`busy`) every segment is disabled and the one chosen beats;
// on a refusal (`failure`) the segment is back on the file's value. A model the list does not hold is a sixth segment, which stays as long
// as the page is open. An agent on Vibe, with no file or with a file that does not read, has no control: its values and its reason.
import type { AgentDetail, AgentView } from "../../utils/assignments";
import SettingsHarness from "./SettingsHarness.vue";
import { effortSource, handWritten, headCount, modelSource, pressed, type AgentSettings, type Source } from "../../utils/agentSettings.ts";
import type { FieldState, SettingsField } from "../../composables/useAgentSettings.ts";
import { harnessShown } from "../../../../../app/utils/provider.ts";
import { EFFORTS, MODELS, modelName } from "../../../../../app/utils/models.ts";

const props = defineProps<{ agent: AgentView; settings: AgentSettings; busy?: boolean; failure?: string; harnesses?: AgentDetail["harnesses"]; refused?: string; dropped?: { key: string; value: string }[]; fields?: Partial<Record<SettingsField, FieldState>>; publication?: string }>();
const emit = defineEmits<{ edit: [change: { harness?: string; model?: string; effort?: string }] }>();
const label = useLabel();
const { t } = useI18n();
const harness = computed(() => harnessShown(props.agent.harness));
const vibe = computed(() => props.agent.harness === "vibe");
// Why no control, when there is none: the agent has no file, or its file does not read (a Vibe agent's reason is its own, below).
const readonly = computed(() => {
  if (!props.agent.declared_by?.length) return t("agent.settings.noFile");
  return props.agent.error ? t("agent.settings.unreadable", { why: props.agent.error }) : "";
});
const head = computed(() => headCount(props.settings, props.agent.harness ?? "claude") ?? t("agent.settings.vibeCount"));

// What the page shows pressed: the file's value, or the segment just clicked while it writes.
const saving = (field: "model" | "effort") => props.fields?.[field]?.state === "saving";
const shown = (field: "model" | "effort") => (saving(field) ? props.fields![field]!.value : pressed(props.settings)[field]);
// What a taken value still waits for: its draft published (waiting, under way, or stuck), else only the next sessions.
const leftOf = (): string => {
  if (props.publication === "pending") return t("agent.settings.status.leftPending");
  if (props.publication === "publishing") return t("agent.settings.status.leftPublishing");
  if (props.publication === "stuck") return t("agent.settings.status.leftStuck");
  return t("agent.settings.status.leftNext");
};
const status = (field: "model" | "effort") => {
  const f = props.fields?.[field];
  if (!f) return null;
  const text = f.state === "saving" ? t("agent.settings.status.saving") : f.state === "refused" ? t("agent.settings.status.refused", { why: f.why }) : `${t("agent.settings.status.taken")} ${leftOf()}`;
  return { state: f.state, text, icon: { saving: "i-lucide-loader-circle", taken: "i-lucide-check", refused: "i-lucide-triangle-alert" }[f.state] };
};
const extra = ref("");   // the model outside the list, kept once seen
watch(() => handWritten(props.settings), (id) => { if (id) extra.value = id; }, { immediate: true });
const choices = (list: readonly { id: string; label: Parameters<typeof label>[0]; hint?: Parameters<typeof label>[0] }[]) => list.map((c) => ({ id: c.id, label: label(c.label), ...(c.hint ? { hint: label(c.hint) } : {}) }));
const models = computed(() => [...choices(MODELS), ...(extra.value ? [{ id: extra.value, label: modelName(extra.value), hint: extra.value }] : [])]);
const efforts = computed(() => EFFORTS.map((e, i) => ({ id: e.id, label: label(e.label), ...(i ? { level: i as 1 | 2 | 3 | 4 | 5, hint: label(e.label) } : {}) })));
const edit = (field: "model" | "effort", value: string) => emit("edit", { [field]: value });
const said = (s: Source) => [
  ...(s.lead ? [{ text: label(s.lead), code: false }] : []), ...(s.code ? [{ text: s.code, code: true }] : []), ...(s.key ? [{ text: label(s.key), code: false }] : []),
];
const facts = computed(() => [
  { label: t("agent.settings.model"), value: vibe.value && props.settings.model_from !== "agent" ? t("agent.settings.vibeDefault") : props.settings.model },
  { label: t("agent.settings.effort"), value: vibe.value && props.settings.effort_from !== "agent" ? t("agent.settings.vibeDefault") : props.settings.effort },
]);
</script>

<template>
  <BaseFold name="agent-rail-settings" :title="$t('agent.settings.title')" icon="i-lucide-sliders-horizontal" :count="head">
    <div class="agent-settings" data-test="agent-settings">
      <SettingsHarness v-if="harnesses?.length && !readonly" :agent="agent" :harnesses="harnesses" :busy="busy" :refused="refused" :dropped="dropped" @edit="(change) => emit('edit', change)" />
      <div v-else class="agent-set">
        <p class="agent-set__label">{{ $t('agent.settings.harness') }}</p>
        <p class="agent-set__row" data-test="agent-harness"><img :src="harness.logo" alt="" width="14" height="14">{{ label(harness.label) }}</p>
      </div>
      <div v-if="vibe || readonly" class="agent-set">
        <BaseFacts :facts="facts" />
        <p v-if="vibe" class="agent-set__source" data-test="agent-settings-readonly"><UIcon name="i-lucide-lock" class="icon-s" /><span>{{ $t('agent.settings.vibeLocked') }}</span></p>
        <p v-else class="agent-set__source" data-test="agent-settings-readonly"><UIcon name="i-lucide-lock" class="icon-s" /><span>{{ readonly }}</span></p>
      </div>
      <template v-else>
        <div class="agent-set">
          <p class="agent-set__label">{{ $t('agent.settings.model') }}<span v-if="status('model')" class="agent-set__status" :data-state="status('model')!.state" role="status" data-test="agent-model-status"><UIcon :name="status('model')!.icon" class="icon-s" />{{ status('model')!.text }}</span></p>
          <BaseSegmented :model-value="shown('model')" :options="models" :label="$t('agent.settings.model')" :busy="saving('model')" data-test="agent-model" @update:model-value="(v) => edit('model', v)" />
          <p class="agent-set__source" data-test="agent-model-source"><template v-for="(part, i) in said(modelSource(settings))" :key="i"><template v-if="i"> · </template><code v-if="part.code">{{ part.text }}</code><template v-else>{{ part.text }}</template></template></p>
        </div>
        <div class="agent-set">
          <p class="agent-set__label">{{ $t('agent.settings.effort') }}<span v-if="status('effort')" class="agent-set__status" :data-state="status('effort')!.state" role="status" data-test="agent-effort-status"><UIcon :name="status('effort')!.icon" class="icon-s" />{{ status('effort')!.text }}</span></p>
          <BaseSegmented :model-value="shown('effort')" :options="efforts" :label="$t('agent.settings.effort')" :busy="saving('effort')" data-test="agent-effort" @update:model-value="(v) => edit('effort', v)" />
          <p class="agent-set__source" data-test="agent-effort-source"><template v-for="(part, i) in said(effortSource(settings, agent.harness ?? 'claude'))" :key="i"><template v-if="i"> · </template><code v-if="part.code">{{ part.text }}</code><template v-else>{{ part.text }}</template></template></p>
        </div>
      </template>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-triangle-alert" data-test="agent-settings-failure">{{ failure }}</BaseNotice>
      <p class="agent-note" data-test="agent-settings-note"><UIcon name="i-lucide-clock" class="icon-s" /><span>{{ $t('agent.settings.applies') }}</span></p>
    </div>
  </BaseFold>
</template>
