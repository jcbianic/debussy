<script setup lang="ts">
// A session's rail, at the very top of the page: the acts (stop the run, archive), then sections that fold (and « Tout replier » folds them at
// once): the environment (repository, branch, worktree, model: the one Claude Code served as soon as it announced it, otherwise the alias asked
// for), the context (how full it is: the trace's once read, before it the one the session kept at its last run's end), the metrics, the permissions, the skills, the result, the changes (as a diff), the connectors. A section
// the gateway has nothing to say about is not there; what the runs did comes from the trace (`trace`, null until it is read).
import type { Chat } from "../../utils/chat";
import type { Detail, Trace } from "../../utils/sessions";

const props = defineProps<{ detail: Detail; trace: Trace | null; chat: Chat; now: number; busy: boolean; failure: string }>();
defineEmits<{ stop: []; archive: [] }>();
const SECTIONS = ["env", "context", "metrics", "access", "skills", "result", "changes", "connectors"] as const;
const open = reactive<Record<(typeof SECTIONS)[number], boolean>>({ env: true, context: true, metrics: true, access: true, skills: true, result: true, changes: true, connectors: false });
const setAll = (v: boolean) => { for (const k of SECTIONS) open[k] = v; };

const session = computed(() => props.detail.session);
const context = computed(() => props.trace?.context ?? session.value.context ?? null);
const served = computed(() => context.value?.model ?? "");
const environment = computed(() => {
  const w = props.trace?.workspace;
  return [
    { label: "Dépôt", value: w?.repo ?? "", mono: true },
    { label: "Branche", value: w?.branch ?? "", mono: true },
    { label: w?.linked ? "Worktree" : "Dossier", value: session.value.cwd, mono: true },
    { label: "Modèle", value: modelLabel({ ...session.value, model: served.value ? modelName(served.value) : session.value.model }) },
    { label: "Owner", value: session.value.owner_name },
    { label: "Fil", value: session.value.thread },
    { label: "Démarrée", value: shortTime(session.value.started_at) },
  ];
});
const metrics = computed(() => [
  { label: "Coût", value: usd(session.value.cost_usd) },
  { label: "Durée", value: duration(session.value.started_at, session.value.ended_at, props.now) },
  { label: "Runs", value: props.chat.runs.length },
  { label: "Tours", value: props.chat.runs.reduce((t, r) => t + (r.turns ?? 0), 0) },
  { label: "En attente", value: props.chat.queue.length, wide: true },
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
    <span class="rail-tools__fold"><button type="button" @click="setAll(false)">Tout replier</button><button type="button" @click="setAll(true)">Tout déplier</button></span>
  </div>
  <BaseFold v-model:open="open.env" title="Environnement" icon="i-lucide-folder-git-2"><BaseFacts :facts="environment" data-test="env" /></BaseFold>
  <BaseFold v-if="context" v-model:open="open.context" title="Contexte" icon="i-lucide-brain"><SessionContext :context="context" /></BaseFold>
  <BaseFold v-model:open="open.metrics" title="Métriques" icon="i-lucide-chart-column"><BaseTiles :tiles="metrics" data-test="metrics" /></BaseFold>
  <BaseFold v-if="trace?.access" v-model:open="open.access" title="Permissions" icon="i-lucide-shield"><SessionAccess :access="trace.access" /></BaseFold>
  <BaseFold v-if="skills.length" v-model:open="open.skills" title="Skills" icon="i-lucide-sparkles" :count="skills.length"><SessionSkills :skills="skills" /></BaseFold>
  <BaseFold v-if="finished" v-model:open="open.result" title="Résultat" icon="i-lucide-flag" :count="`run ${finished.n}`"><p class="rail-result" data-test="result">{{ finished.result }}</p></BaseFold>
  <BaseFold v-if="changes.length" v-model:open="open.changes" title="Modifications" icon="i-lucide-file-diff" :count="`${totals.files} · +${totals.added} −${totals.removed}`"><SessionChanges :changes="changes" /></BaseFold>
  <BaseFold v-if="connectors.length" v-model:open="open.connectors" title="Connecteurs" icon="i-lucide-plug" :count="`${connectors.filter((c) => c.calls).length}/${connectors.length}`"><SessionConnectors :connectors="connectors" /></BaseFold>
</template>
