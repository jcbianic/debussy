<script setup lang="ts">
// An agent's rail: who it presents itself as (its face, its name, its personality), what it may do (who declares it, its model and
// effort, its skills, the tools it has, those it never has), and its function with the posts it holds, each where it is, with its
// share of their assignments (ADR 0042). `face`: where its image is served, null when it names none; an image that does not load is
// not drawn.
import type { AgentPost, AgentView } from "../../utils/assignments";

const props = defineProps<{ agent: AgentView; face: string | null; posts: AgentPost[] }>();
const broken = ref(false);
const BY: Record<string, string> = { core: "le core", instance: "l'instance" };
const facts = computed(() => [
  { label: "Déclaré par", value: props.agent.declared_by.map((w) => BY[w] ?? w).join(" + ") || "personne" },
  { label: "Modèle", value: props.agent.model }, { label: "Effort", value: props.agent.effort },
  { label: "Skills", value: props.agent.skills.join(", ") },
  { label: "Outils", value: props.agent.allowed_tools.join(", ") || "tous", mono: true },
  { label: "Jamais", value: props.agent.disallowed_tools.join(", ") || "aucun", mono: true },
]);
const held = computed(() => props.posts.map((p) => ({ label: p.post, value: `${p.scope_name} · poids ${p.weight} · ${p.share} %` })));
</script>

<template>
  <BaseFold title="Persona" icon="i-lucide-user-round">
    <div class="agent-persona" data-test="agent-persona">
      <img v-if="face && !broken" class="agent-face" :src="face" :alt="`Le visage de ${agent.name || agent.id}`" data-test="agent-face" @error="broken = true">
      <template v-if="agent.name || agent.personality">
        <b v-if="agent.name">{{ agent.name }}</b>
        <p v-if="agent.personality">{{ agent.personality }}</p>
      </template>
      <BaseEmpty v-else>Aucun persona : l'agent ne se présente pas.</BaseEmpty>
    </div>
  </BaseFold>
  <BaseFold title="Permissions" icon="i-lucide-shield">
    <BaseFacts :facts="facts" data-test="agent-permissions" />
  </BaseFold>
  <BaseFold title="Postes" icon="i-lucide-network">
    <div data-test="agent-posts">
      <BaseFacts :facts="[{ label: 'Fonction', value: agent.function, mono: true }, ...held]" />
      <BaseEmpty v-if="!agent.function">Aucune fonction : il ne tient aucun poste, il ne reçoit que des délégations.</BaseEmpty>
      <BaseEmpty v-else-if="!posts.length">Aucun poste ne le prend encore.</BaseEmpty>
    </div>
  </BaseFold>
</template>
