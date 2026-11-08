<script setup lang="ts">
// L'onglet « DAG de session » d'une carte orchestrée : lit le DAG au cœur (jamais simulé), le dessine (SessionDagChart) et ouvre la sous-session
// choisie dans un bottom sheet (SubSessionSheet). Le graphe dit le nœud choisi (`selected`) et qu'on l'ouvre (`open`) ; le sheet change `selected`
// par ◀ ▶, donc le surlignage du graphe suit. Le fil du sous-agent est lu ici (lecture seule), seulement tant que le sheet est ouvert sur un agent.
import type { Card } from "~/data/types";
import { useAgentThread, useCardDag } from "~/composables/card-detail/dag";
import { agentThreadTarget, subSession } from "~/utils/sessionDag";

const props = defineProps<{ card: Card }>();
const gw = useGateway();
const { dag, state, error, reload } = useCardDag(computed(() => props.card.task), computed(() => props.card.rev), gw);
const D = L.card.dag;
const selected = ref<string>();
const open = ref(false);
const chart = ref<{ focusSelected: () => void } | null>(null);
const sub = computed(() => (dag.value && selected.value ? subSession(dag.value, selected.value) : undefined));
// Un nœud qui disparaît d'une relecture ferme le sheet : il n'a plus rien à montrer.
watch(sub, (s) => { if (!s) open.value = false; });
const { thread } = useAgentThread(computed(() => props.card.task), computed(() => (open.value ? agentThreadTarget(sub.value?.node)?.agentId : undefined)), gw);
</script>

<template>
  <section class="pane" :aria-label="L.card.tabs.dag">
    <p v-if="state === 'loading'" class="msg" role="status">{{ D.loading }}</p>
    <p v-else-if="state === 'error'" class="msg bad" role="alert">{{ D.unavailable }} : {{ error }} <button type="button" class="retry" @click="reload()">{{ D.retry }}</button></p>
    <p v-else-if="dag && !dag.nodes.length" class="msg" role="status">{{ D.empty }}</p>
    <CardSessionDagChart v-else-if="dag" ref="chart" v-model:selected="selected" :dag="dag" @open="open = true" />
    <CardSubSessionSheet v-model:open="open" :sub="sub" :thread="thread" @select="selected = $event" @closed="chart?.focusSelected()" />
  </section>
</template>

<style scoped>
.pane { min-width: 0; }
.msg { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.msg.bad { color: var(--sk-bad); }
.retry { border: 0; background: none; padding: 0; font: inherit; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
</style>
