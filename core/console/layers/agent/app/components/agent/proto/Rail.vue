<script setup lang="ts">
// PROTOTYPE: an agent's rail: its figures, its place in the organisation, its versions and what each gave, its alternatives side by side,
// and where it is declared.
import type { ProtoAgent, ProtoPost } from "../../../utils/prototypeOrg";

const props = defineProps<{ agent: ProtoAgent; boss: ProtoAgent | null; team: ProtoAgent[]; agents: ProtoAgent[] }>();
const tiles = computed(() => props.agent.relay ? [
  { label: "En cours", value: props.agent.stats.active }, { label: "Relèves", value: props.agent.stats.total },
  { label: "Coût 30 j", value: usd(props.agent.stats.cost30) }, { label: "Durée d'une relève", value: agentProtoHours(props.agent.stats.medianHours) },
] : [
  { label: "En cours", value: props.agent.stats.active }, { label: "Affectations", value: props.agent.stats.total },
  { label: "Réussite", value: agentProtoPercent(props.agent.stats.success) }, { label: "Coût 30 j", value: usd(props.agent.stats.cost30) },
  { label: "Durée médiane", value: agentProtoHours(props.agent.stats.medianHours) }, { label: "Directeur / affectation", value: props.agent.stats.interventions ?? "—" },
]);
const posts = computed(() => agentProtoPostsOf(props.agent.id));
const holders = (p: ProtoPost) => p.holders.map((h) => props.agents.find((a) => a.id === h.agent)!);
</script>

<template>
  <BaseFold title="Bilan" icon="i-lucide-gauge">
    <BaseTiles :tiles="tiles" />
    <p v-if="agent.relay" class="proto-hint proto-hint--after">Un master se relaie : quand le contexte de sa relève se remplit, le poste passe la main à l'un de
      ses agents, tiré selon les poids ; la passation s'écrit au journal du board, qui fait la mémoire.</p>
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
        <span class="proto-versions__figures num">{{ v.assignments }} {{ agent.relay ? "relève(s)" : "affectation(s)" }}<template v-if="v.success !== null"> · {{ agentProtoPercent(v.success) }}</template> · {{ v.cost === null ? "—" : usd(v.cost) }}</span>
      </li>
    </ol>
  </BaseFold>
  <BaseFold v-if="posts.length" title="Ses postes" icon="i-lucide-briefcase" :count="posts.length">
    <div v-for="{ post } in posts" :key="post.id" class="proto-held">
      <p class="proto-held__head"><b>{{ post.label }}</b> · {{ post.scope }}<span class="num">{{ agentProtoShare(post, agent.id) }}</span></p>
      <p class="proto-hint">{{ post.rule }}</p>
      <table v-if="post.holders.length > 1" class="proto-compare">
        <thead><tr><th /><th v-for="a in holders(post)" :key="a.id"><NuxtLink :to="agentProtoPath(a.id)" class="proto-compare__who"><AgentProtoFace :agent="a" size="s" />{{ a.name.split(" ").pop() }}</NuxtLink></th></tr></thead>
        <tbody>
          <tr><th>Poids</th><td v-for="a in holders(post)" :key="a.id" class="num">{{ post.holders.find((h) => h.agent === a.id)!.weight }}</td></tr>
          <tr><th>{{ post.current ? "Relèves" : "Affectations" }}</th><td v-for="a in holders(post)" :key="a.id" class="num">{{ a.stats.total }}</td></tr>
          <tr v-if="!post.current"><th>Réussite</th><td v-for="a in holders(post)" :key="a.id" class="num">{{ agentProtoPercent(a.stats.success) }}</td></tr>
          <tr><th>Coût / {{ post.current ? "relève" : "carte" }}</th><td v-for="a in holders(post)" :key="a.id" class="num">{{ a.stats.costPerCard === null ? "—" : usd(a.stats.costPerCard) }}</td></tr>
          <tr><th>Durée</th><td v-for="a in holders(post)" :key="a.id" class="num">{{ agentProtoHours(a.stats.medianHours) }}</td></tr>
          <tr v-if="!post.current"><th>Directeur</th><td v-for="a in holders(post)" :key="a.id" class="num">{{ a.stats.interventions }}</td></tr>
          <tr><th>Modèle</th><td v-for="a in holders(post)" :key="a.id">{{ a.model }}</td></tr>
        </tbody>
      </table>
    </div>
    <p v-if="posts.some(({ post }) => post.holders.length > 1)" class="proto-hint">Les agents d'un même poste font le même travail : c'est là qu'ils se comparent.</p>
  </BaseFold>
  <BaseFold title="Fichier" icon="i-lucide-file-code">
    <BaseFacts :facts="[
      { label: 'Déclaré', value: agent.file, mono: true },
      { label: 'Complété', value: agent.completedBy ?? '—' },
      { label: 'Version', value: agent.version, mono: true },
    ]" />
  </BaseFold>
</template>
