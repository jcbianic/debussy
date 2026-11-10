<script setup lang="ts">
// PROTOTYPE: an agent's rail: its figures, its place in the organisation, its versions and what each gave, its alternatives side by side,
// and where it is declared.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

const props = defineProps<{ agent: ProtoAgent; boss: ProtoAgent | null; team: ProtoAgent[]; alternatives: ProtoAgent[] }>();
const tiles = computed(() => props.agent.long ? [
  { label: "En cours", value: props.agent.stats.active }, { label: "Sessions", value: props.agent.long },
  { label: "Coût 30 j", value: usd(props.agent.stats.cost30) }, { label: "Depuis", value: props.agent.versions[props.agent.versions.length - 1]!.date },
] : [
  { label: "En cours", value: props.agent.stats.active }, { label: "Affectations", value: props.agent.stats.total },
  { label: "Réussite", value: agentProtoPercent(props.agent.stats.success) }, { label: "Coût 30 j", value: usd(props.agent.stats.cost30) },
  { label: "Durée médiane", value: agentProtoHours(props.agent.stats.medianHours) }, { label: "Directeur / affectation", value: props.agent.stats.interventions ?? "—" },
]);
const side = computed(() => [props.agent, ...props.alternatives]);
</script>

<template>
  <BaseFold title="Bilan" icon="i-lucide-gauge">
    <BaseTiles :tiles="tiles" />
    <p v-if="agent.long" class="proto-hint proto-hint--after">Un master tient une affectation longue, son board, que jouent ses sessions l'une après l'autre : il se juge au flux de son
      board plus qu'à un taux de réussite.</p>
  </BaseFold>
  <BaseFold title="Hiérarchie" icon="i-lucide-network">
    <p class="proto-label">Rend compte à</p>
    <NuxtLink v-if="boss" :to="agentProtoPath(boss.id)" class="proto-person"><AgentProtoFace :agent="boss" size="s" /><span>{{ boss.name }}</span></NuxtLink>
    <p v-else class="proto-person"><UIcon name="i-lucide-user-round" class="icon-s" />Le Directeur</p>
    <template v-if="team.length">
      <p class="proto-label">Son équipe</p>
      <NuxtLink v-for="m in team" :key="m.id" :to="agentProtoPath(m.id)" class="proto-person"><AgentProtoFace :agent="m" size="s" /><span>{{ m.name }}</span></NuxtLink>
    </template>
  </BaseFold>
  <BaseFold title="Versions" icon="i-lucide-git-commit-vertical" :count="agent.versions.length">
    <ol class="proto-versions">
      <li v-for="(v, i) in agent.versions" :key="v.id" :data-current="i === 0 || undefined">
        <span class="proto-versions__head"><span class="proto-version" :data-current="i === 0 || undefined">{{ v.id }}</span><span class="num">{{ v.date }}</span></span>
        <span class="proto-versions__note">{{ v.note }}</span>
        <span class="proto-versions__figures num">{{ v.assignments }} {{ v.sessions ? "session(s)" : "affectation(s)" }}<template v-if="v.success !== null"> · {{ agentProtoPercent(v.success) }}</template> · {{ v.cost === null ? "—" : usd(v.cost) }}</span>
      </li>
    </ol>
  </BaseFold>
  <BaseFold v-if="alternatives.length" title="En alternance" icon="i-lucide-arrow-left-right">
    <p class="proto-hint">Même fonction, même board, mêmes types de carte : une carte sur deux.</p>
    <table class="proto-compare">
      <thead><tr><th /><th v-for="a in side" :key="a.id"><NuxtLink :to="agentProtoPath(a.id)" class="proto-compare__who"><AgentProtoFace :agent="a" size="s" />{{ a.name.split(" ").pop() }}</NuxtLink></th></tr></thead>
      <tbody>
        <tr><th>Cartes</th><td v-for="a in side" :key="a.id" class="num">{{ a.stats.total }}</td></tr>
        <tr><th>Réussite</th><td v-for="a in side" :key="a.id" class="num">{{ agentProtoPercent(a.stats.success) }}</td></tr>
        <tr><th>Coût / carte</th><td v-for="a in side" :key="a.id" class="num">{{ a.stats.costPerCard === null ? "—" : usd(a.stats.costPerCard) }}</td></tr>
        <tr><th>Durée</th><td v-for="a in side" :key="a.id" class="num">{{ agentProtoHours(a.stats.medianHours) }}</td></tr>
        <tr><th>Directeur</th><td v-for="a in side" :key="a.id" class="num">{{ a.stats.interventions }}</td></tr>
        <tr><th>Modèle</th><td v-for="a in side" :key="a.id">{{ a.model }}</td></tr>
      </tbody>
    </table>
    <p class="proto-hint">Sur {{ side.reduce((n, a) => n + a.stats.total, 0) }} cartes : un écart de quelques points est encore du bruit.</p>
  </BaseFold>
  <BaseFold title="Fichier" icon="i-lucide-file-code">
    <BaseFacts :facts="[
      { label: 'Déclaré', value: agent.file, mono: true },
      { label: 'Complété', value: agent.completedBy ?? '—' },
      { label: 'Version', value: agent.version, mono: true },
    ]" />
  </BaseFold>
</template>
