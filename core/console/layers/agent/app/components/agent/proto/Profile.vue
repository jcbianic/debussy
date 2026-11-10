<script setup lang="ts">
// PROTOTYPE: who an agent is, as its file (and a board that completes it) declares it: its persona (its face, its name, its personality),
// its instructions, its permissions (skills, the tools it has, those it never has), its model and effort, its function (the kind of post
// it may hold) and the posts it holds.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

const props = defineProps<{ agent: ProtoAgent }>();
const posts = computed(() => agentProtoPostsOf(props.agent.id));
</script>

<template>
  <section class="proto-section">
    <h2 class="proto-section__title"><UIcon name="i-lucide-venetian-mask" class="icon-s" />Persona</h2>
    <div class="proto-persona" :data-tint="agentProtoDepartment(agent.department).tint">
      <AgentProtoFace :agent="agent" size="xl" />
      <div class="proto-persona__text">
        <p class="proto-persona__name">{{ agent.name }}</p>
        <p class="proto-persona__tagline">{{ agent.tagline }}</p>
        <blockquote class="proto-quote">{{ agent.personality }}</blockquote>
        <p class="proto-source"><UIcon name="i-lucide-image" class="icon-s" />visage : <code>imagery/{{ agent.id }}.svg</code></p>
      </div>
    </div>
  </section>

  <section class="proto-section">
    <h2 class="proto-section__title"><UIcon name="i-lucide-scroll-text" class="icon-s" />Instructions<span class="proto-section__hint">version {{ agent.version }} · ajoutées au prompt système de Claude Code</span></h2>
    <div class="proto-instructions"><BaseMarkdown :text="agent.instructions" /></div>
  </section>

  <section class="proto-section">
    <h2 class="proto-section__title"><UIcon name="i-lucide-shield-check" class="icon-s" />Permissions</h2>
    <dl class="proto-perms">
      <dt>Modèle</dt>
      <dd><span class="proto-chip">{{ agent.model }}</span><span class="proto-chip">effort {{ agent.effort }}</span>
        <span v-if="agent.completedBy" class="proto-source"><UIcon name="i-lucide-layers" class="icon-s" />complété par le {{ agent.completedBy }}</span></dd>
      <dt>Skills</dt>
      <dd><span v-for="s in agent.skills" :key="s" class="proto-chip"><UIcon name="i-lucide-sparkles" class="icon-s" />{{ s }}</span><span v-if="!agent.skills.length" class="proto-none">aucun</span></dd>
      <dt>Outils permis</dt>
      <dd><span v-for="t in agent.allowedTools ?? []" :key="t" class="proto-chip proto-chip--mono">{{ t }}</span><span v-if="!agent.allowedTools" class="proto-none">tous les outils</span></dd>
      <dt>Jamais</dt>
      <dd><span v-for="t in agent.disallowedTools" :key="t" class="proto-chip proto-chip--mono proto-chip--no">{{ t }}</span><span v-if="!agent.disallowedTools.length" class="proto-none">rien d'interdit</span></dd>
      <dt>Fonction</dt>
      <dd><span v-if="agent.kind" class="proto-chip proto-chip--kind">{{ agent.kind }}</span><span v-else class="proto-none">aucune : ne tient pas de poste, reçoit des délégations</span></dd>
      <dt>{{ posts.length ? "Postes" : "Délégations" }}</dt>
      <dd>
        <span v-for="{ post } in posts" :key="post.id" class="proto-chip">{{ post.label }} · {{ post.scope }} · {{ agentProtoShare(post, agent.id) }}</span>
        <template v-if="!posts.length"><span v-for="f in agent.functions" :key="f" class="proto-chip">{{ f.replace("Délégation : ", "") }}</span></template>
      </dd>
    </dl>
  </section>
</template>
