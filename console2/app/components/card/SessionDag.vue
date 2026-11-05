<script setup lang="ts">
// L'onglet « DAG de session » d'une carte orchestrée : lit le DAG au cœur (jamais simulé) et le dessine (SessionDagChart).
import type { Card } from "~/data/types";
import { useCardDag } from "~/composables/card-detail/dag";

const props = defineProps<{ card: Card }>();
const gw = useGateway();
const { dag, state, error, reload } = useCardDag(computed(() => props.card.task), computed(() => props.card.rev), gw);
const D = L.card.dag;
</script>

<template>
  <section class="pane" :aria-label="L.card.tabs.dag">
    <p v-if="state === 'loading'" class="msg" role="status">{{ D.loading }}</p>
    <p v-else-if="state === 'error'" class="msg bad" role="alert">{{ D.unavailable }} : {{ error }} <button type="button" class="retry" @click="reload()">{{ D.retry }}</button></p>
    <p v-else-if="dag && !dag.nodes.length" class="msg" role="status">{{ D.empty }}</p>
    <CardSessionDagChart v-else-if="dag" :dag="dag" />
  </section>
</template>

<style scoped>
.pane { min-width: 0; }
.msg { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.msg.bad { color: var(--sk-bad); }
.retry { border: 0; background: none; padding: 0; font: inherit; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
</style>
