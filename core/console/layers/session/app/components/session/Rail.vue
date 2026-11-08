<script setup lang="ts">
// Le rail d'une session, tout en haut de la page : les actes (arrêter le run, archiver), puis des sections qui se replient (et « Tout replier »
// les replie d'un coup) : l'environnement (dépôt, branche, worktree, modèle), le contexte (son remplissage), les métriques, les permissions,
// les skills, le résultat, les modifications (en diff), les connecteurs. Une section dont la passerelle n'a rien à dire n'est pas là.
import type { Chat } from "../../utils/chat";
import type { Detail } from "../../utils/sessions";

const props = defineProps<{ detail: Detail; chat: Chat; now: number; busy: boolean }>();
defineEmits<{ stop: []; archive: [] }>();
const SECTIONS = ["env", "context", "metrics", "access", "skills", "result", "changes", "connectors"] as const;
const open = reactive<Record<(typeof SECTIONS)[number], boolean>>({ env: true, context: true, metrics: true, access: true, skills: true, result: true, changes: true, connectors: false });
const setAll = (v: boolean) => { for (const k of SECTIONS) open[k] = v; };

const session = computed(() => props.detail.session);
const environment = computed(() => {
  const w = props.detail.workspace;
  return [
    { label: "Dépôt", value: w?.repo ?? "", mono: true },
    { label: "Branche", value: w?.branch ?? "", mono: true },
    { label: w?.linked ? "Worktree" : "Dossier", value: session.value.cwd, mono: true },
    { label: "Modèle", value: modelLabel(session.value) },
    { label: "Owner", value: session.value.owner },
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
const totals = computed(() => changeTotals(props.detail.changes));
</script>

<template>
  <div class="rail-tools">
    <SessionActions :session="session" :busy="busy" @stop="$emit('stop')" @archive="$emit('archive')" />
    <span class="rail-tools__fold"><button type="button" @click="setAll(false)">Tout replier</button><button type="button" @click="setAll(true)">Tout déplier</button></span>
  </div>
  <BaseFold v-model:open="open.env" title="Environnement"><BaseFacts :facts="environment" data-test="env" /></BaseFold>
  <BaseFold v-if="detail.context" v-model:open="open.context" title="Contexte"><SessionContext :context="detail.context" /></BaseFold>
  <BaseFold v-model:open="open.metrics" title="Métriques"><BaseTiles :tiles="metrics" data-test="metrics" /></BaseFold>
  <BaseFold v-if="detail.access" v-model:open="open.access" title="Permissions"><SessionAccess :access="detail.access" /></BaseFold>
  <BaseFold v-if="detail.skills.length" v-model:open="open.skills" title="Skills" :count="detail.skills.length"><SessionSkills :skills="detail.skills" /></BaseFold>
  <BaseFold v-if="finished" v-model:open="open.result" title="Résultat" :count="`run ${finished.n}`"><p class="rail-result" data-test="result">{{ finished.result }}</p></BaseFold>
  <BaseFold v-if="detail.changes.length" v-model:open="open.changes" title="Modifications" :count="`${totals.files} · +${totals.added} −${totals.removed}`"><SessionChanges :changes="detail.changes" /></BaseFold>
  <BaseFold v-if="detail.connectors.length" v-model:open="open.connectors" title="Connecteurs" :count="`${detail.connectors.filter((c) => c.calls).length}/${detail.connectors.length}`"><SessionConnectors :connectors="detail.connectors" /></BaseFold>
</template>
