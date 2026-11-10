<script setup lang="ts">
// An agent's rail: who it presents itself as (its face, its name, its personality), what it may do (who declares it, its model and
// effort, its skills, the tools it has, those it never has) and where it sits (its department, whom it reports to, who reports to it,
// each leading to its page; ADR 0042, D7). `face`: where its image is served, null when it names none; an image that
// does not load is not drawn.
import type { AgentView } from "../../utils/assignments";

const props = defineProps<{ agent: AgentView; face: string | null }>();
const broken = ref(false);
const BY: Record<string, string> = { core: "le core", instance: "l'instance" };
const facts = computed(() => [
  { label: "Déclaré par", value: props.agent.declared_by.map((w) => BY[w] ?? w).join(" + ") || "personne" },
  { label: "Modèle", value: props.agent.model }, { label: "Effort", value: props.agent.effort },
  { label: "Skills", value: props.agent.skills.join(", ") },
  { label: "Outils", value: props.agent.allowed_tools.join(", ") || "tous", mono: true },
  { label: "Jamais", value: props.agent.disallowed_tools.join(", ") || "aucun", mono: true },
]);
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
  <BaseFold title="Organisation" icon="i-lucide-network">
    <dl class="facts" data-test="agent-line">
      <dt>Département</dt><dd>{{ agent.department || "—" }}</dd>
      <dt>Rend compte à</dt>
      <dd><NuxtLink v-if="agent.reports_to" :to="agentPath(agent.reports_to)" class="agent-link">{{ agent.reports_to_name }}</NuxtLink><template v-else>personne</template></dd>
      <dt>Lui rendent compte</dt>
      <dd v-if="agent.reports.length" class="agent-reports">
        <NuxtLink v-for="r in agent.reports" :key="r.id" :to="agentPath(r.id)" class="agent-link">{{ r.name }}</NuxtLink>
      </dd>
      <dd v-else>personne</dd>
    </dl>
    <span v-if="agent.line_error" class="agent-error" data-test="agent-line-error">{{ agent.line_error }}</span>
  </BaseFold>
</template>
