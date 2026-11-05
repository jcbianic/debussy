<script setup lang="ts">
// L'onglet « DAG de session » d'une carte orchestrée : lit le DAG au cœur (jamais simulé) et le dessine (SessionDagChart).
import type { Card } from "~/data/types";
import type { DagNodeView } from "../../../contract-guildery/orchestrated";
import { useAgentThread, useCardDag } from "~/composables/card-detail/dag";
import { agentThreadTarget } from "~/utils/sessionDag";

const props = defineProps<{ card: Card }>();
const gw = useGateway();
const { dag, state, error, reload } = useCardDag(computed(() => props.card.task), computed(() => props.card.rev), gw);
const D = L.card.dag;
// Le graphe dit le nœud choisi ; le fil de son sous-agent est lu ici (lecture seule) et lui est rendu en prop.
const picked = ref<DagNodeView>();
const { thread } = useAgentThread(computed(() => props.card.task), computed(() => agentThreadTarget(picked.value)?.agentId), gw);
</script>

<template>
  <section class="pane" :aria-label="L.card.tabs.dag">
    <p v-if="state === 'loading'" class="msg" role="status">{{ D.loading }}</p>
    <p v-else-if="state === 'error'" class="msg bad" role="alert">{{ D.unavailable }} : {{ error }} <button type="button" class="retry" @click="reload()">{{ D.retry }}</button></p>
    <p v-else-if="dag && !dag.nodes.length" class="msg" role="status">{{ D.empty }}</p>
    <CardSessionDagChart v-else-if="dag" :dag="dag" :thread="thread" @select="picked = $event" />
  </section>
</template>

<style scoped>
.pane { min-width: 0; }
.msg { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.msg.bad { color: var(--sk-bad); }
.retry { border: 0; background: none; padding: 0; font: inherit; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
</style>
