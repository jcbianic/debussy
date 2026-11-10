<script setup lang="ts">
// PROTOTYPE: asking an agent to learn from its assignments (the Director's answer on memory: the agent keeps none, but it can be asked to
// read its history and to propose a new version of its instructions, which the Director accepts or not). The Director alone asks it, from
// the agent's page: neither the agent above nor a rhythm does. Nothing is sent: a stub.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

const props = defineProps<{ agent: ProtoAgent; total: number }>();
const emit = defineEmits<{ close: [] }>();
type Span = "since" | "last" | "all";
const span = ref<Span>("since");
const asked = ref(false);
const OPTIONS = computed(() => [
  { id: "since" as const, label: `Depuis la version ${props.agent.version}` },
  { id: "last" as const, label: "Les 10 dernières" },
  { id: "all" as const, label: `Toutes · ${props.total}` },
]);
</script>

<template>
  <section class="proto-learn">
    <h2 class="proto-section__title"><UIcon name="i-lucide-graduation-cap" class="icon-s" />Apprendre de ses affectations</h2>
    <template v-if="!asked">
      <p>Une affectation de <b>{{ agent.name }}</b> relira ces affectations : leur issue, le journal de leur owner, ce que le Directeur a dû
        reprendre, ce qu'elles ont coûté. Elle proposera une nouvelle version de ses instructions dans <code>{{ agent.file }}</code>, une
        décision que le Directeur prend : rien ne change avant.</p>
      <BaseSegmented v-model="span" :options="OPTIONS" label="Quelles affectations relire" />
      <div class="proto-learn__acts">
        <UButton icon="i-lucide-send" :label="`Demander à ${agent.name}`" @click="asked = true" />
        <UButton color="neutral" variant="ghost" label="Annuler" @click="emit('close')" />
      </div>
    </template>
    <BaseNotice v-else tone="ok" icon="i-lucide-check">
      Demandé (prototype : rien n'est parti). La proposition arrivera comme une décision : la version suivante de {{ agent.name }}, son
      diff, et les affectations qui la motivent.
    </BaseNotice>
  </section>
</template>
