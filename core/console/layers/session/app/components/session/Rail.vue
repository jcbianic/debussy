<script setup lang="ts">
import type { Chat } from "../../utils/chat";
import type { Detail, Trace } from "../../utils/sessions";
import type { Owners } from "~/utils/owner";
const { shortTime, usd } = useFormat();

const props = defineProps<{ detail: Detail; trace: Trace | null; chat: Chat; now: number; busy: boolean; failure: string; owners?: Owners }>();
defineEmits<{ stop: []; archive: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { duration } = useFormat();
const spent = (ms: number) => duration(new Date(0).toISOString(), new Date(ms).toISOString(), 0);
const SECTIONS = ["env", "context", "metrics", "access", "skills", "result", "changes", "connectors"] as const;
const open = reactive<Record<(typeof SECTIONS)[number], boolean>>({ env: true, context: true, metrics: true, access: true, skills: true, result: true, changes: true, connectors: false });
const setAll = (v: boolean) => { for (const k of SECTIONS) open[k] = v; };

const session = computed(() => props.detail.session);
const context = computed(() => props.trace?.context ?? session.value.context ?? null);
const served = computed(() => context.value?.model ?? "");
const environment = computed(() => {
  const owner = sessionFor(session.value, props.owners ?? {}, tongue.value);
  return [
    { label: t("session.fact.cwd"), value: session.value.cwd, mono: true },
    { label: t("session.fact.model"), value: served.value || session.value.harness !== "vibe" ? modelLabel({ ...session.value, model: served.value ? modelName(served.value) : session.value.model }) : t("session.fact.modelUndeclared") },
    { label: t("session.fact.owner"), value: owner?.label ?? ownerSession(session.value), to: owner?.to },
    { label: t("session.fact.thread"), value: session.value.thread },
    { label: t("session.fact.started"), value: shortTime(session.value.started_at) },
  ];
});
const metrics = computed(() => [
  { label: t("session.fact.cost"), value: usd(session.value.cost_usd) },
  { label: t("session.fact.open"), value: duration(session.value.started_at, session.value.ended_at, props.now) },
  { label: t("session.fact.runTime"), value: spent(chatRunTime(props.chat.runs, props.now)) },
  { label: t("session.fact.runs"), value: props.chat.runs.length },
  { label: t("session.fact.turns"), value: props.chat.runs.reduce((t, r) => t + (r.turns ?? 0), 0) },
  { label: t("session.fact.waiting"), value: props.chat.queue.length, wide: true },
]);
const finished = computed(() => [...props.chat.runs].reverse().find((r) => r.result));
const changes = computed(() => props.trace?.changes ?? []);
const skills = computed(() => props.trace?.skills ?? []);
const connectors = computed(() => props.trace?.connectors ?? []);
const totals = computed(() => changeTotals(changes.value));
</script>

<template>
  <div class="rail-tools">
    <SessionActions :session="session" :busy="busy" :failure="failure" @stop="$emit('stop')" @archive="$emit('archive')" />
    <span class="rail-tools__fold"><button type="button" @click="setAll(false)">{{ t('session.rail.foldAll') }}</button><button type="button" @click="setAll(true)">{{ t('session.rail.unfoldAll') }}</button></span>
  </div>
  <BaseFold v-model:open="open.env" name="session-rail-environment" :title="t('session.rail.environment')" icon="i-lucide-folder-git-2"><BaseFacts :facts="environment" data-test="env" /></BaseFold>
  <BaseFold v-if="context" v-model:open="open.context" name="session-rail-context" :title="t('session.rail.context')" icon="i-lucide-brain"><SessionContext :context="context" /></BaseFold>
  <BaseFold v-model:open="open.metrics" name="session-rail-metrics" :title="t('session.rail.metrics')" icon="i-lucide-chart-column"><BaseTiles :tiles="metrics" data-test="metrics" /></BaseFold>
  <BaseFold v-if="trace?.access" v-model:open="open.access" name="session-rail-permissions" :title="t('session.rail.permissions')" icon="i-lucide-shield"><SessionAccess :access="trace.access" /></BaseFold>
  <BaseFold v-if="skills.length" v-model:open="open.skills" name="session-rail-skills" :title="t('session.rail.skills')" icon="i-lucide-sparkles" :count="skills.length"><SessionSkills :skills="skills" /></BaseFold>
  <BaseFold v-if="finished" v-model:open="open.result" name="session-rail-result" :title="t('session.rail.result')" icon="i-lucide-flag" :count="t('session.run', { n: finished.n })"><p class="rail-result" data-test="result">{{ finished.result }}</p></BaseFold>
  <BaseFold v-if="changes.length" v-model:open="open.changes" name="session-rail-changes" :title="t('session.rail.changes')" icon="i-lucide-file-diff" :count="`${totals.files} · +${totals.added} −${totals.removed}`"><SessionChanges :changes="changes" /></BaseFold>
  <BaseFold v-if="connectors.length" v-model:open="open.connectors" name="session-rail-connectors" :title="t('session.rail.connectors')" icon="i-lucide-plug" :count="`${connectors.filter((c) => c.calls).length}/${connectors.length}`"><SessionConnectors :connectors="connectors" /></BaseFold>
</template>
