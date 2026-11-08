<script setup lang="ts">
// Le rail d'une session, tout en haut de la page : les actes (arrêter le run, fermer), puis des sections qui se replient, repliables d'un
// coup (« Tout replier »). Aujourd'hui ce que la passerelle sait dire : l'environnement, les métriques clés, le dernier résultat.
import type { Chat } from "../../utils/chat";
import type { SessionView } from "../../utils/sessions";

const props = defineProps<{ session: SessionView; chat: Chat; now: number; busy: boolean }>();
defineEmits<{ stop: []; archive: [] }>();
const open = reactive({ env: true, metrics: true, result: true });
const setAll = (v: boolean) => { open.env = open.metrics = open.result = v; };
const environment = computed(() => [
  { label: "Dossier", value: props.session.cwd, mono: true },
  { label: "Modèle", value: modelLabel(props.session) },
  { label: "Owner", value: props.session.owner },
  { label: "Fil", value: props.session.thread },
  { label: "Démarrée", value: shortTime(props.session.started_at) },
]);
const metrics = computed(() => [
  { label: "Coût", value: usd(props.session.cost_usd) },
  { label: "Durée", value: duration(props.session.started_at, props.session.ended_at, props.now) },
  { label: "Runs", value: props.chat.runs.length },
  { label: "Tours", value: props.chat.runs.reduce((t, r) => t + (r.turns ?? 0), 0) },
  { label: "En attente", value: props.chat.queue.length, wide: true },
]);
const finished = computed(() => [...props.chat.runs].reverse().find((r) => r.result));
</script>

<template>
  <div class="rail-tools">
    <SessionActions :session="session" :busy="busy" @stop="$emit('stop')" @archive="$emit('archive')" />
    <span class="rail-tools__fold"><button type="button" @click="setAll(false)">Tout replier</button><button type="button" @click="setAll(true)">Tout déplier</button></span>
  </div>
  <BaseFold v-model:open="open.env" title="Environnement"><BaseFacts :facts="environment" data-test="env" /></BaseFold>
  <BaseFold v-model:open="open.metrics" title="Métriques"><BaseTiles :tiles="metrics" data-test="metrics" /></BaseFold>
  <BaseFold v-if="finished" v-model:open="open.result" title="Résultat" :count="`run ${finished.n}`"><p class="rail-result" data-test="result">{{ finished.result }}</p></BaseFold>
</template>
